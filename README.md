# BTC Edge Lab

Investigação estatística: existe um edge em BTCUSDT perpétuo depois de custos? Só previsões, paper trading e
alertas. Não envia ordens.

**Estado:** Fase 0 concluída, à espera de decisão no Gate 0. Veredicto atual: **INCONCLUSIVO** (nenhuma experiência corrida).

| Ficheiro | Conteúdo |
|---|---|
| [`reports/GATE0.md`](reports/GATE0.md) | Evidência e decisão pendente |
| [`HYPOTHESES.md`](HYPOTHESES.md) | Hipóteses e evidência anterior |
| [`DECISIONS.md`](DECISIONS.md) | Decisões e motivos |
| [`CLAUDE.md`](CLAUDE.md) | Regras invioláveis |

## Correr

Python 3.12 ou superior.

    python3 -m venv .venv && . .venv/bin/activate
    pip install -e ".[dev]"
    pytest -q
    edgelab phase0

`edgelab phase0` descarrega o histórico de velas para `data/` e confere os checksums da Binance.
O holdout nunca é descarregado.

O projeto anterior deste repositório (painel WealthTry) continua no ramo `claude/optimistic-brahmagupta-szrl26`.
