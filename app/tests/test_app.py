import unittest

from fastapi.testclient import TestClient

from k8s_dashboard.cluster import (
    ClusterError,
    ClusterNotFound,
    Condition,
    ContainerInfo,
    DeploymentSummary,
    EventSummary,
    Overview,
    PodDetail,
    PodSummary,
)
from k8s_dashboard.config import Settings
from k8s_dashboard.main import create_app


class FakeReader:
    def __init__(self):
        self.calls = []
        self.error = None
        self.namespaces = ["default", "demo-app"]
        self.pods = [
            PodSummary(
                namespace="demo-app",
                name="web-1",
                status="Running",
                ready="1/1",
                restarts=0,
                age="2m",
                node="docker-desktop",
                image="nginx:1.27-alpine",
            )
        ]
        self.deployments = [
            DeploymentSummary(
                namespace="demo-app",
                name="demo-web",
                desired=2,
                ready=2,
                available=2,
                image="nginx:1.27-alpine",
                age="1h",
            )
        ]
        self.events = [
            EventSummary(
                namespace="demo-app",
                kind="Pod",
                name="web-1",
                reason="Started",
                message="Started container web",
                type="Normal",
                count=1,
                age="2m",
            )
        ]
        self.overview_data = Overview(
            pods_total=1,
            pods_running=1,
            pods_pending=0,
            pods_failed=0,
            pods_succeeded=0,
            restarts_total=0,
            deployments_ready=2,
            deployments_total=2,
            services_total=1,
            nodes_ready=1,
            nodes_total=1,
        )
        self.pod = PodDetail(
            summary=self.pods[0],
            labels={"app": "demo-web"},
            conditions=[Condition(type="Ready", status="True")],
            containers=[
                ContainerInfo(
                    name="web",
                    image="nginx:1.27-alpine",
                    ready=True,
                    restarts=0,
                    state="Running",
                )
            ],
            events=self.events,
        )

    def _raise_if_needed(self):
        if self.error is not None:
            raise self.error

    def list_namespaces(self):
        self.calls.append(("list_namespaces",))
        self._raise_if_needed()
        return self.namespaces

    def list_pods(self, namespace):
        self.calls.append(("list_pods", namespace))
        self._raise_if_needed()
        return self.pods

    def list_deployments(self, namespace):
        self.calls.append(("list_deployments", namespace))
        self._raise_if_needed()
        return self.deployments

    def list_events(self, namespace):
        self.calls.append(("list_events", namespace))
        self._raise_if_needed()
        return self.events

    def overview(self, namespace):
        self.calls.append(("overview", namespace))
        self._raise_if_needed()
        return self.overview_data

    def get_pod(self, namespace, name):
        self.calls.append(("get_pod", namespace, name))
        self._raise_if_needed()
        return self.pod

    def check(self):
        self.calls.append(("check",))
        self._raise_if_needed()

    def restart_deployment(self, namespace, name):
        self.calls.append(("restart_deployment", namespace, name))
        self._raise_if_needed()


class DashboardAppTests(unittest.TestCase):
    def setUp(self):
        self.reader = FakeReader()
        self.settings = Settings(default_namespace="demo-app", auto_refresh_seconds=5)
        self.app = create_app(settings=self.settings, reader=self.reader)
        self.client = TestClient(self.app)

    def test_overview_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Overview", response.text)
        self.assertIn("Pods running", response.text)
        self.assertIn(("overview", "demo-app"), self.reader.calls)

    def test_overview_all_namespaces_query(self):
        response = self.client.get("/?namespace=")
        self.assertEqual(response.status_code, 200)
        self.assertIn(("overview", None), self.reader.calls)

    def test_pods_page(self):
        response = self.client.get("/pods?namespace=demo-app")
        self.assertEqual(response.status_code, 200)
        self.assertIn("web-1", response.text)
        self.assertIn("/pods/demo-app/web-1", response.text)
        self.assertIn(("list_pods", "demo-app"), self.reader.calls)

    def test_pod_detail_page(self):
        response = self.client.get("/pods/demo-app/web-1")
        self.assertEqual(response.status_code, 200)
        self.assertIn("nginx:1.27-alpine", response.text)
        self.assertIn("Started container web", response.text)
        self.assertIn("Ready", response.text)

    def test_pod_not_found_is_404_page(self):
        self.reader.error = ClusterNotFound("Resource not found")
        response = self.client.get("/pods/demo-app/missing")
        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.text.lower())

    def test_cluster_error_shows_error_page(self):
        self.reader.error = ClusterError("Kubernetes API error (status 403)")
        response = self.client.get("/")
        self.assertEqual(response.status_code, 502)
        self.assertIn("Kubernetes API error (status 403)", response.text)
        self.assertNotIn("Traceback", response.text)

    def test_deployments_page(self):
        response = self.client.get("/deployments")
        self.assertEqual(response.status_code, 200)
        self.assertIn("demo-web", response.text)

    def test_events_page(self):
        response = self.client.get("/events")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Started", response.text)

    def test_healthz_ok(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_readyz_ok(self):
        response = self.client.get("/readyz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ready"})

    def test_readyz_not_ready(self):
        self.reader.error = ClusterError("Kubernetes API error (status 403)")
        response = self.client.get("/readyz")
        self.assertEqual(response.status_code, 503)

    def test_auto_refresh_meta_present(self):
        response = self.client.get("/")
        self.assertIn('http-equiv="refresh"', response.text)
        self.assertIn('content="5"', response.text)

    def test_auto_refresh_disabled(self):
        app = create_app(settings=Settings(auto_refresh_seconds=0), reader=self.reader)
        client = TestClient(app)
        response = client.get("/")
        self.assertNotIn("http-equiv", response.text)

    def test_static_css_served(self):
        response = self.client.get("/static/style.css")
        self.assertEqual(response.status_code, 200)
    def test_deployments_page_shows_restart_for_demo_app(self):
        response = self.client.get("/deployments?namespace=demo-app")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Restart", response.text)
        self.assertIn("/deployments/demo-app/demo-web/restart", response.text)

    def test_deployments_page_hides_restart_for_other_namespace(self):
        self.reader.deployments = [
            DeploymentSummary(
                namespace="default",
                name="web",
                desired=1,
                ready=1,
                available=1,
                image="nginx",
                age="1m",
            )
        ]
        response = self.client.get("/deployments?namespace=default")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("/restart", response.text)

    def test_restart_route_calls_reader_and_redirects(self):
        response = self.client.post(
            "/deployments/demo-app/demo-web/restart", follow_redirects=False
        )
        self.assertEqual(response.status_code, 303)
        self.assertIn("/deployments?namespace=demo-app", response.headers["location"])
        self.assertIn(("restart_deployment", "demo-app", "demo-web"), self.reader.calls)

    def test_restart_route_rejects_other_namespace(self):
        response = self.client.post(
            "/deployments/default/demo-web/restart", follow_redirects=False
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(any(c[0] == "restart_deployment" for c in self.reader.calls))

    def test_restart_route_rejects_cross_origin(self):
        response = self.client.post(
            "/deployments/demo-app/demo-web/restart",
            headers={"origin": "http://evil.example"},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(any(c[0] == "restart_deployment" for c in self.reader.calls))

    def test_restart_route_cluster_error_is_502(self):
        self.reader.error = ClusterError("Kubernetes API error (status 403)")
        response = self.client.post(
            "/deployments/demo-app/demo-web/restart", follow_redirects=False
        )
        self.assertEqual(response.status_code, 502)


if __name__ == "__main__":
    unittest.main()
