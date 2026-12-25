# BTC Edge Lab

Investigação estatística: existe um edge em BTCUSDT perpétuo depois de custos? Só previsões, paper trading e
alertas. Não envia ordens.

**Veredicto: SEM EDGE** nos dados históricos. A investigação com preço, funding, OI e basis terminou. Segue-se só a
recolha de livro de ordens e liquidações.

| Ficheiro | Conteúdo |
|---|---|
| [`reports/POSTMORTEM_H5.md`](reports/POSTMORTEM_H5.md) | Resultado do teste único |
| [`docs/COLLECTOR.md`](docs/COLLECTOR.md) | Como pôr a recolha a correr |
| [`reports/GATE0.md`](reports/GATE0.md) | Viabilidade e poder estatístico |
| [`HYPOTHESES.md`](HYPOTHESES.md) | Hipóteses e evidência anterior |
| [`DECISIONS.md`](DECISIONS.md) | Decisões e motivos |
| [`CLAUDE.md`](CLAUDE.md) | Regras invioláveis |

## Correr

Python 3.12 ou superior.

    python3 -m venv .venv && . .venv/bin/activate
    pip install -e ".[dev]"
    pytest -q
    edgelab phase0    # viabilidade e poder
    edgelab h5        # recusa repetir: o teste já foi feito

`edgelab phase0` descarrega o histórico de velas para `data/` e confere os checksums da Binance.
O holdout nunca é descarregado.

O projeto anterior deste repositório (painel WealthTry) continua no ramo `claude/optimistic-brahmagupta-szrl26`.
