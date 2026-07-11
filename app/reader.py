# app/reader.py
"""Cliente standalone del lector Visalock (Regla de Jean).

Habla directo con la cerradura por socket TCP y aplica la Regla de Jean
para convertir el UID hexadecimal en el id_ascensor (entero decimal).
"""
import asyncio
import logging
from typing import Optional

from app import visalock
from app.config import settings

logger = logging.getLogger(__name__)


class VisalockReaderError(Exception):
    """Error base del cliente VisalockReader."""

    def __init__(self, code: str, message: str, http_status: int = 502, **details):
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details
        super().__init__(message)


async def leer_tarjeta_pms(
    dest_addr: Optional[str] = None,
    src_addr: Optional[str] = None,
) -> dict:
    """
    Envia comando 'E' (read card) a la cerradura Visalock, recibe la trama
    cruda y aplica la Regla de Jean.

    Returns:
        dict con: decimal_id, tarjeta_raw, hex_central, huesped, habitacion,
        received_text.

    Raises:
        VisalockReaderError:
          - 'lock_unreachable' (503): socket fallo / timeout contra cerradura.
          - 'lock_no_card' (422): la cerradura respondio sin UID valido.
          - 'lock_protocol_error' (502): la respuesta no se pudo decodificar.
    """
    dest = dest_addr or settings.dest_addr
    src = src_addr or settings.src_addr

    command = visalock.build_read_card_command(dest_addr=dest, src_addr=src)

    logger.info(
        f"VisalockReader -> {settings.server_ip}:{settings.server_port} cmd='E' "
        f"(timeout={settings.timeout_seconds}s, dest={dest}, src={src})"
    )

    response, error = await asyncio.to_thread(
        visalock.send_tcp_command,
        settings.server_ip,
        settings.server_port,
        command,
        settings.timeout_seconds,
    )

    if error:
        logger.error(f"VisalockReader: error de socket con cerradura: {error}")
        raise VisalockReaderError(
            "lock_unreachable",
            f"Cerradura no accesible: {error}",
            http_status=503,
        )

    if response is None:
        raise VisalockReaderError(
            "lock_protocol_error",
            "Cerradura devolvio respuesta vacia.",
            http_status=502,
        )

    try:
        response_text = response.decode("ascii", errors="replace")
    except Exception as e:
        raise VisalockReaderError(
            "lock_protocol_error",
            f"Respuesta no decodificable ASCII: {e}",
            http_status=502,
        )

    try:
        parsed = visalock.parsear_trama_pms(response_text)
        uid = parsed["uid"]
        decimal_id = visalock.transformar_id_regla_jean(uid)
        hex_central = uid.replace("$", "")[1:-2]
    except ValueError as e:
        logger.warning(f"VisalockReader: sin UID valido en trama ({e!r}): {response_text!r}")
        raise VisalockReaderError(
            "lock_no_card",
            "La cerradura respondio sin un UID valido. Acerca una tarjeta y vuelve a intentar.",
            http_status=422,
            received_text=response_text,
        )

    logger.info(
        f"VisalockReader -> decimal_id={decimal_id} huesped='{parsed.get('huesped')}' "
        f"habitacion={parsed.get('habitacion')}"
    )

    return {
        "decimal_id": decimal_id,
        "tarjeta_raw": uid,
        "hex_central": hex_central,
        "huesped": parsed.get("huesped"),
        "habitacion": parsed.get("habitacion"),
        "received_text": response_text,
    }
