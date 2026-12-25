# Gate 0

**Decidido a 2026-12-25:** opção A, com a recolha da opção C em paralelo. Resultado em [`POSTMORTEM_H5.md`](POSTMORTEM_H5.md).

Números em [`phase0.json`](phase0.json), gerados por `edgelab phase0`. Último dia usado: 2026-06-24.

## 1. Só 24h é economicamente viável

| Horizonte | Movimento médio (2024-26) | Breakeven | Com custos 1,5x | Resultado |
|---|---|---|---|---|
| 15 min | 17,0 bp | 88,3% | mais de 100% | Só fonte de features |
| 1h | 33,5 bp | 69,4% | 79,1% | Só fonte de features |
| 4h | 68,1 bp | 59,5% | 64,3% | Só fonte de features, se H3 não for testada |
| 24h | 179,0 bp | 53,6% | 55,5% | Viável |

Custo: 13 bp ida e volta, dos quais 2 bp são estimativa. Dados: Binance como proxy da Bybit.

## 2. O orçamento de 20 tentativas já está excedido

O CryptoScan registou **pelo menos 9 942 configurações** sobre dados que incluem BTC. É um mínimo: os estudos de
níveis, confirmação, reação, zonas e sazonalidade não estão somados. Muitas são parecidas entre si, por isso o número
efetivo de tentativas independentes é menor, mas está muito acima de 20.

| Tentativas | Sharpe exigido | Passa com Sharpe real 0,57 | 1,0 | 1,5 | 2,0 |
|---|---|---|---|---|---|
| 1 | 0,95 | 22% | 54% | 87% | 98% |
| 5 | 1,38 | 5% | 22% | 60% | 90% |
| 20 | 1,72 | 1% | 7% | 33% | 72% |
| 9 942 | 2,67 | 0% | 0% | 1% | 8% |

0,57 é o Sharpe da melhor pista herdada para H5. São limites superiores: os outros critérios só baixam estes números.

## 3. O holdout não é virgem

- O motor f2c do CryptoScan, que incluía funding squeeze e cascade fade, foi avaliado até novembro de 2026.
- A carteira `xsm-w` abriu o período de junho a novembro de 2026.
- H1 e H3 não podem usar este holdout como prova. Para H5 continua utilizável, com reserva.

## 4. Quatro das cinco hipóteses já têm evidência contra

Ver [`HYPOTHESES.md`](../HYPOTHESES.md). Só H5 tem apoio, e fraco.

## Opções

| | Opção | O que acontece |
|---|---|---|
| A | **Um só teste confirmatório de H5** (recomendada) | Regra única, sem ML nem afinação. O registo mostra sempre as tentativas herdadas. Se falhar, post-mortem e fim |
| B | Parar já | Post-mortem com o que se sabe |
| C | Recolher informação nova | Livro e liquidações durante 12 meses ou mais, antes de novo pré-registo |

Com A, o resultado mais provável é **SEM EDGE**. Mesmo positivo, seria uma pista para paper trading e não uma prova.
