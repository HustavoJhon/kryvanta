"""Command line interface: ``uv run kryvanta <command>``."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

from kryvanta.config import get_settings
from kryvanta.log import configure_logging


def _parse_overrides(pairs: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for pair in pairs:
        key, _, raw = pair.partition("=")
        try:
            out[key] = json.loads(raw)
        except json.JSONDecodeError:
            out[key] = raw
    return out


def cmd_serve(_: argparse.Namespace) -> int:
    import uvicorn

    settings = get_settings()
    dev = settings.env == "development"
    uvicorn.run(
        "kryvanta.api.app:create_app",
        factory=True,
        host=settings.api_host,
        port=settings.api_port,
        reload=dev,
        reload_dirs=["src", "models"] if dev else None,
    )
    return 0


def cmd_validate(_: argparse.Namespace) -> int:
    from kryvanta.ingest.validate import summarize, validate_corpus
    from kryvanta.services.workspace import Workspace

    ws = Workspace.from_settings()
    checks = validate_corpus(ws.corpus)
    for c in checks:
        print(f"{c.status.upper():5} {c.id:28} observed={c.observed} expected={c.expected}")
    s = summarize(checks)
    print(
        f"\n{s['pass']} pass, {s['warn']} warn, {s['fail']} fail  (sha256 {ws.corpus.sha256[:16]})"
    )
    return 1 if s["fail"] else 0


def cmd_experiments(args: argparse.Namespace) -> int:
    from kryvanta.experiments.registry import all_specs
    from kryvanta.experiments.runner import run_experiment
    from kryvanta.services.workspace import Workspace

    specs = all_specs()
    if args.action == "list":
        for s in specs:
            print(f"{s.id:30} {s.title}")
        return 0
    ws = Workspace.from_settings()
    ids = [s.id for s in specs] if args.ids == ["all"] else args.ids
    overrides = _parse_overrides(args.set or [])
    for exp_id in ids:
        t0 = time.perf_counter()
        out = run_experiment(ws, exp_id, overrides)
        dt = time.perf_counter() - t0
        print(f"[{exp_id}] {dt:.1f}s run={out['manifest']['run_id']}")
        print(f"  {out['result'].get('conclusion', '')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kryvanta")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("serve", help="Run the API server").set_defaults(fn=cmd_serve)
    sub.add_parser("validate", help="Validate the dataset").set_defaults(fn=cmd_validate)
    exp = sub.add_parser("experiments", help="List or run experiments")
    exp.add_argument("action", choices=["list", "run"])
    exp.add_argument("ids", nargs="*", default=["all"])
    exp.add_argument("--set", action="append", metavar="KEY=VALUE", help="Override a parameter")
    exp.set_defaults(fn=cmd_experiments)
    args = parser.parse_args(argv)
    configure_logging(get_settings())
    result: int = args.fn(args)
    return result


if __name__ == "__main__":
    sys.exit(main())
