#!/usr/bin/env python3
"""Hace una medición con la API de rutas de Google si ahora toca según config.json
y la añade a data.csv. Lo ejecuta GitHub Actions cada 15 minutos (solo stdlib).
Horario fijo: viernes (subida) y domingo (bajada), 14:00-24:00. Más una petición puntual
"hoy" en config.json que solo vale el mismo día. Tope duro: 70 consultas al día.
Guarda también la descripción de la ruta que elige Google (p. ej. por qué carretera va)."""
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


# Horario FIJO: no se lee de config.json, así nadie puede aumentar las consultas desde los ajustes.
FRANJAS = [
    {"dias": ["viernes"], "sentido": "subida", "desde": "14:00", "hasta": "24:00"},
    {"dias": ["domingo"], "sentido": "bajada", "desde": "14:00", "hasta": "24:00"},
]
MAX_POR_DIA = 70  # tope duro de consultas al día, pase lo que pase
MIN_ENTRE_MEDICIONES = 10  # minutos; evita duplicados si coinciden dos disparadores


def franja_activa(cfg, ahora):
    """Devuelve la franja que toca ahora (horario fijo o petición de 'medir hoy'), o None."""
    dia, fecha = DIAS[ahora.weekday()], ahora.strftime("%Y-%m-%d")
    t = ahora.hour * 60 + ahora.minute
    # Días añadidos a mano desde la página (calendario): solo valen el mismo día, hasta las 24:00.
    for e in cfg.get("dias_extra", []):
        if e.get("fecha") == fecha and t >= minutos(e.get("desde", "00:00")):
            return {"sentido": e.get("sentido", "bajada"), "tipo": "extra"}
    hoy = cfg.get("hoy")  # formato antiguo de "medir hoy"
    if hoy and hoy.get("fecha") == fecha and t >= minutos(hoy.get("desde", "00:00")):
        return {"sentido": hoy.get("sentido", "bajada"), "tipo": "extra"}
    for f in FRANJAS:
        if dia in f["dias"] and minutos(f["desde"]) <= t < minutos(f["hasta"]):
            return f
    return None


def ultima_medicion():
    ruta = RAIZ / "data.csv"
    if not ruta.exists():
        return None
    filas = [l for l in ruta.read_text(encoding="utf-8").splitlines()[1:] if l.strip()]
    try:
        return datetime.strptime(filas[-1].split(",")[0], "%Y-%m-%d %H:%M") if filas else None
    except ValueError:
        return None


def consultas_hoy(fecha):
    ruta = RAIZ / "data.csv"
    if not ruta.exists():
        return 0
    return sum(1 for l in ruta.read_text(encoding="utf-8").splitlines()[1:] if l.startswith(fecha))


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
            "X-Goog-FieldMask": "routes.duration,routes.staticDuration,routes.distanceMeters,routes.description",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        ruta = json.load(r)["routes"][0]
    seg = lambda s: round(int(s.rstrip("s")) / 60, 1)
    desc = str(ruta.get("description", "")).replace(",", ";").replace("\n", " ").strip()  # sin comas: va en un CSV
    return seg(ruta["duration"]), seg(ruta["staticDuration"]), round(ruta["distanceMeters"] / 1000, 1), desc


def main():
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    ahora = datetime.now(ZoneInfo(cfg.get("zona", "Europe/Madrid")))
    if os.environ.get("FORZAR"):  # prueba manual desde GitHub: mide aunque no toque
        franja = {"sentido": os.environ.get("SENTIDO") or "bajada", "tipo": "prueba"}
    else:
        franja = franja_activa(cfg, ahora)
    if not franja:
        print(f"{ahora:%a %H:%M}: hoy no toca medir")
        return
    if consultas_hoy(ahora.strftime("%Y-%m-%d")) >= MAX_POR_DIA:
        print(f"{ahora:%a %H:%M}: tope diario de {MAX_POR_DIA} consultas alcanzado")
        return
    if not os.environ.get("FORZAR"):
        ult = ultima_medicion()
        if ult and 0 <= (ahora.replace(tzinfo=None) - ult).total_seconds() < MIN_ENTRE_MEDICIONES * 60:
            print(f"{ahora:%a %H:%M}: ya se midió hace menos de {MIN_ENTRE_MEDICIONES} min")
            return
    sentido = franja.get("sentido", "bajada")
    tipo = franja.get("tipo", "fijo")  # fijo = viernes/domingo habituales; extra = día añadido a mano
    casa, veraneo = cfg["casa"], cfg["veraneo"]
    origen, destino = (veraneo, casa) if sentido == "bajada" else (casa, veraneo)

    clave = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not clave:
        sys.exit("Falta el secreto GOOGLE_MAPS_API_KEY")
    try:
        con, sin, km, desc = consultar(clave, origen, destino)
    except Exception as e:
        sys.exit(f"Error al consultar Google: {e}")

    ruta = RAIZ / "data.csv"
    CAB = "fecha_hora,sentido,minutos,minutos_sin_trafico,km,ruta,tipo"
    nuevo = not ruta.exists() or ruta.stat().st_size == 0  # sin cabecera si el archivo está vacío
    if not nuevo:  # si la cabecera es antigua (sin columna ruta), la ampliamos; también arregla finales de línea de Windows
        t = ruta.read_text(encoding="utf-8").replace("\r\n", "\n")
        cab, _, resto = t.partition("\n")
        if "tipo" not in cab:
            n = cab.count(",")
            if n == 4:  # cabecera de 5 columnas
                ruta.write_text(CAB + "\n" + resto, encoding="utf-8")
            elif n == 5 and "ruta" in cab:  # cabecera de 6 columnas
                ruta.write_text(cab + ",tipo\n" + resto, encoding="utf-8")
    with open(ruta, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(CAB.split(","))
        w.writerow([ahora.strftime("%Y-%m-%d %H:%M"), sentido, con, sin, km, desc, tipo])
    print(f"{ahora:%a %H:%M} {sentido} {origen} -> {destino}: {con} min (sin tráfico {sin}) ruta: {desc or '?'}")


if __name__ == "__main__":
    main()
