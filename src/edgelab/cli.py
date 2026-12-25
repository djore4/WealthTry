import argparse
import json

from . import phase0, run_h5

COMMANDS = {"phase0": lambda _: phase0.run(), "h5": lambda a: run_h5.run(a.correct)}


def main() -> None:
    parser = argparse.ArgumentParser(prog="edgelab")
    parser.add_argument("command", choices=COMMANDS, help="phase0: viabilidade e poder; h5: teste único")
    parser.add_argument("--correct", metavar="MOTIVO", help="h5: corrige um erro acessório sem mudar o resultado")
    args = parser.parse_args()
    print(json.dumps(COMMANDS[args.command](args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
