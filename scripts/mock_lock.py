# scripts/mock_lock.py
"""Cerradura Visalock simulada, solo para pruebas manuales locales.

Escucha en 127.0.0.1:9999, acepta una conexion, y responde con una trama
PMS fija cada vez que recibe el comando 'E' (leer tarjeta).
"""
import socket

HOST, PORT = "127.0.0.1", 9999
TRAMA_RESPUESTA = b"03010|R402|NJean Carlos Bravo|$320FD3056|"

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(1)
    print(f"mock_lock escuchando en {HOST}:{PORT}")
    while True:
        conn, addr = srv.accept()
        with conn:
            data = conn.recv(1024)
            print(f"<- comando recibido: {data!r}")
            conn.sendall(TRAMA_RESPUESTA)
            print(f"-> trama enviada: {TRAMA_RESPUESTA!r}")
