# Guião do pitch — AKATON FC

Dois tempos: **3 minutos** às 16h00 (avaliação intermédia) e **5 minutos** às 18h00 (final).
O texto de cada diapositivo está também nas notas do PowerPoint. Falar devagar: os tempos têm folga de 10 segundos.

## Critérios e onde cada um é respondido

| Critério | Intermédia | Final | Onde se responde |
|---|---|---|---|
| Enquadramento e resposta ao desafio | 25% | 20% | Abertura e "três passos": do dado à ação |
| Facilidade de adoção | 25% | 20% | Diapositivo 8: sensores que já existem, ficha de uma página, piloto reversível |
| Viabilidade e sustentabilidade | 25% | 20% | Diapositivo 8: software livre, centenas de euros, 76 testes |
| Possibilidade de replicação | — | 20% | Diapositivo 8 e fecho: o mesmo método para o local seguinte |
| Apresentação da solução | 25% | 10% | Demonstração ao vivo do cursor |
| Documentação (entregáveis) | — | 10% | Relatório técnico, repositório, fichas |

## Pitch de 3 minutos (16h00)

Usar os diapositivos 2, 4, 5, 6, 8 e 11. Saltar os outros.

| Tempo | Diapositivo | O que dizer |
|---|---|---|
| 0:00–0:20 | 2 — Abertura | "Somos a AKATON FC. O dashboard do ATCLL já mostra onde há problemas em Aveiro. O que falta a quem decide é o passo seguinte: o que fazer, quanto custa e como provar que resultou. Foi isso que construímos, só com os dados que a Câmara já tem." |
| 0:20–0:50 | 4 — Onde dói | "O nosso diagnóstico ordena todos os locais medidos. Em primeiro lugar fica este cruzamento: pelo menos 137 pessoas por dia esperam mais de meio minuto para atravessar." |
| 0:50–1:35 | 5 — O remédio (**ao vivo**) | Abrir a interface na cena "O remédio" e mexer no cursor. "O cruzamento tem botão de peões. Se o semáforo responder em metade do tempo, as pessoas à espera passam de 137 para 44 por dia. O custo para os carros é de cerca de 2 segundos na hora de ponta." |
| 1:35–2:05 | 6 — A prova | "E como sabemos que resultou? O nosso monitor compara o antes e o depois nos mesmos sensores. Sem intervenção não dispara; com o efeito prometido, dispara. E a ficha diz quando reverter." |
| 2:05–2:45 | 8 — Adoção | "Para a Câmara isto é fácil de adotar: não pede sensores novos e termina numa ficha de uma página com um piloto de quatro semanas, reversível. É barato: software livre, e mudar os tempos de um semáforo custa centenas de euros. E replica-se: o mesmo diagnóstico corre sobre todos os locais medidos." |
| 2:45–3:00 | 11 — Fecho | "Propomos um piloto de quatro semanas, reversível, medido nos sensores que Aveiro já tem. Obrigado." |

**Se a demonstração ao vivo falhar:** ficar no diapositivo 5, que tem a captura do ecrã com os mesmos números.

## Pitch de 5 minutos (18h00)

Todos os diapositivos, por ordem.

| Tempo | Diapositivo | O que dizer |
|---|---|---|
| 0:00–0:20 | 2 — Abertura | Como no pitch de 3 minutos. |
| 0:20–0:45 | 3 — Três passos | "Três passos. Um diagnóstico que ordena todos os locais medidos. Para cada problema, o efeito de um remédio e o seu custo. E uma ficha de uma página que acaba num piloto reversível, com um monitor que diz se o número mexeu." |
| 0:45–1:15 | 4 — Onde dói | "Em primeiro lugar fica este cruzamento: pelo menos 137 pessoas por dia esperam mais de meio minuto. Dizemos 'pelo menos' porque quase metade das travessias não tem espera medida." |
| 1:15–1:55 | 5 — O remédio (**ao vivo**) | Mexer no cursor. "Com metade do tempo de resposta ao botão, de 137 para 44. O custo: cerca de 2 segundos por automóvel. Carregando aqui, sai a ficha de decisão." Abrir a ficha no painel lateral. |
| 1:55–2:25 | 6 — A prova (**ao vivo**) | Carregar em "Correr as três provas". "Sem intervenção, não mexeu. Com o efeito injetado, mexeu. É assim que a Câmara fica a saber, ao fim de quatro semanas, se valeu a pena." |
| 2:25–2:55 | 7 — Velocidade | "O mesmo método, outro problema. Na Avenida 25 de Abril, de madrugada, seis em cada dez passagens são acima do limite. Aqui o indicador é ruidoso, por isso o piloto pede quatro semanas de base e uma rua de controlo." |
| 2:55–3:30 | 8 — Adoção, viabilidade, replicação | Como no pitch de 3 minutos, com mais calma. Acrescentar: "Funciona sem internet e tem 76 testes automáticos." |
| 3:30–3:55 | 9 — O que não sabemos | "Cada número tem uma etiqueta: medido, calibrado, simulado ou pressuposto. Também simulámos a avenida em sentido único. O modelo não passou a nossa validação, por isso mostramo-lo como ilustrativo e não o recomendamos." |
| 3:55–4:15 | 11 — Fecho | "Um piloto de quatro semanas, reversível, medido nos sensores que Aveiro já tem. Neste cruzamento, de 137 para 44 pessoas por dia. E o mesmo método para o local seguinte. Obrigado." |

Ficam 45 segundos de folga para a demonstração. O diapositivo 10 (ferramentas) não se lê em palco.

## Respostas preparadas

| Pergunta | Resposta |
|---|---|
| Quanto vem dos nossos dados? | Os casos da espera pedonal, da velocidade e do estacionamento, por inteiro. Do OpenStreetMap só vem a geometria da simulação do sentido único. |
| O dashboard do ATCLL já faz isto? | Mostra a espera. Não compara remédios, não calcula o custo, não gera a ficha nem verifica o depois. |
| Uma semana de dados chega? | Para propor um piloto, sim. Para decidir em definitivo, não: é para isso que serve o piloto. |
| Como sabem os tempos do semáforo? | Não sabemos: estimámo-los a partir das esperas medidas, e isso está etiquetado como pressuposto. O valor exato está no controlador, e a entidade gestora tem-no. |
| E os carros? | Cerca de 2 segundos a mais por automóvel na hora de ponta, com 404 veículos por hora medidos nas aproximações. A ficha define quando reverter: velocidade de aproximação abaixo de 14,5 km/h em duas semanas seguidas. |
| Porque dizem "pelo menos 137"? | Porque 41% das travessias não têm espera medida. Se essas pessoas esperarem como as outras, são até 234. |
| A acalmia vai abrandar os carros? | Não estimamos. Fixamos um alvo, de 28,5% para 18,5%, e medimos com uma rua de controlo. |
| O sentido único resulta? | Não sabemos, e dizemo-lo. A simulação reproduz 59% das contagens onde foi calibrada, mas só 30% em ruas que não viu. O critério era 70%. |
| O que é "congestionado" no painel? | Um troço cuja velocidade, nessa hora, fica abaixo de 65% da sua melhor hora do dia. |
| Como se replica noutra cidade? | Precisa de sensores de passadeira, de velocidade ou de estacionamento em formato NGSI-LD. O diagnóstico e as fichas correm sem alterações. |
| Quanto custa? | O software é livre. Alterar os tempos de um semáforo é da ordem das centenas de euros; uma medida física de acalmia, milhares. São classes de custo, não orçamentos. |
| Usaram inteligência artificial? | Sim, o Claude Code como assistente de programação e de documentação. Está no diapositivo de ferramentas. Todos os números saem de cálculo sobre os dados e têm testes. |

## Antes de subir ao palco

- Abrir `http://localhost:8001/app/` (modo replay: não depende dos dados nem da internet) em ecrã inteiro.
- Ter a cena "O remédio" pronta: `http://localhost:8001/app/#cena=2`.
- Confirmar que o projetor mostra o tema escuro com contraste; se não, mudar para o tema claro no botão do canto.
