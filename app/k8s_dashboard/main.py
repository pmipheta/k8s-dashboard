from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .cluster import ClusterError, ClusterNotFound, ClusterReader
from .config import Settings, load_settings

BASE_DIR = Path(__file__).resolve().parent


def create_app(settings: Settings | None = None, reader: ClusterReader | None = None) -> FastAPI:
    if settings is None:
        settings = load_settings(os.environ)
    if reader is None:
        reader = ClusterReader()

    templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
    app = FastAPI(title="Kubernetes Dashboard", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    app.state.settings = settings
    app.state.reader = reader

    def resolve_namespace(request: Request) -> str:
        value = request.query_params.get("namespace")
        if value is None:
            return settings.default_namespace
        return value.strip()

    def base_context(namespace: str, namespaces: list[str]) -> dict:
        return {
            "namespaces": namespaces,
            "selected_namespace": namespace,
            "auto_refresh_seconds": settings.auto_refresh_seconds,
            "restart_namespace": settings.restart_namespace,
        }

    def error_response(request: Request, message: str, status_code: int):
        try:
            namespaces = reader.list_namespaces()
        except ClusterError:
            namespaces = []
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context={"message": message, **base_context("", namespaces)},
            status_code=status_code,
        )

    @app.get("/", response_class=HTMLResponse)
    def overview_page(request: Request):
        namespace = resolve_namespace(request)
        try:
            namespaces = reader.list_namespaces()
            data = reader.overview(namespace or None)
        except ClusterNotFound:
            return error_response(request, "Resource not found.", 404)
        except ClusterError as exc:
            return error_response(request, str(exc), 502)
        return templates.TemplateResponse(
            request=request,
            name="overview.html",
            context={"overview": data, **base_context(namespace, namespaces)},
        )

    @app.get("/pods", response_class=HTMLResponse)
    def pods_page(request: Request):
        namespace = resolve_namespace(request)
        try:
            namespaces = reader.list_namespaces()
            pods = reader.list_pods(namespace or None)
        except ClusterNotFound:
            return error_response(request, "Resource not found.", 404)
        except ClusterError as exc:
            return error_response(request, str(exc), 502)
        return templates.TemplateResponse(
            request=request,
            name="pods.html",
            context={"pods": pods, **base_context(namespace, namespaces)},
        )

    @app.get("/pods/{namespace}/{name}", response_class=HTMLResponse)
    def pod_detail_page(request: Request, namespace: str, name: str):
        try:
            namespaces = reader.list_namespaces()
            pod = reader.get_pod(namespace, name)
        except ClusterNotFound:
            return error_response(request, f"Pod {namespace}/{name} was not found.", 404)
        except ClusterError as exc:
            return error_response(request, str(exc), 502)
        return templates.TemplateResponse(
            request=request,
            name="pod_detail.html",
            context={"pod": pod, **base_context(namespace, namespaces)},
        )

    @app.get("/deployments", response_class=HTMLResponse)
    def deployments_page(request: Request):
        namespace = resolve_namespace(request)
        try:
            namespaces = reader.list_namespaces()
            deployments = reader.list_deployments(namespace or None)
        except ClusterNotFound:
            return error_response(request, "Resource not found.", 404)
        except ClusterError as exc:
            return error_response(request, str(exc), 502)
        return templates.TemplateResponse(
            request=request,
            name="deployments.html",
            context={"deployments": deployments, **base_context(namespace, namespaces)},
        )

    def same_origin(request: Request) -> bool:
        origin = request.headers.get("origin")
        if origin is None:
            return True
        return urlparse(origin).netloc == request.headers.get("host", "")

    @app.post("/deployments/{namespace}/{name}/restart")
    def restart_deployment(request: Request, namespace: str, name: str):
        if namespace != settings.restart_namespace:
            return error_response(request, f"Restart is not allowed in namespace {namespace!r}.", 403)
        if not same_origin(request):
            return error_response(request, "Cross-origin request rejected.", 403)
        try:
            reader.restart_deployment(namespace, name)
        except ClusterNotFound:
            return error_response(request, f"Deployment {namespace}/{name} was not found.", 404)
        except ClusterError as exc:
            return error_response(request, str(exc), 502)
        return RedirectResponse(f"/deployments?namespace={namespace}&restarted=1", status_code=303)

    @app.get("/events", response_class=HTMLResponse)
    def events_page(request: Request):
        namespace = resolve_namespace(request)
        try:
            namespaces = reader.list_namespaces()
            events = reader.list_events(namespace or None)
        except ClusterNotFound:
            return error_response(request, "Resource not found.", 404)
        except ClusterError as exc:
            return error_response(request, str(exc), 502)
        return templates.TemplateResponse(
            request=request,
            name="events.html",
            context={"events": events, **base_context(namespace, namespaces)},
        )

    @app.get("/healthz")
    def healthz():
        return JSONResponse({"status": "ok"})

    @app.get("/readyz")
    def readyz():
        try:
            reader.check()
        except ClusterError:
            return JSONResponse({"status": "not ready"}, status_code=503)
        return JSONResponse({"status": "ready"})

    return app
