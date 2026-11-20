"""API (M6): diagnóstico, cenários, resultados, ficha e monitor de piloto.

Arrancar:  python -m uvicorn api.main:app --port 8000
Com Parquet calcula ao vivo; sem Parquet serve os JSON de results/ (modo replay).
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import threading
from pathlib import Path

import jsonschema
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from diagnose import casos, piloto
from fastapi.staticfiles import StaticFiles

from diagnose.ranking import diagnostico, rede
from ingest.common import PARQUET, RAIZ

from .fichas import contexto

VERSAO = "dados-2"                       # entra no hash da cache: muda quando o cálculo muda
RESULTADOS = RAIZ / "results"
CACHE = RESULTADOS / "cenarios"
ESQUEMA_CENARIO = json.loads((RAIZ / "contracts" / "cenario.schema.json").read_text(encoding="utf-8"))
DATA = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?)?$")

app = FastAPI(title="AKATON FC — do diagnóstico ao piloto", version=VERSAO)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
tarefas: dict[str, dict] = {}
fecho = threading.Lock()


def ao_vivo() -> bool:
    """Falso em modo replay: sem Parquet, ou com AKATON_REPLAY=1 (ver api/replay.py)."""
    return os.environ.get("AKATON_REPLAY") != "1" and (PARQUET / "crossings.parquet").exists()


def ler(caminho: Path) -> dict:
    return json.loads(caminho.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ rede e diagnóstico
@app.get("/network")
def network() -> dict:
    """GeoJSON dos segmentos com cobertura (medido | sem_dados; calibrado só depois do SUMO)."""
    return rede() if ao_vivo() else ler(RESULTADOS / "network.json")


@app.get("/traffic/hours")
def transito_por_hora() -> dict:
    """Trânsito por hora do dia em cada troço com sensor, e peões à espera no cruzamento do caso P."""
    ficheiro = RESULTADOS / "trafego_horas.json"
    if not ficheiro.exists():
        if not ao_vivo():
            raise HTTPException(503, "sem Parquet nem trânsito pré-calculado")
        from diagnose import trafego
        ficheiro.write_text(json.dumps(trafego.trafego_por_hora(), ensure_ascii=False), encoding="utf-8")
    return ler(ficheiro)


@app.get("/cases/P/grid")
def grelha_caso_p() -> list:
    """Caso P para reduções do vermelho de 0% a 70%: alimenta o momento interativo."""
    ficheiro = RESULTADOS / "caso_P_grelha.json"
    if not ficheiro.exists():
        if not ao_vivo():
            raise HTTPException(503, "sem Parquet nem grelha pré-calculada")
        ficheiro.write_text(json.dumps(casos.grelha_p(), indent=2, ensure_ascii=False), encoding="utf-8")
    return ler(ficheiro)


@functools.lru_cache(maxsize=1)
def diagnostico_em_memoria(carimbo: float) -> dict:
    return json.loads(json.dumps(diagnostico(), default=str))


@app.get("/diagnosis")
def diagnosis() -> dict:
    if ao_vivo():        # recalcula só quando o Parquet muda (são alguns segundos de consultas)
        return diagnostico_em_memoria((PARQUET / "crossings.parquet").stat().st_mtime)
    return ler(RESULTADOS / "diagnosis.json")


# ------------------------------------------------------------------ cenários
def resultado_c(cenario: dict) -> dict:
    """Caso C: corre o SUMO (alguns minutos). Sem SUMO ou sem rede, devolve o resultado em estado de erro."""
    try:
        from run import sumo_c
        return sumo_c.caso_c(cenario)
    except Exception as e:
        r = casos.resultado("C", [], None, ["Caso C (sentido único) precisa do SUMO e da rede: "
                                            "`python -m model.build_network` e `python -m model.segment_edge`"], cenario)
        return r | {"metodo": "sumo", "estado": "erro", "erro": str(e)[:500]}


def executar(ident: str, cenario: dict) -> None:
    try:
        res = casos.correr(cenario)
        if any(a["tipo"] == "sentido_unico" for a in cenario["alteracoes"]):
            res.append(resultado_c(cenario))
        estado = {"id": ident, "estado": "ok", "erro": None, "cenario": cenario, "resultados": res}
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / f"{ident}.json").write_text(json.dumps(estado, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:  # o erro vai para o cliente em vez de ficar "a_correr" para sempre
        estado = {"id": ident, "estado": "erro", "erro": str(e), "cenario": cenario, "resultados": []}
    with fecho:
        tarefas[ident] = estado


def obter(ident: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{12}", ident):
        raise HTTPException(404, "id desconhecido")
    with fecho:
        if ident in tarefas:
            return tarefas[ident]
    ficheiro = CACHE / f"{ident}.json"
    if ficheiro.exists():                # replay: só com ficheiros
        return ler(ficheiro)
    raise HTTPException(404, "id desconhecido")


@app.post("/scenarios", status_code=202)
def scenarios(cenario: dict) -> dict:
    """Devolve logo {id, estado}; consultar GET /results/{id} até estado = ok."""
    try:
        jsonschema.validate(cenario, ESQUEMA_CENARIO)
    except jsonschema.ValidationError as e:
        raise HTTPException(422, f"cenário inválido: {e.message}")
    ident = hashlib.sha1((json.dumps(cenario, sort_keys=True) + VERSAO).encode()).hexdigest()[:12]
    with fecho:
        em_cache = ident in tarefas or (CACHE / f"{ident}.json").exists()
        if not em_cache and not ao_vivo():       # antes de registar: senão ficava "a_correr" para sempre
            raise HTTPException(503, "modo replay: só cenários já calculados")
        if not em_cache:
            tarefas[ident] = {"id": ident, "estado": "a_correr", "erro": None, "cenario": cenario, "resultados": []}
    if not em_cache:
        threading.Thread(target=executar, args=(ident, cenario), daemon=True).start()
    return {"id": ident, "estado": obter(ident)["estado"]}


@app.get("/results/{ident}")
def results(ident: str) -> dict:
    return obter(ident)


# ------------------------------------------------------------------ ficha
def caso_por_omissao(caso: str, fator: float) -> dict:
    if caso == "C":                      # sempre pré-calculado: `python -m run.sumo_c` demora minutos
        if not (RESULTADOS / "caso_C.json").exists():
            raise HTTPException(404, "caso C por calcular: `python -m run.sumo_c`")
        return ler(RESULTADOS / "caso_C.json")
    if ao_vivo():
        return {"P": lambda: casos.caso_p(fator, cenario=casos.cenario_p(fator)),
                "V": casos.caso_v, "E": casos.caso_e}[caso]()
    nome = casos.ficheiro_p(fator) if caso == "P" else f"caso_{caso}.json"
    if not (RESULTADOS / nome).exists():
        raise HTTPException(404, "modo replay: resultado não pré-calculado")
    return ler(RESULTADOS / nome)


@app.get("/cases/{caso}")
def resultado_do_caso(caso: str, fator: float = Query(0.5, gt=0, le=1)) -> dict:
    """JSON de resultados do cenário por omissão de cada caso (P, V, E ou C)."""
    if caso not in ("P", "V", "E", "C"):
        raise HTTPException(404, "casos: P, V, E, C")
    return caso_por_omissao(caso, fator)


@app.get("/sheet/{ident}", response_class=HTMLResponse)
def sheet(request: Request, ident: str, caso: str | None = None,
          fator: float = Query(0.5, gt=0, le=1)) -> HTMLResponse:
    """Ficha de uma página. `ident` é o id de um cenário, ou P, V ou E para a ficha por omissão."""
    if ident in ("P", "V", "E", "C"):
        r = caso_por_omissao(ident, fator)
    else:
        estado = obter(ident)
        prontos = [x for x in estado["resultados"]
                   if x["estado"] in ("ok", "invalido_teleportes") and (caso is None or x["caso"] == caso)]
        if not prontos:
            raise HTTPException(409, f"cenário sem resultado pronto (estado: {estado['estado']})")
        r = prontos[0]
    return templates.TemplateResponse(request, "ficha.html", contexto(r))


# ------------------------------------------------------------------ monitor de piloto
def periodo(texto: str) -> tuple[str, str]:
    partes = texto.split(",")
    if len(partes) != 2 or not all(DATA.match(x) for x in partes):
        raise HTTPException(422, "período no formato AAAA-MM-DD,AAAA-MM-DD (início, fim exclusivo, UTC)")
    return partes[0], partes[1]


@app.get("/pilot/provas")
def provas_do_piloto() -> dict:
    """As três provas da demo: placebo P, efeito injetado P e placebo V."""
    return piloto.provas() if ao_vivo() else ler(RESULTADOS / "piloto_provas.json")


@app.get("/pilot/{caso}")
def pilot(caso: str, antes: str = "2026-11-03,2026-11-07", depois: str = "2026-11-07,2026-11-11",
          injetar: str | None = Query(None, description="pontos percentuais a retirar ao período 'depois', ou 'mde'")) -> dict:
    """Compara o indicador do caso em dois períodos: "mexeu" ou "nao_mexeu"."""
    if caso not in piloto.INDICADORES:
        raise HTTPException(404, "monitor disponível para os casos P e V")
    if not ao_vivo():
        raise HTTPException(503, "sem Parquet: correr `python -m ingest.build`")
    pontos = None
    if injetar:
        try:
            pontos = "mde" if injetar == "mde" else float(injetar)
        except ValueError:
            raise HTTPException(422, "injetar: número de pontos ou 'mde'")
    return piloto.monitor(caso, periodo(antes), periodo(depois), pontos)


INTERFACE = RAIZ / "web" / "dist"
if INTERFACE.exists():                   # interface React compilada: `npm run build` em web/
    app.mount("/app", StaticFiles(directory=str(INTERFACE), html=True), name="app")


@app.get("/", response_class=HTMLResponse)
def indice() -> str:
    return """<!DOCTYPE html><html lang="pt"><meta charset="utf-8"><title>AKATON FC</title>
<body style="font:16px/1.6 system-ui;max-width:640px;margin:40px auto;padding:0 20px">
<h1>AKATON FC — do diagnóstico ao piloto</h1>
<ul>
<li><a href="/app/"><b>Interface</b></a> (ranking, mapa, momento interativo, monitor de piloto)</li>
<li><a href="/sheet/P">Ficha do caso P</a> (espera pedonal; <a href="/sheet/P?fator=0.75">−25%</a>, <a href="/sheet/P?fator=0.5">−50%</a>)</li>
<li><a href="/sheet/V">Ficha do caso V</a> (velocidade na Av. 25 de Abril)</li>
<li><a href="/sheet/E">Ficha do caso E</a> (estacionamento)</li>
<li><a href="/sheet/C">Ficha do caso C</a> (sentido único na Av. 25 de Abril; ilustrativo)</li>
<li><a href="/diagnosis">Diagnóstico</a> · <a href="/network">Rede</a> · <a href="/pilot/P">Monitor P</a> ·
<a href="/pilot/P?injetar=mde">Monitor P com efeito injetado</a> · <a href="/pilot/V">Monitor V</a></li>
<li><a href="/docs">Documentação da API</a></li>
</ul></body></html>"""
