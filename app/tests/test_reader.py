import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from kubernetes.client.exceptions import ApiException

from k8s_dashboard.cluster import (
    ClusterError,
    ClusterNotFound,
    ClusterReader,
    Overview,
)


NOW = datetime.now(timezone.utc)


def make_namespace(name):
    return SimpleNamespace(metadata=SimpleNamespace(name=name))


def make_pod(name, namespace="demo-app", phase="Running", restarts=0):
    return SimpleNamespace(
        metadata=SimpleNamespace(
            namespace=namespace,
            name=name,
            creation_timestamp=NOW - timedelta(minutes=1),
            labels={"app": "demo-web"},
        ),
        spec=SimpleNamespace(
            node_name="docker-desktop",
            containers=[SimpleNamespace(image="nginx:1.27-alpine")],
        ),
        status=SimpleNamespace(
            phase=phase,
            container_statuses=[
                SimpleNamespace(
                    name="web",
                    image="nginx:1.27-alpine",
                    ready=True,
                    restart_count=restarts,
                    state=SimpleNamespace(waiting=None, running=object(), terminated=None),
                )
            ],
            conditions=[SimpleNamespace(type="Ready", status="True")],
        ),
    )


def make_deployment(name, namespace="demo-app"):
    return SimpleNamespace(
        metadata=SimpleNamespace(
            namespace=namespace,
            name=name,
            creation_timestamp=NOW - timedelta(hours=1),
        ),
        spec=SimpleNamespace(
            replicas=2,
            template=SimpleNamespace(
                spec=SimpleNamespace(
                    containers=[SimpleNamespace(image="nginx:1.27-alpine")]
                )
            ),
        ),
        status=SimpleNamespace(ready_replicas=2, available_replicas=2),
    )


def make_event(name, minutes_ago, involved="demo-web"):
    ts = NOW - timedelta(minutes=minutes_ago)
    return SimpleNamespace(
        metadata=SimpleNamespace(namespace="demo-app", name=name, creation_timestamp=ts),
        involved_object=SimpleNamespace(kind="Pod", name=involved),
        reason="Started",
        message=f"message-{name}",
        type="Normal",
        count=1,
        last_timestamp=ts,
        event_time=None,
    )


def make_service(name):
    return SimpleNamespace(metadata=SimpleNamespace(name=name))


def make_node(ready):
    return SimpleNamespace(
        status=SimpleNamespace(
            conditions=[SimpleNamespace(type="Ready", status="True" if ready else "False")]
        )
    )


class FakeCore:
    def __init__(self):
        self.calls = []
        self.error = None
        self.namespace_items = [make_namespace("default"), make_namespace("demo-app")]
        self.pod_items = [make_pod("web-2"), make_pod("web-1")]
        self.event_items = [make_event("evt-old", 10), make_event("evt-new", 1)]
        self.pod_detail = make_pod("web-1")
        self.service_items = [make_service("demo-web"), make_service("kubernetes")]
        self.node_items = [make_node(True), make_node(False)]

    def _raise_if_needed(self):
        if self.error is not None:
            raise self.error

    def list_namespace(self, **kwargs):
        self.calls.append(("list_namespace", kwargs))
        self._raise_if_needed()
        return SimpleNamespace(items=self.namespace_items)

    def list_namespaced_pod(self, namespace, **kwargs):
        self.calls.append(("list_namespaced_pod", namespace))
        self._raise_if_needed()
        return SimpleNamespace(items=self.pod_items)

    def list_pod_for_all_namespaces(self, **kwargs):
        self.calls.append(("list_pod_for_all_namespaces", kwargs))
        self._raise_if_needed()
        return SimpleNamespace(items=self.pod_items)

    def list_namespaced_event(self, namespace, **kwargs):
        self.calls.append(("list_namespaced_event", namespace))
        self._raise_if_needed()
        return SimpleNamespace(items=self.event_items)

    def list_event_for_all_namespaces(self, **kwargs):
        self.calls.append(("list_event_for_all_namespaces", kwargs))
        self._raise_if_needed()
        return SimpleNamespace(items=self.event_items)

    def read_namespaced_pod(self, name, namespace, **kwargs):
        self.calls.append(("read_namespaced_pod", name, namespace))
        self._raise_if_needed()
        return self.pod_detail

    def list_namespaced_service(self, namespace, **kwargs):
        self.calls.append(("list_namespaced_service", namespace))
        self._raise_if_needed()
        return SimpleNamespace(items=self.service_items)

    def list_service_for_all_namespaces(self, **kwargs):
        self.calls.append(("list_service_for_all_namespaces", kwargs))
        self._raise_if_needed()
        return SimpleNamespace(items=self.service_items)

    def list_node(self, **kwargs):
        self.calls.append(("list_node", kwargs))
        self._raise_if_needed()
        return SimpleNamespace(items=self.node_items)


class FakeApps:
    def __init__(self):
        self.calls = []
        self.error = None
        self.deployment_items = [make_deployment("web")]

    def _raise_if_needed(self):
        if self.error is not None:
            raise self.error

    def list_namespaced_deployment(self, namespace, **kwargs):
        self.calls.append(("list_namespaced_deployment", namespace))
        self._raise_if_needed()
        return SimpleNamespace(items=self.deployment_items)

    def list_deployment_for_all_namespaces(self, **kwargs):
        self.calls.append(("list_deployment_for_all_namespaces", kwargs))
        self._raise_if_needed()
        return SimpleNamespace(items=self.deployment_items)

    def patch_namespaced_deployment(self, name, namespace, body, **kwargs):
        self.calls.append(("patch_namespaced_deployment", name, namespace, body))
        self._raise_if_needed()
        return None


class ClusterReaderTests(unittest.TestCase):
    def setUp(self):
        self.core = FakeCore()
        self.apps = FakeApps()
        self.reader = ClusterReader(core_api=self.core, apps_api=self.apps)

    def test_list_namespaces_sorted(self):
        self.assertEqual(self.reader.list_namespaces(), ["default", "demo-app"])

    def test_list_pods_namespaced(self):
        pods = self.reader.list_pods("demo-app")
        self.assertEqual([p.name for p in pods], ["web-1", "web-2"])
        self.assertEqual(self.core.calls[-1], ("list_namespaced_pod", "demo-app"))

    def test_list_pods_all_namespaces(self):
        pods = self.reader.list_pods(None)
        self.assertEqual(len(pods), 2)
        self.assertEqual(self.core.calls[-1][0], "list_pod_for_all_namespaces")

    def test_empty_namespace_means_all(self):
        self.reader.list_pods("")
        self.assertEqual(self.core.calls[-1][0], "list_pod_for_all_namespaces")

    def test_list_deployments_namespaced(self):
        deps = self.reader.list_deployments("demo-app")
        self.assertEqual([d.name for d in deps], ["web"])
        self.assertEqual(self.apps.calls[-1], ("list_namespaced_deployment", "demo-app"))

    def test_list_deployments_all(self):
        self.reader.list_deployments(None)
        self.assertEqual(self.apps.calls[-1][0], "list_deployment_for_all_namespaces")

    def test_list_events_newest_first(self):
        events = self.reader.list_events("demo-app")
        self.assertEqual([e.message for e in events], ["message-evt-new", "message-evt-old"])

    def test_check_ok_calls_list_namespace_with_limit(self):
        self.reader.check()
        self.assertEqual(self.core.calls[-1], ("list_namespace", {"limit": 1}))

    def test_forbidden_becomes_cluster_error(self):
        self.core.error = ApiException(status=403, reason="Forbidden")
        with self.assertRaises(ClusterError):
            self.reader.check()

    def test_api_error_becomes_cluster_error(self):
        self.core.error = ApiException(status=500, reason="Internal Server Error")
        with self.assertRaises(ClusterError):
            self.reader.list_pods("demo-app")

    def test_connection_error_becomes_cluster_error(self):
        self.core.error = ConnectionError("connection refused")
        with self.assertRaises(ClusterError):
            self.reader.check()

    def test_get_pod_returns_detail_with_pod_events(self):
        self.core.event_items = [
            make_event("evt-old", 10, involved="web-1"),
            make_event("evt-new", 1, involved="web-1"),
            make_event("other-pod-event", 0, involved="other-pod"),
        ]
        detail = self.reader.get_pod("demo-app", "web-1")
        self.assertEqual(detail.summary.name, "web-1")
        self.assertEqual(detail.labels, {"app": "demo-web"})
        self.assertEqual(detail.containers[0].state, "Running")
        self.assertEqual([e.message for e in detail.events], ["message-evt-new", "message-evt-old"])

    def test_get_pod_not_found_raises_cluster_not_found(self):
        self.core.error = ApiException(status=404, reason="Not Found")
        with self.assertRaises(ClusterNotFound):
            self.reader.get_pod("demo-app", "missing")

    def test_overview_counts(self):
        self.core.pod_items = [
            make_pod("p-running", phase="Running", restarts=2),
            make_pod("p-pending", phase="Pending"),
            make_pod("p-failed", phase="Failed"),
            make_pod("p-succeeded", phase="Succeeded"),
        ]
        self.apps.deployment_items = [make_deployment("web")]
        overview = self.reader.overview("demo-app")
        self.assertEqual(
            overview,
            Overview(
                pods_total=4,
                pods_running=1,
                pods_pending=1,
                pods_failed=1,
                pods_succeeded=1,
                restarts_total=2,
                deployments_ready=2,
                deployments_total=2,
                services_total=2,
                nodes_ready=1,
                nodes_total=2,
            ),
        )


if __name__ == "__main__":
    unittest.main()

class ClusterReaderRestartTests(unittest.TestCase):
    def setUp(self):
        self.core = FakeCore()
        self.apps = FakeApps()
        self.reader = ClusterReader(core_api=self.core, apps_api=self.apps)

    def test_restart_deployment_patches_template_annotation(self):
        self.reader.restart_deployment("demo-app", "web")
        call = self.apps.calls[-1]
        self.assertEqual(call[0], "patch_namespaced_deployment")
        self.assertEqual(call[1], "web")
        self.assertEqual(call[2], "demo-app")
        annotation = call[3]["spec"]["template"]["metadata"]["annotations"]
        self.assertIn("kubectl.kubernetes.io/restartedAt", annotation)
        self.assertTrue(annotation["kubectl.kubernetes.io/restartedAt"])

    def test_restart_deployment_forbidden_becomes_cluster_error(self):
        self.apps.error = ApiException(status=403, reason="Forbidden")
        with self.assertRaises(ClusterError):
            self.reader.restart_deployment("demo-app", "web")

    def test_restart_deployment_not_found(self):
        self.apps.error = ApiException(status=404, reason="Not Found")
        with self.assertRaises(ClusterNotFound):
            self.reader.restart_deployment("demo-app", "missing")
