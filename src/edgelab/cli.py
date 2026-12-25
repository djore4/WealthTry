import argparse
import json

from . import phase0


def main() -> None:
    parser = argparse.ArgumentParser(prog="edgelab")
    parser.add_argument("command", choices=["phase0"], help="phase0: recalcula reports/phase0.json")
    parser.parse_args()
    print(json.dumps(phase0.run(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
