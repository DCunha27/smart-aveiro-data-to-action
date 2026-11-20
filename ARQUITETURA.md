# AKATON FC — Do diagnóstico ao piloto: simulador de sinalização do corredor instrumentado de Aveiro

## 1. Visão

Levamos os dados do ATCLL até uma decisão de sinalização em três passos:

1. **Diagnóstico (só dados).** Ranking automático de todos os locais medidos (24 passadeiras, troços com limite 30, 10 parques), com evidência.
2. **Remédio.** Cada alteração é avaliada pelo método mais simples que responde à pergunta: cálculo sobre os dados quando chega; simulação SUMO só quando é preciso saber para onde vai o tráfego.
3. **Ação.** Uma ficha de uma página que acaba num **piloto reversível**, e um **monitor de piloto** que diz, nos mesmos sensores, se o número mexeu.

**Frase de pitch:** "O vosso dashboard já mostra onde dói. Falta o remédio, o custo e a prova de que resultou. É isso que fazemos."

É um **modelo de um corredor** (115 segmentos com medição densa, 14,1 km, em 1 436), não um gémeo digital da cidade.

### Quatro casos

| Caso | Evidência medida | Método | Ação na ficha | Dono |
|---|---|---|---|---|
| **P — Espera no cruzamento Av. de Araújo e Silva × Av. Artur Ravara** (principal) | Pelo menos 137 peões por dia esperam mais de 30 s (um em cada oito dos medidos; até 234 se os não medidos esperarem igual) | Dados + cronómetro | Piloto de 4 semanas com vermelho pedonal mais curto | A |
| **V — Velocidade na Av. 25 de Abril** (limite 30) | De madrugada, 60% das passagens acima de 30 km/h e 29% acima de 39: cerca de 290 por noite | Só dados | Piloto de acalmia compatível com autocarros | A |
| **C — Circulação na Av. 25 de Abril** (remate) | Dois sentidos, uma via cada; ~890 veíc/h às 17h | **SUMO** | Comparar sentido único com ciclovia contra manter e acalmar | B + C |
| **E — Folga de estacionamento** (só na ficha) | Pico entre 38% e 83%, conforme o parque e a afinação | Só dados | Não mexer; repetir no verão | A |

**Unidade das velocidades: resolvida pelos dados.** Nos 39 troços vistos por câmara e por radar, a razão das velocidades medianas é 0,99; 32 dos 39 ficam perto de 1 e nenhum perto de 3,6. As câmaras estão na unidade do radar (m/s). O caso V usa radar em 6 dos 8 troços e a ficha mostra a fonte, porque a câmara dá valores mais baixos (42% contra 60%). Âncora no terreno: cronometrar 20 veículos numa distância conhecida.

## 2. O que os dados permitem (medido por nós)

| Facto medido | Consequência no desenho |
|---|---|
| Cada linha de roadsegments é uma travessia (`count` = 1) | Contagem = linhas por segmento, sentido e janela |
| 115 segmentos com ≥ 1 000 observações; 47 com ≥ 100 veíc/h às 17h | A rede simulada é o corredor denso |
| Velocidade implícita comprimento/duração dá valores absurdos | `duration` fora de todos os KPI |
| Contagens câmara/radar no mesmo troço: razão mediana 0,69 (p10 0,09; p90 2,1) | Fator por dispositivo; nível de procura com ±20% declarados |
| 19 segmentos vistos por dois dispositivos | `observedBy` na chave e na escolha da fonte |
| CV entre dias úteis da contagem das 17h: 12% | Piso de ruído para fluxos |
| No cruzamento P, 36% e 29% dos peões esperam mais de 5 s; os outros passam logo | Modelo de mistura, não fórmula de chegada uniforme |
| Placebo no caso P (semana partida ao meio): 7,02% contra 7,08% de esperas > 45 s | Indicador estável; 4 semanas detetam 1 ponto |
| Placebo no caso V: 35,8% contra 25,1% acima de 39 km/h de madrugada | Indicador ruidoso: exige linha de base de 4 semanas e controlo |
| Aproximação ao cruzamento P às 17–18h: 15,9 ± 0,7 km/h e 404 ± 50 veíc/h | Indicador de reversão mensurável |
| 76% das ocupações de estacionamento duram menos de 2 min | Debouncing com 9 afinações; ocupação como mínimo provável |
| Turismo: permanências de segundos, transições só entre zonas vizinhas | Não sustenta decisões de sinalização; só contexto pedonal |

Não existe e não inventamos: origem-destino, viragens, planos de semáforo, sinistralidade (a pedir à ANSR), estacionamento na via, tipo de lugar.

**Denominadores**

| KPI | n | Nota |
|---|---|---|
| Caso P | 8 109 esperas medidas em 13 857 travessias; 960 acima de 30 s; 571 acima de 45 s | Nulos: 47% e 36% |
| Caso V | 215 057 travessias de troço; 7 080 de madrugada em 7 noites | 8 troços de limite 30, uma fonte por troço |
| Caso C | 47 segmentos ≥ 100 veíc/h; 5 dias úteis | 17–18h: ter 3 a seg 9 |
| Caso E | 264 lugares, 10 dispositivos | Lugares sem eventos: estado desconhecido |

## 3. Arquitetura

```
Dataset ATCLL ─► M1 Ingestão + contrato ─► M2 Diagnóstico e ranking ─► casos P, V, E ─┐
                        │                                                             │
OpenStreetMap ─► M3 Modelo do corredor (SUMO) ─► caso C ─► M5 Execução + cache ───────┤
                                                                                      ▼
                                     JSON de resultados ─► M6 Interface, ficha e monitor de piloto
```

### M1 — Ingestão e contrato

DuckDB em streaming para Parquet, parametrizado por intervalo de datas.

| Tabela | Grão | Regras |
|---|---|---|
| `crossings` | 1 travessia | Chave: segmento, `eventTimestamp`, sentido, categoria, sensor, `observedBy`, velocidade. Duplicados contados e removidos. Velocidade ≤ 0 ou −1 nula; `duration` ≤ 0 marcada |
| `edge_flows` | segmento × sentido × 15 min × dia | Colunas: segmento, sentido_corredor, dia, janela, n, dispositivo, fator, disponivel. Uma fonte por segmento e sentido (radar, senão câmara); V2X fora |
| `crosswalk_waits` | 1 travessia pedonal | Nulos contados por passadeira; `traverse_time` < 2 s rejeitado; mínimo de 5 dias |
| `parking_stays` | 1 estadia | Fundir intervalos livres curtos, depois descartar estadias curtas |

- **Dados em falta:** janela em que o dispositivo não tem nenhuma linha em nenhum dos seus segmentos é "sensor em baixo"; se tem linhas noutros segmentos, é fluxo zero.
- **Conservação:** segmentos consecutivos com mais de 30% de diferença; entra na calibração o que tiver radar, senão o de maior contagem.
- **Fator de deteção:** razão por dispositivo contra o radar nos troços partilhados; fora de 0,3–3, o dispositivo sai. Câmaras sem troço partilhado recebem o fator mediano como `pressuposto`.
- **Nível absoluto:** contagem manual de 15 min às 17–18h em 2 pontos, se o relógio o permitir. A precisão desta âncora é ±20% e os níveis de procura são ×0,8, ×1 e ×1,25.
- **Testes** (avisam até à hora 10, depois bloqueiam): unidades emparelhadas, reconciliação de linhas, disponibilidade, conservação.

### M2 — Diagnóstico e ranking

Funciona sozinho e responde a "isto escala?": ordena todas as passadeiras por peões por dia com espera longa, todos os troços por passagens acima do limite, todos os parques por ocupação. Cada linha tem n, banda entre dias, nulos e etiqueta.

### Caso P — Espera pedonal (principal)

**Antes do evento:** confirmar por imagens de rua ou visita se o cruzamento tem semáforo e botão.

**Modelo, já ajustado aos dados.** Dois parâmetros por travessia: a fração que espera (36% na 0011, 29% na 0012) e a distribuição de espera dos que esperam (média 34 s e 25 s; p95 de 90 s e 69 s). O remédio encurta o vermelho por um fator f, e as esperas dos que esperam escalam por f.

| Vermelho pedonal | Peões por dia com espera > 30 s | Esperas > 45 s | Horas de espera por semana |
|---|---|---|---|
| Hoje | pelo menos 137 | 7,0% | 23,2 |
| −25% | 100 | 3,8% | 17,9 |
| −50% | 44 | 0,9% | 12,6 |

A fórmula clássica (C − g)² ÷ 2C serve só de verificação e esperamos que falhe, porque dois terços dos peões atravessam sem esperar.

**Árvore de decisão com o que se encontrar no local**

| No local | Remédio | Alvo do piloto |
|---|---|---|
| Semáforo de tempos fixos | Reduzir o vermelho pedonal por um fator f, escolhido com o ciclo cronometrado | O valor da tabela para esse f |
| Semáforo com botão | Tempo máximo de resposta ao botão, pelo mesmo fator | Idem |
| Sem semáforo | Nenhum; o caso fica em diagnóstico e o V passa a principal | — |

**Modo sem campo** (evento longe, noite, chuva): mesmo cálculo, com o vermelho atual estimado como duas vezes a espera média dos que esperam (cerca de 67 s e 49 s), etiquetado `pressuposto`.

**Custo para os carros.** Atraso uniforme de Webster com o fluxo medido (404 veíc/h nas aproximações), débito de saturação de 1 800 veíc/h por via como `pressuposto` e banda pelo nível de procura. Dizemos que a fórmula subestima acima de 85% de saturação.

**Piloto na ficha**
- Duração: 4 semanas. Indicador: % de travessias com espera acima de 45 s (hoje 7,0%).
- Efeito mínimo detetável: cerca de 1 ponto (erro binomial com 8 109 esperas antes e quatro vezes mais depois).
- **Reversão, medida pelos sensores:** velocidade média de aproximação às 17–18h abaixo de 14,5 km/h (dois desvios abaixo de hoje) em duas semanas seguidas, sem queda de fluxo.
- Quem atua: a entidade que gere o controlador (campo a preencher). Via de aprovação: ato de gestão corrente.
- Acessibilidade: verde pedonal ≥ largura ÷ 0,4 m/s (DL 163/2006), contra os `traverse_time` medidos.

### Caso V — Acalmia, só com dados

- Por troço, sentido e período, só troços de limite 30, uma fonte por troço: % acima de 30 e de 39 km/h (limite + 30%), v85, n e número absoluto por noite.
- O efeito na velocidade não é estimado.

**Piloto na ficha**
- Medida-tipo compatível com os 691 autocarros semanais e com veículos de emergência: almofadas redutoras ou estreitamento com sinalização, e radar pedagógico como primeira fase. Colocada no troço do sensor de radar com mais dados, para o efeito ser medido onde é aplicado.
- Indicador: % acima de 39 km/h entre as 0h e as 6h (hoje 29%).
- **Linha de base de 4 semanas** do histórico da plataforma, porque uma semana não chega: o teste placebo dá 10,7 pontos de diferença entre metades da semana sem intervenção.
- **Controlo:** troços de limite 30 da Av. Dr. Lourenço Peixinho, em diferença de diferenças.
- Efeito mínimo detetável: entre 6 e 20 pontos, conforme a correlação com o controlo; alvo proposto de 10 pontos.
- Via de aprovação: medida física na via exige parecer do operador de transportes e dos bombeiros, e deliberação.

### Caso E — Estacionamento

Regra: pico ≤ 85% no limite superior do intervalo. Até 64 dos 264 lugares excedem a necessidade, em 8 dos 10 parques, como mínimo provável. Ação: não mexer; repetir no verão.

### M3 — Modelo do corredor (serve só o caso C)

- **Rede base:** OSM da caixa lon −8,661 a −8,639, lat 40,626 a 40,646, em ficheiros plain-XML. Cada cenário é um patch sobre esses ficheiros, com identificadores de aresta estáveis e um teste automático que o confirma. Viagens com origem ou destino numa aresta fechada são reancoradas na aresta mais próxima.
- **`segment_edge.csv`** (dona: C, horas 2–8). Colunas: segmento, aresta_sumo, sentido_corredor, metodo, confianca. Correspondência por distância e azimute; vários segmentos numa aresta usam o máximo. Aceitação: 47 segmentos revistos no mapa e teste de sentido.
- **Procura** (`build_demand.py`): candidatas com origens na fronteira e internas, `routeSampler`, redução a viagens.
- **Tráfego de fundo:** sensibilidade a 0%, 25% e 50% da capacidade nas arestas sem medição, mostrada na ficha.
- **Afetação:** reencaminhamento por dispositivo numa só corrida, igual na base e nos cenários, 15 min de aquecimento. Reportamos o GEH depois do reencaminhamento, também nas arestas de calibração, para se ver quanto do ajuste se perde.
- **Semáforos:** plano por defeito como `pressuposto`. Corrida com mais de 2% de teleportes é inválida.

**Validação**

| | Regra |
|---|---|
| Retidos | Rotativo, rua a rua: 3 ou 4 dobras, cada uma retira uma rua inteira (nunca a Av. 25 de Abril) e recalcula só o routeSampler |
| Critério | GEH < 5 em ≥ 70% dos segmentos retidos ≥ 100 veíc/h e erro relativo mediano ≤ 30% |
| Contra os nulos | Erro relativo mediano menor do que o de dois modelos nulos (procura aleatória com o mesmo total; interpolação do troço medido mais próximo), por bootstrap emparelhado |
| Reporte | n de segmentos retidos e intervalo binomial |
| **Hora 12** | Se menos de 50% dos segmentos de calibração tiverem GEH < 5, o caso C passa já a `ilustrativo` |

Os tempos de viagem levam `simulado, não validado`.

**Incerteza.** 3 níveis de procura × 3 sementes, e cada semente regenera a procura. Efeito = diferença emparelhada; ruído = variação entre sementes, com piso de 12%.

**Orçamento.** Por omissão, só 17–18h: 2 cenários + 1 base = 3 configurações × 9 = 27 corridas. A janela 8–9h é extra. À hora 6 mede-se o tempo de uma corrida; acima de 2 h no total, ficam 5 combinações; acima de 4 h, 3.

**O que o caso C compara**
- Opção 1: sentido único com cerca de 1 km de via libertada para ciclovia ou passeio. Custo: veículos por hora desviados para cada rua medida, minutos por viagem, autocarros afetados (283 e 408 por semana, por sentido). Só é proposta com acalmia, porque um sentido único tende a aumentar velocidades. Via de aprovação: deliberação e postura de trânsito.
- Opção 2: manter os dois sentidos com a acalmia do caso V.

Se o resultado for "dentro da banda" ou "piora a rua X", a ficha recomenda a opção 2.

### M4 e M5 — Cenários, execução e contratos

Catálogo YAML sinal → alteração, com código do RST (DR 22-A/98, redação do DR 6/2019). `ProcessPoolExecutor`; cache por hash(cenário + versão da rede + versão da procura); replay só com ficheiros.

**JSON de cenário**
```json
{"nome": "…", "janela": {"tipo_dia": "util", "hora": 17}, "alteracoes": [
  {"tipo": "vermelho_pedonal", "passadeiras": ["0011", "0012"], "fator": 0.5},
  {"tipo": "sentido_unico", "segmentos": ["urn:ngsi-ld:RoadSegment:10084"], "sentido_corredor_mantido": 0}
]}
```

**JSON de resultados**
```json
{"caso": "P|V|C|E", "metodo": "dados|formula|sumo",
 "estado": "pendente|a_correr|ok|invalido_teleportes|erro", "erro": null,
 "versao_modelo": "…", "validacao": "passou|ilustrativo|n/a",
 "kpis": [{"nome": "…", "unidade": "…", "base": 0, "cenario": 0, "banda": [0, 0], "ruido": 0, "n": 0,
           "acima_do_ruido": false, "fonte": "radar|camara", "proveniencia": "medido|calibrado|simulado|pressuposto"}],
 "arestas": [{"segmento": "…", "aresta_sumo": "…", "cobertura": "medido|calibrado|sem_dados",
              "fluxo_base": 0, "fluxo_cenario": 0, "banda": [0, 0]}],
 "afetados": {"autocarros_veic_h": 0, "pesados_veic_h": 0, "saidas_da_caixa": ["…"]},
 "piloto": {"indicador": "…", "valor_hoje": 0, "alvo": 0, "efeito_minimo_detetavel": [0, 0],
            "controlo": ["…"], "reversao": "…", "via_de_aprovacao": "gestao|deliberacao"},
 "avisos": ["…"]}
```

**API** (dono: B)
- `GET /network`: GeoJSON das arestas com `cobertura`.
- `GET /diagnosis`: lista de {local, tipo, indicador, valor, n, banda, nulos, posição no ranking}.
- `POST /scenarios`: devolve logo {id, estado}; a UI consulta `GET /results/{id}` até `ok`.
- `GET /sheet/{id}`: HTML gerado no servidor (Jinja).
- `GET /pilot/{caso}?antes=…&depois=…`: o monitor de piloto.

`medicoes_campo.json`: por travessia, ciclo, verde, vermelho, botão, largura, hora da medição. Uma página de esquemas e um fixture por caso ficam no repositório antes de arrancar.

### M6 — Interface, ficha e monitor de piloto

- Ranking e mapa de diagnóstico; mapa de confiança; cor só acima do ruído; glossário de uma linha para as quatro etiquetas.
- **Momento interativo:** o júri escolhe a redução do vermelho e vê peões por dia e custo automóvel a mudar.
- **Monitor de piloto**, demonstrado com dados reais: compara dois períodos nos mesmos sensores e diz "mexeu" ou "não mexeu". Mostramos duas provas: o placebo (as duas metades da semana, sem intervenção: não dispara no caso P) e um efeito injetado do tamanho do mínimo detetável (dispara). No caso V o placebo dispara, e é por isso que a ficha exige linha de base de 4 semanas e controlo.
- **Ficha**, template fixo: recomendação numa frase; local, sinal e código RST; evidência em linguagem de munícipe, com n, nulos e fonte; efeito estimado com banda; quem ganha e quem perde (peões, automobilistas, autocarros e pesados medidos, ruas com desvio, aviso para a Rua dos Bombeiros Voluntários); a verificar no local (escolas, moradores, comércio, cargas e descargas, lugares reservados, bicicletas); verde pedonal face ao DL 163/2006; classe de custo como `pressuposto` (centenas, milhares ou dezenas de milhares de euros); via de aprovação e pareceres habituais; piloto (duração, indicador, valor de hoje, alvo, efeito mínimo detetável, controlo, reversão); limites.

## 4. Stack e preparação

Python (DuckDB, GeoPandas, osmnx, Jinja), SUMO, FastAPI, React com MapLibre e Recharts. Sem serviços pagos.

**Antes do evento, com dono**
- D: confirmar semáforo e botão no cruzamento P; conferir os códigos RST e o DL 163/2006 no texto legal.
- B: mesma versão do SUMO nos 4 portáteis; rede base construída; `build_demand.py` corrido uma vez, com tempos anotados.
- A: Parquet gerado. C: página de esquemas e fixtures; esqueleto React a ler os fixtures.

Se não for permitido preparar, estas tarefas ocupam as primeiras 3 horas e as variações em lote caem.

## 5. Plano (24 h, 4 pessoas)

| Hora | A — Dados | B — Modelo e API | C — Cenários e validação | D — Produto e campo |
|---|---|---|---|---|
| 0–2 | Esquemas com C | FastAPI sobre fixtures | Esquemas; React a ler fixtures | Campo, por prioridade: cruzamento P; cronometragem de 20 veículos; contagem manual |
| 2–6 | M1; `edge_flows` v0 à hora 4 | Esqueleto SUMO de ponta a ponta | `segment_edge.csv` | UI: ranking, mapas |
| 6–10 | M2; casos V e E | `build_demand.py`; calibração | `segment_edge.csv` aceite; modelos nulos e script de validação | Template da ficha |
| 10–14 | Caso P; monitor de piloto | Calibração; caso C | Validação rotativa; custo automóvel do caso P | Ficha com dados reais |
| 14–18 | Pilotos: alvos, placebo, efeito injetado | Reforça D na UI | Caso C em lote | Momento interativo; pitch |
| 18–20 | Verificação de números | Extra: 8–9h | Extra: variações | Guiões alternativos |
| 20–24 | Congelar, replay, vídeo, 3 ensaios | | | |

Integrações às horas 8 e 16. Decisões com critério: hora 2 (ramo do caso P), hora 6 (orçamento de corridas), hora 12 (50% de GEH < 5 na calibração, senão `ilustrativo`), hora 14 (o nó do caso P existe na rede com semáforo? senão só fórmula).

**Ordem de corte:** variações, 8–9h, contexto de autocarros do OSM, sábado no diagnóstico. Nunca: M2, caso P, monitor de piloto, mapa de confiança, ficha.

**Variantes.** 36–48 h: descanso de 4 h aos pares e os extras. 3 pessoas: C absorve B depois do esqueleto.

## 6. Riscos

| Risco | Mitigação |
|---|---|
| Sem semáforo, ou sem ida ao campo | Confirmado antes; árvore de decisão; modo sem campo |
| Contagens incoerentes | Fator por dispositivo, conservação, níveis ±20% |
| Calibração falha | Critério à hora 12; `ilustrativo`; P, V e E não dependem dela |
| Caso C dentro da banda | Resultado válido; recomenda-se a opção 2 |
| Identificadores de aresta mudam | Patch plain-XML e teste automático |
| Demo ao vivo | Cache, replay, vídeo |

## 7. Guião da demo (4 min; formato por confirmar)

1. **Abertura (25 s).** "O vosso dashboard já mostra que aqui se espera muito. Neste cruzamento são pelo menos 137 pessoas por dia a esperar mais de meio minuto. Falta saber o que fazer."
2. **Remédio (55 s).** O júri escolhe a redução do vermelho. Vê-se quantos peões deixam de esperar e quanto custa aos carros.
3. **Ação (35 s).** A ficha: piloto de 4 semanas, alvo, e a regra de reversão medida nos sensores.
4. **Prova (35 s).** Monitor de piloto: o placebo não dispara; o efeito injetado dispara.
5. **Velocidade (40 s).** "Na Av. 25 de Abril, de madrugada, seis em cada dez passagens são acima do limite: quase 300 por noite. Aqui o placebo dispara, por isso o piloto pede quatro semanas de base e uma rua de controlo."
6. **Remate (25 s).** "E se a avenida fosse de sentido único, com ciclovia?" Para onde vão os carros e o que fica a cinzento.
7. **Fecho (25 s).** Ranking de todos os locais; o achado das unidades entregue à organização; frase de pitch.

**Guiões alternativos escritos:** caso C `ilustrativo` (o ponto 6 passa a 10 s); sem semáforo (abre-se pelo caso V e o P fica em diagnóstico).

**Respostas preparadas**
- "Quanto vem dos nossos dados?" P, V e E por inteiro; em C, a procura e a validação. Do OSM, a geometria.
- "O dashboard já faz isto?" Mostra a espera. Não compara remédios, não calcula o custo, não gera a ficha nem verifica o depois.
- "Porquê SUMO?" Só um caso precisa: saber para onde vai o tráfego desviado.
- "E o turismo?" São passagens de segundos entre zonas vizinhas; fica como contexto pedonal.
- "Uma semana chega?" Para propor um piloto, sim; para decidir em definitivo, não.
- "A acalmia vai abrandar?" Não estimamos; fixamos o alvo e medimos com controlo.

## 8. Em aberto

Duração, equipa e critérios; se é permitido preparar antes; planos de semáforo e quem gere os controladores.

## 9. Estado da construção (20 nov 2026)

Tudo o que a secção 3 descreve está construído e testado (`python -m pytest tests`). O que os dados e o terreno mostraram, e que difere do texto acima:

| Tema | No texto acima | O que ficou |
|---|---|---|
| Cruzamento do caso P | "Confirmar se tem semáforo e botão" | Confirmado: semáforos em todos os vértices e botão de peões. Vale o ramo "semáforo com botão": reduz-se o tempo máximo de resposta ao botão, pelo mesmo fator |
| Tempos do semáforo | Ciclo cronometrado no local | Não há cronometragem: modo sem campo, vermelho estimado em 67 s, etiqueta `pressuposto` |
| Caso V, efeito mínimo detetável | Entre 6 e 20 pontos | Entre 6,3 e 14,1 pontos (correlação com o controlo entre 0,8 e 0). Não foi possível reconstituir os 20 |
| Monitor de piloto, efeito injetado | "Do tamanho do mínimo detetável" (1 ponto) | Com a semana partida ao meio o mínimo detetável é 1,65 pontos; 1 ponto só vale para 1 semana antes e 4 depois |
| Caso C, validação | Critério: GEH < 5 em ≥ 70% e erro ≤ 30%, melhor que dois nulos | Não passa: 30% e 73% em 23 arestas retidas, sem bater os nulos. O caso sai `ilustrativo` e a ficha recomenda a opção 2 |
| Caso C, calibração | Hora 12: ≥ 50% com GEH < 5 | 59% das 56 arestas medidas, erro mediano 26% |
| Caso C, teleportes | Corrida com mais de 2% é inválida | 5 dos 9 pares de corridas excluídos; o valor central usa 2 corridas |
| Duplicados | "Contados e removidos" | 6 linhas repetidas no CSV; a Av. 25 de Abril tem 215 055 travessias sem duplicados (215 057 com) |
| `observedBy` | Dispositivo que viu a travessia | É uma lista por segmento (0, 1 ou 2 dispositivos); cada lista conta como um dispositivo |
| Fonte única | Por segmento e sentido | Por segmento (radar se tiver ≥ 500 travessias, senão câmara), como no perfil que mediu os factos |

Por fazer: tráfego de fundo, regra de conservação na escolha das contagens, planos de semáforo reais, janela das 8–9h, e os códigos do RST no catálogo (`scenarios/catalogo.yaml`), que ficam vazios até serem conferidos no texto legal.
