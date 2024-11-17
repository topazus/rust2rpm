"""
Simple logging implementation that wraps long messages to 80 characters,
indents multi-line messages, and uses colors for errors (red), warnings
(yellow), and success (green), and prints output to STDERR only.
"""

import shutil
import sys
import textwrap

from termcolor import colored

NOWRAP = False


def _eprint(message: str):
    # T201: this print is used to implement custom logging
    print(message, file=sys.stderr)  # noqa: T201


def _wrap(message: str, prefix: str, width: int | None = None) -> list[str]:
    if NOWRAP:
        return [f"{prefix} {message}"]

    if not width:
        width = shutil.get_terminal_size().columns

    return textwrap.wrap(message, 80, initial_indent=f"{prefix} ", subsequent_indent=" " * (len(prefix) + 1))


def success(message: str):
    _eprint(colored("\n".join(_wrap(message, "•")), "green"))


def info(message: str):
    _eprint("\n".join(_wrap(message, "•")))


def warn(message: str):
    _eprint(colored("\n".join(_wrap(message, "WARNING:")), "yellow"))


def error(message: str):
    _eprint(colored("\n".join(_wrap(message, "ERROR:")), "red", attrs=["dark"]))
