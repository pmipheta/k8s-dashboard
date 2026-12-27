# Kubernetes Cluster Dashboard

[![CI](https://github.com/pmipheta/k8s-dashboard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pmipheta/k8s-dashboard/actions/workflows/ci.yml)

A small dashboard that runs inside Kubernetes and shows live cluster state — Pods, Deployments, Services, restarts, Nodes and Events — by reading the Kubernetes API with its own ServiceAccount and cluster-wide read-only RBAC, plus one namespaced `patch` permission. It is read-only except for **one scoped action**: restarting a Deployment in `demo-app`.

![Overview](docs/screenshots/overview.png)

## What it shows

- **Overview** cards: Pods running / pending / failed / succeeded, total restarts, Deployments ready vs desired, Services, Nodes Ready.
- **Pods** table: namespace, name, status (including waiting reasons like `CrashLoopBackOff`), ready containers, restarts, age, node, image.
- **Pod detail**: labels, containers, conditions and recent Events for that Pod.
- **Deployments**: ready / desired replicas, available, image, age — and a **Restart** button for `demo-app` (rolling restart via the pod-template annotation).
- **Events**: newest first, Warnings highlighted.
- Namespace filter and auto-refresh every 5 s (ConfigMap).
- `/healthz` (liveness) and `/readyz` (checks Kubernetes API access).

![Pods](docs/screenshots/pods.png)

![Deployments with scoped Restart](docs/screenshots/deployments.png)

## Architecture

```text
browser -> http://localhost:30080
  -> Service k8s-dashboard (NodePort 30080)
    -> Pod k8s-dashboard (FastAPI + Jinja2)
      -> ServiceAccount token (mounted by Kubernetes)
        -> Kubernetes API server (https://kubernetes.default.svc)
          -> ClusterRole k8s-dashboard-reader (get / list / watch only)
          -> Role k8s-dashboard-restarter (demo-app only): patch deployments
```

## RBAC — read-only, with one scoped action

| Object | Name |
|---|---|
| Namespace | `k8s-dashboard` (dashboard), `demo-app` (sample workload) |
| ServiceAccount | `k8s-dashboard` |
| ClusterRole + ClusterRoleBinding | `k8s-dashboard-reader` |
| Role + RoleBinding (namespace `demo-app`) | `k8s-dashboard-restarter` — `patch` deployments only |
| Allowed | `get`, `list`, `watch` on pods, services, namespaces, nodes, events, apps/deployments; `patch` deployments in `demo-app` only |
| Not allowed | write verbs elsewhere, delete pods, Secrets, ConfigMaps, exec / port-forward, wildcards |

Proof is recorded in [docs/verification.md](docs/verification.md).

## UI design

The interface uses a light operations-console design system generated with the **ui-ux-pro-max** skill: light slate background, white cards, blue accent, Inter UI type with Fira Code for monospace data, app-shell sidebar, dense dashboard spacing and subtle motion. The design decisions, contrast checks and mobile verification are in [docs/ui-design.md](docs/ui-design.md); tokens live in [design-system/kubernetes-cluster-dashboard-light/MASTER.md](design-system/kubernetes-cluster-dashboard-light/MASTER.md).

![Events](docs/screenshots/events.png)

## Tech stack

Python 3.13 · FastAPI · Jinja2 · Uvicorn · official `kubernetes` Python client · Docker · Kubernetes on Docker Desktop (single node, v1.36.1).

## Run it

Prerequisites: Docker Desktop with Kubernetes enabled, kubectl, Python 3.13.

### Tests (no cluster needed)

```powershell
cd app
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
cd ..
```

### Build image and deploy

```powershell
docker build -t k8s-dashboard:0.1.0 ./app
kubectl apply -f k8s/namespace-dashboard.yaml -f k8s/namespace-demo.yaml
kubectl apply -f k8s/
kubectl -n k8s-dashboard rollout status deployment/k8s-dashboard --timeout=180s
```

The image tag is fixed at `k8s-dashboard:0.1.0` with `imagePullPolicy: IfNotPresent`. After rebuilding the same tag, roll the Deployment so it picks up the new image:

```powershell
kubectl -n k8s-dashboard rollout restart deployment/k8s-dashboard
kubectl -n k8s-dashboard rollout status deployment/k8s-dashboard --timeout=180s
```

Open <http://localhost:30080>.

### Cleanup

```powershell
kubectl delete namespace k8s-dashboard demo-app
kubectl delete clusterrole k8s-dashboard-reader
kubectl delete clusterrolebinding k8s-dashboard-reader
```

### Local development (without Docker)

```powershell
cd app
.\.venv\Scripts\Activate.ps1
$env:DEFAULT_NAMESPACE = "demo-app"
python -m uvicorn k8s_dashboard.main:create_app --factory --host 127.0.0.1 --port 8000
```

Local development uses your own kubeconfig (your credentials are not limited by the dashboard RBAC).

## Project structure

```text
k8s-dashboard/
  app/
    k8s_dashboard/    config.py, cluster.py, main.py, templates/, static/
    tests/            54 unit tests (config, cluster helpers, ClusterReader, web app)
    requirements.txt, requirements-dev.txt, Dockerfile, .dockerignore
  k8s/                namespace-dashboard.yaml, namespace-demo.yaml, rbac.yaml, restart-rbac.yaml,
                      configmap.yaml, deployment.yaml, service.yaml, demo-app.yaml
  docs/               verification.md, ui-design.md, screenshots/
  README.md
```

## Verification

See [docs/verification.md](docs/verification.md) for the commands and observed output: tests, image build, deployment, RBAC checks, HTTP checks and the Pod self-healing demo.

## Limitations and next steps

- Mostly read-only: the only write action is a Deployment restart in `demo-app`; no login; local cluster only (localhost NodePort).
- The Restart POST checks the target namespace against `RESTART_NAMESPACE` (default `demo-app`) and compares the `Origin` host (with port) to the request `Host` when an `Origin` is sent; requests without an `Origin` header are accepted. The confirmation prompt is client-side only.
- No logs, CPU/memory metrics or charts yet.
- Auto-refresh is a meta-refresh (polling); Kubernetes `watch` is future work.
- Next ideas: metrics-server CPU/memory, container logs, Helm chart, NetworkPolicy, EKS.
