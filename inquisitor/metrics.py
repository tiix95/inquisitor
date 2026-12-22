"""Metric model, Prometheus text rendering and atomic .prom file writing.

Every metric name exposed by Inquisitor is built here, so the "inquisitor_"
prefix is guaranteed by construction: collectors never spell it out.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from math import isinf, isnan
from os import chmod, replace
from pathlib import Path
from re import compile as re_compile
from tempfile import mkstemp
from typing import Iterable, Mapping, Sequence

METRIC_PREFIX = "inquisitor"

_NAME_RE = re_compile(r"^[a-z][a-z0-9_]*$")
_LABEL_RE = re_compile(r"^[a-z][a-z0-9_]*$")


class MetricType(str, Enum):
    """Prometheus metric types used by Inquisitor."""

    GAUGE = "gauge"
    COUNTER = "counter"


@dataclass(frozen=True, slots=True)
class Metric:
    """A single sample.

    `name` is the part after the namespace: a collector named "kernel"
    returning Metric(name="modules_loaded") yields the exposed metric
    `inquisitor_kernel_modules_loaded`.

    `anomaly` marks a sample whose value counts towards the aggregated
    `inquisitor_collector_anomalies` gauge, which is what first-level
    alerting rules should watch.
    """

    name: str
    value: float
    labels: Mapping[str, str] = field(default_factory=dict)
    help_text: str = ""
    metric_type: MetricType = MetricType.GAUGE
    anomaly: bool = False


#: A rendering unit: a namespace (collector name, or "" for agent-wide
#: metrics) and the samples to render under it.
MetricGroup = tuple[str, Sequence[Metric]]


def qualified_name(namespace: str, name: str) -> str:
    """Return the fully prefixed metric name, validating both parts."""
    if not _NAME_RE.match(name):
        raise ValueError(f"invalid metric name: {name!r}")
    if not namespace:
        return f"{METRIC_PREFIX}_{name}"
    if not _NAME_RE.match(namespace):
        raise ValueError(f"invalid metric namespace: {namespace!r}")
    return f"{METRIC_PREFIX}_{namespace}_{name}"


def escape_label_value(value: str) -> str:
    """Escape a label value as required by the Prometheus text format."""
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _format_value(value: float) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    number = float(value)
    if isnan(number):
        return "NaN"
    if isinf(number):
        return "+Inf" if number > 0 else "-Inf"
    return repr(number)


def _format_labels(labels: Mapping[str, str]) -> str:
    if not labels:
        return ""
    for key in labels:
        if not _LABEL_RE.match(key):
            raise ValueError(f"invalid label name: {key!r}")
    pairs = (f'{key}="{escape_label_value(str(labels[key]))}"' for key in labels)
    return "{" + ",".join(pairs) + "}"


def render(groups: Sequence[MetricGroup]) -> str:
    """Render metric groups as a Prometheus text exposition document.

    HELP and TYPE lines are emitted once per metric name, on first sight,
    which keeps a file valid when several namespaces share a name.
    """
    lines: list[str] = []
    seen: set[str] = set()
    for namespace, metrics in groups:
        for metric in metrics:
            full_name = qualified_name(namespace, metric.name)
            if full_name not in seen:
                seen.add(full_name)
                if metric.help_text:
                    help_text = metric.help_text.replace("\\", "\\\\").replace("\n", " ")
                    lines.append(f"# HELP {full_name} {help_text}")
                lines.append(f"# TYPE {full_name} {metric.metric_type.value}")
            labels = _format_labels(metric.labels)
            lines.append(f"{full_name}{labels} {_format_value(metric.value)}")
    return "\n".join(lines) + "\n" if lines else ""


def prom_path(directory: Path, stem: str) -> Path:
    """Return the .prom file path for a collector or meta stem."""
    return directory / f"{METRIC_PREFIX}_{stem}.prom"


def write_prom(directory: Path, stem: str, content: str) -> Path:
    """Write a .prom file atomically.

    node_exporter scrapes the directory while we write, so the content goes
    to a temporary file in the same directory and is then renamed: a reader
    sees either the previous file or the new one, never a partial one.
    """
    directory.mkdir(parents=True, exist_ok=True)
    target = prom_path(directory, stem)
    handle, temporary = mkstemp(dir=directory, prefix=f".{target.name}.", suffix=".tmp")
    temporary_path = Path(temporary)
    try:
        with open(handle, "w", encoding="ascii") as stream:
            stream.write(content)
        chmod(temporary_path, 0o644)
        replace(temporary_path, target)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    return target


def gauge(
    name: str,
    value: float,
    *,
    help_text: str = "",
    labels: Mapping[str, str] | None = None,
    anomaly: bool = False,
) -> Metric:
    """Shorthand for a gauge sample."""
    return Metric(
        name=name,
        value=value,
        labels=dict(labels or {}),
        help_text=help_text,
        metric_type=MetricType.GAUGE,
        anomaly=anomaly,
    )


def counter(
    name: str,
    value: float,
    *,
    help_text: str = "",
    labels: Mapping[str, str] | None = None,
) -> Metric:
    """Shorthand for a counter sample."""
    return Metric(
        name=name,
        value=value,
        labels=dict(labels or {}),
        help_text=help_text,
        metric_type=MetricType.COUNTER,
    )


def anomaly_total(metrics: Iterable[Metric]) -> float:
    """Sum the values of the samples flagged as anomalies."""
    return sum(metric.value for metric in metrics if metric.anomaly)
