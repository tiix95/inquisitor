"""Collector execution: timing, isolation, meta metrics and file writing.

One failing collector must never hide the others, so each one runs inside
its own try/except and reports its own health alongside its samples.
"""

from __future__ import annotations

from dataclasses import dataclass
from logging import Logger, getLogger
from pathlib import Path
from time import monotonic, time
from typing import Sequence

from . import VERSION
from .baseline import BaselineStore
from .config import Config
from .metrics import (
    Metric,
    MetricGroup,
    anomaly_total,
    gauge,
    prom_path,
    render,
    write_prom,
)
from .registry import Collector, Context, all_collectors

META_STEM = "meta"

_HELP_SUCCESS = "1 when the collector completed its last run without error"
_HELP_DURATION = "Duration of the last collector run in seconds"
_HELP_LAST_RUN = "Unix timestamp of the last collector run"
_HELP_ANOMALIES = "Number of anomalous observations reported by the collector"
_HELP_SAMPLES = "Number of samples produced by the collector"
_HELP_BASELINE_PRESENT = "1 when a baseline has been captured for the collector"
_HELP_BASELINE_AGE = "Seconds since the collector baseline was captured"


@dataclass(frozen=True, slots=True)
class CollectorResult:
    """Outcome of a single collector run."""

    name: str
    tier: str
    metrics: tuple[Metric, ...]
    duration_seconds: float
    success: bool
    error: str
    baseline: BaselineStore

    @property
    def anomalies(self) -> float:
        """Aggregated anomaly count for this collector."""
        return anomaly_total(self.metrics)


def _meta_metrics(result: CollectorResult) -> list[Metric]:
    # The tier is carried as a label so an alerting rule can apply a staleness
    # threshold per cadence: a fast collector silent for five minutes is an
    # incident, a daily collector silent for five minutes is a Tuesday.
    labels = {"collector": result.name, "tier": result.tier}
    metrics = [
        gauge(
            "collector_success",
            1 if result.success else 0,
            labels=labels,
            help_text=_HELP_SUCCESS,
        ),
        gauge(
            "collector_duration_seconds",
            round(result.duration_seconds, 4),
            labels=labels,
            help_text=_HELP_DURATION,
        ),
        gauge(
            "collector_last_run_timestamp_seconds",
            int(time()),
            labels=labels,
            help_text=_HELP_LAST_RUN,
        ),
        gauge(
            "collector_anomalies",
            result.anomalies,
            labels=labels,
            help_text=_HELP_ANOMALIES,
        ),
        gauge(
            "collector_samples",
            len(result.metrics),
            labels=labels,
            help_text=_HELP_SAMPLES,
        ),
    ]
    if result.baseline.has_staged or result.baseline.exists:
        age = result.baseline.age_seconds()
        metrics.append(
            gauge(
                "baseline_present",
                1 if age is not None else 0,
                labels=labels,
                help_text=_HELP_BASELINE_PRESENT,
            )
        )
        if age is not None:
            metrics.append(
                gauge(
                    "baseline_age_seconds",
                    int(age),
                    labels=labels,
                    help_text=_HELP_BASELINE_AGE,
                )
            )
    return metrics


def run_collector(
    collector_type: type[Collector], config: Config, log: Logger
) -> CollectorResult:
    """Run one collector, never raising."""
    name = collector_type.name
    store = BaselineStore(directory=config.baseline_dir, collector=name)
    context = Context(
        collector=name,
        config=config,
        baseline=store,
        defaults=collector_type.defaults,
        log=log.getChild(name),
    )
    started = monotonic()
    metrics: tuple[Metric, ...] = ()
    success = True
    error = ""
    try:
        metrics = tuple(collector_type().collect(context))
    # A collector must never break the agent: whatever it raises, the other
    # collectors still run and this one reports its own failure.
    except Exception as failure:  # pylint: disable=broad-exception-caught
        success = False
        error = f"{type(failure).__name__}: {failure}"
        log.exception("collector %s failed", name)
    return CollectorResult(
        name=name,
        tier=collector_type.tier.value,
        metrics=metrics,
        duration_seconds=monotonic() - started,
        success=success,
        error=error,
        baseline=store,
    )


def render_result(result: CollectorResult) -> str:
    """Render a collector result as a Prometheus text document."""
    groups: list[MetricGroup] = [
        (result.name, result.metrics),
        ("", _meta_metrics(result)),
    ]
    return render(groups)


def render_agent_meta(config: Config) -> str:
    """Render the agent-wide metrics, rewritten on every invocation.

    The enabled count is taken from the registry and the configuration, not
    from the collectors selected for this run: the three tiers all rewrite
    this one file, so a per-run count would make them contradict each other
    every minute.
    """
    enabled = sum(
        1 for collector in all_collectors() if config.is_enabled(collector.name)
    )
    metrics = [
        gauge("up", 1, help_text="1 when the Inquisitor agent completed a run"),
        gauge(
            "build_info",
            1,
            labels={"version": VERSION},
            help_text="Inquisitor version, always 1",
        ),
        gauge(
            "collectors_registered",
            len(all_collectors()),
            help_text="Number of collectors built into the agent",
        ),
        gauge(
            "collectors_enabled",
            enabled,
            help_text="Number of collectors enabled on this host",
        ),
    ]
    return render([("", metrics)])


def select_collectors(
    config: Config, names: Sequence[str] | None, candidates: Sequence[type[Collector]]
) -> list[type[Collector]]:
    """Filter candidates by explicit names and by host configuration."""
    selected = list(candidates)
    if names:
        wanted = set(names)
        selected = [item for item in selected if item.name in wanted]
    return [item for item in selected if config.is_enabled(item.name)]


def prune_disabled(config: Config, directory: Path, log: Logger) -> int:
    """Remove the .prom files of collectors disabled on this host.

    Without this, disabling a collector would leave its last values in place
    for ever, and node_exporter would keep serving them as if they were
    fresh. Only files belonging to a registered collector are touched.
    """
    removed = 0
    for collector_type in all_collectors():
        if config.is_enabled(collector_type.name):
            continue
        target = prom_path(directory, collector_type.name)
        try:
            target.unlink()
        except FileNotFoundError:
            continue
        except OSError as error:
            log.warning("cannot remove stale %s: %s", target, error)
            continue
        log.info("removed stale metrics of disabled collector %s", collector_type.name)
        removed += 1
    return removed


def execute(
    collector_types: Sequence[type[Collector]],
    config: Config,
    *,
    textfile_dir: Path | None = None,
    write: bool = True,
    commit_baseline: bool = False,
    log: Logger | None = None,
) -> list[CollectorResult]:
    """Run collectors, then write or commit according to the mode."""
    logger = log or getLogger("inquisitor")
    directory = textfile_dir or config.textfile_dir
    results: list[CollectorResult] = []
    for collector_type in collector_types:
        result = run_collector(collector_type, config, logger)
        results.append(result)
        if commit_baseline:
            if result.success and result.baseline.has_staged:
                path = result.baseline.commit()
                logger.info("baseline captured for %s in %s", result.name, path)
            elif not result.success:
                logger.error("baseline not captured for %s: %s", result.name, result.error)
        if write:
            write_prom(directory, result.name, render_result(result))
    if write:
        prune_disabled(config, directory, logger)
        write_prom(directory, META_STEM, render_agent_meta(config))
    return results
