# -*- coding: utf-8 -*-
"""Run the source checkout with the selected Python; never bootstrap pip."""
from pathlib import Path
import sys

# Also work from another cwd or with an older cfquant installed in this Python.
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main(argv=None):
    if sys.version_info < (3, 8):
        print("CFQuant requires Python 3.8 or newer.", file=sys.stderr)
        return 2
    try:
        from cfquant.cli import main as cli_main
        return cli_main(argv)
    except ModuleNotFoundError as error:
        print("Missing dependency: %s. Install dependencies with this Python first:\n"
              '  "%s" -m pip install -r "%s"\n'
              "Then run python main.py again." %
              (error.name, sys.executable, Path(__file__).resolve().with_name("requirements.txt")),
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
