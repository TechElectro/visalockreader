# app/main.py
"""Mini API standalone del lector de tarjetas Visalock (Regla de Jean).

Sin base de datos, sin autenticacion de panel: pensada para correr cerca
de la cerradura (misma red local) o detras de tu propio proxy/auth si la
expones mas alla de la red local.
"""
import logging
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app import visalock
from app.config import settings, update_config
from app.reader import VisalockReaderError, leer_tarjeta_pms

_IPV4_RE = re.compile(r"^(\d{1,3}\.){3}\d{1,3}$")
_HEX2_RE = re.compile(r"^[0-9A-Fa-f]{2}$")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="VisalockReader API",
    description="Lector de tarjetas Visalock standalone (Regla de Jean: UID hex -> id decimal de ascensor).",
    version="1.0.0",
)


class LeerTarjetaResponse(BaseModel):
    status: str
    decimal_id: int
    card_number_le_hex: str
    tarjeta_raw: str
    hex_central: str
    huesped: str | None = None
    habitacion: str | None = None


class ConfigOut(BaseModel):
    server_ip: str
    server_port: int
    dest_addr: str
    src_addr: str


class ConfigUpdate(BaseModel):
    server_ip: str = Field(..., min_length=1, max_length=45,
                            description="IP de la cerradura (IPv4 o IPv6 textual).")
    server_port: int = Field(..., ge=1, le=65535)
    dest_addr: str = Field(..., min_length=2, max_length=2,
                            description="Direccion destino dd: exactamente 2 chars hex.")
    src_addr: str = Field(..., min_length=2, max_length=2,
                           description="Direccion origen ss: exactamente 2 chars hex.")

    @field_validator("server_ip")
    @classmethod
    def _validate_server_ip(cls, v: str) -> str:
        v = v.strip()
        if _IPV4_RE.match(v):
            octets = v.split(".")
            if not all(0 <= int(o) <= 255 for o in octets):
                raise ValueError(f"server_ip no es una IPv4 valida: {v!r}")
            return v
        if ":" in v:
            return v
        raise ValueError(
            f"server_ip debe ser IPv4 (ej. '192.168.0.50') o IPv6 textual. Recibido: {v!r}"
        )

    @field_validator("dest_addr", "src_addr")
    @classmethod
    def _validate_hex_addr(cls, v: str) -> str:
        if not _HEX2_RE.match(v):
            raise ValueError(f"Direccion invalida: {v!r}. Debe ser exactamente 2 chars hex (00..FF).")
        return v.upper()


@app.get("/config", response_model=ConfigOut)
async def get_config():
    return {
        "server_ip": settings.server_ip,
        "server_port": settings.server_port,
        "dest_addr": settings.dest_addr,
        "src_addr": settings.src_addr,
    }


@app.put("/config", response_model=ConfigOut)
async def put_config(data: ConfigUpdate):
    """Actualiza IP/puerto/dd/ss de la cerradura. Se aplica de inmediato y
    se persiste en runtime_config.json (sobrevive un reinicio)."""
    update_config(
        server_ip=data.server_ip,
        server_port=data.server_port,
        dest_addr=data.dest_addr,
        src_addr=data.src_addr,
    )
    logger.info(
        f"Config actualizada -> {data.server_ip}:{data.server_port} "
        f"dd={data.dest_addr} ss={data.src_addr}"
    )
    return {
        "server_ip": settings.server_ip,
        "server_port": settings.server_port,
        "dest_addr": settings.dest_addr,
        "src_addr": settings.src_addr,
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "server_ip": settings.server_ip,
        "server_port": settings.server_port,
    }


@app.post("/leer-tarjeta", response_model=LeerTarjetaResponse)
async def leer_tarjeta():
    """Lee una tarjeta de la cerradura y aplica la Regla de Jean.

    No persiste nada: solo devuelve el id_ascensor (decimal) y los datos
    crudos leidos de la tarjeta.
    """
    try:
        lectura = await leer_tarjeta_pms()
    except VisalockReaderError as e:
        detail = {"error": {"code": e.code, "message": e.message}}
        if e.details:
            detail["error"]["details"] = e.details
        raise HTTPException(status_code=e.http_status, detail=detail)

    return {
        "status": "success",
        "decimal_id": lectura["decimal_id"],
        "card_number_le_hex": visalock.decimal_a_cardnumber(lectura["decimal_id"]),
        "tarjeta_raw": lectura["tarjeta_raw"],
        "hex_central": lectura["hex_central"],
        "huesped": lectura.get("huesped"),
        "habitacion": lectura.get("habitacion"),
    }


# Sirve el frontend estatico (index.html, style.css, app.js) en "/".
# Montado al final para que las rutas de la API definidas arriba tengan
# prioridad sobre el catch-all de archivos estaticos.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
