from collections.abc import Mapping
from dataclasses import dataclass


class ConfigError(RuntimeError):
    """Raised when application configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    default_namespace: str = ""
    auto_refresh_seconds: int = 5
    restart_namespace: str = "demo-app"


def load_settings(env: Mapping[str, str]) -> Settings:
    default_namespace = env.get("DEFAULT_NAMESPACE", "").strip()
    restart_namespace = env.get("RESTART_NAMESPACE", "demo-app").strip()
    raw_refresh = env.get("AUTO_REFRESH_SECONDS", "5")

    try:
        auto_refresh_seconds = int(raw_refresh)
    except ValueError as exc:
        raise ConfigError(
            f"AUTO_REFRESH_SECONDS must be an integer, got {raw_refresh!r}"
        ) from exc

    if auto_refresh_seconds < 0:
        raise ConfigError(
            f"AUTO_REFRESH_SECONDS must be >= 0, got {auto_refresh_seconds}"
        )

    return Settings(
        default_namespace=default_namespace,
        auto_refresh_seconds=auto_refresh_seconds,
        restart_namespace=restart_namespace,
    )
