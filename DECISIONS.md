# Decisões

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-25 | Horizonte principal 24h; 4h só para cascade fade; 15 min e 1h sem modelo | Breakeven de 88%, 69%, 60% e 54% (aprovado pelo dono) |
| 2026-12-25 | `max_breakeven = 0,56` | Fixado **depois** de ver a tabela. Formaliza a decisão anterior; não é um critério independente |
| 2026-12-25 | Máximo de 20 tentativas, incluindo as do CryptoScan | Mais tentativas baixam a probabilidade de um edge real passar (aprovado). **Ver GATE0: já está excedido** |
| 2026-12-25 | Se nada passar o Gate 3, o projeto para | Aprovado pelo dono |
| 2026-12-25 | Holdout de 2026-06-25 a 2026-12-24 | Os 6 meses mais recentes no arranque |
| 2026-12-25 | O mês onde começa o holdout é lido por ficheiros diários | Nenhum dado do holdout chega ao disco |
| 2026-12-25 | Binance como proxy na Fase 0 | A API da Bybit está bloqueada no ambiente de desenvolvimento |
| 2026-12-25 | Gate 4 mede execução e degradação, não prova edge | 90 dias só detetam Sharpe acima de 5,6 |
| 2026-12-25 | Liquidações e livro fora do primeiro modelo | Não há histórico suficiente para os validar |
| 2026-12-25 | Dashboard completo só depois do Gate 3 | Não construir operação para um modelo que não existe (aprovado) |
| 2026-12-25 | Um só teste de H5, como exceção registada ao limite de 20 | Aprovado pelo dono |
| 2026-12-25 | Em H5, o custo só é pago quando a posição muda | Fixado antes do teste. Manter a posição não obriga a reabrir |
| 2026-12-25 | H5: **SEM EDGE**. A investigação histórica termina | Falhou os seis critérios. Ver `reports/POSTMORTEM_H5.md` |
| 2026-12-25 | Correções a um resultado registam-se ao lado do original | O registo é só de acrescento, e o resultado principal não pode mudar |
| 2026-12-25 | Collector grava o livro a 1 s e 50 níveis, não todos os deltas | Os horizontes viáveis não precisam de mais |
| 2026-12-25 | A qualidade da recolha lê dados posteriores ao holdout | Só mede completude; não calcula retornos nem sinais |

## Migração do CryptoScan (aprovada e feita a 2026-12-25)

Código reescrito em Python e comparado com a saída do original (`tests/fixtures/cryptoscan_golden.json`).

| Peça | Proposta | Motivo |
|---|---|---|
| Bootstrap por blocos semanais (`lab/stats.ts`) | Migrar | Trata a dependência entre trades |
| Benjamini-Hochberg do scan | Migrar | Igual ao que o Gate 3 exige |
| Controlo aleatório com 100 sementes | Migrar | O projeto já descobriu que uma só semente engana |
| Teste de sanidade com sinal artificial | Migrar | Prova que o pipeline encontra edge quando ele existe |
| Regras de `available_at` (OI 5 min depois) | Migrar | Compatível com a regra 1 |
| Ingestão | Não migrar | `edgelab.binance` já cobre, com checksums |
| Paper trader | Não migrar | Rebalanceia carteiras; aqui há uma posição de cada vez |
| Indicadores do motor f2c | Não migrar | Rejeitados |
