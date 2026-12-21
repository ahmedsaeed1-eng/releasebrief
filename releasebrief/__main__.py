"""Command-line entry point."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import build_preview, next_version, parse_records, read_records, render_console, render_markdown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="releasebrief", description="Draft a changelog from supplied Conventional Commit subjects, without modifying a repository.")
    parser.add_argument("input", nargs="?", default="-", help="UTF-8 source file or '-' for stdin (default)")
    parser.add_argument("--input-format", choices=("text", "json"), default="text")
    parser.add_argument("--format", choices=("markdown", "json", "console"), default="markdown", help="output format (default: markdown)")
    parser.add_argument("--current-version", metavar="X.Y.Z", help="stable version to suggest a next version from")
    parser.add_argument("--expect-version", metavar="X.Y.Z", help="fail with exit 2 unless this matches the suggested version (requires --current-version)")
    parser.add_argument("--date", metavar="YYYY-MM-DD", help="optional release date, Markdown only")
    parser.add_argument("--include", metavar="TYPE,TYPE", help="include only these types, except breaking changes")
    parser.add_argument("--exclude", metavar="TYPE,TYPE", default="", help="hide listed types, except breaking changes; does not change bump")
    parser.add_argument("--strict", action="store_true", help="fail with exit 2 if any record is not conventional")
    parser.add_argument("--version", action="version", version=__version__)
    # Consistent UTF-8 on redirected Windows streams and Unix terminals.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8-sig" if stream is sys.stdin else "utf-8")
    args = parser.parse_args(argv)
    try:
        content = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        parsed = parse_records(read_records(content, args.input_format))
        if args.strict and parsed.ignored:
            raise ValueError(f"{parsed.ignored} non-conventional record(s)")
        def types(raw):
            return [part.strip().lower() for part in raw.split(",") if part.strip()]
        result = build_preview(parsed, args.current_version, types(args.include) if args.include is not None else None, types(args.exclude))
        if args.expect_version is not None:
            if args.current_version is None:
                raise ValueError("--expect-version requires --current-version")
            expected = next_version(args.expect_version, "none")
            if expected != result["suggested_version"]:
                raise ValueError(f"expected version {expected}, suggested {result['suggested_version']}")
        if args.date and args.format != "markdown":
            raise ValueError("--date is only supported with Markdown output")
        output = json.dumps(result, ensure_ascii=False, indent=2) + "\n" if args.format == "json" else render_console(result) if args.format == "console" else render_markdown(result, release_date=args.date)
        print(output, end="")
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"releasebrief: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
