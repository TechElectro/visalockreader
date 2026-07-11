# app/visalock.py
"""
Protocolo TCP/IP Visalock + Regla de Jean (hex -> decimal para el ascensor).

Modulo standalone extraido de VisalockOs (backend/services/visalock.py).
No tiene dependencias externas al proyecto: es la unica fuente de verdad
para el protocolo PMS y la conversion de UID.

Contiene:
  - Constantes del protocolo (STX, ETX, RS).
  - Builder del comando 'E' (leer tarjeta).
  - Envio/recepcion por socket TCP sincrono.
  - Regla de Jean: conversion UID hexadecimal -> ID decimal para el ascensor.
"""
from __future__ import annotations

import re
import socket
from typing import Optional, Tuple

# --- Constantes del protocolo (basado en la documentacion PMS) ---
STX = b"\x02"   # Inicio de registro
ETX = b"\x03"   # Fin de registro
RS = b"|"       # Separador (0x7C)


# ---------------------------------------------------------------------------
# Protocolo PMS / cerraduras
# ---------------------------------------------------------------------------

def build_read_card_command(dest_addr: str = "01", src_addr: str = "03") -> bytes:
    """Comando 'E' (Leer tarjeta).  <STX>ddssE<ETX>"""
    return STX + dest_addr.encode("ascii") + src_addr.encode("ascii") + b"E" + ETX


def send_tcp_command(server_ip: str, server_port: int, command: bytes,
                      timeout: float = 5.0) -> Tuple[Optional[bytes], Optional[str]]:
    """Abre socket, envia comando y devuelve (respuesta_bytes, error_string).

    Socket bloqueante. El caller async debe envolver la llamada con
    asyncio.to_thread() para no trabar el event loop.
    """
    if not server_ip or not server_port:
        return None, "Faltan server_ip o server_port"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect((server_ip, int(server_port)))
            s.sendall(command)
            response = s.recv(1024)
            return response, None
    except socket.timeout:
        return None, f"Timeout: sin respuesta de {server_ip}:{server_port}"
    except socket.error as e:
        return None, f"Error de Socket: {e}"
    except Exception as e:
        return None, f"Error desconocido: {e}"


# ---------------------------------------------------------------------------
# Regla de Jean (hex -> decimal para el ascensor)
# ---------------------------------------------------------------------------

# Captura el identificador de tarjeta posterior al caracter '$'.
# Termina en '|' (separador), '#', ETX (0x03) o whitespace.
_CARD_RE = re.compile(r"\$([^|#\x03\s]+)")
# Campos PMS opcionales: |N<huesped>, |R<habitacion>
_NOMBRE_RE = re.compile(r"\|N([^|#\x03]+)")
_HABIT_RE = re.compile(r"\|R([^|#\x03]+)")


def _looks_like_raw_uid(s: str) -> bool:
    """True si `s` ya es un UID PMS crudo: exactamente 9 chars hex, sin separadores."""
    return len(s) == 9 and all(c in "0123456789abcdefABCDEF" for c in s)


def extraer_uid_trama(trama: str) -> str:
    """Devuelve la cadena UID en formato '$XXXXX' a partir de una trama PMS.

    Si no encuentra '$...' en la trama, pero la cadena completa parece ya
    ser un UID PMS (9 hex chars exactos), la devuelve tal cual.
    En cualquier otro caso levanta ValueError.
    """
    if trama is None:
        raise ValueError("Trama vacia")
    raw = trama.strip()
    match = _CARD_RE.search(raw)
    if match:
        return f"${match.group(1)}"
    # Fallback: solo si TODA la cadena ya es un UID limpio (sin separadores).
    if _looks_like_raw_uid(raw):
        return raw
    raise ValueError(
        "Formato de trama invalido. No se detecto el identificador de tarjeta ($)."
    )


def transformar_id_regla_jean(card_id: str) -> int:
    """Aplica la Regla de Jean:
    1) Quita el prefijo '$'
    2) Slicing dinamico [1:-2]  -> bloque central de 3 bytes
    3) Inversion de endianness (byte3 byte2 byte1)
    4) Convierte el hex final a entero decimal (para el ascensor)
    """
    limpio = card_id.replace("$", "").strip()
    if len(limpio) < 9:
        raise ValueError("La cadena de la tarjeta es demasiado corta para procesar el lote.")
    hex_central = limpio[1:-2]
    if len(hex_central) < 6:
        raise ValueError("El bloque central extraido no tiene los 3 bytes esperados.")
    byte1 = hex_central[0:2]
    byte2 = hex_central[2:4]
    byte3 = hex_central[4:6]
    hex_final = f"{byte3}{byte2}{byte1}"
    return int(hex_final, 16)


def parsear_trama_pms(trama: str) -> dict:
    """Extrae UID, huesped y habitacion de una trama de comando 'E'."""
    raw = trama or ""
    return {
        "uid": extraer_uid_trama(raw),
        "huesped": (_NOMBRE_RE.search(raw).group(1).strip()
                    if _NOMBRE_RE.search(raw) else "No especificado"),
        "habitacion": (_HABIT_RE.search(raw).group(1).strip()
                        if _HABIT_RE.search(raw) else "No especificada"),
    }


def decimal_a_cardnumber(decimal_id: int) -> str:
    """Convierte el entero decimal a 4 bytes little-endian, hex upper (formato
    canonico esperado por controladores de ascensor que usan comando 0xC1)."""
    raw = int(decimal_id).to_bytes(4, "little", signed=False)
    return raw.hex().upper()
