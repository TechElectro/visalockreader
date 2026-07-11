# app/config.py
"""Configuracion de la cerradura Visalock.

Los valores por defecto vienen de variables de entorno / `.env` (ver
`.env.example`). El panel de Configuracion del frontend puede cambiar
server_ip/server_port en caliente via PUT /config; esos cambios se
persisten en `runtime_config.json` para sobrevivir un reinicio, sin tocar
el `.env` original.
"""
import json
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

RUNTIME_CONFIG_PATH = Path(__file__).resolve().parent.parent / "runtime_config.json"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VISALOCK_", env_file=".env", extra="ignore")

    server_ip: str = "192.168.0.50"
    server_port: int = 12345
    dest_addr: str = "01"
    src_addr: str = "03"
    timeout_seconds: float = 5.0


settings = Settings()


def _load_runtime_overrides() -> None:
    """Aplica overrides de runtime_config.json (si existe) sobre el .env."""
    if not RUNTIME_CONFIG_PATH.exists():
        return
    try:
        data = json.loads(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    if "server_ip" in data:
        settings.server_ip = data["server_ip"]
    if "server_port" in data:
        settings.server_port = int(data["server_port"])
    if "dest_addr" in data:
        settings.dest_addr = data["dest_addr"]
    if "src_addr" in data:
        settings.src_addr = data["src_addr"]


_load_runtime_overrides()


def update_config(server_ip: str, server_port: int, dest_addr: str, src_addr: str) -> None:
    """Actualiza IP/puerto/dd/ss en memoria y los persiste en runtime_config.json."""
    settings.server_ip = server_ip
    settings.server_port = server_port
    settings.dest_addr = dest_addr
    settings.src_addr = src_addr
    RUNTIME_CONFIG_PATH.write_text(
        json.dumps({
            "server_ip": server_ip,
            "server_port": server_port,
            "dest_addr": dest_addr,
            "src_addr": src_addr,
        }, indent=2),
        encoding="utf-8",
    )
