# Contratos JSON — página de esquemas

| Ficheiro | Para quê | Exemplo ou fixture |
|---|---|---|
| `cenario.schema.json` | Entrada de `POST /scenarios` | `cenario.exemplo.json` |
| `resultados.schema.json` | Saída de `GET /results/{id}`; um por caso e cenário | `resultados.exemplo.json`, `fixtures/resultados_{P,V,E}.json` |
| `diagnosis.schema.json` | Saída de `GET /diagnosis` (ranking do M2) | `../results/diagnosis.json` |
| `medicoes_campo.schema.json` | O que se cronometrou no local | `medicoes_campo.exemplo.json` |

Os fixtures de `fixtures/` são gerados por `python -m diagnose.casos` a partir dos dados reais; a interface pode lê-los sem backend. `python -m pytest tests` valida exemplos, fixtures e saídas contra os esquemas.

## Regras
- **Identificadores.** Segmentos pelo URN completo (`urn:ngsi-ld:RoadSegment:10084`); passadeiras, lugares e dispositivos pelos 4 dígitos finais (`0011`).
- **`fator`** em `vermelho_pedonal`: vermelho novo ÷ vermelho atual (0,5 = metade).
- **`sentido_corredor_mantido`**: valor de `directionLane` (0 ou 1) que continua aberto.
- **`cenario` nulo num KPI** significa que o efeito não é estimado (casos V e E): fixa-se o alvo no `piloto` e mede-se depois.
- **`banda`**: dois números, mínimo e máximo; o significado vem em `avisos`. **`ruido`**: diferença abaixo da qual não há sinal; `acima_do_ruido` compara `|cenario − base|` com ele.
- **`fonte`**: `radar`, `camara`, `radar+camara` (uma fonte por troço, mas troços de fontes diferentes somados) ou `sensor_de_lugar`.
- **`proveniencia`**: `medido` (contado nos sensores), `calibrado` (ajustado a medições), `simulado` (saída de modelo), `pressuposto` (valor assumido, por confirmar).
- **`piloto`**: `efeito_minimo_detetavel` é um intervalo `[mínimo, máximo]`; `via_de_aprovacao` é `gestao`, `deliberacao` ou `n/a`.
- **`arestas` e `afetados`** só são preenchidos pelo caso C (SUMO).

## Acrescentado ao esquema inicial da arquitetura
`cenario` (cópia do cenário de origem) no JSON de resultados; `duracao_semanas` no `piloto`; alteração do tipo `acalmia`; os valores `radar+camara` e `sensor_de_lugar` em `fonte`; `n/a` em `via_de_aprovacao`.
