import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from k8s_dashboard.cluster import (
    DeploymentSummary,
    EventSummary,
    PodSummary,
    format_age,
    pod_status,
    to_deployment_summary,
    to_event_summary,
    to_pod_summary,
)


NOW = datetime.now(timezone.utc)


def make_pod(*, phase="Running", waiting_reason=None, restarts=0, ready=True, age_seconds=90):
    container_status = SimpleNamespace(
        name="web",
        image="nginx:1.27-alpine",
        ready=ready,
        restart_count=restarts,
        state=SimpleNamespace(
            waiting=SimpleNamespace(reason=waiting_reason) if waiting_reason else None,
            running=object(),
            terminated=None,
        ),
    )
    return SimpleNamespace(
        metadata=SimpleNamespace(
            namespace="demo-app",
            name="demo-web-abc123",
            creation_timestamp=datetime.fromtimestamp(NOW.timestamp() - age_seconds, tz=timezone.utc),
            labels={"app": "demo-web"},
        ),
        spec=SimpleNamespace(
            node_name="docker-desktop",
            containers=[SimpleNamespace(image="nginx:1.27-alpine")],
        ),
        status=SimpleNamespace(
            phase=phase,
            container_statuses=[container_status],
            conditions=[],
        ),
    )


class FormatAgeTests(unittest.TestCase):
    def test_units(self):
        self.assertEqual(format_age(NOW - timedelta(seconds=45), now=NOW), "45s")
        self.assertEqual(format_age(NOW - timedelta(minutes=12), now=NOW), "12m")
        self.assertEqual(format_age(NOW - timedelta(hours=3), now=NOW), "3h")
        self.assertEqual(format_age(NOW - timedelta(days=2), now=NOW), "2d")

    def test_none_and_future(self):
        self.assertEqual(format_age(None, now=NOW), "?")
        self.assertEqual(format_age(NOW + timedelta(seconds=5), now=NOW), "0s")


class PodStatusTests(unittest.TestCase):
    def test_running(self):
        self.assertEqual(pod_status(make_pod()), "Running")

    def test_waiting_reason_wins(self):
        self.assertEqual(
            pod_status(make_pod(phase="Running", waiting_reason="CrashLoopBackOff")),
            "CrashLoopBackOff",
        )

    def test_phase_without_waiting(self):
        self.assertEqual(pod_status(make_pod(phase="Pending")), "Pending")


class PodSummaryTests(unittest.TestCase):
    def test_summary_fields(self):
        summary = to_pod_summary(make_pod())
        self.assertEqual(
            summary,
            PodSummary(
                namespace="demo-app",
                name="demo-web-abc123",
                status="Running",
                ready="1/1",
                restarts=0,
                age="1m",
                node="docker-desktop",
                image="nginx:1.27-alpine",
            ),
        )

    def test_restarts_and_not_ready(self):
        summary = to_pod_summary(make_pod(restarts=3, ready=False))
        self.assertEqual(summary.restarts, 3)
        self.assertEqual(summary.ready, "0/1")


class DeploymentSummaryTests(unittest.TestCase):
    def make_deployment(self):
        return SimpleNamespace(
            metadata=SimpleNamespace(
                namespace="demo-app",
                name="demo-web",
                creation_timestamp=NOW - timedelta(hours=2),
            ),
            spec=SimpleNamespace(
                replicas=2,
                template=SimpleNamespace(
                    spec=SimpleNamespace(
                        containers=[SimpleNamespace(image="nginx:1.27-alpine")]
                    )
                ),
            ),
            status=SimpleNamespace(ready_replicas=2, available_replicas=1),
        )

    def test_summary_fields(self):
        self.assertEqual(
            to_deployment_summary(self.make_deployment()),
            DeploymentSummary(
                namespace="demo-app",
                name="demo-web",
                desired=2,
                ready=2,
                available=1,
                image="nginx:1.27-alpine",
                age="2h",
            ),
        )

    def test_missing_status_counts_are_zero(self):
        deployment = self.make_deployment()
        deployment.status = SimpleNamespace(ready_replicas=None, available_replicas=None)
        summary = to_deployment_summary(deployment)
        self.assertEqual(summary.ready, 0)
        self.assertEqual(summary.available, 0)


class EventSummaryTests(unittest.TestCase):
    def test_summary_fields(self):
        event = SimpleNamespace(
            metadata=SimpleNamespace(
                namespace="demo-app",
                name="evt-1",
                creation_timestamp=NOW - timedelta(minutes=5),
            ),
            involved_object=SimpleNamespace(kind="Pod", name="demo-web-abc123"),
            reason="Started",
            message="Started container web",
            type="Normal",
            count=1,
            last_timestamp=NOW - timedelta(minutes=2),
            event_time=None,
        )
        self.assertEqual(
            to_event_summary(event),
            EventSummary(
                namespace="demo-app",
                kind="Pod",
                name="demo-web-abc123",
                reason="Started",
                message="Started container web",
                type="Normal",
                count=1,
                age="2m",
            ),
        )

    def test_event_time_used_when_last_timestamp_missing(self):
        event = SimpleNamespace(
            metadata=SimpleNamespace(
                namespace="demo-app",
                name="evt-2",
                creation_timestamp=NOW - timedelta(minutes=5),
            ),
            involved_object=SimpleNamespace(kind="Pod", name="demo-web-abc123"),
            reason="Pulled",
            message="Pulled image",
            type="Normal",
            count=None,
            last_timestamp=None,
            event_time=NOW - timedelta(minutes=1),
        )
        summary = to_event_summary(event)
        self.assertEqual(summary.age, "1m")
        self.assertEqual(summary.count, 1)


if __name__ == "__main__":
    unittest.main()
