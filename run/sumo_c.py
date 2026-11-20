"""Caso C — sentido único na Av. 25 de Abril, simulado no SUMO com procura calibrada.

Base e cenário correm com a mesma procura (diferença emparelhada), em 3 níveis de procura
x 3 sementes; cada semente regenera a procura (candidatas e routeSampler).
A etiqueta de validação vem de results/validacao_C.json (`python -m run.validar`):
sem validação aprovada, o caso sai como `ilustrativo`.

Uso:
    python -m run.sumo_c            # escreve results/caso_C.json (cerca de 10 min)
    python -m run.sumo_c --rapido   # só o nível de procura x1 (cerca de 4 min)
    python -m run.sumo_c --reutilizar   # volta a montar o JSON com as corridas já feitas em model/runs/
"""
from __future__ import annotations

import json
import shutil
import statistics
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import duckdb
import sumolib

from diagnose.casos import kpi
from ingest.common import PARQUET, RAIZ, p
from model import build_demand, segment_edge
from model.build_network import plain_para_rede
from model.common import CORRIDAS, PLAIN, REDE_BASE, binario, correr, ferramenta
from model.medido import HORA, fluxos_medidos, geh

VERSAO_MODELO = "calibrado-1 (routeSampler, 17-18h)"
AQUECIMENTO_S, FIM_S = 900, build_demand.FIM_S   # 15 min de aquecimento + 1 hora (17-18h)
SEMENTES = (1, 2, 3)
NIVEIS = (0.8, 1.0, 1.25)                   # a âncora de nível da procura tem ±20%
PISO_RUIDO = 0.12                           # CV entre dias úteis da contagem das 17h
TELEPORTES_MAX = 0.02
DESVIO_MINIMO = 50                          # veíc/h para uma aresta sem medição entrar no mapa de desvios
GEH_MINIMO_CALIBRACAO = 50                 # % de arestas de calibração com GEH < 5 (decisão da hora 12)
RUA_C = "Avenida 25 de Abril"
VALIDACAO = RAIZ / "results" / "validacao_C.json"


# ------------------------------------------------------------------ procura aleatória (modelo nulo) e simulação
def gerar_procura(rede: Path, destino: Path, semente: int, veic_h: float) -> None:
    """Viagens aleatórias com origens preferencialmente na fronteira: é o modelo nulo da validação."""
    correr(ferramenta("randomTrips.py") + [
        "-n", rede, "-o", destino, "-b", 0, "-e", FIM_S, "-p", 3600 / veic_h,
        "--fringe-factor", 10, "--min-distance", 300, "--seed", semente, "--validate",
    ])


def simular(rede: Path, viagens: Path, pasta: Path, semente: int, escala: float = 1.0,
            reutilizar: bool = False) -> dict:
    """Uma corrida: reencaminhamento por dispositivo, contagens por aresta depois do aquecimento.

    reutilizar: se a pasta já tiver as saídas de uma corrida anterior, lê-as em vez de simular.
    """
    if reutilizar and (pasta / "arestas.xml").exists() and (pasta / "estatisticas.xml").exists():
        return ler_corrida(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "saidas.add.xml").write_text(
        f'<additional><edgeData id="ponta" file="arestas.xml" begin="{AQUECIMENTO_S}" end="{FIM_S}" '
        f'excludeEmpty="true"/></additional>', encoding="utf-8")
    correr([
        binario("sumo"), "-n", rede, "-r", viagens, "-a", pasta / "saidas.add.xml",
        "--begin", 0, "--end", FIM_S, "--seed", semente, "--scale", escala,
        "--device.rerouting.probability", 1, "--device.rerouting.adaptation-interval", 10,
        "--ignore-route-errors", "--time-to-teleport", 300,
        "--statistic-output", pasta / "estatisticas.xml", "--duration-log.statistics",
        "--no-step-log", "--no-warnings",
    ])
    return ler_corrida(pasta)


def ler_corrida(pasta: Path) -> dict:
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


def estado_da_validacao() -> tuple[str, str]:
    """('passou' | 'ilustrativo', frase para os avisos), a partir de results/validacao_C.json."""
    if not VALIDACAO.exists():
        return "ilustrativo", "Validação rotativa por correr (`python -m run.validar`)"
    v = json.loads(VALIDACAO.read_text(encoding="utf-8"))
    return ("passou" if v["passou"] else "ilustrativo"), v["resumo"]


# ------------------------------------------------------------------ o caso
def caso_c(cenario: dict | None = None, sementes=SEMENTES, niveis=NIVEIS, reutilizar: bool = False) -> dict:
    cenario = cenario or cenario_por_omissao()
    t0 = time.time()
    rede_base = sumolib.net.readNet(str(REDE_BASE))
    medidos = fluxos_medidos()
    fechadas, sem_aresta = arestas_a_fechar(cenario)
    if not fechadas:
        raise RuntimeError("nenhum dos segmentos do cenário tem aresta SUMO em segment_edge.csv")
    pasta = CORRIDAS / "caso_c"
    rede_cen = fechar_arestas(fechadas, pasta / "cenario" / "cenario")

    corridas, viagens_h, reanc = [], [], []
    for s in sementes:                       # cada semente regenera a procura
        viagens = CORRIDAS / "procura" / f"calibrada_s{s}.trips.xml"
        if reutilizar and viagens.exists():
            n_viagens = sum(1 for _ in ET.parse(viagens).getroot().iter("trip"))
        else:
            viagens, resumo = build_demand.calibrar(CORRIDAS / "procura", s, medidos)
            n_viagens = resumo["viagens"]
        viagens_cen = pasta / f"s{s}.cenario.trips.xml"
        reanc.append(reancorar(viagens, viagens_cen, fechadas, rede_base))
        viagens_h.append(n_viagens * 3600 / FIM_S)
        for nivel in niveis:
            corridas.append({"semente": s, "nivel": nivel,
                             "base": simular(REDE_BASE, viagens, pasta / f"s{s}_n{nivel}_base", s, nivel, reutilizar),
                             "cen": simular(rede_cen, viagens_cen, pasta / f"s{s}_n{nivel}_cen", s, nivel, reutilizar)})

    # Corrida com mais de 2% de teleportes é inválida: sai das contas.
    todas_as_corridas = corridas
    pior = lambda c: max(c["base"]["pct_teleportes"], c["cen"]["pct_teleportes"])
    invalidas = [c for c in corridas if pior(c) > TELEPORTES_MAX]
    corridas = [c for c in corridas if pior(c) <= TELEPORTES_MAX]
    centrais = [c for c in corridas if c["nivel"] == 1.0]      # nível x1: o valor central
    caso_invalido = len(centrais) < 2
    if caso_invalido:
        corridas = centrais = [c for c in todas_as_corridas if c["nivel"] == 1.0] or todas_as_corridas

    media = lambda xs: sum(xs) / len(xs)
    fb = lambda e: media([c["base"]["fluxos"].get(e, 0) for c in centrais])
    fc = lambda e: media([c["cen"]["fluxos"].get(e, 0) for c in centrais])
    difs = lambda e: [c["cen"]["fluxos"].get(e, 0) - c["base"]["fluxos"].get(e, 0) for c in centrais]
    ruido = lambda e: max(PISO_RUIDO * fb(e), statistics.pstdev(difs(e)))        # entre sementes, com piso de 12%
    banda = lambda e: [round(min(c["cen"]["fluxos"].get(e, 0) for c in corridas)),  # entre níveis e sementes
                       round(max(c["cen"]["fluxos"].get(e, 0) for c in corridas))]

    # Ajuste da base às arestas de calibração, depois do reencaminhamento.
    alvo = [e for e, v in medidos.items() if v["veic_h"] >= 100]
    pct_geh = 100 * sum(geh(medidos[e]["veic_h"], fb(e)) < 5 for e in alvo) / max(len(alvo), 1)
    erro_rel = statistics.median(abs(fb(e) - medidos[e]["veic_h"]) / medidos[e]["veic_h"] for e in alvo)
    validacao, frase_validacao = estado_da_validacao()
    if pct_geh < GEH_MINIMO_CALIBRACAO:
        validacao = "ilustrativo"

    # Para onde vai o tráfego: por rua, a aresta aberta com a maior variação média.
    vistas = {e for c in centrais for e in (*c["base"]["fluxos"], *c["cen"]["fluxos"])} - fechadas
    por_rua: dict[str, str] = {}
    for e in vistas:
        if e.startswith(":") or not rede_base.hasEdge(e):
            continue
        rua = rede_base.getEdge(e).getName() or "sem nome"
        if rua not in por_rua or abs(fc(e) - fb(e)) > abs(fc(por_rua[rua]) - fb(por_rua[rua])):
            por_rua[rua] = e
    desvios = sorted(por_rua.items(), key=lambda kv: -abs(fc(kv[1]) - fb(kv[1])))[:6]

    dur = lambda lado, cs: media([c[lado]["duracao_media_s"] for c in cs]) / 60
    dur_ruido = max(PISO_RUIDO * dur("base", centrais), statistics.pstdev(
        [(c["cen"]["duracao_media_s"] - c["base"]["duracao_media_s"]) / 60 for c in centrais]))
    n = len(centrais)
    medida_na_avenida = "radar+camara"
    kpis = [kpi("veic_h_no_sentido_fechado", "veíc/h", round(max(fb(e) for e in fechadas)), 0.0, n, medida_na_avenida,
                "calibrado"),
            kpi("tempo_medio_de_viagem", "min", round(dur("base", centrais), 2), round(dur("cen", centrais), 2), n,
                medida_na_avenida, "simulado", ruido=round(dur_ruido, 2),
                banda=[round(min(c["cen"]["duracao_media_s"] for c in corridas) / 60, 2),
                       round(max(c["cen"]["duracao_media_s"] for c in corridas) / 60, 2)]),
            kpi("pct_arestas_medidas_geh_menor_5", "%", round(pct_geh, 1), None, len(alvo), medida_na_avenida, "calibrado")]
    for rua, e in desvios:
        kpis.append(kpi(f"fluxo: {rua}", "veíc/h", round(fb(e)), round(fc(e)), n, medida_na_avenida,
                        "calibrado" if e in medidos else "simulado", banda=banda(e), ruido=round(ruido(e))))

    # Arestas para o mapa: as medidas (calibradas), as fechadas, e as sem medição onde o desvio é claro.
    def geometria(e: str) -> list:
        return [[round(v, 6) for v in rede_base.convertXY2LonLat(x, y)] for x, y in rede_base.getEdge(e).getShape()]

    def aresta(e: str) -> dict:
        return {"segmento": medidos[e]["segmento"] if e in medidos else "", "aresta_sumo": e,
                "cobertura": "calibrado" if e in medidos else "sem_dados",
                "fluxo_base": round(fb(e)), "fluxo_cenario": round(fc(e)), "banda": banda(e),
                "ruido": round(ruido(e)), "acima_do_ruido": abs(fc(e) - fb(e)) > ruido(e),
                "fechada": e in fechadas, "rua": rede_base.getEdge(e).getName() or "sem nome", "geometria": geometria(e)}

    desviadas = {e for e in vistas if not e.startswith(":") and rede_base.hasEdge(e) and e not in medidos
                 and abs(fc(e) - fb(e)) >= DESVIO_MINIMO and abs(fc(e) - fb(e)) > ruido(e)}
    arestas = [aresta(e) for e in sorted({e for e in medidos if rede_base.hasEdge(e)} | fechadas | desviadas)]

    alt = next(a for a in cenario["alteracoes"] if a["tipo"] == "sentido_unico")
    fechado = 1 - alt["sentido_corredor_mantido"]
    bus, pesados = duckdb.execute(f"""
        select sum((categoria = 'D')::int) / 5.0, sum((categoria = 'C')::int) / 5.0
        from '{p(PARQUET / "crossings.parquet")}' x join '{p(PARQUET / "ref_segments.parquet")}' r using (segmento)
        where r.nome = '{RUA_C}' and sentido = {fechado} and hour(ts) = {HORA} and dayofweek(ts) between 1 and 5""").fetchone()

    avisos = [
        ("VALIDADO: " if validacao == "passou" else "ILUSTRATIVO: ") + frase_validacao,
        f"Calibração (routeSampler): GEH < 5 em {pct_geh:.0f}% das {len(alvo)} arestas medidas com ≥ 100 veíc/h, "
        f"depois do reencaminhamento; erro relativo mediano {100 * erro_rel:.0f}%"
        + ("" if pct_geh >= GEH_MINIMO_CALIBRACAO else f". Abaixo de {GEH_MINIMO_CALIBRACAO}%: ilustrativo"),
        f"Procura: {media(viagens_h):.0f} viagens/h na caixa; {len(sementes)} sementes (cada uma regenera a procura) "
        f"x níveis {', '.join(f'×{x}' for x in niveis)}; valor central = nível ×1, banda = todos os níveis e sementes",
        f"Sentido fechado: {len(fechadas)} arestas reservadas a bicicletas e peões; "
        f"{media(reanc):.0f} extremos de viagem reancorados por semente",
        "Ruído = variação entre sementes da diferença emparelhada, com piso de 12% (variação entre dias úteis)",
        "Semáforos: plano por defeito do netconvert (pressuposto); tempos de viagem simulados, não validados",
        "Sem tráfego de fundo nas arestas sem medição: o custo do desvio pode estar subestimado",
        "Um sentido único tende a aumentar velocidades: só é proposto com a acalmia do caso V",
    ]
    if sem_aresta:
        avisos.append(f"{len(sem_aresta)} segmentos do cenário sem aresta SUMO no sentido fechado")
    if invalidas:
        lista = "; ".join(f"semente {c['semente']} ×{c['nivel']}: {100 * pior(c):.1f}%" for c in invalidas)
        avisos.append(f"Corridas com mais de 2% de teleportes, fora das contas: {lista}"
                      + (". Menos de 2 corridas válidas no nível ×1: resultado inválido" if caso_invalido else ""))
    return {
        "caso": "C", "metodo": "sumo", "estado": "invalido_teleportes" if caso_invalido else "ok", "erro": None,
        "versao_modelo": VERSAO_MODELO, "validacao": validacao, "cenario": cenario, "kpis": kpis, "arestas": arestas,
        "afetados": {"autocarros_veic_h": round(bus or 0, 1), "pesados_veic_h": round(pesados or 0, 1),
                     "saidas_da_caixa": []},
        "piloto": None, "avisos": avisos + [f"Tempo de cálculo: {time.time() - t0:.0f} s, {len(todas_as_corridas)} pares de corridas"],
    }


def main() -> None:
    r = caso_c(niveis=(1.0,) if "--rapido" in sys.argv else NIVEIS, reutilizar="--reutilizar" in sys.argv)
    (RAIZ / "results" / "caso_C.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print(r["estado"], r["validacao"])
    for k in r["kpis"]:
        print(f"  {k['nome']}: {k['base']} -> {k['cenario']} {k['unidade']}  banda={k['banda']} ruído={k['ruido']} "
              f"acima={k['acima_do_ruido']} [{k['proveniencia']}]")
    for a in r["avisos"]:
        print(" -", a)
    print(" afetados:", r["afetados"])


if __name__ == "__main__":
    main()
