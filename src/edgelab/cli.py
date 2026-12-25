import argparse
import json

from . import phase0, quality, run_h5


def collect() -> None:
    from . import collector  # dependência opcional
    collector.main()


COMMANDS = {"phase0": lambda _: phase0.run(), "h5": lambda a: run_h5.run(a.correct),
            "collect": lambda _: collect(), "gate1": lambda _: quality.gate1()}


def main() -> None:
    parser = argparse.ArgumentParser(prog="edgelab")
    parser.add_argument("command", choices=COMMANDS, help="phase0: viabilidade e poder; h5: teste único; collect: recolha 24/7; gate1: estado da recolha")
    parser.add_argument("--correct", metavar="MOTIVO", help="h5: corrige um erro acessório sem mudar o resultado")
    args = parser.parse_args()
    result = COMMANDS[args.command](args)
    if result is not None:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
