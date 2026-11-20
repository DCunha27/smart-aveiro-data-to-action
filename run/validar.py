"""Validação rotativa do modelo do corredor, rua a rua.

Cada dobra retira uma rua inteira das contagens (nunca a Av. 25 de Abril), recalcula só o
routeSampler, simula a base e compara, nas arestas retiradas, o fluxo simulado com o medido.

Critério: GEH < 5 em >= 70% das arestas retidas com >= 100 veíc/h, erro relativo mediano <= 30%,
e erro menor do que o de dois modelos nulos (bootstrap emparelhado):
  1. procura aleatória com o mesmo total;
  2. interpolação pelo troço medido mais próximo que não foi retirado.

Uso:
    python -m run.validar           # escreve results/validacao_C.json (cerca de 5 min)
"""
from __future__ import annotations

import json
import math
import random
import statistics
import time

import sumolib

from ingest.common import RAIZ
from model import build_demand
from model.common import CORRIDAS, REDE_BASE
from model.medido import fluxos_medidos, geh

from . import sumo_c

DOBRAS = 4
FLUXO_MINIMO = 100
GEH_OK, PCT_MINIMO, ERRO_MAXIMO = 5, 70, 0.30
CONFIANCA_NULOS = 0.95
REAMOSTRAGENS = 5000
RUA_NUNCA_RETIRADA = sumo_c.RUA_C


def ruas_das_dobras(medidos: dict) -> list[str]:
    """As ruas com mais arestas medidas >= 100 veíc/h, fora a Av. 25 de Abril."""
    conta: dict[str, int] = {}
    for v in medidos.values():
        if v["veic_h"] >= FLUXO_MINIMO and v["rua"] != RUA_NUNCA_RETIRADA:
            conta[v["rua"]] = conta.get(v["rua"], 0) + 1
    return [r for r, n in sorted(conta.items(), key=lambda kv: (-kv[1], kv[0])) if n >= 3][:DOBRAS]


def vizinho_medido(rede, aresta: str, medidos: dict, fora: set[str]) -> float:
    """Modelo nulo 2: fluxo medido da aresta medida mais próxima que ficou na calibração."""
    meio = lambda e: rede.getEdge(e).getShape()[len(rede.getEdge(e).getShape()) // 2]
    x, y = meio(aresta)
    perto = min((e for e in medidos if e not in fora), key=lambda e: math.dist((x, y), meio(e)))
    return medidos[perto]["veic_h"]


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    p, d = k / n, 1 + z * z / n
    c, m = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(100 * (c - m), 1), round(100 * (c + m), 1)]


def prob_melhor(modelo: list[float], nulo: list[float], semente: int = 7) -> float:
    """Bootstrap emparelhado: probabilidade de o erro mediano do modelo ser menor do que o do nulo."""
    rnd, n, ganhos = random.Random(semente), len(modelo), 0
    for _ in range(REAMOSTRAGENS):
        idx = [rnd.randrange(n) for _ in range(n)]
        ganhos += statistics.median(modelo[i] for i in idx) < statistics.median(nulo[i] for i in idx)
    return ganhos / REAMOSTRAGENS


def validar(semente: int = 1) -> dict:
    t0 = time.time()
    medidos = fluxos_medidos()
    rede = sumolib.net.readNet(str(REDE_BASE))
    pasta = CORRIDAS / "validacao"

    # Modelo nulo 1: procura aleatória, escalada para o mesmo total nas arestas medidas.
    ensaio_v = pasta / "aleatoria_ensaio.trips.xml"
    pasta.mkdir(parents=True, exist_ok=True)
    sumo_c.gerar_procura(REDE_BASE, ensaio_v, semente, 5000)
    ensaio = sumo_c.simular(REDE_BASE, ensaio_v, pasta / "aleatoria_ensaio", semente)
    escala = sum(v["veic_h"] for v in medidos.values()) / max(sum(ensaio["fluxos"].get(e, 0) for e in medidos), 1)
    sumo_c.gerar_procura(REDE_BASE, pasta / "aleatoria.trips.xml", semente, 5000 * escala)
    aleatoria = sumo_c.simular(REDE_BASE, pasta / "aleatoria.trips.xml", pasta / "aleatoria", semente)["fluxos"]

    dobras, pontos = [], []
    for i, rua in enumerate(ruas_das_dobras(medidos)):
        fora = {e for e, v in medidos.items() if v["rua"] == rua}
        viagens, _ = build_demand.calibrar(pasta, semente, medidos, excluir=fora, nome=f"dobra{i}")
        corrida = sumo_c.simular(REDE_BASE, viagens, pasta / f"dobra{i}", semente)
        retidas = [e for e in fora if medidos[e]["veic_h"] >= FLUXO_MINIMO]
        for e in retidas:
            m = medidos[e]["veic_h"]
            pontos.append({"rua": rua, "aresta": e, "medido": round(m),
                           "modelo": round(corrida["fluxos"].get(e, 0)),
                           "nulo_aleatorio": round(aleatoria.get(e, 0)),
                           "nulo_vizinho": round(vizinho_medido(rede, e, medidos, fora))})
        meus = [x for x in pontos if x["rua"] == rua]
        dobras.append({"rua": rua, "arestas_retidas": len(retidas),
                       "pct_geh_menor_5": round(100 * sum(geh(x["medido"], x["modelo"]) < GEH_OK for x in meus) / len(meus), 1),
                       "erro_relativo_mediano": round(statistics.median(abs(x["modelo"] - x["medido"]) / x["medido"] for x in meus), 3),
                       "pct_teleportes": round(100 * corrida["pct_teleportes"], 2)})

    erro = lambda chave: [abs(x[chave] - x["medido"]) / x["medido"] for x in pontos]
    n, k = len(pontos), sum(geh(x["medido"], x["modelo"]) < GEH_OK for x in pontos)
    pct, mediano = 100 * k / n, statistics.median(erro("modelo"))
    nulos = {nome: {"erro_relativo_mediano": round(statistics.median(erro(chave)), 3),
                    "pct_geh_menor_5": round(100 * sum(geh(x["medido"], x[chave]) < GEH_OK for x in pontos) / n, 1),
                    "prob_modelo_melhor": round(prob_melhor(erro("modelo"), erro(chave)), 3)}
             for nome, chave in (("procura_aleatoria", "nulo_aleatorio"), ("vizinho_mais_proximo", "nulo_vizinho"))}
    bate_nulos = all(v["prob_modelo_melhor"] >= CONFIANCA_NULOS for v in nulos.values())
    passou = pct >= PCT_MINIMO and mediano <= ERRO_MAXIMO and bate_nulos
    ic = wilson(k, n)
    resumo = (f"validação rotativa em {len(dobras)} ruas retiradas à vez ({n} arestas): GEH < 5 em {pct:.0f}% "
              f"(intervalo {ic[0]:.0f}–{ic[1]:.0f}%; critério ≥ {PCT_MINIMO}%), erro relativo mediano {100 * mediano:.0f}% "
              f"(critério ≤ {100 * ERRO_MAXIMO:.0f}%); modelos nulos: procura aleatória "
              f"{100 * nulos['procura_aleatoria']['erro_relativo_mediano']:.0f}%, vizinho mais próximo "
              f"{100 * nulos['vizinho_mais_proximo']['erro_relativo_mediano']:.0f}%"
              + ("" if bate_nulos else "; o modelo não bate os dois nulos com 95% de confiança"))
    return {"passou": passou, "resumo": resumo, "criterio": {"pct_geh_minimo": PCT_MINIMO, "erro_maximo": ERRO_MAXIMO,
                                                              "confianca_nulos": CONFIANCA_NULOS},
            "n_arestas_retidas": n, "pct_geh_menor_5": round(pct, 1), "intervalo_binomial_95": ic,
            "erro_relativo_mediano": round(mediano, 3), "modelos_nulos": nulos, "dobras": dobras, "pontos": pontos,
            "semente": semente, "segundos": round(time.time() - t0)}


def main() -> None:
    v = validar()
    sumo_c.VALIDACAO.write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")
    print("PASSOU" if v["passou"] else "NÃO PASSOU", "—", v["resumo"])
    for d in v["dobras"]:
        print("  ", d)
    print("  nulos:", v["modelos_nulos"])
    print(f"  {v['segundos']} s")


if __name__ == "__main__":
    main()
