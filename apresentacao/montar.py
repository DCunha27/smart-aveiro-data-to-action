"""Monta a apresentação sobre o template oficial do ATC Hackathon 2026.

Uso:
    python apresentacao/montar.py
Lê apresentacao/template_atc_hackathon_2026.pptx e apresentacao/img/*.png (ver capturar.py).
O template é da organização do hackathon e não está no repositório: quem quiser remontar tem de o
obter junto dela e pô-lo nessa pasta;
escreve apresentacao/AKATON_FC_apresentacao.pptx. O guião vai nas notas de cada diapositivo.
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

AQUI = Path(__file__).parent
IMG = AQUI / "img"
TINTA, SUAVE, VERDE, VERDE_VIVO, CARTAO, BRANCO = (RGBColor(0x11, 0x14, 0x18), RGBColor(0x55, 0x5F, 0x6B),
                                                   RGBColor(0x06, 0x8A, 0x48), RGBColor(0x2B, 0xF5, 0x8A),
                                                   RGBColor(0xF1, 0xF4, 0xF7), RGBColor(0xFF, 0xFF, 0xFF))
ESQ, LARG = 0.33, 9.34            # margens do template (polegadas)
TOPO, FUNDO = 1.0, 4.72           # área livre entre o logótipo e a faixa de parceiros


def layout(prs, nome):
    return next(l for l in prs.slide_layouts if l.name == nome)


def texto(slide, x, y, w, h, linhas, tamanho=14, cor=TINTA, negrito=False, alinhar=PP_ALIGN.LEFT, ancora=MSO_ANCHOR.TOP):
    """Caixa de texto; `linhas` é uma lista de str ou de (str, {tamanho, cor, negrito})."""
    cx = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = cx.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = ancora
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, 0)
    for i, linha in enumerate(linhas):
        s, o = (linha, {}) if isinstance(linha, str) else linha
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = alinhar
        p.space_after = Pt(o.get("depois", 4))
        r = p.add_run()
        r.text = s
        r.font.size = Pt(o.get("tamanho", tamanho))
        r.font.bold = o.get("negrito", negrito)
        r.font.color.rgb = o.get("cor", cor)
    return cx


def cartao(slide, x, y, w, h, cor=CARTAO):
    f = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    f.adjustments[0] = 0.08
    f.fill.solid()
    f.fill.fore_color.rgb = cor
    f.line.fill.background()
    f.shadow.inherit = False
    return f


def titulo(slide, s, tamanho=22, cor=TINTA):
    """Título por cima da área livre, na mesma posição em todos os diapositivos de conteúdo."""
    for ph in list(slide.placeholders):          # os marcadores do template ficam vazios: retiram-se
        ph._element.getparent().remove(ph._element)
    texto(slide, ESQ, TOPO, LARG, 0.75, [s], tamanho=tamanho, cor=cor, negrito=True, ancora=MSO_ANCHOR.MIDDLE)


def imagem(slide, nome, x, y, w):
    """Captura da interface sem a barra de topo nem o rodapé, para caber acima da faixa de parceiros."""
    from PIL import Image
    recorte = IMG / f"_recorte_{nome}.png"
    with Image.open(IMG / f"{nome}.png") as im:
        im.crop((0, int(im.height * 0.097), im.width, int(im.height * 0.875))).save(recorte)
    slide.shapes.add_picture(str(recorte), Inches(x), Inches(y), width=Inches(w))


def notas(slide, s):
    slide.notes_slide.notes_text_frame.text = s


def montar() -> Path:
    prs = Presentation(str(AQUI / "template_atc_hackathon_2026.pptx"))
    # Fica só a capa do template; os outros diapositivos-modelo saem.
    ids = prs.slides._sldIdLst
    for sld in list(ids)[1:]:
        prs.part.drop_rel(sld.rId)
        ids.remove(sld)
    notas(prs.slides[0], "Capa do template da organização.")
    claro, escuro, fecho = layout(prs, "Title and Content"), layout(prs, "1_Title Slide"), layout(prs, "2_Title Slide")

    # 2 — abertura (escuro)
    s = prs.slides.add_slide(escuro)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    texto(s, ESQ, 1.45, LARG, 0.5, ["AKATON FC  ·  Desafio #1 — Smart Aveiro: From Data to Action"], tamanho=14, cor=VERDE_VIVO, negrito=True)
    texto(s, ESQ, 1.95, LARG, 1.5, ["Do diagnóstico ao piloto"], tamanho=44, cor=BRANCO, negrito=True)
    texto(s, ESQ, 3.0, 8.4, 1.2, ["O vosso dashboard já mostra onde dói. Falta o remédio, o custo e a prova de que resultou."],
          tamanho=20, cor=BRANCO)
    notas(s, "[20 s] Somos a AKATON FC. A plataforma do ATCLL já mostra onde há problemas em Aveiro. O que falta a quem decide "
             "é o passo seguinte: o que fazer, quanto custa e como provar que resultou. Foi isso que construímos, só com os "
             "dados que a Câmara já tem.")

    # 3 — a solução em três passos
    s = prs.slides.add_slide(claro)
    titulo(s, "Dos sensores a uma decisão, em três passos")
    passos = [("1", "Diagnóstico", "Ordena todos os locais medidos por gravidade: 24 passadeiras, troços de limite 30 e 10 parques."),
              ("2", "Remédio", "Calcula o efeito de cada alteração e o seu custo, pelo método mais simples que responde."),
              ("3", "Ação", "Gera uma ficha de uma página com um piloto reversível e um monitor que diz se o número mexeu.")]
    for i, (num, nome, desc) in enumerate(passos):
        x = ESQ + i * 3.16
        cartao(s, x, 1.95, 3.02, 2.55)
        texto(s, x + 0.25, 2.1, 0.8, 0.8, [num], tamanho=40, cor=VERDE, negrito=True)
        texto(s, x + 0.25, 2.85, 2.55, 0.4, [nome], tamanho=20, negrito=True)
        texto(s, x + 0.25, 3.3, 2.55, 1.1, [desc], tamanho=14, cor=SUAVE)
    notas(s, "[25 s] Três passos. Primeiro, um diagnóstico automático que ordena todos os locais medidos. Segundo, para cada "
             "problema, calculamos o efeito de um remédio e o que custa. Terceiro, sai uma ficha de uma página que acaba num "
             "piloto reversível, e um monitor que diz, nos mesmos sensores, se o número mexeu.")

    # 4 — onde dói
    s = prs.slides.add_slide(claro)
    titulo(s, "O pior local: 137 pessoas por dia esperam mais de 30 s")
    texto(s, ESQ, 1.9, 3.3, 2.8, [
        ("137", {"tamanho": 60, "cor": VERDE, "negrito": True, "depois": 0}),
        ("peões por dia com espera acima de 30 s", {"tamanho": 14, "negrito": True, "depois": 10}),
        ("Cruzamento Av. de Araújo e Silva × Av. Artur Ravara, com semáforos e botão de peões.", {"tamanho": 13, "cor": SUAVE}),
        ("Medido em 8 109 esperas numa semana. É um mínimo: 41% das travessias não têm medição.", {"tamanho": 13, "cor": SUAVE}),
    ])
    imagem(s, "onde_doi", 3.85, 1.9, 5.82)
    notas(s, "[30 s] O diagnóstico põe este cruzamento em primeiro lugar. Pelo menos 137 pessoas por dia esperam mais de meio "
             "minuto para atravessar, uma em cada oito das que os sensores mediram. Dizemos 'pelo menos' porque quase metade "
             "das travessias não tem espera medida. O mesmo ranking cobre velocidade e estacionamento.")

    # 5 — o remédio
    s = prs.slides.add_slide(claro)
    titulo(s, "Responder mais depressa ao botão: de 137 para 44")
    imagem(s, "remedio", ESQ, 1.9, 5.82)
    for i, (num, rot) in enumerate([("−68%", "peões à espera mais de 30 s (137 → 44 por dia)"),
                                    ("−10,6 h", "de espera por semana (23,2 → 12,6 h)"),
                                    ("+1,8 s", "de atraso por automóvel, às 17–18h (pressuposto)")]):
        y = 1.85 + i * 0.95
        cartao(s, 6.35, y, 3.32, 0.83)
        texto(s, 6.5, y + 0.07, 1.35, 0.7, [num], tamanho=22, cor=VERDE, negrito=True, ancora=MSO_ANCHOR.MIDDLE)
        texto(s, 7.85, y + 0.07, 1.72, 0.7, [rot], tamanho=11, cor=TINTA, ancora=MSO_ANCHOR.MIDDLE)
    notas(s, "[35 s — demonstração ao vivo] Este é o momento interativo. O júri escolhe quanto encurtar o tempo de resposta ao "
             "botão de peões. Com metade, as pessoas à espera passam de 137 para 44 por dia. Mostramos também o custo: cerca "
             "de 2 segundos a mais por automóvel na hora de ponta. Esse custo é uma estimativa, e está etiquetado como tal.")

    # 6 — a prova
    s = prs.slides.add_slide(claro)
    titulo(s, "A prova: um monitor que diz se o número mexeu a sério")
    imagem(s, "prova", 3.85, 1.9, 5.82)
    texto(s, ESQ, 1.9, 3.3, 2.8, [
        ("Sem intervenção, não dispara", {"tamanho": 15, "negrito": True, "depois": 2}),
        ("7,0% contra 7,1% entre as duas metades da semana.", {"tamanho": 13, "cor": SUAVE, "depois": 10}),
        ("Com o efeito prometido, dispara", {"tamanho": 15, "negrito": True, "depois": 2}),
        ("Quatro semanas de piloto detetam cerca de 1 ponto.", {"tamanho": 13, "cor": SUAVE, "depois": 10}),
        ("Reversão medida nos sensores", {"tamanho": 15, "negrito": True, "depois": 2}),
        ("Se a aproximação cair abaixo de 14,5 km/h, repõe-se.", {"tamanho": 13, "cor": SUAVE}),
    ])
    notas(s, "[30 s] Como sabemos que resultou? O monitor compara o mesmo indicador em dois períodos, nos mesmos sensores. "
             "Sem intervenção, não dispara. Quando injetamos o efeito que prometemos detetar, dispara. E a ficha diz quando "
             "reverter: se a velocidade de aproximação dos carros cair abaixo de 14 e meio, o piloto desfaz-se.")

    # 7 — velocidade
    s = prs.slides.add_slide(claro)
    titulo(s, "Av. 25 de Abril: de madrugada, 6 em 10 acima do limite")
    imagem(s, "velocidade", ESQ, 1.9, 5.82)
    texto(s, 6.35, 1.9, 3.32, 2.8, [
        ("59,5%", {"tamanho": 40, "cor": VERDE, "negrito": True, "depois": 0}),
        ("acima de 30 km/h entre as 0h e as 6h", {"tamanho": 13, "negrito": True, "depois": 8}),
        ("289 passagens por noite acima de 39 km/h.", {"tamanho": 13, "cor": SUAVE}),
        ("O indicador varia muito de noite para noite: o piloto pede 4 semanas de base e uma rua de controlo.", {"tamanho": 13, "cor": SUAVE}),
    ])
    notas(s, "[30 s] O mesmo método, outro problema. Na Avenida 25 de Abril, com limite 30, seis em cada dez passagens de "
             "madrugada são acima do limite: quase 300 por noite acima de 39. Aqui o monitor dispara sozinho, porque o "
             "indicador é ruidoso. Por isso a ficha pede quatro semanas de linha de base e uma rua de controlo.")

    # 8 — adoção, viabilidade, replicação
    s = prs.slides.add_slide(claro)
    titulo(s, "Pronto a adotar, barato de manter, fácil de replicar")
    blocos = [("Adoção", ["Usa os sensores e os dados que a Câmara já tem", "Termina numa ficha de uma página, não num relatório",
                          "Piloto de 4 semanas, reversível"]),
              ("Viabilidade", ["Só software livre, sem serviços pagos", "Alterar tempos de semáforo custa centenas de euros",
                               "76 testes automáticos; funciona sem internet"]),
              ("Replicação", ["O diagnóstico corre sozinho sobre todos os locais", "Serve qualquer cruzamento ou rua com sensores",
                              "Dados no formato NGSI-LD do ATCLL"])]
    for i, (nome, pontos) in enumerate(blocos):
        x = ESQ + i * 3.16
        cartao(s, x, 1.95, 3.02, 2.6)
        texto(s, x + 0.22, 2.08, 2.6, 0.45, [nome], tamanho=20, cor=VERDE, negrito=True)
        texto(s, x + 0.22, 2.6, 2.6, 1.9, [(p, {"depois": 9}) for p in pontos], tamanho=13)
    notas(s, "[35 s] Para a Câmara, isto é fácil de adotar: não pede sensores novos e o resultado é uma ficha de uma página "
             "com um piloto reversível. É viável: software livre, e mudar tempos de um semáforo custa centenas de euros. E "
             "replica-se: o diagnóstico corre sozinho sobre todos os locais medidos, e o método serve qualquer rua com sensores.")

    # 9 — honestidade
    s = prs.slides.add_slide(claro)
    titulo(s, "Dizemos o que é medido e o que ainda não sabemos")
    imagem(s, "remate", 3.85, 1.9, 5.82)
    texto(s, ESQ, 1.9, 3.3, 2.8, [
        ("Cada número tem etiqueta", {"tamanho": 15, "negrito": True, "depois": 2}),
        ("medido, calibrado, simulado ou pressuposto.", {"tamanho": 13, "cor": SUAVE, "depois": 10}),
        ("Sentido único: ilustrativo", {"tamanho": 15, "negrito": True, "depois": 2}),
        ("A simulação não passou a nossa validação, por isso não a recomendamos.", {"tamanho": 13, "cor": SUAVE, "depois": 10}),
        ("Uma semana de dados", {"tamanho": 15, "negrito": True, "depois": 2}),
        ("Chega para propor um piloto, não para decidir em definitivo.", {"tamanho": 13, "cor": SUAVE}),
    ])
    notas(s, "[25 s] Uma palavra sobre rigor. Cada número sai com uma etiqueta: medido, calibrado, simulado ou pressuposto. "
             "Também simulámos a avenida em sentido único com ciclovia. O modelo não passou a nossa própria validação, por "
             "isso mostramo-lo como ilustrativo e não o recomendamos. Preferimos dizer isto a prometer o que os dados não dão.")

    # 10 — ferramentas utilizadas (obrigatório)
    s = prs.slides.add_slide(claro)
    titulo(s, "Ferramentas utilizadas")
    grupos = [("Dados e cálculo", "Python, DuckDB, Parquet, pytest"),
              ("Simulação", "SUMO (routeSampler), OpenStreetMap"),
              ("API e interface", "FastAPI, Jinja, React, Vite, MapLibre, Recharts"),
              ("Inteligência artificial", "Claude Code (Anthropic), como assistente de programação e de documentação"),
              ("Documentação", "LaTeX (Tectonic), Git")]
    for i, (nome, lista) in enumerate(grupos):
        y = 1.9 + i * 0.55
        texto(s, ESQ, y, 2.6, 0.45, [nome], tamanho=14, negrito=True, ancora=MSO_ANCHOR.MIDDLE)
        texto(s, 3.0, y, 6.6, 0.45, [lista], tamanho=14, cor=SUAVE, ancora=MSO_ANCHOR.MIDDLE)
    notas(s, "[não se lê em palco] Menção obrigatória das ferramentas utilizadas, incluindo as de inteligência artificial.")

    # 11 — fecho (escuro)
    s = prs.slides.add_slide(fecho)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    texto(s, ESQ, 1.5, 9.0, 1.9, ["Um piloto de 4 semanas, reversível, medido nos sensores que Aveiro já tem."],
          tamanho=34, cor=BRANCO, negrito=True)
    texto(s, ESQ, 3.55, 9.0, 0.9, ["De 137 para 44 pessoas à espera por dia, neste cruzamento. E o mesmo método para os seguintes."],
          tamanho=18, cor=VERDE_VIVO)
    notas(s, "[20 s] Em resumo: propomos um piloto de quatro semanas, reversível, medido nos sensores que Aveiro já tem. Neste "
             "cruzamento, de 137 para 44 pessoas à espera por dia. E o mesmo método para o local seguinte da lista. Obrigado.")

    destino = AQUI / "AKATON_FC_apresentacao.pptx"
    prs.save(str(destino))
    return destino


if __name__ == "__main__":
    print(montar())
