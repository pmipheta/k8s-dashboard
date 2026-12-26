# Verification record — Kubernetes Cluster Dashboard

Date: 2026-12-25 (Asia/Bangkok)
Environment: Windows laptop, Docker Desktop Kubernetes v1.36.1 (single node `docker-desktop`), Python 3.13.14.

## 1. Unit tests

Command (from `app/`):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Result: **Ran 54 tests — OK**

- 6 config tests
- 11 cluster helper tests
- 17 ClusterReader tests (14 read-only + 3 scoped-restart; fake Kubernetes APIs, no cluster)
- 20 web app tests (fake reader, TestClient)

## 2. Image build

```powershell
docker build -t k8s-dashboard:0.1.0 ./app
```

Image `k8s-dashboard:0.1.0` built (image id 76fbfb8e944a, 286 MB). Non-root UID 10001; read-only root filesystem in the Deployment.

## 3. Kubernetes resources

```powershell
kubectl apply -f k8s/namespace-dashboard.yaml -f k8s/namespace-demo.yaml
kubectl apply -f k8s/
kubectl -n k8s-dashboard rollout status deployment/k8s-dashboard --timeout=180s
```

Observed:

- namespace/k8s-dashboard created, namespace/demo-app created
- serviceaccount/k8s-dashboard, clusterrole/k8s-dashboard-reader, clusterrolebinding/k8s-dashboard-reader created
- configmap/k8s-dashboard-config, service/k8s-dashboard created
- deployment.apps/k8s-dashboard created → "deployment "k8s-dashboard" successfully rolled out"
- demo-web Deployment (2 replicas, nginx:1.27-alpine) and Service created

```text
k8s-dashboard   deployment.apps/k8s-dashboard   1/1   1   1
k8s-dashboard   pod/k8s-dashboard-69c5b5889c-2j2fm   1/1   Running   0   2m20s
k8s-dashboard   service/k8s-dashboard   NodePort   10.100.86.198   <none>   80:30080/TCP
demo-app        deployment.apps/demo-web   2/2   2   2
demo-app        pod/demo-web-97d88cc5b-dclqm   1/1   Running   0
demo-app        pod/demo-web-97d88cc5b-lqqgk   1/1   Running   0
```

## 4. RBAC proof

```powershell
kubectl auth can-i list pods   --as=system:serviceaccount:k8s-dashboard:k8s-dashboard   # yes
kubectl auth can-i delete pods --as=system:serviceaccount:k8s-dashboard:k8s-dashboard   # no
kubectl auth can-i get secrets --as=system:serviceaccount:k8s-dashboard:k8s-dashboard   # no
```

`kubectl auth can-i --list --as=system:serviceaccount:k8s-dashboard:k8s-dashboard` shows these cluster-wide read permissions:

```text
events           [get list watch]
namespaces       [get list watch]
nodes            [get list watch]
pods             [get list watch]
services         [get list watch]
deployments.apps [get list watch]
```

(plus Kubernetes' own SelfSubject* review create permissions). No Secrets, no wildcards. In `demo-app`, `k8s/restart-rbac.yaml` additionally grants `deployments.apps [patch]` (section 10).

## 5. HTTP checks from the laptop (NodePort)

```text
GET /                                -> 200
GET /pods?namespace=demo-app         -> 200
GET /deployments?namespace=demo-app  -> 200
GET /events?namespace=demo-app       -> 200
GET /healthz                         -> 200  {"status":"ok"}
GET /readyz                          -> 200  {"status":"ready"}
GET /static/style.css                -> 200
```

Overview (all namespaces) rendered: 13 pods running (of 13), 0 pending, 0 failed, 0 succeeded, 40 restarts, deployments 6/6 ready replicas, 5 services, nodes 1/1 Ready. With `?namespace=demo-app`: 2 pods running, deployments 2/2 ready, 1 service.

Pod detail page rendered for a live demo Pod: container image `nginx:1.27-alpine`, conditions and Events shown.

## 6. Self-healing demo

Before:

```text
demo-web-97d88cc5b-f9424
demo-web-97d88cc5b-lqqgk
```

```powershell
kubectl -n demo-app delete pod demo-web-97d88cc5b-f9424
kubectl -n demo-app rollout status deployment/demo-web --timeout=120s
```

After:

```text
demo-web-97d88cc5b-dclqm
demo-web-97d88cc5b-lqqgk
```

Dashboard `/pods?namespace=demo-app` contained both new Pod names and no longer contained the deleted Pod. Events included: Killing (old Pod), SuccessfulCreate (new Pod), Started / Created / Pulled for the new Pod.

## 7. Screenshots

- `docs/screenshots/overview.png` — all-namespaces overview
- `docs/screenshots/pods.png` — pods in demo-app
- `docs/screenshots/pod-detail.png` — pod detail with conditions and events

Captured with headless Chrome from `http://localhost:30080`.

## Not verified live (unit tests only)

- `/readyz` returning 503 when RBAC/API is broken (covered by fake-reader test).
- No CPU/memory metrics, logs, charts or login exist yet. The only write action is the scoped Deployment restart in `demo-app` (section 10).
## 8. UI redesign verification (2026-12-25)

- After the ui-ux-pro-max redesign: 44 unit tests pass (`Ran 44 tests in 0.255s — OK`).
- Docker image rebuilt, Deployment restarted: rollout successful; Pod `k8s-dashboard-ddf895599-plmbb` 1/1 Running.
- App-shell HTML confirmed over NodePort (sidebar, inline SVG icons, quick links, "Pods running" card present).
- Screenshots refreshed (overview.png, pods.png, pod-detail.png) and events.png added.
- Mobile: Playwright 390×844 viewport → window.innerWidth 390, document.documentElement.scrollWidth 390 on Overview and Pods (no horizontal scroll). Screenshots overview-mobile.png and pods-mobile.png added.
- Contrast ratios of the new palette were calculated (all text pairs ≥ 4.5:1; see docs/ui-design.md).
## 9. Light theme update (2026-12-25)

- User rejected the dark theme; the UI was switched to the light design system (Accessible & Ethical style, blue accent #0369A1, Inter UI font, Fira Code for mono data).
- After theme change: 44 unit tests pass (Ran 44 tests in 0.282s — OK).
- Image rebuilt and Deployment restarted: rollout successful; new Pod `k8s-dashboard-57c7d764d4-q5fm5` 1/1 Running.
- Screenshots recaptured in the light theme (overview.png, pods.png, pod-detail.png, events.png, overview-mobile.png, pods-mobile.png).
- Playwright 390×844 viewport check again: innerWidth 390, scrollWidth 390 on Overview and Pods.
- Contrast ratios for the light palette were calculated (all text pairs ≥ 4.5:1; see docs/ui-design.md).
## 10. Scoped Restart button (2026-12-25)

- Added `k8s/restart-rbac.yaml`: Role `k8s-dashboard-restarter` + RoleBinding in `demo-app`, granting `patch` on `apps/deployments` to ServiceAccount `k8s-dashboard` in `demo-app` only.
- `kubectl apply -f k8s/restart-rbac.yaml` → role and rolebinding created.
- `kubectl auth can-i patch deployments --as=system:serviceaccount:k8s-dashboard:k8s-dashboard -n demo-app` → yes
- `... -n k8s-dashboard` → no
- `kubectl auth can-i delete pods ... -n demo-app` → no
- Dashboard Deployment rebuilt/restarted: Pod `k8s-dashboard-596bc7b6dc-fqx78` 1/1 Running (final rollout).
- `/deployments?namespace=demo-app` contains the Restart form action `/deployments/demo-app/demo-web/restart`.
- POST with `Origin: http://evil.example` → 403 (rejected).
- POST with `Origin: http://localhost:30080` → 303 → `/deployments?namespace=demo-app&restarted=1`; page shows "Restart requested".
- After the restart: demo-web Pods changed from `demo-web-97d88cc5b-dclqm` + `demo-web-97d88cc5b-lqqgk` to `demo-web-5b6d8bd668-8vkl6` + `demo-web-5b6d8bd668-9zm57`; rollout successful.
- Tests: 54 tests OK.
- New screenshot: `docs/screenshots/deployments.png` (Restart button on the Deployments page).
