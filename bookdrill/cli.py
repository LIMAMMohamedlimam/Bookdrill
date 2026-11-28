"""Command line: `uv run bookdrill <command>`."""

from __future__ import annotations

import argparse
import sys

from bookdrill.config import ConfigError, load_config
from bookdrill.db.session import db_url, migrate


def _cmd_migrate(_args: argparse.Namespace) -> int:
    _config, data_dir = load_config()
    data_dir.mkdir(parents=True, exist_ok=True)
    migrate(db_url(data_dir))
    print(f"Database at {data_dir / 'bookdrill.sqlite'} is up to date.")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "bookdrill.api.app:app_from_env",
        factory=True,
        host=args.host,
        port=args.port,
        reload=args.reload,
    )
    return 0


def _cmd_ingest(args: argparse.Namespace) -> int:
    from pathlib import Path

    from bookdrill.core.chunking import estimate_tokens
    from bookdrill.core.parse import ParseError, parse_book

    config, _ = load_config()
    try:
        book = parse_book(Path(args.file))
    except ParseError as exc:
        print(f"Can't parse {args.file}: {exc}", file=sys.stderr)
        return 1
    print(f"{book.title} — {book.author or 'unknown author'} ({book.format})")
    total = 0
    for s in book.sections:
        tokens = estimate_tokens(book.section_text(s), config.llm.chars_per_token)
        total += tokens if s.enabled else 0
        mark = " " if s.enabled else "-"
        print(f"{mark} {'  ' * s.level}{s.title}  [{tokens:,} tok, {s.ref or ''}]")
    print(f"{len(book.sections)} sections, {total:,} tokens enabled. '-' = disabled by default.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bookdrill")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("migrate", help="Create or upgrade the database")
    p.set_defaults(func=_cmd_migrate)

    p = sub.add_parser("ingest", help="Parse a book and print the detected TOC (no LLM calls)")
    p.add_argument("file")
    p.set_defaults(func=_cmd_ingest)

    p = sub.add_parser("serve", help="Run the API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reload", action="store_true")
    p.set_defaults(func=_cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        code: int = args.func(args)
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    return code


if __name__ == "__main__":
    sys.exit(main())
