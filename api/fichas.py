"""Conteúdo fixo da ficha de uma página, por caso. Os números vêm do JSON de resultados."""
from __future__ import annotations

from scenarios import catalogo
from scenarios.catalogo import POR_CONFERIR

ETIQUETAS = {
    "medido": "contado diretamente nos sensores",
    "calibrado": "ajustado a medições",
    "simulado": "saída de modelo",
    "pressuposto": "valor assumido, por confirmar",
}

NOMES_KPI = {
    "peoes_dia_espera_maior_30s": "Peões por dia que esperam mais de 30 s",
    "pct_esperas_maior_45s": "Travessias com espera acima de 45 s",
    "horas_espera_semana": "Horas de espera somadas por semana",
    "atraso_medio_automovel": "Atraso médio por automóvel (17–18h)",
    "pct_acima_39kmh_madrugada": "Passagens acima de 39 km/h, 0–6h",
    "passagens_noite_acima_39kmh": "Passagens por noite acima de 39 km/h",
    "pct_acima_30kmh_madrugada": "Passagens acima de 30 km/h, 0–6h",
    "pct_acima_30kmh": "Passagens acima de 30 km/h, todo o dia",
    "pct_acima_39kmh": "Passagens acima de 39 km/h, todo o dia",
    "v85": "Velocidade que 85% não ultrapassam",
    "veic_h_no_sentido_fechado": "Veículos por hora no sentido que fecha",
    "tempo_medio_de_viagem": "Tempo médio de viagem na caixa (minutos)",
    "pct_arestas_medidas_geh_menor_5": "Arestas medidas com GEH < 5 na base (%)",
    "pico_de_ocupacao_maximo": "Pico de ocupação do parque mais cheio",
    "lugares_acima_da_necessidade": "Lugares acima da necessidade (pico ≤ 85%)",
}

VERIFICAR = ["Escolas e horários de entrada e saída", "Moradores e comércio", "Cargas e descargas",
             "Lugares reservados", "Circulação de bicicletas"]

FICHAS = {
    "P": {
        "titulo": "Espera pedonal no cruzamento Av. de Araújo e Silva × Av. Artur Ravara",
        "local": "Cruzamento Av. de Araújo e Silva × Av. Artur Ravara (passadeiras 0011 e 0012)",
        "sinal": "Semáforos com botão de peões em todos os vértices do cruzamento: reduzir o tempo máximo de resposta "
                 "ao botão, sem sinal novo",
        "rst": f"Sinalização luminosa; artigo aplicável do RST {POR_CONFERIR}",
        "ganha": ["Peões: menos espera longa e menos atravessamentos no vermelho"],
        "perde": ["Automobilistas nas aproximações: mais atraso por veículo (linha do quadro)",
                  "Autocarros e pesados nas aproximações: mesmo atraso; contagem por medir neste cruzamento"],
        "verificar": ["Tempo de resposta ao botão programado hoje no controlador (não foi cronometrado)"] + VERIFICAR,
        "acessibilidade": "Verde pedonal ≥ largura ÷ 0,4 m/s (DL 163/2006, " + POR_CONFERIR
                          + "): precisa da largura medida no local.",
        "custo": "Centenas de euros: reprogramação do controlador",
        "aprovacao": "Ato de gestão corrente da entidade que gere o controlador (a preencher)",
        "limites": ["Uma semana de novembro: chega para propor um piloto, não para decidir em definitivo",
                    "Quase metade das travessias não tem espera medida",
                    "Tempos do semáforo estimados, não cronometrados: o alvo do piloto confirma-se com o valor "
                    "programado no controlador"],
    },
    "V": {
        "titulo": "Velocidade na Av. 25 de Abril (limite 30 km/h)",
        "local": "Av. 25 de Abril, 8 troços com limite 30 km/h (1 078 m)",
        "sinal": "Acalmia compatível com autocarros: almofadas redutoras ou estreitamento com sinalização; "
                 "radar pedagógico como primeira fase",
        "rst": f"Sinais de perigo e de limite de velocidade associados; códigos do RST {POR_CONFERIR}",
        "ganha": ["Peões e moradores, sobretudo de madrugada", "Quem atravessa nas passadeiras da avenida"],
        "perde": ["Automobilistas: velocidade mais baixa de madrugada",
                  "Autocarros e veículos de emergência, se a medida não for compatível (ver avisos)"],
        "verificar": ["Parecer do operador de transportes", "Parecer dos bombeiros (Rua dos Bombeiros Voluntários)"] + VERIFICAR,
        "acessibilidade": None,
        "custo": "Milhares a dezenas de milhares de euros, conforme a medida física",
        "aprovacao": "Deliberação, com parecer do operador de transportes e dos bombeiros",
        "limites": ["O efeito da medida na velocidade não é estimado: mede-se no piloto",
                    "Sem dados de sinistralidade (a pedir à ANSR)"],
    },
    "C": {
        "titulo": "Circulação na Av. 25 de Abril: sentido único com ciclovia",
        "local": "Av. 25 de Abril, troços com limite 30 km/h (dois sentidos, uma via cada)",
        "sinal": "Opção 1: sentido único, com a via libertada para ciclovia ou passeio. "
                 "Opção 2: manter os dois sentidos com a acalmia do caso V",
        "rst": f"Sinais de sentido proibido e de via de sentido único; códigos do RST {POR_CONFERIR}",
        "ganha": ["Peões e ciclistas: cerca de 1 km de via libertada"],
        "perde": ["Automobilistas do sentido fechado: desvio por ruas paralelas",
                  "Autocarros e pesados do sentido fechado (linha de afetados)",
                  "Moradores das ruas que recebem o desvio"],
        "verificar": ["Percursos dos autocarros no sentido fechado", "Acesso de emergência à Rua dos Bombeiros Voluntários"] + VERIFICAR,
        "acessibilidade": None,
        "custo": "Dezenas de milhares de euros: sinalização, marcação e ciclovia",
        "aprovacao": "Deliberação e postura de trânsito",
        "limites": ["Sem origem-destino nem viragens medidas: para onde vai o tráfego é saída de modelo"],
    },
    "E": {
        "titulo": "Folga de estacionamento nos 10 parques instrumentados",
        "local": "264 lugares em 10 parques com sensor de lugar",
        "sinal": "Nenhum: não mexer",
        "rst": "Não se aplica",
        "ganha": ["Ninguém perde lugares enquanto a medição não for repetida"],
        "perde": [],
        "verificar": ["Repetir a medição no verão", "Tipo de lugar (reservado, cargas), que os dados não têm"],
        "acessibilidade": None,
        "custo": "Sem custo",
        "aprovacao": "Não se aplica",
        "limites": ["Só estes 264 lugares: não há dados de estacionamento na via"],
    },
}


def numero(x) -> str:
    """Número à portuguesa: vírgula decimal, sem casas inúteis."""
    if x is None:
        return "—"
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return f"{x:,}".replace(",", " ").replace(".", ",") if isinstance(x, int) else f"{x:.1f}".replace(".", ",")


def recomendacao(r: dict) -> str:
    k = {x["nome"]: x for x in r["kpis"]}
    if r["caso"] == "P":
        a = k["peoes_dia_espera_maior_30s"]
        fator = next((x["fator"] for x in (r.get("cenario") or {}).get("alteracoes", []) if x["tipo"] == "vermelho_pedonal"), None)
        corte = f" em {round((1 - fator) * 100)}%" if fator else ""
        return (f"Fazer um piloto de {r['piloto']['duracao_semanas']} semanas com o tempo máximo de resposta ao botão "
                f"de peões encurtado{corte}: "
                f"os peões que esperam mais de 30 s passam de pelo menos {numero(a['base'])} para cerca de "
                f"{numero(a['cenario'])} por dia.")
    if r["caso"] == "C":
        if r["validacao"] != "passou":
            return ("Para já, manter os dois sentidos com a acalmia do caso V (opção 2): o modelo de circulação ainda é "
                    "ilustrativo e não chega para recomendar o sentido único.")
        return "Comparar o sentido único com ciclovia contra manter os dois sentidos com acalmia, com os desvios abaixo."
    if r["caso"] == "V":
        return (f"Fazer um piloto de acalmia compatível com autocarros, com {r['piloto']['duracao_semanas']} semanas de "
                f"linha de base e uma rua de controlo: de madrugada, {numero(k['pct_acima_39kmh_madrugada']['base'])}% das "
                f"passagens são acima de 39 km/h, cerca de {numero(k['passagens_noite_acima_39kmh']['base'])} por noite.")
    return (f"Não retirar nem acrescentar lugares agora e repetir a medição no verão: o parque mais cheio chega a "
            f"{numero(k['pico_de_ocupacao_maximo']['base'])}% no pico e "
            f"{numero(k['lugares_acima_da_necessidade']['base'])} dos {numero(k['lugares_acima_da_necessidade']['n'])} "
            f"lugares excedem a necessidade, como mínimo provável.")


def evidencia(r: dict) -> list[str]:
    k = {x["nome"]: x for x in r["kpis"]}
    if r["caso"] == "P":
        a, b = k["peoes_dia_espera_maior_30s"], k["pct_esperas_maior_45s"]
        um_em = round(a["n"] / (a["base"] * 7))
        return [f"Pelo menos {numero(a['base'])} pessoas por dia esperam mais de meio minuto para atravessar: "
                f"uma em cada {um_em} das que os sensores mediram.",
                f"{numero(b['base'])}% das travessias medidas têm espera acima de 45 s.",
                f"Medido em {numero(a['n'])} travessias com espera registada, por câmara, numa semana."]
    if r["caso"] == "C":
        af = r["afetados"]
        return ["A avenida tem dois sentidos, com uma via cada, e cerca de 890 veículos por hora às 17h no troço mais carregado.",
                f"No sentido que fecharia passam, em média, {numero(af['autocarros_veic_h'])} autocarros e "
                f"{numero(af['pesados_veic_h'])} pesados por hora entre as 17h e as 18h (medido).",
                f"O quadro abaixo é simulado em {numero(k['tempo_medio_de_viagem']['n'])} corridas e não está validado."]
    if r["caso"] == "V":
        a, b = k["pct_acima_30kmh_madrugada"], k["pct_acima_39kmh_madrugada"]
        return [f"Entre a meia-noite e as 6h, {numero(a['base'])}% das passagens são acima do limite de 30 km/h "
                f"e {numero(b['base'])}% acima de 39 km/h.",
                f"São cerca de {numero(k['passagens_noite_acima_39kmh']['base'])} passagens por noite acima de 39 km/h.",
                f"Medido em {numero(b['n'])} passagens de madrugada em 7 noites ({numero(k['pct_acima_30kmh']['n'])} na "
                f"semana toda), por radar em 6 troços e câmara em 2."]
    a = k["pico_de_ocupacao_maximo"]
    return [f"No pico, os parques ficam entre {numero(a['banda'][0])}% e {numero(a['banda'][1])}% ocupados, "
            f"conforme o parque e a afinação do sensor.",
            "Nenhum parque chega a 90% em nenhuma hora da semana.",
            f"Medido em {numero(a['n'])} lugares com sensor, numa semana de novembro."]


def contexto(r: dict) -> dict:
    """Tudo o que o template precisa para a ficha de um resultado."""
    f = dict(FICHAS[r["caso"]])
    entrada = catalogo.do_caso(r["caso"])
    if entrada:                              # medida e RST vêm do catálogo (scenarios/catalogo.yaml)
        f["sinal"], f["rst"] = entrada["medida"], catalogo.texto_rst(entrada)
    rotulo = lambda nome: NOMES_KPI.get(nome) or nome.replace("fluxo: ", "Veículos por hora — ")
    quadro = [dict(x, rotulo=rotulo(x["nome"])) for x in r["kpis"]
              if x["nome"] in NOMES_KPI or x["nome"].startswith("fluxo: ")]
    return {"r": r, "f": f, "recomendacao": recomendacao(r), "evidencia": evidencia(r), "quadro": quadro,
            "tem_cenario": any(x["cenario"] is not None for x in quadro), "etiquetas": ETIQUETAS, "n": numero, "nomes": NOMES_KPI}
