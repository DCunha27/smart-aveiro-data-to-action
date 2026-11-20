"""Caso C — esqueleto SUMO de ponta a ponta, com procura ALEATÓRIA (ainda sem calibração).

Base e cenário de sentido único correm com a mesma procura (diferença emparelhada),
3 sementes, e cada semente regenera a procura. O resultado sai sempre como `ilustrativo`:
a procura aleatória só é escalada ao total medido (é o primeiro modelo nulo da validação).

Uso:
    python -m run.sumo_c            # escreve results/caso_C.json
"""
from __future__ import annotations

import json
import math
import shutil
import statistics
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import duckdb
import sumolib

from diagnose.casos import kpi
from ingest.common import PARQUET, RAIZ, p
from model import segment_edge
from model.build_network import plain_para_rede
from model.common import CORRIDAS, PLAIN, REDE_BASE, binario, correr, ferramenta

VERSAO_MODELO = "esqueleto-1 (procura aleatória)"
AQUECIMENTO_S, FIM_S = 900, 4500            # 15 min de aquecimento + 1 hora (17-18h)
HORA = 17
SEMENTES = (1, 2, 3)
VEIC_H_INICIAL = 5000                       # só para a corrida que mede a escala
PISO_RUIDO = 0.12                           # CV entre dias úteis da contagem das 17h
TELEPORTES_MAX = 0.02
RUA_C = "Avenida 25 de Abril"


# ------------------------------------------------------------------ o que os sensores mediram
def fluxos_medidos() -> dict[str, dict]:
    """veíc/h às 17-18h em dia útil por aresta SUMO (fonte única, corrigido pelo fator do dispositivo).

    Vários segmentos na mesma aresta: fica o máximo.
    """
    por_segmento = {(s, d): v for s, d, v in duckdb.execute(f"""
        select segmento, sentido_corredor, avg(h) from (
            select segmento, sentido_corredor, dia, sum(n) / any_value(fator) h
            from '{p(PARQUET / "edge_flows.parquet")}'
            where hour(janela) = {HORA} and dayofweek(janela) between 1 and 5 and fator is not null
            group by 1, 2, 3 having bool_and(disponivel))
        group by 1, 2""").fetchall()}
    saida: dict[str, dict] = {}
    for x in segment_edge.ler():
        v = por_segmento.get((x["segmento"], int(x["sentido_corredor"])))
        if v is not None and x["confianca"] != "baixa" and v > saida.get(x["aresta_sumo"], {"veic_h": -1})["veic_h"]:
            saida[x["aresta_sumo"]] = {"veic_h": v, "segmento": x["segmento"], "sentido": int(x["sentido_corredor"])}
    return saida


def geh(m: float, c: float) -> float:
    return math.sqrt(2 * (m - c) ** 2 / (m + c)) if m + c > 0 else 0.0


# ------------------------------------------------------------------ procura e simulação
def gerar_procura(rede: Path, destino: Path, semente: int, veic_h: float) -> None:
    """Viagens aleatórias com origens preferencialmente na fronteira da caixa."""
    correr(ferramenta("randomTrips.py") + [
        "-n", rede, "-o", destino, "-b", 0, "-e", FIM_S, "-p", 3600 / veic_h,
        "--fringe-factor", 10, "--min-distance", 300, "--seed", semente, "--validate",
    ])


def simular(rede: Path, viagens: Path, pasta: Path, semente: int) -> dict:
    """Uma corrida: reencaminhamento por dispositivo, contagens por aresta depois do aquecimento."""
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "saidas.add.xml").write_text(
        f'<additional><edgeData id="ponta" file="arestas.xml" begin="{AQUECIMENTO_S}" end="{FIM_S}" '
        f'excludeEmpty="true"/></additional>', encoding="utf-8")
    correr([
        binario("sumo"), "-n", rede, "-r", viagens, "-a", pasta / "saidas.add.xml",
        "--begin", 0, "--end", FIM_S, "--seed", semente,
        "--device.rerouting.probability", 1, "--device.rerouting.adaptation-interval", 10,
        "--ignore-route-errors", "--time-to-teleport", 300,
        "--statistic-output", pasta / "estatisticas.xml", "--duration-log.statistics",
        "--no-step-log", "--no-warnings",
    ])
    horas = (FIM_S - AQUECIMENTO_S) / 3600
    fluxos = {e.get("id"): (float(e.get("entered")) + float(e.get("departed"))) / horas
              for e in ET.parse(pasta / "arestas.xml").iter("edge")}
    est = ET.parse(pasta / "estatisticas.xml").getroot()
    inseridos = int(est.find("vehicles").get("inserted"))
    teleportes = int(est.find("teleports").get("total"))
    return {"fluxos": fluxos, "inseridos": inseridos, "teleportes": teleportes,
            "pct_teleportes": teleportes / max(inseridos, 1),
            "duracao_media_s": float(est.find("vehicleTripStatistics").get("duration"))}


# ------------------------------------------------------------------ cenário: patch sobre o plain-XML
def fechar_arestas(fechadas: set[str], prefixo: Path) -> Path:
    """Copia o plain-XML da base e reserva as arestas fechadas a bicicletas e peões.

    As arestas continuam a existir: os identificadores não mudam e a via libertada fica ciclovia.
    """
    prefixo.parent.mkdir(parents=True, exist_ok=True)
    for suf in ("nod", "con", "tll"):
        shutil.copy(f"{PLAIN}.{suf}.xml", f"{prefixo}.{suf}.xml")
    arvore = ET.parse(f"{PLAIN}.edg.xml")
    tocadas = 0
    for e in arvore.getroot().iter("edge"):
        if e.get("id") in fechadas:
            tocadas += 1
            for el in [e, *e.iter("lane")]:
                el.attrib.pop("disallow", None)
                el.set("allow", "bicycle pedestrian")
    if tocadas != len(fechadas):
        raise RuntimeError(f"arestas a fechar não encontradas no plain-XML: {len(fechadas) - tocadas}")
    arvore.write(f"{prefixo}.edg.xml", encoding="utf-8", xml_declaration=True)
    destino = Path(f"{prefixo}.net.xml")
    plain_para_rede(prefixo, destino)
    return destino


def reancorar(viagens: Path, destino: Path, fechadas: set[str], rede_base) -> int:
    """Viagens com origem ou destino numa aresta fechada passam para a aresta aberta mais próxima."""
    def vizinha(ident: str) -> str:
        forma = rede_base.getEdge(ident).getShape()
        x, y = forma[len(forma) // 2]
        cand = [(d, e.getID()) for e, d in rede_base.getNeighboringEdges(x, y, 150)
                if e.getID() not in fechadas and e.allows("passenger")]
        return min(cand)[1]
    troca = {e: vizinha(e) for e in fechadas}
    arvore, n = ET.parse(viagens), 0
    for v in arvore.getroot().iter("trip"):
        for k in ("from", "to"):
            if v.get(k) in troca:
                v.set(k, troca[v.get(k)])
                n += 1
    arvore.write(destino, encoding="utf-8", xml_declaration=True)
    return n


def arestas_a_fechar(cenario: dict) -> tuple[set[str], list[str]]:
    """Arestas SUMO do sentido que deixa de circular, a partir do JSON de cenário."""
    alt = next(a for a in cenario["alteracoes"] if a["tipo"] == "sentido_unico")
    fechado = 1 - alt["sentido_corredor_mantido"]
    pares = {(x["segmento"], int(x["sentido_corredor"])): x["aresta_sumo"] for x in segment_edge.ler()}
    arestas = {pares[(s, fechado)] for s in alt["segmentos"] if (s, fechado) in pares}
    sem = [s for s in alt["segmentos"] if (s, fechado) not in pares]
    return arestas, sem


def cenario_por_omissao() -> dict:
    """Sentido único nos troços de limite 30 da Av. 25 de Abril, mantendo o sentido 0."""
    segs = [r[0] for r in duckdb.execute(f"""
        select segmento from '{p(PARQUET / "ref_segments.parquet")}'
        where nome = '{RUA_C}' and vmax_ms between 8.3 and 8.4 order by 1""").fetchall()]
    conhecidos = {x["segmento"] for x in segment_edge.ler()}
    return {"nome": "Sentido único na Av. 25 de Abril, com a via libertada para ciclovia",
            "janela": {"tipo_dia": "util", "hora": HORA},
            "alteracoes": [{"tipo": "sentido_unico", "segmentos": [s for s in segs if s in conhecidos],
                            "sentido_corredor_mantido": 0}]}


# ------------------------------------------------------------------ o caso
def caso_c(cenario: dict | None = None, sementes=SEMENTES) -> dict:
    cenario = cenario or cenario_por_omissao()
    t0 = time.time()
    rede_base = sumolib.net.readNet(str(REDE_BASE))
    medidos = fluxos_medidos()
    fechadas, sem_aresta = arestas_a_fechar(cenario)
    if not fechadas:
        raise RuntimeError("nenhum dos segmentos do cenário tem aresta SUMO em segment_edge.csv")
    pasta = CORRIDAS / "caso_c"
    rede_cen = fechar_arestas(fechadas, pasta / "cenario" / "cenario")

    # Escala da procura aleatória: uma corrida de ensaio e a razão medido ÷ simulado nas arestas medidas.
    gerar_procura(REDE_BASE, pasta / "ensaio.trips.xml", 0, VEIC_H_INICIAL)
    ensaio = simular(REDE_BASE, pasta / "ensaio.trips.xml", pasta / "ensaio", 0)
    soma_m = sum(v["veic_h"] for v in medidos.values())
    soma_s = sum(ensaio["fluxos"].get(e, 0) for e in medidos)
    veic_h = VEIC_H_INICIAL * soma_m / max(soma_s, 1)

    corridas = []
    for s in sementes:                       # cada semente regenera a procura
        viagens = pasta / f"s{s}.trips.xml"
        gerar_procura(REDE_BASE, viagens, s, veic_h)
        reanc = reancorar(viagens, pasta / f"s{s}.cenario.trips.xml", fechadas, rede_base)
        corridas.append({"semente": s, "reancoradas": reanc,
                         "base": simular(REDE_BASE, viagens, pasta / f"s{s}_base", s),
                         "cen": simular(rede_cen, pasta / f"s{s}.cenario.trips.xml", pasta / f"s{s}_cen", s)})

    # Corrida com mais de 2% de teleportes é inválida: sai das médias; com menos de 2 válidas o caso é inválido.
    todas_as_corridas = corridas
    invalidas = [c["semente"] for c in corridas
                 if max(c["base"]["pct_teleportes"], c["cen"]["pct_teleportes"]) > TELEPORTES_MAX]
    validas = [c for c in corridas if c["semente"] not in invalidas]
    caso_invalido = len(validas) < 2
    corridas = validas if not caso_invalido else corridas

    media = lambda xs: sum(xs) / len(xs)
    fb = lambda e: media([c["base"]["fluxos"].get(e, 0) for c in corridas])
    fc = lambda e: media([c["cen"]["fluxos"].get(e, 0) for c in corridas])
    difs = lambda e: [c["cen"]["fluxos"].get(e, 0) - c["base"]["fluxos"].get(e, 0) for c in corridas]
    ruido = lambda e: max(PISO_RUIDO * fb(e), statistics.pstdev(difs(e)))

    # Ajuste da base ao medido (GEH depois do reencaminhamento), nas arestas com >= 100 veíc/h medidos.
    alvo = [e for e, v in medidos.items() if v["veic_h"] >= 100]
    gehs = [geh(medidos[e]["veic_h"], fb(e)) for e in alvo]
    pct_geh = 100 * sum(g < 5 for g in gehs) / max(len(gehs), 1)
    erro_rel = statistics.median(abs(fb(e) - medidos[e]["veic_h"]) / medidos[e]["veic_h"] for e in alvo)

    # Para onde vai o tráfego: por rua, a aresta aberta com a maior variação média.
    todas = {e for c in corridas for e in (*c["base"]["fluxos"], *c["cen"]["fluxos"])} - fechadas
    por_rua: dict[str, str] = {}
    for e in todas:
        if e.startswith(":") or not rede_base.hasEdge(e):
            continue
        rua = rede_base.getEdge(e).getName() or "sem nome"
        if rua not in por_rua or abs(fc(e) - fb(e)) > abs(fc(por_rua[rua]) - fb(por_rua[rua])):
            por_rua[rua] = e
    desvios = sorted(por_rua.items(), key=lambda kv: -abs(fc(kv[1]) - fb(kv[1])))[:6]

    dur_b =media([c["base"]["duracao_media_s"] for c in corridas]) / 60
    dur_c = media([c["cen"]["duracao_media_s"] for c in corridas]) / 60
    dur_ruido = max(PISO_RUIDO * dur_b, statistics.pstdev(
        [(c["cen"]["duracao_media_s"] - c["base"]["duracao_media_s"]) / 60 for c in corridas]))
    retirado = max(fb(e) for e in fechadas)

    n_corridas = len(corridas)
    kpis = [kpi("veic_h_no_sentido_fechado", "veíc/h", round(retirado), 0.0, n_corridas, "radar+camara", "simulado"),
            kpi("tempo_medio_de_viagem", "min", round(dur_b, 2), round(dur_c, 2), n_corridas, "radar+camara",
                "simulado", ruido=round(dur_ruido, 2)),
            kpi("pct_arestas_medidas_geh_menor_5", "%", round(pct_geh, 1), None, len(alvo), "radar+camara", "simulado")]
    for rua, e in desvios:
        kpis.append(kpi(f"fluxo: {rua}", "veíc/h", round(fb(e)), round(fc(e)), n_corridas, "radar+camara", "simulado",
                        banda=[round(min(c["cen"]["fluxos"].get(e, 0) for c in corridas)),
                               round(max(c["cen"]["fluxos"].get(e, 0) for c in corridas))],
                        ruido=round(ruido(e))))

    arestas = [{"segmento": v["segmento"], "aresta_sumo": e, "cobertura": "medido",
                "fluxo_base": round(fb(e)), "fluxo_cenario": round(fc(e)),
                "banda": [round(min(c["cen"]["fluxos"].get(e, 0) for c in corridas)),
                          round(max(c["cen"]["fluxos"].get(e, 0) for c in corridas))]}
               for e, v in sorted(medidos.items())]

    alt = next(a for a in cenario["alteracoes"] if a["tipo"] == "sentido_unico")
    fechado = 1 - alt["sentido_corredor_mantido"]
    bus, pesados = duckdb.execute(f"""
        select sum((categoria = 'D')::int) / 5.0, sum((categoria = 'C')::int) / 5.0
        from '{p(PARQUET / "crossings.parquet")}' x join '{p(PARQUET / "ref_segments.parquet")}' r using (segmento)
        where r.nome = '{RUA_C}' and sentido = {fechado} and hour(ts) = {HORA} and dayofweek(ts) between 1 and 5""").fetchone()

    avisos = [
        "ILUSTRATIVO: procura aleatória, só escalada ao total medido. Ainda não há calibração (routeSampler) "
        "nem validação rotativa; os números mostram que a cadeia funciona, não para onde vai o tráfego",
        f"Ajuste da base: GEH < 5 em {pct_geh:.0f}% das {len(alvo)} arestas medidas com ≥ 100 veíc/h; "
        f"erro relativo mediano {100 * erro_rel:.0f}% (critério: ≥ 70% e ≤ 30%)",
        f"Procura: {veic_h:.0f} veíc/h inseridos na caixa; {len(sementes)} sementes, cada uma regenera a procura",
        f"Sentido fechado: {len(fechadas)} arestas reservadas a bicicletas e peões; "
        f"{media([c['reancoradas'] for c in corridas]):.0f} extremos de viagem reancorados por corrida",
        "Semáforos: plano por defeito do netconvert (pressuposto); tempos de viagem simulados, não validados",
        "Sem tráfego de fundo nas arestas sem medição; um sentido único tende a aumentar velocidades: só com acalmia",
    ]
    if sem_aresta:
        avisos.append(f"{len(sem_aresta)} segmentos do cenário sem aresta SUMO no sentido fechado")
    if invalidas:
        pcts = "; ".join(f"semente {c['semente']}: base {100 * c['base']['pct_teleportes']:.1f}%, "
                         f"cenário {100 * c['cen']['pct_teleportes']:.1f}%" for c in todas_as_corridas)
        avisos.append(f"Teleportes ({pcts}). Sementes {invalidas} acima de 2%: "
                      + ("menos de 2 corridas válidas, resultado inválido" if caso_invalido
                         else f"fora das médias, que usam {n_corridas} corridas"))
    return {
        "caso": "C", "metodo": "sumo", "estado": "invalido_teleportes" if caso_invalido else "ok", "erro": None,
        "versao_modelo": VERSAO_MODELO, "validacao": "ilustrativo", "cenario": cenario, "kpis": kpis, "arestas": arestas,
        "afetados": {"autocarros_veic_h": round(bus or 0, 1), "pesados_veic_h": round(pesados or 0, 1),
                     "saidas_da_caixa": []},
        "piloto": None, "avisos": avisos + [f"Tempo de cálculo: {time.time() - t0:.0f} s"],
    }


def main() -> None:
    r = caso_c()
    (RAIZ / "results" / "caso_C.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print(r["estado"], r["validacao"])
    for k in r["kpis"]:
        print(f"  {k['nome']}: {k['base']} -> {k['cenario']} {k['unidade']}  banda={k['banda']} ruído={k['ruido']} "
              f"acima={k['acima_do_ruido']}")
    for a in r["avisos"]:
        print(" -", a)
    print(" afetados:", r["afetados"])


if __name__ == "__main__":
    main()
