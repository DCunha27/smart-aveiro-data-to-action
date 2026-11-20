"""API (M6): diagnóstico, cenários, resultados, ficha e monitor de piloto.

Arrancar:  python -m uvicorn api.main:app --port 8000
Com Parquet calcula ao vivo; sem Parquet serve os JSON de results/ (modo replay).
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from pathlib import Path

import jsonschema
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from diagnose import casos, piloto
from diagnose.ranking import abrir, diagnostico
from ingest.common import PARQUET, RAIZ

from .fichas import contexto

VERSAO = "dados-1"                       # entra no hash da cache: muda quando o cálculo muda
RESULTADOS = RAIZ / "results"
CACHE = RESULTADOS / "cenarios"
ESQUEMA_CENARIO = json.loads((RAIZ / "contracts" / "cenario.schema.json").read_text(encoding="utf-8"))
DENSO = 1000                             # observações para um segmento contar como medido
DATA = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?)?$")

app = FastAPI(title="AKATON FC — do diagnóstico ao piloto", version=VERSAO)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
tarefas: dict[str, dict] = {}
fecho = threading.Lock()


def ao_vivo() -> bool:
    return (PARQUET / "crossings.parquet").exists()


def ler(caminho: Path) -> dict:
    return json.loads(caminho.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ rede e diagnóstico
@app.get("/network")
def network() -> dict:
    """GeoJSON dos segmentos com cobertura (medido | sem_dados; calibrado só depois do SUMO)."""
    if not ao_vivo():
        raise HTTPException(503, "sem Parquet: correr `python -m ingest.build`")
    linhas = abrir().execute(f"""
        select r.segmento, r.nome, r.geometria, round(r.vmax_ms * 3.6) limite_kmh, r.oneway,
               coalesce(s.n, 0) n, s.sensor
        from ref_segments r left join (select segmento, any_value(sensor) sensor, sum(n) n
                                       from segment_source group by 1) s using (segmento)""").fetchall()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": json.loads(g)},
         "properties": {"segmento": seg, "nome": nome, "limite_kmh": lim, "oneway": ow, "observacoes": n,
                        "fonte": {"Radar": "radar", "Camera": "camara"}.get(sensor),
                        "cobertura": "medido" if n >= DENSO else "sem_dados"}}
        for seg, nome, g, lim, ow, n, sensor in linhas]}


@app.get("/diagnosis")
def diagnosis() -> dict:
    if ao_vivo():
        return json.loads(json.dumps(diagnostico(), default=str))
    return ler(RESULTADOS / "diagnosis.json")


# ------------------------------------------------------------------ cenários
def pendente_c(cenario: dict) -> dict:
    r = casos.resultado("C", [], None, ["Caso C (sentido único) precisa do modelo SUMO, ainda por construir"], cenario)
    return r | {"metodo": "sumo", "estado": "pendente"}


def executar(ident: str, cenario: dict) -> None:
    try:
        res = casos.correr(cenario)
        if any(a["tipo"] == "sentido_unico" for a in cenario["alteracoes"]):
            res.append(pendente_c(cenario))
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
        if not em_cache:
            tarefas[ident] = {"id": ident, "estado": "a_correr", "erro": None, "cenario": cenario, "resultados": []}
    if not em_cache:
        if not ao_vivo():
            raise HTTPException(503, "modo replay: só cenários já calculados")
        threading.Thread(target=executar, args=(ident, cenario), daemon=True).start()
    return {"id": ident, "estado": obter(ident)["estado"]}


@app.get("/results/{ident}")
def results(ident: str) -> dict:
    return obter(ident)


# ------------------------------------------------------------------ ficha
def caso_por_omissao(caso: str, fator: float) -> dict:
    if ao_vivo():
        cen = {"nome": f"Vermelho pedonal ×{fator}", "janela": {"tipo_dia": "util", "hora": casos.HORA_PONTA},
               "alteracoes": [{"tipo": "vermelho_pedonal", "fator": fator,
                               "passadeiras": list(casos.CRUZAMENTOS[casos.CRUZAMENTO_P])}]}
        return {"P": lambda: casos.caso_p(fator, cenario=cen), "V": casos.caso_v, "E": casos.caso_e}[caso]()
    nome = f"caso_P_f{round(fator * 100):03d}.json" if caso == "P" else f"caso_{caso}.json"
    if not (RESULTADOS / nome).exists():
        raise HTTPException(404, "modo replay: resultado não pré-calculado")
    return ler(RESULTADOS / nome)


@app.get("/sheet/{ident}", response_class=HTMLResponse)
def sheet(request: Request, ident: str, caso: str | None = None,
          fator: float = Query(0.5, gt=0, le=1)) -> HTMLResponse:
    """Ficha de uma página. `ident` é o id de um cenário, ou P, V ou E para a ficha por omissão."""
    if ident in ("P", "V", "E"):
        r = caso_por_omissao(ident, fator)
    else:
        estado = obter(ident)
        prontos = [x for x in estado["resultados"] if x["estado"] == "ok" and (caso is None or x["caso"] == caso)]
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


@app.get("/", response_class=HTMLResponse)
def indice() -> str:
    return """<!DOCTYPE html><html lang="pt"><meta charset="utf-8"><title>AKATON FC</title>
<body style="font:16px/1.6 system-ui;max-width:640px;margin:40px auto;padding:0 20px">
<h1>AKATON FC — do diagnóstico ao piloto</h1>
<ul>
<li><a href="/sheet/P">Ficha do caso P</a> (espera pedonal; <a href="/sheet/P?fator=0.75">−25%</a>, <a href="/sheet/P?fator=0.5">−50%</a>)</li>
<li><a href="/sheet/V">Ficha do caso V</a> (velocidade na Av. 25 de Abril)</li>
<li><a href="/sheet/E">Ficha do caso E</a> (estacionamento)</li>
<li><a href="/diagnosis">Diagnóstico</a> · <a href="/network">Rede</a> · <a href="/pilot/P">Monitor P</a> ·
<a href="/pilot/P?injetar=mde">Monitor P com efeito injetado</a> · <a href="/pilot/V">Monitor V</a></li>
<li><a href="/docs">Documentação da API</a></li>
</ul></body></html>"""
