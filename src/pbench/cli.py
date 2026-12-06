"""Command-line interface for prompt-benchmark-cli."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import List, Optional

from pbench import __version__
from pbench.auditor import (
    audit_prompt,
    diff_prompts,
    format_audit_report,
    format_diff_report,
)


def _read_prompt_file(file_path: str) -> tuple[str, str]:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo de prompt: {file_path}")
    if not path.is_file():
        raise IsADirectoryError(f"La ruta no es un archivo válido: {file_path}")
    content = path.read_text(encoding="utf-8")
    if not content.strip():
        raise ValueError(f"El archivo de prompt está vacío: {file_path}")
    return path.name, content


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pbench",
        description="Audita, puntúa (0-100) y compara versiones de prompts offline.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser(
        "audit",
        help="Audita un prompt (.md o .txt) en 6 dimensiones y detecta palabras vagas.",
    )
    audit_parser.add_argument("file", help="Ruta al prompt (.md o .txt).")
    audit_parser.add_argument(
        "--json",
        action="store_true",
        help="Imprime el resultado en formato JSON.",
    )
    audit_parser.add_argument(
        "--fail-below",
        type=int,
        default=None,
        metavar="SCORE",
        help="Devuelve código de salida 2 si quality_score es menor que SCORE.",
    )

    diff_parser = subparsers.add_parser(
        "diff",
        help="Compara 2 versiones de un prompt (delta de score, tokens y dimensiones).",
    )
    diff_parser.add_argument("v1", help="Ruta a la versión 1 del prompt.")
    diff_parser.add_argument("v2", help="Ruta a la versión 2 del prompt.")
    diff_parser.add_argument(
        "--json",
        action="store_true",
        help="Imprime la comparación en formato JSON.",
    )

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "audit":
        try:
            name, text = _read_prompt_file(args.file)
        except (OSError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        result = audit_prompt(text, source_name=name)
        if args.json:
            print(result.to_json())
        else:
            print(format_audit_report(result), end="")

        if args.fail_below is not None and result.quality_score < args.fail_below:
            return 2
        return 0

    if args.command == "diff":
        try:
            v1_name, v1_text = _read_prompt_file(args.v1)
            v2_name, v2_text = _read_prompt_file(args.v2)
        except (OSError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        diff = diff_prompts(v1_text, v2_text, v1_name=v1_name, v2_name=v2_name)
        if args.json:
            print(diff.to_json())
        else:
            print(format_diff_report(diff), end="")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
