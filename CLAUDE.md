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
- Duração do hackathon, critérios do júri, se se pode preparar antes.
- Códigos do RST e critério de 0,4 m/s do DL 163/2006: conferir no texto legal.
