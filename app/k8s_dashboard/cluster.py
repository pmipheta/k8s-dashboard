from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class PodSummary:
    namespace: str
    name: str
    status: str
    ready: str
    restarts: int
    age: str
    node: str
    image: str


@dataclass(frozen=True)
class DeploymentSummary:
    namespace: str
    name: str
    desired: int
    ready: int
    available: int
    image: str
    age: str


@dataclass(frozen=True)
class EventSummary:
    namespace: str
    kind: str
    name: str
    reason: str
    message: str
    type: str
    count: int
    age: str


def format_age(timestamp: datetime | None, now: datetime | None = None) -> str:
    """Return a short age like 45s, 12m, 3h or 2d."""
    if timestamp is None:
        return "?"
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    seconds = int((now - timestamp).total_seconds())
    if seconds <= 0:
        return "0s"
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def pod_status(pod: Any) -> str:
    """Show a container waiting reason (e.g. CrashLoopBackOff) when present."""
    status = pod.status
    for container_status in getattr(status, "container_statuses", None) or []:
        state = getattr(container_status, "state", None)
        waiting = getattr(state, "waiting", None) if state is not None else None
        reason = getattr(waiting, "reason", None) if waiting is not None else None
        if reason:
            return reason
    return getattr(status, "phase", None) or "Unknown"


def to_pod_summary(pod: Any) -> PodSummary:
    metadata = pod.metadata
    spec = pod.spec
    status = pod.status

    container_statuses = getattr(status, "container_statuses", None) or []
    containers = getattr(spec, "containers", None) or []

    ready_count = sum(1 for cs in container_statuses if getattr(cs, "ready", False))
    restarts = sum(getattr(cs, "restart_count", 0) or 0 for cs in container_statuses)
    image = getattr(containers[0], "image", "-") if containers else "-"

    return PodSummary(
        namespace=metadata.namespace,
        name=metadata.name,
        status=pod_status(pod),
        ready=f"{ready_count}/{len(containers)}",
        restarts=restarts,
        age=format_age(metadata.creation_timestamp),
        node=getattr(spec, "node_name", None) or "-",
        image=image or "-",
    )


def to_deployment_summary(deployment: Any) -> DeploymentSummary:
    metadata = deployment.metadata
    spec = deployment.spec
    status = deployment.status

    template = getattr(spec, "template", None)
    pod_spec = getattr(template, "spec", None) if template is not None else None
    containers = getattr(pod_spec, "containers", None) or []
    image = getattr(containers[0], "image", "-") if containers else "-"

    return DeploymentSummary(
        namespace=metadata.namespace,
        name=metadata.name,
        desired=getattr(spec, "replicas", None) or 0,
        ready=getattr(status, "ready_replicas", None) or 0,
        available=getattr(status, "available_replicas", None) or 0,
        image=image or "-",
        age=format_age(metadata.creation_timestamp),
    )


def to_event_summary(event: Any) -> EventSummary:
    metadata = event.metadata
    involved = getattr(event, "involved_object", None)

    timestamp = (
        getattr(event, "last_timestamp", None)
        or getattr(event, "event_time", None)
        or metadata.creation_timestamp
    )

    return EventSummary(
        namespace=metadata.namespace,
        kind=getattr(involved, "kind", None) or "-",
        name=getattr(involved, "name", None) or "-",
        reason=getattr(event, "reason", None) or "",
        message=getattr(event, "message", None) or "",
        type=getattr(event, "type", None) or "",
        count=getattr(event, "count", None) or 1,
        age=format_age(timestamp),
    )
