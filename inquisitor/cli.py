"""Command line entry point: inquisitor run | baseline | list | show."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from logging import INFO, WARNING, Formatter, Logger, StreamHandler, getLogger
from pathlib import Path
from sys import stderr, stdout
from typing import Sequence

from . import VERSION
from .collectors import load_collectors
from .config import Config
from .registry import Collector, Tier, all_collectors, by_tier
from .runner import CollectorResult, execute, render_result, select_collectors

_LOG_FORMAT = "%(levelname)s %(name)s: %(message)s"


def _build_logger(verbose: bool) -> Logger:
    logger = getLogger("inquisitor")
    if not logger.handlers:
        handler = StreamHandler(stderr)
        handler.setFormatter(Formatter(_LOG_FORMAT))
        logger.addHandler(handler)
    logger.setLevel(INFO if verbose else WARNING)
    return logger


def build_parser() -> ArgumentParser:
    """Build the argument parser."""
    parser = ArgumentParser(
        prog="inquisitor",
        description="Host intrusion detection agent writing Prometheus metrics.",
    )
    parser.add_argument("--version", action="version", version=f"inquisitor {VERSION}")
    parser.add_argument(
        "--config",
        type=Path,
        action="append",
        metavar="PATH",
        help="configuration file to read instead of the default locations",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="log to stderr")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="collect and write .prom files")
    run_parser.add_argument(
        "--tier",
        choices=[tier.value for tier in Tier] + ["all"],
        default="all",
        help="run the collectors of this tier (default: all)",
    )
    run_parser.add_argument(
        "--collector",
        action="append",
        metavar="NAME",
        help="restrict the run to this collector, repeatable",
    )
    run_parser.add_argument(
        "--textfile-dir",
        type=Path,
        metavar="PATH",
        help="write .prom files here instead of the configured directory",
    )

    baseline_parser = subparsers.add_parser(
        "baseline", help="capture the current state as the trusted baseline"
    )
    baseline_parser.add_argument(
        "--collector",
        action="append",
        metavar="NAME",
        help="restrict the capture to this collector, repeatable",
    )

    show_parser = subparsers.add_parser(
        "show", help="print metrics on standard output without writing files"
    )
    show_parser.add_argument(
        "--collector",
        action="append",
        metavar="NAME",
        help="restrict the output to this collector, repeatable",
    )

    subparsers.add_parser("list", help="list the built-in collectors")
    return parser


def _candidates(tier: str) -> list[type[Collector]]:
    if tier == "all":
        return all_collectors()
    return by_tier(Tier(tier))


def _command_list() -> int:
    for collector in all_collectors():
        stdout.write(
            f"{collector.name:<12} {collector.tier.value:<6} {collector.description}\n"
        )
    return 0


def _report(results: Sequence[CollectorResult]) -> int:
    return 1 if any(not result.success for result in results) else 0


def _unknown_names(names: Sequence[str] | None) -> list[str]:
    if not names:
        return []
    known = {collector.name for collector in all_collectors()}
    return sorted(set(names) - known)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line interface."""
    parser = build_parser()
    args: Namespace = parser.parse_args(argv)
    logger = _build_logger(args.verbose)
    load_collectors()

    if args.command == "list":
        return _command_list()

    config = Config.load(args.config)
    names = getattr(args, "collector", None)
    unknown = _unknown_names(names)
    if unknown:
        logger.error("unknown collector(s): %s", ", ".join(unknown))
        return 2

    tier = getattr(args, "tier", "all")
    collectors = select_collectors(config, names, _candidates(tier))
    if not collectors:
        logger.warning("no collector selected")
        return 0

    if args.command == "show":
        results = execute(collectors, config, write=False, log=logger)
        for result in results:
            stdout.write(render_result(result))
            if not result.success:
                logger.error("collector %s failed: %s", result.name, result.error)
        return _report(results)

    if args.command == "baseline":
        results = execute(
            collectors, config, write=False, commit_baseline=True, log=logger
        )
        captured = sum(1 for item in results if item.success)
        logger.info("baseline captured for %d collector(s)", captured)
        return _report(results)

    results = execute(
        collectors, config, textfile_dir=args.textfile_dir, write=True, log=logger
    )
    for result in results:
        if not result.success:
            logger.error("collector %s failed: %s", result.name, result.error)
    return _report(results)
