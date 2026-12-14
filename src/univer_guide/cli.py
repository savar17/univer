"""Command-line interface for validating data, monitoring official sources, and building the web bundle."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from univer_guide.pipeline import export_web_bundle, run_monitoring_cycle
from univer_guide.schema import load_knowledge_base, validate_knowledge_base


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="univer-guide",
        description="Fergana Student Support Guide - KB Validator, Monitor, and Static Bundle Builder",
    )
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Path to the knowledge base data directory (default: data)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("validate", help="Validate knowledge base schema and source-reference completeness")

    build_p = sub.add_parser("build-web", help="Export static JSON bundle for GitHub Pages frontend")
    build_p.add_argument(
        "--output",
        default="web/data/published_guide.json",
        help="Output path for published_guide.json",
    )

    mon_p = sub.add_parser("monitor", help="Run automated source check across official university URLs")
    mon_p.add_argument("--timeout", type=float, default=15.0, help="HTTP request timeout in seconds")
    mon_p.add_argument("--min-changed-tokens", type=int, default=3, help="Minimum changed tokens threshold")
    mon_p.add_argument("--no-entity-guard", action="store_true", help="Disable factual entity guard")
    mon_p.add_argument(
        "--sources",
        nargs="*",
        default=None,
        help="Optional subset of source_ids to check",
    )
    mon_p.add_argument(
        "--rebuild-web",
        action="store_true",
        help="Also rebuild web/data/published_guide.json after monitoring",
    )

    args = parser.parse_args(argv)
    data_dir = Path(args.data_dir)

    if args.command == "validate":
        kb = load_knowledge_base(data_dir)
        result = validate_knowledge_base(kb)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["valid"] else 1

    if args.command == "build-web":
        bundle = export_web_bundle(data_dir, args.output)
        print(
            f"Exported {args.output}: {len(bundle['universities'])} universities, "
            f"{len(bundle['situations'])} situations, {len(bundle['sources'])} sources, "
            f"{len(bundle['instructions'])} instructions."
        )
        return 0

    if args.command == "monitor":
        report = run_monitoring_cycle(
            data_dir=data_dir,
            timeout_seconds=args.timeout,
            min_changed_tokens=args.min_changed_tokens,
            use_entity_guard=not args.no_entity_guard,
            source_filter=args.sources,
            run_mode="live_http",
        )
        print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
        if args.rebuild_web:
            export_web_bundle(data_dir, Path("web/data/published_guide.json"))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
