# Protocolo Visalock + Regla de Jean

Este documento explica en detalle el protocolo de bajo nivel implementado
en [`app/visalock.py`](../app/visalock.py) — el framing de bytes, el
comando soportado, el formato de las tramas de respuesta y la
transformación conocida como **Regla de Jean**. Si solo quieres instalar
y usar VisalockReader, ve al [`README.md`](../README.md); este documento
es la referencia técnica para quien necesite tocar el protocolo mismo o
integrar hardware nuevo.

## 1. Framing

Toda trama del protocolo va delimitada por dos bytes de control:

| Constante | Byte | Significado |
|---|---|---|
| `STX` | `0x02` | Inicio de registro |
| `ETX` | `0x03` | Fin de registro |
| `RS`  | `0x7C` (`\|`) | Separador de campos dentro de una trama |

Definidas en [`app/visalock.py`](../app/visalock.py):

```python
STX = b"\x02"
ETX = b"\x03"
RS  = b"|"
```

## 2. Comando implementado: `E` (leer tarjeta)

VisalockReader es una extracción enfocada solo en **lectura** de tarjetas.
El protocolo PMS completo de VisalockOs también define comandos `G`
(check-in) y `B` (check-out), pero este proyecto standalone solo
construye el comando `E`:

```
<STX> dd ss E <ETX>
```

- `dd`: dirección destino (2 caracteres hex, ej. `01`) — a quién va dirigido el comando (la cerradura/controlador).
- `ss`: dirección origen (2 caracteres hex, ej. `03`) — quién lo envía.
- `E`: código de comando, "leer tarjeta".

`build_read_card_command(dest_addr="01", src_addr="03")` arma exactamente
7 bytes: `STX + "01" + "03" + "E" + ETX`. Ejemplo con los valores por
defecto:

```
\x02 0 1 0 3 E \x03
```

`dd`/`ss` son configurables en tiempo de ejecución desde el panel web
(`PUT /config`) o vía `.env` (`VISALOCK_DEST_ADDR` / `VISALOCK_SRC_ADDR`).

## 3. Trama de respuesta

La cerradura responde con una trama de texto que incluye el UID de la
tarjeta precedido por `$`, y opcionalmente el nombre del huésped y la
habitación, separados por `|`:

```
03010|R402|NJean Carlos Bravo|$320FD3056|
```

### Extracción del UID — `extraer_uid_trama`

```python
_CARD_RE = re.compile(r"\$([^|#\x03\s]+)")
```

Busca `$` seguido de cualquier secuencia que no sea `|`, `#`, `ETX` o
espacio, y devuelve el UID con el prefijo `$` incluido (ej. `$320FD3056`).

**Fallback sin `$`**: si la trama completa no contiene `$` pero es
*exactamente* 9 caracteres hexadecimales (`_looks_like_raw_uid`), se
asume que es un UID crudo y se devuelve tal cual. Cualquier otro caso
(trama vacía, corta, con separadores pero sin `$`) levanta `ValueError`.

### Campos opcionales — `parsear_trama_pms`

```python
_NOMBRE_RE = re.compile(r"\|N([^|#\x03]+)")
_HABIT_RE  = re.compile(r"\|R([^|#\x03]+)")
```

`parsear_trama_pms(trama)` devuelve un dict con `uid`, `huesped`
("No especificado" si no viene `|N...`) y `habitacion` ("No especificada"
si no viene `|R...`).

## 4. Regla de Jean — `transformar_id_regla_jean`

Convierte el UID hexadecimal de 9 caracteres en el entero decimal que
espera el controlador del ascensor. Pasos:

1. **Quitar el prefijo `$`** y espacios: `"$320FD3056"` → `"320FD3056"`.
2. **Slicing dinámico `[1:-2]`**: se descarta el primer carácter y los
   últimos dos, quedando el **bloque central de 3 bytes (6 hex chars)**.
   Para `"320FD3056"` (9 chars) → `[1:-2]` → `"20FD30"`.
3. **Inversión de endianness**: el bloque de 6 chars se interpreta como
   3 bytes (`byte1 byte2 byte3`) y se reordena a `byte3 byte2 byte1`.
   `"20FD30"` → `byte1="20" byte2="FD" byte3="30"` → `"30FD20"`.
4. **Hex → decimal**: `int("30FD20", 16)` = `3210528`.

### Casos verificados (`tests/test_visalock_protocol.py`)

| UID | Bloque central | Invertido | Decimal |
|---|---|---|---|
| `$320FD3056` | `20FD30` | `30FD20` | `3210528` |
| `$3E64A432E` | `E64A43` | `43A4E6` | `4410086` |
| `$36D0AE0D2` | `D0AE0D` | `0DAED0` | `14682733` |

> Nota histórica: el proyecto de origen (`PMS_Unified`) documentaba en su
> README valores distintos para estos mismos UID (`3203872`, `1051988782`,
> `230837970`). Se confirmó que esos valores del README eran incorrectos;
> el código real (y estos tests) producen los valores de la tabla de
> arriba. Ver comentarios en `tests/test_visalock_protocol.py`.

Si el UID limpio mide menos de 9 caracteres, o el bloque central extraído
mide menos de 6, la función levanta `ValueError` — mapeado por
`app/reader.py` al código de error `lock_no_card`.

## 5. `decimal_a_cardnumber`

```python
def decimal_a_cardnumber(decimal_id: int) -> str:
    raw = int(decimal_id).to_bytes(4, "little", signed=False)
    return raw.hex().upper()
```

Codifica el `decimal_id` como 4 bytes little-endian en hex mayúsculas.
Existe porque el controlador físico del ascensor espera el número de
tarjeta en ese formato exacto para su comando `0xC1`; el `decimal_id`
"legible" se mantiene también en la respuesta para integradores que ya
trabajan con el entero.

## 6. Errores del cliente — `VisalockReaderError`

`app/reader.py::leer_tarjeta_pms()` normaliza cualquier falla a uno de
estos tres códigos, que `app/main.py` traduce a HTTP:

| Código | HTTP | Cuándo ocurre |
|---|---|---|
| `lock_unreachable` | 503 | Falla el socket TCP (timeout, conexión rechazada, IP/puerto incorrectos). |
| `lock_no_card` | 422 | La cerradura respondió pero la trama no tiene un UID válido (nadie acercó tarjeta). |
| `lock_protocol_error` | 502 | La cerradura no respondió nada, o la respuesta no se pudo decodificar como ASCII. |

## 7. Alcance de este documento

Este documento cubre únicamente lo que `app/visalock.py` implementa en
este repo (comando `E`, lectura). El protocolo PMS completo de
VisalockOs (comandos `G`/`B` para check-in/check-out contra la
cerradura) vive en el proyecto de origen y no está replicado aquí — este
repo es intencionalmente un extracto enfocado solo en lectura de tarjetas.
