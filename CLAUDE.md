# AKATON FC — contexto para o Claude Code

Projeto do Aveiro Tech City Hackathon, Desafio #1 "Smart Aveiro: From Data to Action".
Lê primeiro `ARQUITETURA.md` (o que construir) e `FACTOS_DOS_DADOS.md` (números já medidos no dataset; servem de teste).

## Onde está o quê
- `data/raw/` — os 5 CSV do desafio e `reference-entities/` (não versionar; ~4 GiB; ver `data/raw/LEIA-ME.md`).
- `contracts/` — exemplos dos JSON de cenário e de resultados.
- `data/parquet/`, `data/derived/` — saídas do M1.
- `scripts_perfil/` — scripts DuckDB que mediram os factos; correm com `python scripts_perfil/profileN.py data/raw` (ver README.md).
- `CRITICAS_POR_RONDA.md` — o que cinco revisores criticaram em cada versão; evita repetir esses erros.

## Regras que não se discutem
- Nunca carregar `roadsegments_stats.csv` (3,1 GiB) em pandas. DuckDB em streaming.
- `documentJson` é Extended JSON: números vêm como `$numberDouble`/`$numberInt`, datas como `$date.$numberLong` (ms).
- NÃO converter velocidades de câmara de km/h para m/s: os dados mostram que já estão em m/s (razão câmara/radar 0,99 em 39 troços).
- `duration` não entra em nenhum KPI. V2X não entra em contagens.
- Uma fonte por segmento e sentido (radar, senão câmara). `count` é sempre 1: contagem = número de linhas.
- Estacionamento: fundir intervalos livres curtos primeiro, descartar estadias curtas depois.
- Cada KPI sai com n, banda e proveniência (`medido|calibrado|simulado|pressuposto`).
- SUMO só serve o caso C. Os casos P, V e E são cálculo direto e têm de funcionar sem SUMO.

## Números que o M1/M2 têm de reproduzir
- roadsegments: 1 682 214 linhas; 542 segmentos com dados; 115 com ≥ 1 000 observações.
- Av. 25 de Abril, 8 troços de limite 30, fonte única: 215 057 travessias; 36,1% acima de 30 km/h; 12,0% acima de 39; madrugada (0–6h): 59,5% e 28,5%.
- Cruzamento das passadeiras 0011 + 0012: 13 857 travessias, 8 109 com espera medida, 960 acima de 30 s, 571 acima de 45 s.
- Estacionamento: 264 lugares, 10 dispositivos; pico de ocupação entre 38% e 83% nas 9 afinações.

## Ordem de construção
1. Esquemas JSON e fixtures (`contracts/`).
2. M1 (ingestão + testes de dados) e M2 (ranking de diagnóstico).
3. Casos P, V, E e o monitor de piloto.
4. Esqueleto SUMO de ponta a ponta com procura aleatória; depois calibração e validação rotativa.
5. API FastAPI, ficha em HTML (Jinja), interface React em modo replay.

## Por confirmar com pessoas
- Cruzamento Av. de Araújo e Silva × Av. Artur Ravara: **semáforo confirmado** (20 nov 2026, pela equipa: há semáforos em todos os vértices da interseção). **Há botão de peões** (confirmado no mesmo dia), por isso o remédio do caso P é encurtar o tempo máximo de resposta ao botão, pelo mesmo fator. O caso P segue como principal. **Não há cronometragem:** os tempos do semáforo ficam estimados (modo sem campo, etiqueta `pressuposto`); se um dia houver medições, entram em `contracts/medicoes_campo.json`.
- Códigos do RST e critério de 0,4 m/s do DL 163/2006: conferir no texto legal.

## Formato do hackathon (Guia de Participantes 2026)
- **Calendário:** começou online a 16 nov; checkpoint com mentores e Sumário Executivo (PDF, máx. 2 páginas) a 18 nov, 19h00; dia presencial a 20 nov na Fábrica Centro Ciência Viva de Aveiro. Trabalhar antes do dia presencial faz parte do formato.
- **20 nov:** 16h00 avaliação intermédia (pitch de 3 min + 2 min de perguntas, a mentores e jurado do desafio; passam 3 finalistas por desafio); **17h30 submissão** da Apresentação (PPT, pelo template) e do link do repositório (opcional), via Google Drive; 18h00 finais em palco (5 min + 3 min de perguntas).
- **Entregáveis em português**, com menção das ferramentas utilizadas (inclui as de IA).
- **Critérios intermédios (25% cada):** enquadramento e resposta ao desafio; facilidade de adoção; viabilidade e sustentabilidade; apresentação da solução.
- **Critérios finais:** enquadramento e resposta ao desafio 20%; facilidade de adoção 20%; viabilidade e sustentabilidade 20%; possibilidade de replicação 20%; apresentação 10%; documentação (entregáveis) 10%.
- **Júri do desafio #1:** um investigador do Instituto de Telecomunicações e um vereador da Câmara Municipal de Aveiro. O pitch tem de falar para os dois: rigor dos dados e decisão municipal.
- O guião de 4 minutos do `ARQUITETURA.md` não bate com estes tempos: são precisos um de 3 e um de 5 minutos.
