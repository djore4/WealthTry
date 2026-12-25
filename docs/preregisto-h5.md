# Pré-registo de H5: momentum e reversão por regime de volatilidade

Fixado a 2026-12-25, commitado antes de calcular qualquer retorno da regra. Corre **uma vez**: `edgelab h5`.
Aprovado pelo dono como exceção única ao limite de 20 tentativas, já excedido pelas tentativas herdadas.

## Regra

Uma decisão por dia, às 00:00 UTC, com velas já fechadas.

| Regime (volatilidade de 7 dias face ao último ano) | Posição |
|---|---|
| Tercis baixo e médio | Sentido do retorno de 72h |
| Tercil alto, com \|retorno de 24h\| acima do p90 do último ano | Contra o retorno de 24h |
| Tercil alto, restantes casos | Fora |

Código: `src/edgelab/h5.py`. Não há parâmetros ajustados aos dados, por isso não há treino nem purging a fazer.

## Execução e custos

- Execução na abertura do minuto 00:01 (1 min de latência).
- 13 bp ida e volta, mais funding liquidado (posições pagam ou recebem).
- **O custo só é pago quando a posição muda.** Manter a mesma posição de um dia para o outro não obriga a fechar e reabrir.
- **Trade** = sequência de dias com a mesma posição. O resultado se se pagasse 13 bp todos os dias é reportado como sensibilidade.

## Dados

- Binance BTCUSDT perp, como proxy da Bybit. Decisões de 2021-01-01 a 2026-05-30.
- Termina a 31 de maio porque o funding de junho só existe num ficheiro mensal que inclui o holdout.
- O holdout não é tocado.

## Critérios (Gate 3, todos obrigatórios)

1. IC a 95% do retorno líquido por trade acima de zero. Bootstrap por blocos de 28 dias, 5000 amostras.
2. Deflated Sharpe >= 0,95 com **todas** as tentativas herdadas mais esta. Também se reporta com 1 e com 20.
3. Sharpe acima de todos os baselines, com os mesmos dias e custos: não operar, comprar e segurar, momentum simples (72h), reversão simples (24h).
4. Média por trade positiva com custos a 1,5x.
5. Pelo menos 200 trades, e nenhum ano com mais de metade do lucro.
6. Sharpe acima do percentil 95 de 1000 controlos com as posições deslocadas no tempo (labels baralhadas por blocos).

**PBO não é calculável** com uma só configuração: mede a escolha entre várias. A escolha herdada do CryptoScan é
tratada pelo critério 2. A regressão logística não entra porque este teste é sem aprendizagem.

## Diagnósticos (não decidem)

Custos a 2x, atraso de mais 60 min, atraso de mais um dia, sem os 5 melhores trades, por ano, por regime e ablação
(só momentum, só reversão).

## Veredicto

- **SEM EDGE:** falha qualquer um de 1, 3, 4 ou 6.
- **INCONCLUSIVO:** passa 1, 3, 4 e 6, mas falha 2 ou 5.
- **Passa:** todos. Nesse caso, pede-se autorização para abrir o holdout.

Nos dois primeiros casos, a investigação sobre dados históricos termina e escreve-se o post-mortem. Nenhum
diagnóstico pode reabrir a hipótese.

## Conhecimento prévio declarado

- Do CryptoScan: `tsm-3d` com Sharpe líquido 0,57 e `tsm-w` com 0,56, em carteiras de várias moedas que incluem BTC.
- Existe lá uma variante só com BTC (`btc-tsm-w`). O resultado **não foi lido** antes deste pré-registo.
- A história geral do preço do BTC em 2021-2026 é conhecida de quem escreveu a regra.
