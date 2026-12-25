#!/usr/bin/env python3
"""Verifica se esta máquina consegue ler os dados públicos da Bybit. Só leitura, sem chaves, sem dependências.

Corre no sítio onde o collector vai viver:  python3 scripts/check_access.py
"""
import base64
import json
import os
import socket
import ssl
import urllib.error
import urllib.request

API = "https://api.bybit.com/v5/market/"
CHECKS = {
    "hora do servidor": "time",
    "velas de 1 min (2020)": "kline?category=linear&symbol=BTCUSDT&interval=1&start=1590969600000&limit=1",
    "open interest": "open-interest?category=linear&symbol=BTCUSDT&intervalTime=5min&limit=1",
    "funding": "funding/history?category=linear&symbol=BTCUSDT&limit=1",
}


def rest(path: str) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(API + path, timeout=15) as r:
            body = json.load(r)
        ok = body.get("retCode") == 0 and (path == "time" or bool(body["result"]["list"]))
        return ok, body.get("retMsg", "")
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}: {e.read(160).decode(errors='replace').strip()}"
    except (OSError, ValueError, KeyError) as e:
        return False, str(e)


def websocket() -> tuple[bool, str]:
    host = "stream.bybit.com"
    try:
        with (socket.create_connection((host, 443), timeout=15) as raw,
              ssl.create_default_context().wrap_socket(raw, server_hostname=host) as s):
            key = base64.b64encode(os.urandom(16)).decode()
            s.sendall((f"GET /v5/public/linear HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                       f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                       "Sec-WebSocket-Version: 13\r\n\r\n").encode())
            status = s.recv(1024).decode(errors="replace").splitlines()[0]
        return " 101 " in status + " ", status
    except (OSError, IndexError) as e:
        return False, str(e)


def main() -> int:
    results = {name: rest(path) for name, path in CHECKS.items()}
    results["WebSocket público"] = websocket()
    for name, (ok, detail) in results.items():
        print(f"{'OK   ' if ok else 'FALHA'} {name}: {detail}")
    live, history = results["WebSocket público"][0], all(ok for ok, _ in list(results.values())[:-1])
    if live and history:
        print("\nEsta máquina serve para o collector.")
    elif live:
        print("\nO collector funciona aqui, mas sem recuperar trades depois de falhas (REST indisponível).")
    else:
        print("\nEsta máquina NÃO serve para o collector.")
    return 0 if live else 1


if __name__ == "__main__":
    raise SystemExit(main())
