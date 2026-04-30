"""CLI entry point for brew-panda."""

from __future__ import annotations

import argparse
import sys

from .pipeline import run


def main() -> None:
    """Parse CLI arguments and run the maintenance pipeline."""
    parser = argparse.ArgumentParser(
        prog="brew-panda",
        description="Automates Homebrew maintenance with a polished interactive CLI",
    )
    parser.add_argument(
        "-y", "--yes",
        action="store_true",
        help="Skip all confirmation prompts",
    )

    args = parser.parse_args()

    if not args.yes:
        from rich.prompt import Confirm
        if not Confirm.ask("[bold]Run brew maintenance?[/]", default=True):
            sys.exit(0)

    try:
        run()
    except FileNotFoundError:
        print("Error: 'brew' command not found. Is Homebrew installed?")
        sys.exit(1)


if __name__ == "__main__":
    main()
