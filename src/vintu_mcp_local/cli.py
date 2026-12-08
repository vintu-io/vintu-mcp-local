"""Orden `vintu-mcp-local`."""

from __future__ import annotations

import argparse

from . import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vintu-mcp-local")
    parser.add_argument("--version", action="version", version=f"vintu-mcp-local {__version__}")
    parser.parse_args(argv)
    return 0
