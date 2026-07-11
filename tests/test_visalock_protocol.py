# tests/test_visalock_protocol.py
"""Tests unitarios del protocolo Visalock + Regla de Jean.

Casos documentados y verificados contra el algoritmo real:
  $320FD3056  -> 3210528
  $3E64A432E  -> 4410086
  $36D0AE0D2  -> 14682733
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.visalock import (
    STX,
    ETX,
    build_read_card_command,
    extraer_uid_trama,
    parsear_trama_pms,
    transformar_id_regla_jean,
)


# ---------------------------------------------------------------------------
# Regla de Jean
# ---------------------------------------------------------------------------

def test_regla_jean_caso_1_documentado():
    assert transformar_id_regla_jean("$320FD3056") == 3210528


def test_regla_jean_caso_2_documentado():
    assert transformar_id_regla_jean("$3E64A432E") == 4410086


def test_regla_jean_caso_3_documentado():
    assert transformar_id_regla_jean("$36D0AE0D2") == 14682733


def test_regla_jean_sin_prefijo_dolar():
    assert transformar_id_regla_jean("320FD3056") == 3210528


def test_regla_jean_con_espacios_y_minusculas():
    assert transformar_id_regla_jean("  $320fd3056  ") == 3210528


def test_regla_jean_uid_corto_falla():
    with pytest.raises(ValueError):
        transformar_id_regla_jean("$1234")


def test_regla_jean_uid_vacio_falla():
    with pytest.raises(ValueError):
        transformar_id_regla_jean("")


def test_regla_jean_uid_solo_prefijo_falla():
    with pytest.raises(ValueError):
        transformar_id_regla_jean("$")


# ---------------------------------------------------------------------------
# extraer_uid_trama
# ---------------------------------------------------------------------------

def test_extraer_uid_con_prefijo_dolar():
    uid = extraer_uid_trama("03010|R402|NJean Carlos Bravo|$320FD3056|")
    assert uid == "$320FD3056"


def test_extraer_uid_sin_prefijo_dolar_fallback():
    uid = extraer_uid_trama("320FD3056")
    assert uid == "320FD3056"


def test_extraer_uid_trama_vacia_falla():
    with pytest.raises(ValueError):
        extraer_uid_trama("")


def test_extraer_uid_trama_none_falla():
    with pytest.raises(ValueError):
        extraer_uid_trama(None)


def test_extraer_uid_con_terminador_etx():
    trama = "03010|R402|$320FD3056\x03"
    assert extraer_uid_trama(trama) == "$320FD3056"


def test_extraer_uid_con_terminador_hash():
    trama = "03010|R402|$320FD3056#metadata"
    assert extraer_uid_trama(trama) == "$320FD3056"


# ---------------------------------------------------------------------------
# parsear_trama_pms
# ---------------------------------------------------------------------------

def test_parsear_trama_completa():
    trama = "03010|R402|NJean Carlos Bravo|$320FD3056|"
    parsed = parsear_trama_pms(trama)
    assert parsed["uid"] == "$320FD3056"
    assert parsed["huesped"] == "Jean Carlos Bravo"
    assert parsed["habitacion"] == "402"


def test_parsear_trama_sin_nombre():
    trama = "03010|R402|$320FD3056|"
    parsed = parsear_trama_pms(trama)
    assert parsed["uid"] == "$320FD3056"
    assert parsed["huesped"] == "No especificado"
    assert parsed["habitacion"] == "402"


def test_parsear_trama_vacia_falla():
    with pytest.raises(ValueError):
        parsear_trama_pms("")


def test_parsear_trama_sin_uid_falla():
    with pytest.raises(ValueError):
        parsear_trama_pms("03010|R402|sin uid")


# ---------------------------------------------------------------------------
# build_read_card_command
# ---------------------------------------------------------------------------

def test_build_read_card_command_default():
    cmd = build_read_card_command()
    assert cmd == STX + b"0103E" + ETX
    assert len(cmd) == 7


def test_build_read_card_command_custom_addrs():
    cmd = build_read_card_command(dest_addr="02", src_addr="04")
    assert cmd == STX + b"0204E" + ETX


def test_build_read_card_command_inicia_con_stx_termina_con_etx():
    cmd = build_read_card_command()
    assert cmd[0:1] == STX
    assert cmd[-1:] == ETX


def test_build_read_card_command_contiene_letra_E():
    cmd = build_read_card_command()
    assert chr(cmd[5]) == "E"
