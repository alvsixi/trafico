#!/usr/bin/env python3
"""Prueba puntual: enseña todas las rutas que ofrece Google entre casa y veraneo (1 consulta).
No guarda nada: el resultado sale en el registro de la ejecución de GitHub Actions."""
import json, os, sys, urllib.request
from pathlib import Path

URL = "https://routes.googleapis.com/directions/v2:computeRoutes"


def pedir(clave, origen, destino):
    cuerpo = {
        "origin": {"address": origen},
        "destination": {"address": destino},
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
        "computeAlternativeRoutes": True,
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(cuerpo).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": clave,
            "X-Goog-FieldMask": "routes.description,routes.duration,routes.staticDuration,routes.distanceMeters,routes.routeLabels",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def mostrar(datos):
    rutas = datos.get("routes", [])
    if not rutas:
        print("Google no devolvió ninguna ruta:", json.dumps(datos, ensure_ascii=False))
    for i, r in enumerate(rutas, 1):
        seg = lambda s: round(int(str(s).rstrip("s")) / 60, 1) if s else "?"
        print(f"Ruta {i}: descripción = {r.get('description', '(sin descripción)')!r} | "
              f"{seg(r.get('duration'))} min (sin tráfico {seg(r.get('staticDuration'))}) | "
              f"{round(r.get('distanceMeters', 0) / 1000, 1)} km | etiquetas {r.get('routeLabels')}")


def main():
    cfg = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8"))
    sentido = os.environ.get("SENTIDO") or "bajada"
    casa, veraneo = cfg["casa"], cfg["veraneo"]
    origen, destino = (veraneo, casa) if sentido == "bajada" else (casa, veraneo)
    clave = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not clave:
        sys.exit("Falta el secreto GOOGLE_MAPS_API_KEY")
    print(f"{sentido}: {origen} -> {destino}")
    try:
        mostrar(pedir(clave, origen, destino))
    except Exception as e:
        sys.exit(f"Error al consultar Google: {e}")


if __name__ == "__main__":
    main()
