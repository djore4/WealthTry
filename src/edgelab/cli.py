import argparse
import json

from . import phase0, run_h5

COMMANDS = {"phase0": phase0.run, "h5": run_h5.run}


def main() -> None:
    parser = argparse.ArgumentParser(prog="edgelab")
    parser.add_argument("command", choices=COMMANDS, help="phase0: viabilidade e poder; h5: teste único")
    args = parser.parse_args()
    print(json.dumps(COMMANDS[args.command](), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
