"""
Root launcher script for running the Longman-to-Anki CLI without package installation.

Ensures ``src/`` is available on ``sys.path`` when executed directly via
``python main.py`` or ``exec_get_meanings.cmd``, then delegates to ``longman_to_anki.cli.main``.

"""

from __future__ import annotations

import sys
from importlib import import_module
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    """
    Bootstrap ``src/`` onto ``sys.path`` if needed and invoke the package CLI entry point.

    Args:
        argv: Optional command-line arguments forwarded to ``longman_to_anki.cli.main``.

    Returns:
        int: Exit status code returned by the CLI pipeline.

    """

    src_directory = Path(__file__).resolve().parent / "src"
    if str(src_directory) not in sys.path:
        sys.path.insert(0, str(src_directory))

    cli_module = import_module("longman_to_anki.cli")
    return int(cli_module.main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
