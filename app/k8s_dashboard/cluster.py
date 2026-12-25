from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException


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


@dataclass(frozen=True)
class ContainerInfo:
    name: str
    image: str
    ready: bool
    restarts: int
    state: str


@dataclass(frozen=True)
class Condition:
    type: str
    status: str


@dataclass(frozen=True)
class PodDetail:
    summary: PodSummary
    labels: dict[str, str]
    conditions: list[Condition]
    containers: list[ContainerInfo]
    events: list[EventSummary]


@dataclass(frozen=True)
class Overview:
    pods_total: int
    pods_running: int
    pods_pending: int
    pods_failed: int
    pods_succeeded: int
    restarts_total: int
    deployments_ready: int
    deployments_total: int
    services_total: int
    nodes_ready: int
    nodes_total: int


class ClusterError(Exception):
    """The Kubernetes API could not be read."""


class ClusterNotFound(ClusterError):
    """A requested Kubernetes object does not exist."""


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


def event_timestamp(event: Any) -> datetime:
    """When the event last happened."""
    return (
        getattr(event, "last_timestamp", None)
        or getattr(event, "event_time", None)
        or event.metadata.creation_timestamp
    )


def to_event_summary(event: Any) -> EventSummary:
    metadata = event.metadata
    involved = getattr(event, "involved_object", None)

    return EventSummary(
        namespace=metadata.namespace,
        kind=getattr(involved, "kind", None) or "-",
        name=getattr(involved, "name", None) or "-",
        reason=getattr(event, "reason", None) or "",
        message=getattr(event, "message", None) or "",
        type=getattr(event, "type", None) or "",
        count=getattr(event, "count", None) or 1,
        age=format_age(event_timestamp(event)),
    )


def container_state(container_status: Any) -> str:
    state = getattr(container_status, "state", None)
    if state is None:
        return "Unknown"
    waiting = getattr(state, "waiting", None)
    if waiting is not None:
        return getattr(waiting, "reason", None) or "Waiting"
    if getattr(state, "running", None) is not None:
        return "Running"
    terminated = getattr(state, "terminated", None)
    if terminated is not None:
        return getattr(terminated, "reason", None) or "Terminated"
    return "Unknown"


def to_container_info(container_status: Any) -> ContainerInfo:
    return ContainerInfo(
        name=container_status.name,
        image=container_status.image or "-",
        ready=bool(container_status.ready),
        restarts=container_status.restart_count or 0,
        state=container_state(container_status),
    )


def to_pod_detail(pod: Any, events: list[EventSummary]) -> PodDetail:
    metadata = pod.metadata
    status = pod.status
    labels = dict(getattr(metadata, "labels", None) or {})
    conditions = [
        Condition(type=condition.type, status=condition.status)
        for condition in (getattr(status, "conditions", None) or [])
    ]
    containers = [
        to_container_info(container_status)
        for container_status in (getattr(status, "container_statuses", None) or [])
    ]
    return PodDetail(
        summary=to_pod_summary(pod),
        labels=labels,
        conditions=conditions,
        containers=containers,
        events=list(events),
    )


def _node_is_ready(node: Any) -> bool:
    for condition in (getattr(node.status, "conditions", None) or []):
        if condition.type == "Ready":
            return condition.status == "True"
    return False


def _to_cluster_error(exc: Exception) -> ClusterError:
    if isinstance(exc, ApiException):
        if exc.status == 404:
            return ClusterNotFound("Resource not found")
        return ClusterError(f"Kubernetes API error (status {exc.status})")
    return ClusterError("Could not reach the Kubernetes API")


class ClusterReader:
    """Kubernetes API reader with one scoped write action: restart a Deployment."""

    def __init__(self, core_api: Any = None, apps_api: Any = None) -> None:
        if core_api is None or apps_api is None:
            try:
                config.load_incluster_config()
            except Exception:
                config.load_kube_config()
        self._core = core_api if core_api is not None else client.CoreV1Api()
        self._apps = apps_api if apps_api is not None else client.AppsV1Api()

    def check(self) -> None:
        try:
            self._core.list_namespace(limit=1)
        except Exception as exc:
            raise _to_cluster_error(exc) from exc

    def list_namespaces(self) -> list[str]:
        try:
            response = self._core.list_namespace()
        except Exception as exc:
            raise _to_cluster_error(exc) from exc
        return sorted(namespace.metadata.name for namespace in (response.items or []))

    def list_pods(self, namespace: str | None) -> list[PodSummary]:
        try:
            if namespace:
                response = self._core.list_namespaced_pod(namespace)
            else:
                response = self._core.list_pod_for_all_namespaces()
        except Exception as exc:
            raise _to_cluster_error(exc) from exc
        pods = [to_pod_summary(pod) for pod in (response.items or [])]
        pods.sort(key=lambda pod: (pod.namespace, pod.name))
        return pods

    def list_deployments(self, namespace: str | None) -> list[DeploymentSummary]:
        try:
            if namespace:
                response = self._apps.list_namespaced_deployment(namespace)
            else:
                response = self._apps.list_deployment_for_all_namespaces()
        except Exception as exc:
            raise _to_cluster_error(exc) from exc
        deployments = [to_deployment_summary(item) for item in (response.items or [])]
        deployments.sort(key=lambda item: (item.namespace, item.name))
        return deployments

    def restart_deployment(self, namespace: str, name: str) -> None:
        """Trigger a rolling restart by patching the pod-template annotation."""
        body = {
            "spec": {
                "template": {
                    "metadata": {
                        "annotations": {
                            "kubectl.kubernetes.io/restartedAt": datetime.now(timezone.utc).isoformat()
                        }
                    }
                }
            }
        }
        try:
            self._apps.patch_namespaced_deployment(name=name, namespace=namespace, body=body)
        except Exception as exc:
            raise _to_cluster_error(exc) from exc

    def list_events(self, namespace: str | None) -> list[EventSummary]:
        try:
            if namespace:
                response = self._core.list_namespaced_event(namespace)
            else:
                response = self._core.list_event_for_all_namespaces()
        except Exception as exc:
            raise _to_cluster_error(exc) from exc
        events = sorted(response.items or [], key=event_timestamp, reverse=True)
        return [to_event_summary(event) for event in events[:100]]

    def get_pod(self, namespace: str, name: str) -> PodDetail:
        try:
            pod = self._core.read_namespaced_pod(name=name, namespace=namespace)
        except Exception as exc:
            raise _to_cluster_error(exc) from exc
        try:
            response = self._core.list_namespaced_event(namespace)
        except Exception as exc:
            raise _to_cluster_error(exc) from exc
        pod_events = [
            event
            for event in (response.items or [])
            if event.involved_object
            and event.involved_object.kind == "Pod"
            and event.involved_object.name == name
        ]
        pod_events.sort(key=event_timestamp, reverse=True)
        return to_pod_detail(pod, [to_event_summary(event) for event in pod_events])

    def overview(self, namespace: str | None) -> Overview:
        pods = self.list_pods(namespace)
        deployments = self.list_deployments(namespace)
        try:
            if namespace:
                services = self._core.list_namespaced_service(namespace)
            else:
                services = self._core.list_service_for_all_namespaces()
            nodes = self._core.list_node()
        except Exception as exc:
            raise _to_cluster_error(exc) from exc

        running = pending = failed = succeeded = 0
        for pod in pods:
            if pod.status == "Running":
                running += 1
            elif pod.status == "Succeeded":
                succeeded += 1
            elif pod.status in ("Pending", "ContainerCreating", "PodInitializing"):
                pending += 1
            else:
                failed += 1

        node_items = nodes.items or []
        return Overview(
            pods_total=len(pods),
            pods_running=running,
            pods_pending=pending,
            pods_failed=failed,
            pods_succeeded=succeeded,
            restarts_total=sum(pod.restarts for pod in pods),
            deployments_ready=sum(item.ready for item in deployments),
            deployments_total=sum(item.desired for item in deployments),
            services_total=len(services.items or []),
            nodes_ready=sum(1 for node in node_items if _node_is_ready(node)),
            nodes_total=len(node_items),
        )
