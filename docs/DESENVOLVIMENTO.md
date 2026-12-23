# Guia de desenvolvimento

Como reconstruir tudo a partir dos dados do desafio. Os comandos correm na raiz do repositório.
Para só experimentar a interface, sem dados, ver o [README](../README.md).

## Por onde começar
1. Ler `ARQUITETURA.md` (o que construir) e `FACTOS_DOS_DADOS.md` (números medidos no dataset).
2. Pôr os dados em `data/raw/` (ver `data/raw/LEIA-ME.md`).
3. `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
4. Confirmar que os dados leem bem: `python scripts_perfil/profile8.py data/raw`
   (demora 1 a 2 minutos; tem de dar 215 057 travessias na Av. 25 de Abril e razão câmara/radar ≈ 0,99).

## M1 e M2 (construídos)
No Windows: `python -m venv .venv` e `.venv\Scripts\pip install duckdb pytz pyarrow pytest` chegam para estes dois módulos.
| Comando | O que faz |
|---|---|
| `python -m ingest.build [--desde AAAA-MM-DD --ate AAAA-MM-DD]` | M1: CSV → `data/parquet/` e `data/derived/` (cerca de 30 s) |
| `python -m ingest.checks [--estrito]` | Testes de dados: unidades, reconciliação, disponibilidade, conservação |
| `python -m diagnose.ranking` | M2: ranking de passadeiras, troços de limite 30 e parques → `results/diagnosis.json` |
| `python -m diagnose.verificar` | Confronta com os números do `CLAUDE.md` |
| `python -m diagnose.casos` | Casos P, V e E → `results/caso_*.json` e `contracts/fixtures/` |
| `python -m diagnose.piloto` | Monitor de piloto: placebo e efeito injetado |
| `python -m pytest tests` | Números do `CLAUDE.md`, factos dos casos e esquemas JSON (precisa de `jsonschema`) |

## API e ficha
`pip install fastapi uvicorn jinja2 httpx` e depois `python -m uvicorn api.main:app --port 8000`. Abrir `http://localhost:8000`.
| Endpoint | O que devolve |
|---|---|
| `GET /network` | GeoJSON dos 1 436 segmentos com `cobertura` |
| `GET /diagnosis` | Ranking do M2 |
| `POST /scenarios` | `{id, estado}`; o resultado fica em `GET /results/{id}` e em `results/cenarios/` (cache e replay) |
| `GET /sheet/{id}` | Ficha de uma página em HTML; `id` de um cenário, ou `P`, `V`, `E` (`/sheet/P?fator=0.75`) |
| `GET /pilot/{caso}?antes=a,b&depois=c,d&injetar=mde` | Monitor de piloto para os casos P e V |

## Interface React
Precisa de Node.js. Em `web/`: `npm install` e `npm run build`; a API passa a servir a interface em `http://localhost:8000/app/`.
Para desenvolver com recarga automática: API a correr em `:8000` e `npm run dev` em `web/`.
Tem o ranking com mapa (sem mosaicos externos: funciona sem internet), o momento interativo do caso P e o monitor de piloto.
Abre num **painel central** ao estilo de sala de controlo: quatro indicadores, o mapa do trânsito pintado por estado (fluido, moderado, congestionado) na hora escolhida, as propostas com o seu efeito, um leitor que percorre as 24 horas, as horas críticas e a curva de peões à espera hoje e com a proposta. Os dados vêm de `python -m diagnose.trafego` (`results/trafego_horas.json`): o estado de cada troço compara a velocidade da hora com a melhor hora do próprio troço.

Seguem-se cinco cenas, pela ordem do guião, com navegação por botões ou pelas setas do teclado:
1. **Onde dói:** mapa com uma marca por local (as piores pulsam) e o ranking ao lado.
2. **O remédio:** um cursor e quatro botões; 137 figuras mostram quem deixa de esperar.
3. **A prova:** cada prova do monitor só mostra o veredicto depois de se carregar em "Correr".
4. **Velocidade:** escolhe-se a hora do dia e dez carros mostram quantos passam acima do limite.
5. **E se…?:** um interruptor entre hoje e o sentido único; a largura das ruas no mapa é o tráfego.

As fichas abrem num painel lateral. Há tema escuro (por omissão) e claro.

**Modo replay (plano B da demo):** `python -m uvicorn api.replay:app --port 8001` serve só os JSON de `results/`, sem Parquet nem SUMO; o mesmo acontece sozinho numa máquina sem os dados. Os JSON são gerados por `diagnose.ranking`, `diagnose.casos`, `diagnose.piloto` e `run.sumo_c`, e estão versionados. Em replay não funcionam o monitor com períodos à escolha (`/pilot/{caso}`) nem cenários novos; `tests/test_replay.py` cobre o resto.

## Caso C (SUMO)
`pip install eclipse-sumo sumolib traci pyproj numpy scipy`. O caso só sai como `passou` se a validação rotativa for aprovada; senão sai como `ilustrativo`.
| Comando | O que faz |
|---|---|
| `python -m model.build_network [--osm]` | OSM da caixa → plain-XML em `model/net/` (versionado) → `base.net.xml` |
| `python -m model.segment_edge` | Segmentos do ATCLL → arestas SUMO, por distância e azimute → `contracts/segment_edge.csv` |
| `python -m model.build_demand [semente]` | Rotas candidatas → `routeSampler` contra as contagens das 17–18h → viagens calibradas |
| `python -m run.validar` | Validação rotativa: retira uma rua de cada vez, recalibra e compara com dois modelos nulos → `results/validacao_C.json` (cerca de 3 min) |
| `python -m run.sumo_c [--rapido]` | Base e sentido único na Av. 25 de Abril, 3 níveis de procura × 3 sementes → `results/caso_C.json` (cerca de 10 min; `--rapido` só o nível ×1) |

O cenário é um patch sobre o plain-XML (as arestas fechadas ficam para bicicletas e peões), por isso os identificadores de aresta não mudam; `tests/test_modelo.py` confirma-o.
Estado: a validação rotativa não passa (ver `results/validacao_C.json`), por isso o caso C está `ilustrativo`.
Falta: tráfego de fundo, regra de conservação na escolha das contagens, planos de semáforo reais e a janela das 8–9h.

## Catálogo de alterações (M4)
`scenarios/catalogo.yaml` liga cada tipo de alteração ao caso, à medida e ao código do RST; as fichas leem daí a medida e o código. Os códigos estão vazios (`rst: null`) e a ficha escreve "a conferir" até alguém os conferir no texto legal e os preencher com a data.

Os esquemas JSON estão descritos em `contracts/ESQUEMAS.md`.

## Pastas
| Pasta | Módulo |
|---|---|
| `contracts/` | Exemplos dos JSON de cenário e de resultados; aqui entram os JSON Schema, fixtures e `segment_edge.csv` |
| `ingest/` | M1 — CSV → Parquet, contrato de dados, testes |
| `diagnose/` | M2 — ranking de diagnóstico; casos P, V, E; monitor de piloto |
| `model/` | M3 — rede SUMO, procura, calibração, validação |
| `scenarios/` | M4 — catálogo YAML, compilador de cenários |
| `run/` | M5 — runner, cache, lote |
| `api/`, `web/` | M6 — FastAPI, ficha (Jinja), React |
| `results/` | JSON pré-calculados para o modo replay |
| `scripts_perfil/` | Scripts DuckDB usados para medir os factos (ponto de partida) |

## Scripts de perfil
Todos recebem a pasta dos dados como argumento: `python scripts_perfil/profileN.py data/raw`.
| Script | O que mede |
|---|---|
| `profile.py`, `profile2.py` | Primeira passagem (cobertura, sensores, passadeiras, estacionamento). O `profile2.py` foi corrigido a meio; os seguintes substituem-nos |
| `profile3.py` | Pontas horárias, ruas densas, ruído entre dias, estacionamento |
| `profile4.py` | Localização das passadeiras críticas, distribuição de esperas |
| `profile5.py` | Velocidade em troços de 30, disponibilidade das passadeiras, sensibilidade do estacionamento |
| `profile6.py` | Horas de espera acima de um teto |
| `profile7.py` | Av. 25 de Abril por período, sentidos, autocarros |
| `profile8.py` | Teste emparelhado de unidades, caso V com fonte única, variação diária |
| `profile9.py` | Modelo de mistura das esperas, indicador de reversão, testes placebo |
