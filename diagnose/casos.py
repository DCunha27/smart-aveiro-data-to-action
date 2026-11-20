"""Casos P, V e E — cálculo direto sobre o Parquet do M1, sem SUMO.

Cada caso devolve um JSON de resultados (contracts/resultados.schema.json).

Uso:
    python -m diagnose.casos      # escreve results/ e contracts/fixtures/
"""
from __future__ import annotations

import json
import math

from ingest.common import RAIZ, V30, V39

from .ranking import CRUZAMENTOS, ESPERA_LONGA_S, ESPERA_MUITO_LONGA_S, abrir, esperas, linhas, ocupacao, ranking_parques, velocidade

ESPERA_MINIMA_S = 5                 # acima disto o peão "esperou" (modelo de mistura)
CRUZAMENTO_P = "Av. de Araújo e Silva × Av. Artur Ravara"
APROXIMACOES_P = ("10179", "10943", "10555", "10941")   # troços de aproximação ao cruzamento P (só câmara)
HORA_PONTA = 17
SATURACAO_VEIC_H = 1800             # débito de saturação por via: pressuposto
NIVEIS_PROCURA = (0.8, 1.0, 1.25)   # a âncora de nível tem ±20%
RUA_V = "Avenida 25 de Abril"
RUA_CONTROLO_V = "Avenida Doutor Lourenço Peixinho"
ALVO_V_PONTOS = 10
Z_MDE = 2.8                         # alfa 5% bilateral, potência 80%
SEMANAS_PILOTO = 4


def kpi(nome, unidade, base, cenario, n, fonte, proveniencia, banda=None, ruido=None) -> dict:
    acima = None if cenario is None or base is None else (abs(cenario - base) > (ruido or 0))
    return {"nome": nome, "unidade": unidade, "base": base, "cenario": cenario, "banda": banda, "ruido": ruido,
            "n": n, "acima_do_ruido": acima, "fonte": fonte, "proveniencia": proveniencia}


def resultado(caso: str, kpis: list, piloto: dict | None, avisos: list, cenario: dict | None = None) -> dict:
    return {"caso": caso, "metodo": "dados", "estado": "ok", "erro": None, "versao_modelo": "n/a",
            "validacao": "n/a", "cenario": cenario, "kpis": kpis, "arestas": [],
            "afetados": {"autocarros_veic_h": None, "pesados_veic_h": None, "saidas_da_caixa": []},
            "piloto": piloto, "avisos": avisos}


def pt(x) -> str:
    """Número com vírgula decimal, para texto que vai para a ficha."""
    return str(x).replace(".", ",")


def em_lista(ids) -> str:
    return "(" + ",".join(f"'{i}'" for i in ids) + ")"


# ------------------------------------------------------------------ caso P
def mistura(c, passadeiras) -> list[dict]:
    """Modelo de mistura por passadeira: fração que espera e distribuição dos que esperam."""
    return linhas(c, f"""
        select passadeira, count(espera) medidas,
               round(100.0 * avg(case when espera is not null then (espera > {ESPERA_MINIMA_S})::int end), 1) pct_espera,
               round(avg(case when espera > {ESPERA_MINIMA_S} then espera end), 1) media_s,
               round(median(case when espera > {ESPERA_MINIMA_S} then espera end), 1) mediana_s,
               round(quantile_cont(case when espera > {ESPERA_MINIMA_S} then espera end, 0.95)) p95_s,
               round(quantile_cont(travessia, 0.9), 1) travessia_p90_s
        from crosswalk_waits where passadeira in {em_lista(passadeiras)} group by 1 order by 1""")


def esperas_escaladas(c, passadeiras, fator: float) -> dict:
    """Escala por `fator` a espera de quem esperou mais de 5 s; os outros passam como hoje."""
    r = linhas(c, f"""
        with w as (select case when espera > {ESPERA_MINIMA_S} then espera * {fator} else espera end e
                   from crosswalk_waits where passadeira in {em_lista(passadeiras)} and espera is not null),
        lim as (select round(epoch(max(ts) - min(ts)) / 86400.0) dias from crosswalk_waits)
        select count(*) n, sum((e > {ESPERA_LONGA_S})::int) acima_30, sum((e > {ESPERA_MUITO_LONGA_S})::int) acima_45,
               sum(e) / 3600 horas, any_value(dias) dias from w, lim""")[0]
    return {"peoes_dia_acima_30s": round(r["acima_30"] / r["dias"]),
            "pct_acima_30s": round(100 * r["acima_30"] / r["n"], 1),
            "pct_acima_45s": round(100 * r["acima_45"] / r["n"], 1),
            "horas_semana": round(r["horas"] * 7 / r["dias"], 1), "n": r["n"]}


def aproximacao_p(c) -> dict:
    """Fluxo e velocidade nas aproximações ao cruzamento P, 17-18h em dia útil (indicador de reversão)."""
    r = linhas(c, f"""
        select round(avg(n)) fluxo, round(stddev(n)) fluxo_dp, round(avg(v), 1) v_kmh, round(stddev(v), 1) v_dp,
               count(*) dias, list(n order by d) fluxos, list(round(v, 1) order by d) velocidades
        from (select cast(ts as date) d, count(*) n, avg(velocidade) * 3.6 v from crossings
              where right(segmento, 5) in {em_lista(APROXIMACOES_P)} and sensor <> 'V2X' and velocidade is not null
                and hour(ts) = {HORA_PONTA} and dayofweek(ts) between 1 and 5 group by 1)""")[0]
    r["limiar_reversao_kmh"] = round(r["v_kmh"] - 2 * r["v_dp"], 1)
    return r


def webster(ciclo: float, verde: float, fluxo: float, saturacao: float = SATURACAO_VEIC_H) -> tuple[float, float]:
    """Atraso uniforme de Webster (s/veículo) e grau de saturação."""
    lam = verde / ciclo
    x = fluxo / (saturacao * lam)
    return 0.5 * ciclo * (1 - lam) ** 2 / (1 - min(x, 1.0) * lam), x


def custo_automovel(c, mist: list[dict], fator: float, campo: dict | None) -> tuple[dict, list[str]]:
    """Atraso automóvel antes e depois de encurtar o vermelho pedonal (= verde dos carros)."""
    ap = aproximacao_p(c)
    pior = max(mist, key=lambda m: m["media_s"])
    if campo:                      # medido no local
        vermelho, verde_ped, origem = campo["vermelho_pedonal_s"], campo["verde_pedonal_s"], "cronometrado no local"
    else:                          # modo sem campo
        vermelho = 2 * pior["media_s"]
        verde_ped = max(m["travessia_p90_s"] for m in mist)
        origem = (f"modo sem campo: vermelho pedonal = 2 × espera média dos que esperam na {pior['passadeira']} "
                  f"({vermelho:.0f} s); fase pedonal = p90 do tempo de travessia ({verde_ped:.0f} s)")
    def atraso(nivel: float, f: float) -> tuple[float, float]:
        g = vermelho * f
        return webster(g + verde_ped, g, ap["fluxo"] * nivel)
    base, x0 = atraso(1.0, 1.0)
    cen, x1 = atraso(1.0, fator)
    banda = sorted(round(atraso(n, fator)[0], 1) for n in (NIVEIS_PROCURA[0], NIVEIS_PROCURA[-1]))
    avisos = [f"Custo automóvel: Webster uniforme com {ap['fluxo']:.0f} veíc/h medidos nas aproximações "
              f"(17-18h, dias úteis), todos numa via, e {SATURACAO_VEIC_H} veíc/h de saturação (pressuposto); {origem}",
              f"Grau de saturação: {x0:.2f} hoje, {x1:.2f} no cenário"
              + ("; acima de 0,85 a fórmula subestima o atraso" if max(x0, x1) > 0.85 else "")]
    return kpi("atraso_medio_automovel", "s/veículo", round(base, 1), round(cen, 1), int(ap["fluxo"]), "camara",
               "pressuposto", banda=banda), avisos


def caso_p(fator: float = 0.5, passadeiras=CRUZAMENTOS[CRUZAMENTO_P], campo: dict | None = None,
           cenario: dict | None = None) -> dict:
    c = abrir()
    onde = f"passadeira in {em_lista(passadeiras)}"
    hoje, esc = esperas(c, onde), esperas_escaladas(c, passadeiras, fator)
    base = esperas_escaladas(c, passadeiras, 1.0)
    mist = mistura(c, passadeiras)
    ap = aproximacao_p(c)
    n, total = hoje["medidas"], hoje["n"]
    # Efeito mínimo detetável do indicador > 45 s: erro binomial, 1 semana antes e 4 depois.
    p0 = hoje["acima_45s"] / n
    mde = round(Z_MDE * 100 * math.sqrt(p0 * (1 - p0) * (1 / n + 1 / (SEMANAS_PILOTO * n))), 1)
    kpis = [
        kpi("peoes_dia_espera_maior_30s", "peoes/dia", base["peoes_dia_acima_30s"], esc["peoes_dia_acima_30s"], n,
            "camara", "medido", banda=[esc["peoes_dia_acima_30s"], round(esc["peoes_dia_acima_30s"] * total / n)]),
        kpi("pct_esperas_maior_45s", "%", base["pct_acima_45s"], esc["pct_acima_45s"], n, "camara", "medido", ruido=mde),
        kpi("horas_espera_semana", "h/semana", base["horas_semana"], esc["horas_semana"], n, "camara", "medido"),
    ]
    custo, avisos_custo = custo_automovel(c, mist, fator, campo)
    kpis.append(custo)
    avisos = [
        f"Cenário: a espera de quem hoje espera mais de {ESPERA_MINIMA_S} s escala por {fator}, o fator aplicado ao "
        "tempo máximo de resposta ao botão de peões",
        f"Banda do primeiro KPI: {kpis[0]['banda'][0]} se os peões sem espera medida não esperam; "
        f"até {kpis[0]['banda'][1]} se esperam como os medidos (nulos: {hoje['nulos_pct']}%)",
        "Modelo de mistura: " + "; ".join(
            f"{m['passadeira']}: {m['pct_espera']}% esperam, média {m['media_s']} s, p95 {m['p95_s']:.0f} s" for m in mist),
        "Confirmado no local: semáforos em todos os vértices do cruzamento e botão de peões. "
        "Os tempos do semáforo não foram cronometrados: usam-se valores estimados a partir das esperas medidas",
        "Verde pedonal face ao DL 163/2006 (largura ÷ 0,4 m/s): precisa da largura medida no local",
    ] + avisos_custo
    piloto = {
        "indicador": "pct_esperas_maior_45s", "valor_hoje": base["pct_acima_45s"], "alvo": esc["pct_acima_45s"],
        "efeito_minimo_detetavel": [mde, mde], "controlo": [], "duracao_semanas": SEMANAS_PILOTO,
        "reversao": f"velocidade média de aproximação 17-18h abaixo de {pt(ap['limiar_reversao_kmh'])} km/h "
                    f"(hoje {pt(ap['v_kmh'])} ± {pt(ap['v_dp'])}) em duas semanas seguidas, sem queda de fluxo "
                    f"(hoje {ap['fluxo']:.0f} ± {ap['fluxo_dp']:.0f} veíc/h)",
        "via_de_aprovacao": "gestao",
    }
    return resultado("P", kpis, piloto, avisos, cenario)


# ------------------------------------------------------------------ caso V
def noites(c, rua: str = RUA_V) -> dict:
    """% acima de 39 km/h entre as 0h e as 6h, por noite, fonte única."""
    return linhas(c, f"""
        select list(round(x, 1) order by d) por_noite, round(avg(x), 1) media, round(stddev(x), 1) dp, count(*) noites
        from (select cast(x.ts as date) d, 100.0 * avg((x.velocidade > {V39})::int) x
              from crossings x join ref_segments r using (segmento)
              join (select distinct segmento, sensor from segment_source) s on s.segmento = x.segmento and s.sensor = x.sensor
              where r.nome = '{rua}' and r.vmax_ms between 8.3 and 8.4 and x.velocidade is not null and hour(x.ts) < 6
              group by 1 having count(*) > 300)""")[0]


def periodos(c, rua: str = RUA_V) -> list[dict]:
    """Velocidade por período do dia, fonte única, nos troços de limite 30."""
    return linhas(c, f"""
        select case when hour(x.ts) < 6 then '00–06h' when hour(x.ts) < 10 then '06–10h' when hour(x.ts) < 16 then '10–16h'
                    when hour(x.ts) < 20 then '16–20h' else '20–24h' end periodo,
               count(*) n, round(100.0 * avg((x.velocidade > {V30})::int), 1) pct_acima_30,
               round(100.0 * avg((x.velocidade > {V39})::int), 1) pct_acima_39,
               round(quantile_cont(x.velocidade, 0.85) * 3.6) v85_kmh
        from crossings x join ref_segments r using (segmento)
        join (select distinct segmento, sensor from segment_source) s on s.segmento = x.segmento and s.sensor = x.sensor
        where r.nome = '{rua}' and r.vmax_ms between 8.3 and 8.4 and x.velocidade is not null
        group by 1 order by 1""")


def caso_v(cenario: dict | None = None) -> dict:
    c = abrir()
    v = velocidade(c, f"r.nome = '{RUA_V}'")[0]
    nt = noites(c)
    fonte = "radar+camara" if 0 < v["trocos_radar"] < v["trocos"] else "radar"
    # Erro-padrão da diferença de médias de noites: 1 semana antes, 4 depois.
    ep = nt["dp"] * math.sqrt(1 / nt["noites"] + 1 / (SEMANAS_PILOTO * 7))
    # Diferença de diferenças: o erro escala com raiz(2(1 - rho)); rho = correlação com o controlo.
    mde = [round(Z_MDE * ep * math.sqrt(2 * (1 - 0.8)), 1), round(Z_MDE * ep * math.sqrt(2), 1)]
    kpis = [
        kpi("pct_acima_39kmh_madrugada", "%", v["pct_acima_39_madrugada"], None, v["n_madrugada"], fonte, "medido",
            banda=[min(nt["por_noite"]), max(nt["por_noite"])], ruido=round(Z_MDE * ep, 1)),
        kpi("passagens_noite_acima_39kmh", "passagens/noite", v["acima_39_por_noite"], None, v["n_madrugada"], fonte, "medido"),
        kpi("pct_acima_30kmh_madrugada", "%", v["pct_acima_30_madrugada"], None, v["n_madrugada"], fonte, "medido"),
        kpi("pct_acima_30kmh", "%", v["pct_acima_30"], None, v["n"], fonte, "medido"),
        kpi("pct_acima_39kmh", "%", v["pct_acima_39"], None, v["n"], fonte, "medido"),
        kpi("v85", "km/h", v["v85_kmh"], None, v["n"], fonte, "medido"),
    ]
    bus = dict(c.execute(f"""select sentido, count(*) from crossings x join ref_segments r using (segmento)
                             where r.nome = '{RUA_V}' and categoria = 'D' group by 1""").fetchall())
    avisos = [
        f"Autocarros medidos na avenida na semana: {sum(bus.values())} ({bus.get(0, 0)} e {bus.get(1, 0)} por sentido)",
        f"{v['trocos']} troços de limite 30, uma fonte por troço: radar em {v['trocos_radar']} "
        f"({v['n_radar']} travessias), câmara nos restantes; a câmara dá valores mais baixos",
        "Velocidades lidas em m/s nas duas fontes (razão câmara/radar 0,99 em 39 troços); "
        "âncora no terreno: cronometrar 20 veículos numa distância conhecida",
        "O efeito da acalmia na velocidade não é estimado: fixa-se o alvo e mede-se com controlo",
        f"% acima de 39 km/h por noite: {nt['por_noite']} (desvio {nt['dp']} pontos): "
        "uma semana não chega, por isso a linha de base é de 4 semanas",
        "Efeito mínimo detetável: entre correlação 0,8 e 0 com o troço de controlo (pressuposto)",
        "Medida-tipo compatível com autocarros e emergência: almofadas redutoras ou estreitamento; radar pedagógico primeiro",
    ]
    piloto = {
        "indicador": "pct_acima_39kmh_madrugada", "valor_hoje": v["pct_acima_39_madrugada"],
        "alvo": round(v["pct_acima_39_madrugada"] - ALVO_V_PONTOS, 1), "efeito_minimo_detetavel": mde,
        "controlo": [f"{RUA_CONTROLO_V} (troços de limite 30), em diferença de diferenças"],
        "duracao_semanas": SEMANAS_PILOTO,
        "reversao": "medida física reversível: retirar se o operador de transportes ou os bombeiros reportarem impedimento",
        "via_de_aprovacao": "deliberacao",
    }
    return resultado("V", kpis, piloto, avisos, cenario) | {
        "detalhe": {"periodos": periodos(c), "noites_pct_acima_39": nt["por_noite"],
                    "noites_media": nt["media"], "noites_desvio": nt["dp"]}}


# ------------------------------------------------------------------ caso E
def caso_e(cenario: dict | None = None) -> dict:
    c = abrir()
    parques = ranking_parques(c)
    o = [x["detalhe"] for x in parques]
    lugares = sum(x["lugares"] for x in o)
    excedente = sum(x["lugares_acima_da_necessidade"] for x in o)
    kpis = [
        kpi("pico_de_ocupacao_maximo", "%", max(x["pico_max_pct"] for x in o), None, lugares, "sensor_de_lugar", "medido",
            banda=[min(x["pico_min_pct"] for x in o), max(x["pico_max_pct"] for x in o)]),
        kpi("lugares_acima_da_necessidade", "lugares", excedente, None, lugares, "sensor_de_lugar", "medido"),
    ] + [kpi(f"pico_de_ocupacao_{x['dispositivo']}", "%", x["pico_max_pct"], None, x["lugares"], "sensor_de_lugar",
             "medido", banda=[x["pico_min_pct"], x["pico_max_pct"]]) for x in o]
    avisos = [
        f"Regra: pico ≤ 85% no limite superior do intervalo; {excedente} de {lugares} lugares excedem a necessidade, "
        f"em {sum(x['lugares_acima_da_necessidade'] > 0 for x in o)} dos {len(o)} parques",
        "Banda = pico mínimo e máximo nas 9 afinações de debouncing (fundir 30/60/120 s, mínimo 2/5/10 min)",
        "A ocupação é um mínimo provável: o ruído do sensor também parte estadias longas",
        "Uma semana de novembro: repetir no verão antes de retirar lugares. Ação: não mexer",
        "Lugares sem eventos: estado desconhecido; não há dados de estacionamento na via",
    ]
    piloto = {"indicador": "pico_de_ocupacao_maximo", "valor_hoje": kpis[0]["base"], "alvo": None,
              "efeito_minimo_detetavel": None, "controlo": [], "duracao_semanas": None,
              "reversao": None, "via_de_aprovacao": "n/a"}
    return resultado("E", kpis, piloto, avisos, cenario)


def correr(cenario: dict) -> list[dict]:
    """JSON de cenário -> resultados dos casos de cálculo direto que ele toca."""
    saida = []
    for a in cenario["alteracoes"]:
        if a["tipo"] == "vermelho_pedonal":
            saida.append(caso_p(a["fator"], tuple(a["passadeiras"]), cenario=cenario))
        elif a["tipo"] == "acalmia":
            saida.append(caso_v(cenario=cenario))
        # sentido_unico é o caso C (SUMO): fora deste módulo
    return saida


FATORES_GRELHA = [round(1 - i * 0.05, 2) for i in range(15)]     # 1,00 … 0,30


def cenario_p(fator: float) -> dict:
    """JSON de cenário do caso P por omissão, para um dado fator."""
    return {"nome": f"Tempo de resposta ao botão de peões ×{fator}", "janela": {"tipo_dia": "util", "hora": HORA_PONTA},
            "alteracoes": [{"tipo": "vermelho_pedonal", "fator": fator, "passadeiras": list(CRUZAMENTOS[CRUZAMENTO_P])}]}


def ficheiro_p(fator: float) -> str:
    return f"caso_P_f{round(fator * 100):03d}.json"


def grelha_p() -> list[dict]:
    """Caso P para uma grelha de fatores: alimenta o momento interativo sem esperar pelo servidor."""
    saida = []
    for f in FATORES_GRELHA:
        k = {x["nome"]: x for x in caso_p(f)["kpis"]}
        a = k["peoes_dia_espera_maior_30s"]
        saida.append({"fator": f, "reducao_pct": round((1 - f) * 100),
                      "peoes_dia": a["cenario"], "peoes_dia_max": a["banda"][1],
                      "pct_45s": k["pct_esperas_maior_45s"]["cenario"],
                      "horas_semana": k["horas_espera_semana"]["cenario"],
                      "atraso_carro_s": k["atraso_medio_automovel"]["cenario"],
                      "atraso_carro_banda": k["atraso_medio_automovel"]["banda"], "n": a["n"]})
    return saida


def main() -> None:
    res, fix = RAIZ / "results", RAIZ / "contracts" / "fixtures"
    fix.mkdir(exist_ok=True)
    grava = lambda pasta, nome, d: (pasta / nome).write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    grava(res, "caso_P_grelha.json", grelha_p())
    for f in FATORES_GRELHA + [0.33]:          # um ficheiro por posição do cursor: a ficha abre em modo replay
        d = caso_p(f, cenario=cenario_p(f))
        grava(res, ficheiro_p(f), d)
        k = d["kpis"]
        if f not in (0.75, 0.5, 0.33):
            continue
        print(f"P f={f}: {k[0]['base']} -> {k[0]['cenario']} peões/dia > 30 s; {k[1]['base']}% -> {k[1]['cenario']}% > 45 s; "
              f"{k[2]['base']} -> {k[2]['cenario']} h/semana; carros {k[3]['base']} -> {k[3]['cenario']} s/veíc {k[3]['banda']}")
    grava(fix, "resultados_P.json", caso_p(0.5, cenario=cenario_p(0.5)))
    for nome, d in (("V", caso_v()), ("E", caso_e())):
        grava(res, f"caso_{nome}.json", d)
        grava(fix, f"resultados_{nome}.json", d)
        print(f"{nome}: " + "; ".join(f"{k['nome']}={k['base']}" for k in d["kpis"][:6]))
        print(f"   piloto: {d['piloto']}")
    print(f"P piloto: {caso_p(0.5)['piloto']}")


if __name__ == "__main__":
    main()
