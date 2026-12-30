#!/usr/bin/env python3
"""Hace una medición con la API de rutas de Google si ahora toca según config.json
y la añade a data.csv. Lo ejecuta GitHub Actions cada 20 minutos (solo stdlib).
Horario fijo: viernes (subida) y domingo (bajada), 10:00-14:00 cada hora y 14:00-24:00 cada 20 min. Más una petición puntual
"hoy" en config.json que solo vale el mismo día. Mide varias zonas (config.json: "zonas") hacia el mismo destino. Topes duros: 450 consultas al día y 4.500 al mes.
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
MAX_POR_DIA = 450  # tope duro al día (9 zonas x 48 mediciones, de 8 a 24 h cada 20 min)
MAX_POR_MES = 4500  # tope duro al mes, por debajo del cupo gratuito de Google (5.000)
COLUMNAS = ["fecha_hora", "sentido", "minutos", "minutos_sin_trafico", "km", "ruta", "tipo", "zona"]
HUECO_MIN = 20  # minutos: se mide una vez por hueco (14:00-14:20, 14:20-14:40...), llegue el disparo cuando llegue
HUECO_MANANA = 60  # por la mañana (10-14 h) de viernes y domingo, un hueco por hora
LIMITE_MANANA = 30  # por la mañana solo se acepta un disparo tardío hasta el minuto 30 de la hora


def franja_activa(cfg, ahora):
    """Devuelve la franja que toca ahora (horario fijo o petición de 'medir hoy'), o None."""
    dia, fecha = DIAS[ahora.weekday()], ahora.strftime("%Y-%m-%d")
    t = ahora.hour * 60 + ahora.minute
    # Días añadidos a mano desde la página (calendario): solo valen el mismo día, hasta las 24:00.
    for e in cfg.get("dias_extra", []):
        if e.get("fecha") == fecha and minutos(e.get("desde", "00:00")) <= t < minutos(e.get("hasta", "24:00")):
            # Campos opcionales de un día añadido: "tipo" (p. ej. "semana" o "sabado"), "zonas" (lista de ids) y "cada" (minutos entre mediciones).
            cada = int(e.get("cada", HUECO_MIN))
            if cada >= HUECO_MANANA and ahora.minute >= LIMITE_MANANA:
                return None  # medición horaria: solo se acepta en la primera media hora
            return {"sentido": e.get("sentido", "bajada"), "tipo": e.get("tipo", "extra"), "zonas": e.get("zonas"), "hueco": cada}
    hoy = cfg.get("hoy")  # formato antiguo de "medir hoy"
    if hoy and hoy.get("fecha") == fecha and t >= minutos(hoy.get("desde", "00:00")):
        return {"sentido": hoy.get("sentido", "bajada"), "tipo": "extra"}
    for f in FRANJAS:
        if dia in f["dias"] and minutos(f["desde"]) <= t < minutos(f["hasta"]):
            return f
        # Mañana de viernes y domingo: una sola medición por hora (10, 11, 12 y 13 h).
        if dia in f["dias"] and 600 <= t < minutos(f["desde"]) and ahora.minute < LIMITE_MANANA:
            return {**f, "hueco": HUECO_MANANA}
    return None


def ultima_medicion():
    """Fecha y hora de la última medición real (las pruebas manuales no cuentan)."""
    ruta = RAIZ / "data.csv"
    if not ruta.exists():
        return None
    for l in reversed(ruta.read_text(encoding="utf-8").splitlines()[1:]):
        c = l.split(",")
        if not l.strip() or (len(c) > 6 and c[6] == "prueba"):
            continue
        try:
            return datetime.strptime(c[0], "%Y-%m-%d %H:%M")
        except ValueError:
            return None
    return None


def hueco_ocupado(ahora, ult, hueco):
    """True si ya hay una medición en el hueco actual (p. ej. 14:40-15:00)."""
    t = ahora.hour * 60 + ahora.minute
    inicio = t - t % hueco
    return bool(ult and ult.date() == ahora.date() and ult.hour * 60 + ult.minute >= inicio)


def consultas(prefijo):
    """Número de mediciones (= consultas a Google) guardadas cuya fecha empieza por el prefijo."""
    ruta = RAIZ / "data.csv"
    if not ruta.exists():
        return 0
    return sum(1 for l in ruta.read_text(encoding="utf-8").splitlines()[1:] if l.startswith(prefijo))


def zonas_cfg(cfg):
    """Zonas a medir. Si config.json no tiene 'zonas', solo la Cerdanya (formato antiguo con 'veraneo')."""
    z = cfg.get("zonas") or [{"id": "cerdanya", "nombre": "Cerdanya", "origen": cfg.get("veraneo", "Bolvir, Girona")}]
    return [x for x in z if x.get("activa", True)]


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
    ahora = datetime.now(ZoneInfo(cfg.get("huso_horario") or cfg.get("zona", "Europe/Madrid")))
    if os.environ.get("FORZAR"):  # prueba manual desde GitHub: mide aunque no toque
        franja = {"sentido": os.environ.get("SENTIDO") or "bajada", "tipo": "prueba"}
    else:
        franja = franja_activa(cfg, ahora)
    if not franja:
        print(f"{ahora:%a %H:%M}: hoy no toca medir")
        return
    fecha, mes = ahora.strftime("%Y-%m-%d"), ahora.strftime("%Y-%m")
    usadas_dia, usadas_mes = consultas(fecha), consultas(mes)
    if usadas_dia >= MAX_POR_DIA or usadas_mes >= MAX_POR_MES:
        print(f"{ahora:%a %H:%M}: tope alcanzado (hoy {usadas_dia}/{MAX_POR_DIA}, este mes {usadas_mes}/{MAX_POR_MES})")
        return
    if not os.environ.get("FORZAR"):
        if hueco_ocupado(ahora, ultima_medicion(), franja.get("hueco", HUECO_MIN)):
            print(f"{ahora:%a %H:%M}: ya hay una medición en este hueco")
            return
    sentido = franja.get("sentido", "bajada")
    tipo = franja.get("tipo", "fijo")  # fijo = viernes/domingo habituales; extra = día añadido a mano
    destino = cfg.get("destino") or cfg["casa"]
    clave = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not clave:
        sys.exit("Falta el secreto GOOGLE_MAPS_API_KEY")

    filas, avisos = [], []
    zonas_a_medir = zonas_cfg(cfg)
    if franja.get("zonas"):
        zonas_a_medir = [z for z in zonas_a_medir if z["id"] in franja["zonas"]]
    for z in zonas_a_medir:
        if usadas_dia + len(filas) >= MAX_POR_DIA or usadas_mes + len(filas) >= MAX_POR_MES:
            avisos.append("tope alcanzado, se omiten las zonas restantes")
            break
        origen, fin = (z["origen"], destino) if sentido == "bajada" else (destino, z["origen"])
        try:
            con, sin, km, desc = consultar(clave, origen, fin)
        except Exception as e:
            avisos.append(f"{z['id']}: error al consultar Google: {e}")
            continue
        filas.append([ahora.strftime("%Y-%m-%d %H:%M"), sentido, con, sin, km, desc, tipo, z["id"]])
        print(f"{ahora:%a %H:%M} {z['id']} {sentido}: {con} min (sin tráfico {sin}) ruta: {desc or '?'}")
    for a in avisos:
        print("Aviso:", a)
    if not filas:
        if avisos and "tope" not in avisos[0]:
            sys.exit("No se pudo medir ninguna zona")
        return

    ruta = RAIZ / "data.csv"
    nuevo = not ruta.exists() or ruta.stat().st_size == 0  # sin cabecera si el archivo está vacío
    if not nuevo:  # amplía la cabecera antigua con las columnas que falten (también arregla finales de línea de Windows)
        t = ruta.read_text(encoding="utf-8").replace("\r\n", "\n")
        cab, _, resto = t.partition("\n")
        campos = cab.split(",")
        if campos == COLUMNAS[: len(campos)] and len(campos) < len(COLUMNAS):
            ruta.write_text(",".join(COLUMNAS) + "\n" + resto, encoding="utf-8")
    with open(ruta, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(COLUMNAS)
        w.writerows(filas)


if __name__ == "__main__":
    main()
