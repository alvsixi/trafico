#!/usr/bin/env python3
"""Hace una medición con la API de rutas de Google si ahora toca según config.json
y la añade a data.csv. Lo ejecuta GitHub Actions cada 15 minutos (solo stdlib)."""
import csv, json, os, sys, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
RAIZ = Path(__file__).parent


def minutos(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def franja_activa(cfg, ahora):
    """Devuelve la franja de config.json que toca ahora, o None."""
    dia, fecha = DIAS[ahora.weekday()], ahora.strftime("%Y-%m-%d")
    t = ahora.hour * 60 + ahora.minute
    for f in cfg.get("franjas", []):
        toca = f.get("fecha") == fecha if "fecha" in f else dia in f.get("dias", [])
        if toca and minutos(f.get("desde", "14:00")) <= t < minutos(f.get("hasta", "24:00")):
            return f
    return None


def consultar(clave, origen, destino):
    cuerpo = {
        "origin": {"address": origen},
        "destination": {"address": destino},
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(cuerpo).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": clave,
            "X-Goog-FieldMask": "routes.duration,routes.staticDuration,routes.distanceMeters",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        ruta = json.load(r)["routes"][0]
    seg = lambda s: round(int(s.rstrip("s")) / 60, 1)
    return seg(ruta["duration"]), seg(ruta["staticDuration"]), round(ruta["distanceMeters"] / 1000, 1)


def main():
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    ahora = datetime.now(ZoneInfo(cfg.get("zona", "Europe/Madrid")))
    if os.environ.get("FORZAR"):  # prueba manual desde GitHub: mide aunque no toque
        franja = {"sentido": os.environ.get("SENTIDO") or "bajada"}
    else:
        franja = franja_activa(cfg, ahora)
    if not franja:
        print(f"{ahora:%a %H:%M}: hoy no toca medir")
        return
    sentido = franja.get("sentido", "bajada")
    casa, veraneo = cfg["casa"], cfg["veraneo"]
    origen, destino = (veraneo, casa) if sentido == "bajada" else (casa, veraneo)

    clave = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not clave:
        sys.exit("Falta el secreto GOOGLE_MAPS_API_KEY")
    try:
        con, sin, km = consultar(clave, origen, destino)
    except Exception as e:
        sys.exit(f"Error al consultar Google: {e}")

    ruta = RAIZ / "data.csv"
    nuevo = not ruta.exists()
    with open(ruta, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["fecha_hora", "sentido", "minutos", "minutos_sin_trafico", "km"])
        w.writerow([ahora.strftime("%Y-%m-%d %H:%M"), sentido, con, sin, km])
    print(f"{ahora:%a %H:%M} {sentido} {origen} -> {destino}: {con} min (sin tráfico {sin})")


if __name__ == "__main__":
    main()
