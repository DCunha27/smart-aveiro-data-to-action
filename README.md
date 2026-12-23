# Do diagnóstico ao piloto — AKATON FC

**Dos sensores de uma cidade a uma decisão de sinalização: o que fazer, quanto custa e como provar que resultou.**

Projeto do [Aveiro Tech City Hackathon 2026](https://techweek.aveirotechcity.pt), Desafio #1 «Smart Aveiro: From Data to Action» (Câmara Municipal de Aveiro e Instituto de Telecomunicações).

> *English summary.* A decision-support tool built on one week of real sensor data from Aveiro's smart-city platform (1.7 M vehicle crossings, 131 k pedestrian crossings, 264 parking spots). It ranks every measured location, computes the effect and cost of a signalling change, and outputs a one-page decision sheet ending in a reversible pilot — plus a monitor that tells, from the same sensors, whether the number actually moved. Python, DuckDB, FastAPI, React, MapLibre, SUMO.

![Painel central: trânsito por hora, propostas e indicadores](apresentacao/img/painel.png)

## O problema

A plataforma da cidade já tem dashboards que mostram onde há problemas. A quem decide falta o passo seguinte: **que alteração fazer, quanto custa e como saber, depois, se resultou.**

## O que faz

1. **Diagnóstico.** Ordena todos os locais medidos por gravidade (24 passadeiras, troços de limite 30, 10 parques), só com dados.
2. **Remédio.** Calcula o efeito de uma alteração e o seu custo, pelo método mais simples que responde: cálculo direto quando chega, simulação de tráfego só quando é preciso saber para onde vão os carros.
3. **Ação.** Gera uma ficha de decisão de uma página que termina num piloto reversível de 4 semanas, e um monitor que compara o antes e o depois nos mesmos sensores.

## Resultados

| Caso | O que os dados mostram | Estado |
|---|---|---|
| **Espera pedonal** num cruzamento com botão de peões | Pelo menos 137 pessoas por dia esperam mais de 30 s; com metade do tempo de resposta ao botão passam a 44, com cerca de 2 s de atraso por automóvel | Pronto |
| **Velocidade** numa avenida de limite 30 | De madrugada, 59,5% das passagens acima de 30 km/h e 28,5% acima de 39 km/h: 289 por noite | Pronto |
| **Estacionamento** | Pico de ocupação entre 38% e 83%; 64 dos 264 lugares acima da necessidade | Pronto |
| **Sentido único** com ciclovia (simulação SUMO) | 397 veículos por hora desviados para ruas paralelas | Ilustrativo: não passou a validação |

O último caso é o mais instrutivo. O modelo reproduz 59% das contagens onde foi calibrado, mas só 30% em ruas que não viu, contra um critério de 70%. O programa etiqueta-o sozinho como `ilustrativo` e a ficha recomenda não avançar. Preferimos dizer isto a prometer o que os dados não dão.

## Capturas

| O remédio: quem deixa de esperar | A prova: o número mexeu? |
|---|---|
| ![Pictograma de 137 pessoas e cursor de redução](apresentacao/img/remedio.png) | ![Três provas do monitor de piloto](apresentacao/img/prova.png) |

| Onde dói: todos os locais medidos | E se a avenida fosse de sentido único? |
|---|---|
| ![Mapa com marcas por local e ranking](apresentacao/img/onde_doi.png) | ![Mapa de fluxos antes e depois](apresentacao/img/remate.png) |

## Experimentar sem os dados

O repositório traz os resultados pré-calculados, por isso a interface corre em **modo replay**, sem o dataset nem o simulador. Precisa de Python 3.12 e Node.js.

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-demo.txt      # Linux e macOS: .venv/bin/pip
cd web && npm install && npm run build && cd ..
.venv/Scripts/python -m uvicorn api.replay:app --port 8001
```

Abrir `http://localhost:8001/app/`. Navega-se pelos passos no topo ou pelas setas do teclado.

Para reconstruir tudo a partir dos dados do desafio, ver [docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md).

## Como está construído

| Módulo | Pasta | O que faz |
|---|---|---|
| Ingestão | `ingest/` | 3,1 GiB de CSV para Parquet em *streaming* com DuckDB, em 25 s; testes de unidades, reconciliação e disponibilidade |
| Diagnóstico e casos | `diagnose/` | Ranking, três casos de cálculo direto, monitor de piloto, trânsito por hora |
| Modelo de tráfego | `model/`, `run/` | Rede SUMO a partir do OpenStreetMap, procura calibrada com `routeSampler`, validação rotativa rua a rua contra dois modelos nulos |
| API e fichas | `api/` | FastAPI; fichas de decisão em HTML; modo replay |
| Interface | `web/` | React, MapLibre e Recharts; mapa sem mosaicos externos, funciona sem internet |
| Contratos | `contracts/` | Esquemas JSON de cenários e resultados |

**Rigor.** Cada indicador sai com n, banda, ruído, fonte e uma de quatro etiquetas: `medido`, `calibrado`, `simulado` ou `pressuposto`. Há 76 testes automáticos; 18 deles exigem que a ingestão reproduza, com código independente, os números medidos no perfil inicial dos dados.

**O que os dados ensinaram.** A documentação dizia que as câmaras reportavam em km/h; um teste emparelhado com o radar em 39 troços mostrou que estavam em m/s. Converter às cegas teria estragado todos os indicadores de velocidade.

Mais detalhe no [relatório técnico](relatorio/relatorio_tecnico.pdf), no [documento de arquitetura](ARQUITETURA.md) e na [apresentação](apresentacao/AKATON_FC_apresentacao.pptx).

## Limites

- Uma semana de dados (3 a 10 de novembro de 2026): chega para propor pilotos, não para decidir em definitivo.
- Os tempos do semáforo são estimados a partir das esperas medidas, não cronometrados.
- Os códigos do Regulamento de Sinalização do Trânsito nas fichas estão por conferir no texto legal.
- A análise detalhada aponta para locais fixos; o diagnóstico é que corre sozinho sobre qualquer semana de dados.

## Ferramentas e inteligência artificial

Python (DuckDB, FastAPI, Jinja, pytest), SUMO, OpenStreetMap, React, Vite, MapLibre, Recharts, LaTeX.

A implementação foi escrita com o [Claude Code](https://claude.com/claude-code) como assistente de programação e de documentação. A avaliação é feita por código determinístico e testado: quando a aplicação corre, não há modelo de linguagem envolvido.

## Equipa

Projeto da equipa AKATON FC no Aveiro Tech City Hackathon 2026.

- [@DCunha27](https://github.com/DCunha27)
- [@guiponte](https://github.com/guiponte)

## Dados, créditos e direitos

- **Dados:** plataforma ATCLL (Aveiro Tech City Living Lab), cedidos aos participantes do hackathon. O dataset original não está neste repositório; estão só resultados agregados e a geometria da rede necessária à demonstração.
- **Rede viária da simulação:** © contribuidores do [OpenStreetMap](https://www.openstreetmap.org/copyright), licença ODbL.
- **Propriedade intelectual:** nos termos do artigo 22.º das Normas de Participação, a propriedade intelectual dos projetos é das entidades que lançaram os desafios, com livre acesso de uso e adaptação sem fins comerciais e obrigação de partilha.
- **Autoria:** equipa AKATON FC ([DCunha27](https://github.com/DCunha27) e [guiponte](https://github.com/guiponte)). Repositório mantido por [DCunha27](https://github.com/DCunha27).
