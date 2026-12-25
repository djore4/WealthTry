# Post-mortem: investigação sobre dados históricos

**Veredicto: SEM EDGE.** A regra pré-registada falhou os seis critérios. Corrida única a 2026-12-25, pré-registo no
commit `756043b`. Registo completo em [`experiments.jsonl`](experiments.jsonl).

## Resultado de H5

BTCUSDT perp, 2021-01-01 a 2026-05-31, 558 trades.

| Critério | Exigido | Obtido | |
|---|---|---|---|
| IC a 95% por trade | acima de 0 | −45,5 a +26,3 bp (média −9,5) | Falha |
| Deflated Sharpe, 9 943 tentativas | >= 0,95 | 0,00 (0,31 com uma só tentativa) | Falha |
| Sharpe face aos baselines | acima de todos | −0,21, contra +0,40 de comprar e segurar | Falha |
| Custos a 1,5x | positivo | −16,0 bp por trade | Falha |
| Trades e anos | >= 200, sem ano dominante | 558, mas sem lucro total | Falha |
| Labels baralhadas | percentil >= 95 | percentil 54 | Falha |

O percentil 54 é o número mais informativo: a regra não se distingue de escolher os mesmos blocos de posições noutras
datas. Antes de custos e funding rendeu 4,2 bp por trade; os custos são 13.

**Nenhum diagnóstico aponta para outra leitura.** Momentum (−9,5 bp) e reversão (−9,8 bp) perdem em separado. Só 2023
e 2025 foram positivos.

## O que este resultado não prova

- O intervalo inclui valores até +26 bp por trade. Não prova que o edge é zero; prova que não há evidência dele.
- Testa uma regra, não todo o momentum em BTC.
- Usa a Binance como proxy da Bybit, e 2 dos 13 bp de custos são estimativa.

## Verificações

- Um recálculo independente, sem partilhar código, deu o mesmo total (−5 276,2 bp), o mesmo bruto e os mesmos 558 trades.
- Em dados sintéticos, o pipeline encontra um edge plantado e rejeita passeios aleatórios.
- **Erro encontrado e corrigido:** na primeira corrida, o baseline comprar e segurar pagava custos todos os dias
  (−13 281 bp em vez de +12 394). H5 não mudou. As duas entradas estão no registo.
- Depois do teste, li a variante só com BTC do CryptoScan (`btc-tsm-w`): Sharpe 0,12, IC de −0,77 a +0,97. É compatível.

## Porque falhou

1. **Custos:** o movimento previsível, se existir, é menor do que 13 bp por trade.
2. **Sem informação nova:** preço, funding, OI e basis já tinham sido explorados em pelo menos 9 942 configurações.
3. **Um só ativo:** uma decisão por dia em BTC dá poucas apostas independentes.

## Consequências

- A investigação com preço, volume, funding, OI e basis históricos **termina aqui**. Não se afinam janelas nem limiares.
- O holdout continua por abrir. Nada o justificou.
- Não há modelo, sinais, paper trading nem dashboard completo.
- Só informação nova pode reabrir a questão: livro de ordens e liquidações, com novo pré-registo.

## Aviso para essa próxima fase

O livro prevê sobretudo segundos a minutos. A Fase 0 mostrou que abaixo de 4h os custos taker exigem mais de 60% de
acerto. A recolha só faz sentido para uma pergunta: **o livro e as liquidações agregados preveem as 24h seguintes?** A
probabilidade à partida é baixa.
