FROM python:3.13-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd --gid 10001 dashboard \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin dashboard
COPY --from=build /install /usr/local
COPY k8s_dashboard ./k8s_dashboard
USER 10001
EXPOSE 8000
CMD ["uvicorn", "k8s_dashboard.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
