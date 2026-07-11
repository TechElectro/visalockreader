# VisalockReader

Mini API + frontend web standalone para leer tarjetas de una cerradura
Visalock por TCP/IP y convertir el UID hexadecimal en un id decimal para
el ascensor (**Regla de Jean**). Extraido de VisalockOs, sin base de
datos: solo el protocolo, un endpoint HTTP y una pagina para usarlo.

## Como funciona

1. El backend abre un socket TCP contra la cerradura y envia el comando
   `E` (leer tarjeta).
2. La cerradura responde una trama con el UID (`$XXXXXXXXX`), opcionalmente
   con nombre de huesped (`|N...`) y habitacion (`|R...`).
3. Se aplica la Regla de Jean: se toma el bloque central de 3 bytes del
   UID, se invierte el orden (endianness) y se convierte el hex resultante
   a un entero decimal — ese es el `id_ascensor`.

Detalle tecnico completo del protocolo (framing, formato de tramas,
tabla de casos verificados): [`docs/PROTOCOLO.md`](docs/PROTOCOLO.md).

## Instalacion

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # y edita IP/puerto de tu cerradura
```

## Uso

```bash
uvicorn app.main:app --reload --port 8000
```

Abre `http://127.0.0.1:8000/` para usar la interfaz web: boton "Leer
tarjeta", historial de la sesion, y un panel de configuracion (icono ⚙
en la esquina superior derecha) para cambiar la IP y el puerto de la
cerradura sin editar `.env` ni reiniciar el servidor.

### Endpoints

- `GET /health` — chequeo rapido, muestra la config activa.
- `GET /config` / `PUT /config` — lee o actualiza `server_ip`,
  `server_port`, `dest_addr` (dd) y `src_addr` (ss) en caliente. Los
  cambios se guardan en `runtime_config.json` (ignorado por git) y
  sobreviven un reinicio sin tocar el `.env` original.
- `POST /leer-tarjeta` — lee la tarjeta puesta en la cerradura y devuelve:

```json
{
  "status": "success",
  "decimal_id": 3210528,
  "card_number_le_hex": "A0F03000",
  "tarjeta_raw": "$320FD3056",
  "hex_central": "20FD30",
  "huesped": "Jean Carlos Bravo",
  "habitacion": "402"
}
```

Errores posibles:
- `503 lock_unreachable` — no se pudo conectar a la cerradura (IP/puerto
  incorrectos, cerradura apagada, red).
- `422 lock_no_card` — la cerradura respondio pero sin tarjeta valida
  (acerca una tarjeta e intenta de nuevo).
- `502 lock_protocol_error` — respuesta no decodificable.

## Tests

```bash
pytest
```

Los tests cubren el protocolo (`build_read_card_command`), el parseo de
tramas (`parsear_trama_pms`, `extraer_uid_trama`) y la Regla de Jean
(`transformar_id_regla_jean`) — no requieren hardware ni red, son
puramente unitarios.

## Estructura

```
app/
  visalock.py   # protocolo TCP + Regla de Jean (sin dependencias externas)
  reader.py     # cliente async: conecta, lee, aplica la regla
  config.py     # configuracion via .env + overrides en runtime_config.json
  main.py       # API FastAPI (health, config, leer-tarjeta) + sirve /static
static/
  index.html, style.css, app.js   # frontend web
tests/
  test_visalock_protocol.py
scripts/
  mock_lock.py  # cerradura simulada por TCP, para probar sin hardware
docs/
  PROTOCOLO.md  # detalle tecnico del protocolo + Regla de Jean
```

## Seguridad

Esta API no incluye autenticacion. Si la expones mas alla de tu red
local (LAN del hotel), ponla detras de tu propio proxy/auth — no la
publiques directamente a internet.
