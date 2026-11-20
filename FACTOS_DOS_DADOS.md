# Factos medidos no dataset real (perfil feito com DuckDB sobre datasets.zip)

Estes números foram medidos diretamente nos CSV do desafio. Usem-nos para confrontar as premissas da arquitetura.

## Contexto do hackathon
- Aveiro Tech City Hackathon, Desafio #1 "Smart Aveiro: From Data to Action". Organização: ATCLL / Instituto de Telecomunicações.
- O documento do desafio (work/hackathon.txt) é só documentação técnica dos dados: NÃO indica duração, tamanho de equipa nem critérios de avaliação. A arquitetura assume 4 pessoas e 24–36 h.
- A plataforma ATCLL já tem dashboards por vertical (mobilidade, segurança rodoviária, smart parking, turismo) e um assistente de IA generativa.

## roadsegments_stats.csv (1 682 214 linhas, 3,1 GiB)
- Período: 2026-11-03 11:21 → 2026-11-10 11:22 UTC (7 dias; dias 3 e 10 parciais).
- `count` é sempre 1: cada linha é UMA travessia de veículo (não é agregado).
- Rede de referência (RoadSegment.csv): 1 436 segmentos, 143 km, comprimento mediano 59 m, 302 nomes de rua; 666 one-way; vias: 753 com 1, 638 com 2, 45 com 3; limite 50 km/h em 1 314 segmentos, 30 km/h em 84.
- Cobertura real: só 542 dos 1 436 segmentos têm alguma observação; só 160 têm ≥100 observações na semana (28,2 km de rede); 115 têm ≥1 000; 62 têm ≥5 000. Mediana por segmento observado: 13,5 observações na semana. Distribuição muito concentrada (top segmento: 110 283).
- Sensores: Camera 883 742 linhas (193 segmentos), Radar 790 981 (53 segmentos), V2X 7 491 (511 segmentos, muito esparso — é amostra de frota, não contagem).
- 167 segmentos são vistos por 2 ou 3 tipos de sensor (risco de dupla contagem); ~10 467 grupos com (segmento, timestamp, sentido, categoria, sensor) repetidos.
- Categorias: B (ligeiros) 92%, A (motos) 5%, C (camiões) 2%, D (autocarros) 0,7%.
- directionLane: 0 → 1 139 357; 1 → 542 857.
- **Unidades — atenção:** a documentação diz que as câmaras reportam km/h e o resto m/s. Mas a velocidade mediana reportada pelas câmaras é 6,82 e o p95 é 12,5 — valores quase iguais aos do radar (7,44 / 12,9, em m/s). A velocidade implícita comprimento/duração nos segmentos de câmara é 8,96 m/s. Se as câmaras estivessem em km/h, a mediana seria 1,9 m/s, o que é implausível. Ou seja, os dados sugerem que as câmaras JÁ estão em m/s (ou a doc está errada); converter cegamente estragaria os dados.
- `duration`: 35 258 linhas com duração ≤ 0; máximo 78 194 s; mediana 9 s; p99 133 s.
- Perfil horário (toda a semana): pico suave e largo das 8h às 19h (100–130 mil linhas/hora-do-dia), máximo às 17h; sem ponta da manhã muito marcada.
- Volumes: na hora 8–9 de dia útil, mediana por segmento observado = 16 veíc/h; p90 = 311 veíc/h; máximo = 1 554 veíc/h.
- Não há matrizes OD, nem movimentos de viragem, nem tempos de semáforo.

## smartcrosswalk.csv (131 175 linhas)
- 24 passadeiras inteligentes (24 Crosswalk, 46 Sidewalk nas referências).
- `wait_time` é null em 54 690 linhas (42%).
- Espera: mediana 1,5 s; p90 4,7 s; p99 49 s. Travessia: mediana 5,4 s; p90 10,5 s.
- Só 2 passadeiras têm esperas altas: SmartCrosswalk:0011 (p90 = 45,5 s) e :0012 (p90 = 26,1 s). Nas restantes o p90 fica entre 1,6 e 6 s.
- Muito concentrado: a passadeira :0002 tem 30 465 registos, a maioria tem < 7 000.

## smartparking.csv (262 753 linhas)
- 264 lugares individuais, observados por 10 dispositivos. Cada linha é uma mudança de estado (occupied/free), ~50/50.
- A duração mediana das ocupações (registada no evento "free") é 32 s — indica muito "flicker" do sensor/oclusões; precisa de debouncing antes de calcular rotação.
- Campos: status, duration, refDevice, location (ponto). Não há tipo de lugar, preço nem capacidade de parque neste CSV.
- Não há dados de estacionamento na via fora destes 264 lugares.

## touriststats_visits.csv (510 304) e transitions (26 249)
- 11 zonas turísticas: Rossio (2), Saída de Moliceiros, Fórum, Av. Lourenço Peixinho (4), Ria de Aveiro (2), Estação de Comboios.
- Visitas por zona: de 7 412 a 114 079. Muitas permanências são de dezenas de segundos (passagem de peões, não "visita").
- As transições são entre zonas vizinhas, a pé.

## Geografia
- As zonas com dados densos são: Av. Lourenço Peixinho, Rossio, Fórum, Estação, Rua de Santiago (campus). Tudo num raio de ~2 km.

## Factos adicionais (segunda passagem de perfil)
- Calendário: 3 nov 2026 é terça-feira. Há 5 dias úteis com a hora 17–18h completa (ter 3, qua 4, qui 5, sex 6, seg 9); sábado 7 e domingo 8; ter 10 só tem manhã.
- Dias úteis têm duas pontas: 8–9h (97 mil travessias somadas) e 17–18h (103 mil, a maior).
- Segmentos densos (≥1 000 obs.): 115 segmentos, 14,1 km, dentro da caixa lon −8,661…−8,639, lat 40,626…40,646. Ruas principais por volume: Av. 25 de Abril, Av. da Universidade, Rua do Alavário, Rua Dr. Mário Sacramento, Rua da Ass. Hum. dos Bombeiros Voluntários, Cais da Fonte Nova, Rua da Pega, Rua Artur de Almeida Eça, Av. Dr. Lourenço Peixinho, Rua Viana do Castelo, Av. de Santa Joana, Av. Artur Ravara, Rua de Santiago.
- Só 47 segmentos têm média ≥100 veíc/h às 17h em dia útil.
- Variação entre dias úteis da contagem das 17h nos segmentos densos: coeficiente de variação mediano 12% (quartis 7%–17%). É o ruído natural: diferenças abaixo disto não são sinal.
- Câmara vs radar no mesmo segmento (39 segmentos com ambos): razão de contagens câmara/radar mediana 0,69, p10 0,09, p90 2,1. Os sensores discordam muito; a taxa de deteção de cada um é desconhecida.
- Velocidades: a velocidade reportada (averageVelocity) é 0,4–0,7× a velocidade implícita comprimento/duração. A implícita dá valores absurdos nalguns segmentos (v85 de 140+ km/h no Nó das Pirâmides), o que indica que `duration` não cobre sempre o segmento inteiro. Nenhuma das duas medidas de velocidade é de confiança sem confirmação da organização.
- Pesados (categoria C): 2–6% nas ruas densas (máximo 6,1% na Rua Viana do Castelo).
- Passadeiras com espera alta (p90 / % de esperas > 30 s / % nulos): 0011 Av. de Araújo e Silva (45,5 s / 16,2% / 47%), 0019 (40,4 s / 16,5% / 31%), 0009 (37,1 s / 14,0% / 48%), 0012 Av. Artur Ravara (26,1 s / 8,3% / 36%). Nas quatro a mediana é só 1,5–2,8 s: distribuição bimodal (a maioria atravessa logo, uma parte espera muito), típica de travessia semaforizada. Na 0011 o p90 fica em 37–55 s das 8h às 19h.
- Estacionamento com debouncing (só ocupações ≥ 5 min): ficam 17 994 estadias de 131 401; 76% das "ocupações" duram menos de 2 min (ruído). Estadia mediana 10–27 min por dispositivo. Ocupação de pico por dispositivo: 38% a 80%; nenhum dispositivo chega a 90% em nenhuma hora da semana. (Ressalva: o flicker também parte estadias longas, por isso a ocupação pode estar subestimada.)

## Factos adicionais (terceira passagem)
- As 4 passadeiras com espera alta ficam dentro da caixa do corredor. 0011 e 0012 são o MESMO cruzamento (Av. de Araújo e Silva × Av. Artur Ravara, RoadSideUnit:0025), a 3–10 m de segmentos com 4 245 a 14 424 observações. 0009 fica na Rua Dr. Mário Sacramento (segmento com 84 945 obs.). 0019 fica na Av. 25 de Abril mas só tem 2 dias de dados (660 e 1 406 linhas): sensor provavelmente parado depois.
- Passadeira 0011, entre as travessias com espera medida: 36% esperam mais de 5 s; entre esses, espera média 34 s e p95 90 s; o histograma decresce de forma contínua dos 10 s até ~120 s (não é plano). 0012: 29% esperam mais de 5 s, p95 69 s, cauda até ~90 s. Um modelo de chegada uniforme a um vermelho fixo daria histograma plano; o decréscimo sugere atravessamento no vermelho, atuação por botão ou vermelho variável.
- Soma das esperas medidas na semana: 0011 = 13,3 h; 0012 = 9,9 h; 0009 = 4,4 h (sem corrigir nulos).
- Tempo de travessia (mediana / p90 / p99): 0011 = 9,0 / 13,3 / 43 s; 0012 = 11,6 / 19,5 / 49 s; 0009 = 4,3 / 6,9 / 17 s.
- Av. 25 de Abril (limite 30 km/h, 275 298 travessias de câmara/radar): velocidade reportada, lida como m/s, mediana 26 km/h, v85 37 km/h; 34,6% acima de 30 km/h; 10,6% acima de 39 km/h. v85 por hora em dia útil: 45 km/h às 3h, 34–36 km/h entre as 8h e as 17h, 39 km/h às 22h. Av. Dr. Lourenço Peixinho (troços a 30): 15,6% acima de 30. Em ruas de 50 km/h o excesso é baixo (1,6–3% na maioria; 12–13% no Nó das Pirâmides e Rua da Pega).
- Mediana da velocidade das câmaras por dispositivo: de 2,4 a 11,5 (unidade nominal m/s). Varia com o local, por isso um teste de unidades por dispositivo precisa de comparar com o limite da via.
- Estacionamento, debouncing na ordem certa (fundir intervalos livres curtos, depois descartar estadias curtas), 9 combinações (fusão 30/60/120 s × mínimo 2/5/10 min): ocupação de pico por dispositivo entre 38% e 83%; nenhum chega a 90% em nenhuma combinação.
- RoadSegment.csv de referência tem averageVelocity com sentinelas −1,0 (48 linhas) e 0,0 (220 linhas).

## Factos adicionais (quarta passagem)
- Av. 25 de Abril: nos troços com limite 30 é de dois sentidos, 1 via por sentido (RoadSegment.csv: oneway=false, totalLaneNumber=1). 12 segmentos com dados, 277 060 travessias; sentido 0: 137 196, sentido 1: 139 864; autocarros (cat. D) medidos na semana: 283 no sentido 0 e 408 no sentido 1; camiões: 1 064 e 1 357. Troço mais carregado em dia útil: ~660 veíc/h às 8–9h e ~890 veíc/h às 17–18h (soma dos dois sentidos).
- Av. 25 de Abril por período (todas as travessias de câmara/radar; n / % acima de 30 km/h / % acima de 39 km/h / v85): 00–06h: 9 222 / 55,8% / 24,8% / 43 km/h; 06–10h: 40 615 / 38,5% / 14,0% / 39; 10–16h: 107 165 / 34,9% / 10,1% / 37; 16–20h: 84 291 / 27,1% / 7,1% / 34; 20–24h: 35 449 / 42,3% / 12,9% / 38. Às 3h há 910 travessias na semana.
- Espera pedonal que excede um teto R (horas na semana / % do total de espera medida): passadeira 0011 (total 13,3 h): R=30 s → 4,4 h (33%); R=45 → 2,4 h; R=60 → 1,2 h (9%). Passadeira 0012 (total 9,9 h): R=30 → 2,1 h (21%); R=45 → 0,9 h; R=60 → 0,3 h. Cruzamento (0011+0012, 23,2 h): R=30 → 6,5 h (28%); R=45 → 3,3 h; R=60 → 1,5 h (6%). Travessias com espera > 30 s: 593 na 0011 e 367 na 0012.
- Estacionamento, regra "manter pico ≤ 85% usando o limite superior do intervalo de ocupação": lugares acima dessa necessidade, por dispositivo (capacidade → excedente): 0001 21→11; 0003 30→7; 0004 49→10; 0015 36→0; 0022 16→0; 0028 12→6; 0030 10→1; 0033 21→4; 0035 25→10; 0038 44→15. Total 64 de 264.

## Factos adicionais (quinta passagem)
- **Teste emparelhado de unidades:** nos 39 segmentos com ≥200 travessias de câmara e ≥200 de radar, razão (mediana de velocidade da câmara ÷ mediana do radar) por segmento: mediana 0,99; quartis 0,77–1,05; p10 0,63; p90 1,45. 32 dos 39 ficam entre 0,6 e 1,6; nenhum fica entre 2,5 e 4,5. Conclusão: câmaras e radar estão na mesma unidade; como a documentação dá o radar em m/s, as câmaras também estão em m/s.
- **Caso V recalculado** (Av. 25 de Abril, só os 8 troços com limite 30 km/h, uma fonte por troço — radar em 6, câmara em 2 —, cada troço visto por um único dispositivo): 215 057 travessias; 36,1% acima de 30 km/h; 12,0% acima de 39; v85 37 km/h. Por período (n / >30 / >39 / v85): 00–06h 7 080 / 59,5% / 28,5% / 45; 06–10h 32 077 / 38,5% / 15,0% / 39; 10–16h 82 494 / 35,4% / 11,3% / 37; 16–20h 66 540 / 29,0% / 8,2% / 35; 20–24h 26 866 / 46,6% / 15,3% / 39. Só radar: 00–06h 6 965 / 60,2% / 28,8% / 45; 06–20h 173 779 / 34,6% / 11,1%; 20–24h 47,9% / 15,7%. Só câmara dá valores mais baixos (00–06h 41,8% / 12,1%). Noite em dia útil vs fim de semana: 29,0% vs 27,9% acima de 39.
- Variação diária da % acima de 39 km/h entre as 0h e as 6h (7 noites): 25,2; 32,8; 43,6; 27,4; 28,2; 16,0; 27,0 → média 28,6, desvio-padrão 8,4 pontos. Com 7 noites antes e 28 depois, o erro-padrão da diferença é ~3,6 pontos; efeito mínimo detetável ≈ 10 pontos.
- Cruzamento 0011+0012: 13 857 travessias pedonais, 8 109 com espera medida, 960 com espera > 30 s (espera média dessas: 54 s), 571 com espera > 45 s (7,0% das medidas). Percentagem diária com espera > 30 s nos 5 dias com mais de 1 500 travessias: 11,9; 12,6; 12,3; 12,4; 12,5 → média 12,3, desvio 0,3. Cerca de 137 por dia (960 em 7 dias). Nulos: 47% na 0011, 36% na 0012.
- Comprimento dos troços densos da Av. 25 de Abril: 1 078 m.

## Factos adicionais (sexta passagem)
- Modelo de mistura das esperas (entre travessias com espera medida): passadeira 0011 — 36,2% esperam mais de 5 s; nesses, média 33,7 s, mediana 26,1 s, p95 90 s, máximo 121 s. Passadeira 0012 — 28,7% esperam mais de 5 s; média 24,7 s, mediana 18,3 s, p95 69 s, máximo 92 s. Média > mediana: não é uniforme.
- Escalar as esperas dos que esperam (>5 s) por um fator f, no cruzamento 0011+0012 (hoje: 23,2 h/semana; 12% com espera > 30 s; 7,0% > 45 s; 137 peões/dia > 30 s): f=0,75 → 17,9 h; 8,7%; 3,8%; 100/dia. f=0,5 → 12,6 h; 3,8%; 0,9%; 44/dia. f=0,33 → 9,0 h; 0,8%; 0,0%; 9/dia.
- Limite superior de peões/dia com espera > 30 s se os nulos esperaram como os medidos: 960 ÷ 8 109 × 13 857 ÷ 7 ≈ 234/dia.
- Placebo (semana partida em 7 nov): % de esperas > 45 s no cruzamento: 7,02% (n=5 173) vs 7,08% (n=2 936). % > 30 s: 12,35% vs 10,93%. Erro binomial do indicador > 45 s com 7 dias antes e 28 depois: ~0,32 pontos; efeito mínimo detetável ~1 ponto.
- Placebo caso V (radar, 0–6h, troços de limite 30 da Av. 25 de Abril): 35,8% acima de 39 km/h na primeira metade (n=2 430) vs 25,1% na segunda (n=4 535): 10,7 pontos de diferença sem qualquer intervenção. Cerca de 289 passagens por noite acima de 39 km/h.
- Troços de aproximação ao cruzamento P (segmentos 10179, 10943, 10555, 10941; só câmara), 17–18h em dia útil: fluxo somado por dia 329, 375, 444, 436, 437 (média 404, desvio 50 veíc/h); velocidade média 15,2; 15,2; 16,5; 16,6; 16,0 km/h (média 15,9, desvio 0,7).
- Troços com limite 30 fora da Av. 25 de Abril com dados: Av. Dr. Lourenço Peixinho (9 262 travessias, 15,6% acima de 30), Parque dos Remadores Olímpicos (14 823, 7,7%). Rua do Alavário e Av. da Universidade têm limite 50.
