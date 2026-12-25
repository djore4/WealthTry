# Collector: pôr a correr num computador sempre ligado

Precisa de Docker (Docker Desktop em Windows ou Mac), Git, e cerca de 50 GB livres para um ano. Não usa chaves da Bybit.

## 1. Descarregar e testar o acesso

    git clone -b claude/dreamy-cannon-dpnkgd https://github.com/djore4/WealthTry.git btc-edge-lab
    cd btc-edge-lab
    docker compose build
    docker compose run --rm collector python scripts/check_access.py

- **Tudo OK:** segue para o passo 2.
- **Só o WebSocket OK:** o collector funciona, mas sem recuperar trades depois de falhas.
- **WebSocket com FALHA:** para. Não contornes o bloqueio com um servidor noutro país.

## 2. Arrancar

    docker compose up -d
    docker compose logs -f

Arranca sozinho depois de reiniciar, desde que o Docker arranque com o computador. **Desliga a suspensão automática** e
deixa a sincronização de relógio ligada.

## 3. Confirmar

    docker compose ps                              # ao fim de 3 minutos: healthy
    docker compose exec collector edgelab gate1    # completude por dia

O Gate 1 passa com 7 dias seguidos de pelo menos 99,5%. O primeiro dia, por ser incompleto, falha: é normal.

## Alertas (opcional)

Copia `.env.example` para `.env`, preenche o bot do Telegram e repete `docker compose up -d`. Nunca partilhes o `.env`.

## O que grava, em `data/live/`

| Pasta | Conteúdo |
|---|---|
| `trades` | Todos os trades, com o lado agressor |
| `book` | 50 níveis de cada lado, uma vez por segundo |
| `liquidations` | Todas as liquidações |
| `ticker` | Mark, index, OI e funding, uma vez por segundo |
| `gaps` | Períodos sem ligação |
| `quality` | Relatório diário |

Faz cópias de `data/live/` para outro disco: estes dados não se conseguem recuperar.

**Limites conhecidos:** o livro e as liquidações perdidos durante uma falha não têm backfill. Dos trades, recuperam-se
os últimos 1000. A comparação entre exchanges ainda não está no relatório diário.
