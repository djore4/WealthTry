# BTC Edge Lab

Determina se existe edge em BTCUSDT perp depois de custos. **"Não há edge" é um resultado válido.**
O trabalho é tentar destruir cada resultado positivo, não produzir um backtest bonito.

## Regras invioláveis

1. **Point-in-time.** Cada registo tem `event_time` e `available_at`. Uma feature só usa `available_at <= decision_time`. Velas incompletas nunca entram.
2. **Um só código de features** em treino, backtest e live, com teste automático de paridade.
3. **Sem splits aleatórios.** Walk-forward com purging e embargo >= horizonte da label.
4. **Transformações ajustadas só no treino:** scaling, percentis, seleção de features, calibração.
5. **Holdout protegido** (2026-06-25 a 2026-12-24). Todo o acesso passa por `edgelab.holdout`. Abre uma vez, com modelo congelado e autorização explícita do dono. Se falhar, fica queimado.
6. **Todas as experiências contam**, incluindo as falhadas e as herdadas (`config/inherited_trials.toml`). Regista hash dos dados, commit, parâmetros e resultado.
7. **Custos sempre incluídos:** fees taker, spread, slippage, funding, latência. Sem fills maker sem simular fila e seleção adversa.
8. **Reprodutível:** seeds fixas, dados versionados, um comando por experiência.

## Estado

Investigação histórica **terminada: SEM EDGE** (`reports/POSTMORTEM_H5.md`). Não testar variantes de H1 a H5 sobre
estes dados. Só a recolha live continua; usar esses dados exige novo pré-registo aprovado pelo dono.

## Nunca

- Afrouxar um critério, mudar um threshold ou trocar a métrica principal para um modelo passar.
- Mudar a direção de uma hipótese depois de ver resultados.
- Escrever código que envie ordens ou pedir chaves de API com permissão de trading.
- Alterar o repositório antigo (`Trade`) ou migrar código dele sem aprovação.
- Escrever `HOLDOUT_AUTHORIZATION.json`: só o dono do projeto o cria.

## Forma de trabalhar

Por fases. No fim de cada uma: testes, evidência do gate, e parar até haver aprovação.
Discordar do dono quando um pedido comprometa a validade estatística.

## Comandos

    pip install -e ".[dev]"
    pytest -q && ruff check .
    edgelab phase0                    # recalcula reports/phase0.json
    edgelab collect                   # recolha 24/7 (ver docs/COLLECTOR.md)
    edgelab gate1                     # completude dos últimos 7 dias
    python3 scripts/check_access.py   # esta máquina consegue ler a Bybit?
