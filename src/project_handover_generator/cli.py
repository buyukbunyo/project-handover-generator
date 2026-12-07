"""Command-line interface; reads explicit input, writes only to a new directory."""
import argparse
import json
import sys
from pathlib import Path
from . import __version__
from .core import load_manifest, render, ValidationError

TEMPLATE = {"schema_version": 1, "project": {"name": "Example project", "version": "0.1.0"}, "summary": "Describe the delivered software.", "architecture": [], "deployment": [], "operations": [], "checks": [], "limitations": [], "next_steps": []}
EXT = {"markdown": "md", "html": "html", "json": "json"}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="phg", description="Generate software handover reports from local JSON.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("template", help="Print a starter manifest to stdout")
    validate = sub.add_parser("validate", help="Validate a manifest without writing files")
    validate.add_argument("manifest", type=Path)
    generate = sub.add_parser("generate", help="Render reports into a new directory")
    generate.add_argument("manifest", type=Path)
    generate.add_argument("--output-dir", required=True, type=Path)
    generate.add_argument("--format", choices=["all", *EXT], default="all")
    args = parser.parse_args(argv)
    try:
        if args.command == "template":
            print(json.dumps(TEMPLATE, indent=2))
            return 0
        report = load_manifest(args.manifest)
        if args.command == "validate":
            print("Manifest valid (declared check status: " + report["check_summary"]["status"] + ")")
            return 0
        formats = list(EXT) if args.format == "all" else [args.format]
        payloads = [(f"handover.{EXT[f]}", render(report, f)) for f in formats]
        args.output_dir.mkdir(exist_ok=False)
        for name, content in payloads:
            with (args.output_dir / name).open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
        print("Generated " + ", ".join(name for name, _ in payloads))
        return 0
    except (OSError, ValidationError, RecursionError) as exc:
        # Do not echo filesystem paths or arbitrary input content.
        print(f"Error: {exc if isinstance(exc, ValidationError) else 'input/output operation failed; check paths and permissions'}", file=sys.stderr)
        return 2
