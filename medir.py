#!/usr/bin/env python3
"""Hace una medición con la API de rutas de Google si ahora toca según config.json
y la añade a data.csv. Lo ejecuta GitHub Actions cada 20 minutos (solo stdlib).
Horario semanal fijo: se mide la Cerdanya todos los días de 8:00 a 24:00 (sentido principal cada 20 min, el otro cada hora). Más una petición puntual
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


# Horario SEMANAL FIJO: no se lee de config.json, así nadie puede aumentar las consultas desde los ajustes.
# Se mide cada día de 8:00 a 24:00. Para cada día: (sentido, tipo de día, minutos entre mediciones).
# El sentido principal va cada 20 min; el otro, cada hora.
# Tipos: fijo = viernes (subida) y domingo (bajada) de siempre; sabado = sábado y subida del domingo; semana = lunes a jueves y bajada del viernes;
# otro = los sentidos secundarios de viernes y domingo.
SEMANA = {
    "lunes": [("bajada", "semana", 60), ("subida", "semana", 60)],
    "martes": [("bajada", "semana", 60), ("subida", "semana", 60)],
    "miercoles": [("bajada", "semana", 60), ("subida", "semana", 60)],
    "jueves": [("bajada", "semana", 60), ("subida", "semana", 60)],
    "viernes": [("subida", "fijo", 20), ("bajada", "otro", 60)],
    "sabado": [("subida", "sabado", 20), ("bajada", "sabado", 60)],
    "domingo": [("bajada", "fijo", 20), ("subida", "otro", 60)],
}
DESDE_SEMANA, HASTA_SEMANA = "08:00", "24:00"
MAX_POR_DIA = 450  # tope duro al día (con una sola zona activa se usan unas 64; el margen permite reactivar zonas)
MAX_POR_MES = 4500  # tope duro al mes, por debajo del cupo gratuito de Google (5.000)
COLUMNAS = ["fecha_hora", "sentido", "minutos", "minutos_sin_trafico", "km", "ruta", "tipo", "zona"]
HUECO_MIN = 20  # minutos: se mide una vez por hueco (14:00-14:20, 14:20-14:40...), llegue el disparo cuando llegue
HUECO_MANANA = 60  # huecos de una hora (sentido secundario y días de poco tráfico)
LIMITE_MANANA = 30  # en huecos de una hora solo se acepta un disparo tardío hasta el minuto 30


def tareas_activas(cfg, ahora):
    """Lista de mediciones que tocan ahora: cada una con sentido, tipo, hueco (minutos) y, a veces, zonas."""
    dia, fecha = DIAS[ahora.weekday()], ahora.strftime("%Y-%m-%d")
    t = ahora.hour * 60 + ahora.minute
    # Días añadidos a mano desde la página (calendario): sustituyen al horario semanal ese día.
    for e in cfg.get("dias_extra", []):
        if e.get("fecha") == fecha and minutos(e.get("desde", "00:00")) <= t < minutos(e.get("hasta", "24:00")):
            # Campos opcionales: "tipo", "zonas" (lista de ids) y "cada" (minutos entre mediciones).
            cada = int(e.get("cada", HUECO_MIN))
            if cada >= HUECO_MANANA and ahora.minute >= LIMITE_MANANA:
                return []
            return [{"sentido": e.get("sentido", "bajada"), "tipo": e.get("tipo", "extra"), "zonas": e.get("zonas"), "hueco": cada}]
    hoy = cfg.get("hoy")  # formato antiguo de "medir hoy"
    if hoy and hoy.get("fecha") == fecha and t >= minutos(hoy.get("desde", "00:00")):
        return [{"sentido": hoy.get("sentido", "bajada"), "tipo": "extra", "hueco": HUECO_MIN}]
    tareas = []
    if minutos(DESDE_SEMANA) <= t < minutos(HASTA_SEMANA):
        for sentido, tipo, cada in SEMANA[dia]:
            if cada >= HUECO_MANANA and ahora.minute >= LIMITE_MANANA:
                continue
            tareas.append({"sentido": sentido, "tipo": tipo, "hueco": cada})
    return tareas


def ultima_medicion(sentido=None):
    """Fecha y hora de la última medición real, del sentido indicado (las pruebas manuales no cuentan)."""
    ruta = RAIZ / "data.csv"
    if not ruta.exists():
        return None
    for l in reversed(ruta.read_text(encoding="utf-8").splitlines()[1:]):
        c = l.split(",")
        if not l.strip() or (len(c) > 6 and c[6] == "prueba") or (sentido and c[1:2] != [sentido]):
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
        tareas = [{"sentido": os.environ.get("SENTIDO") or "bajada", "tipo": "prueba", "hueco": HUECO_MIN}]
    else:
        tareas = tareas_activas(cfg, ahora)
    if not tareas:
        print(f"{ahora:%a %H:%M}: hoy no toca medir")
        return
    fecha, mes = ahora.strftime("%Y-%m-%d"), ahora.strftime("%Y-%m")
    destino = cfg.get("destino") or cfg["casa"]
    clave = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not clave:
        sys.exit("Falta el secreto GOOGLE_MAPS_API_KEY")
    hubo_exito, fallo = False, ""
    for tarea in tareas:
        usadas_dia, usadas_mes = consultas(fecha), consultas(mes)
        if usadas_dia >= MAX_POR_DIA or usadas_mes >= MAX_POR_MES:
            print(f"{ahora:%a %H:%M}: tope alcanzado (hoy {usadas_dia}/{MAX_POR_DIA}, este mes {usadas_mes}/{MAX_POR_MES})")
            return
        sentido, tipo = tarea.get("sentido", "bajada"), tarea.get("tipo", "fijo")
        if not os.environ.get("FORZAR") and hueco_ocupado(ahora, ultima_medicion(sentido), tarea.get("hueco", HUECO_MIN)):
            print(f"{ahora:%a %H:%M} {sentido}: ya hay una medición en este hueco")
            continue
        zonas_a_medir = zonas_cfg(cfg)
        if tarea.get("zonas"):
            zonas_a_medir = [z for z in zonas_a_medir if z["id"] in tarea["zonas"]]
        filas, avisos = [], []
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
                fallo = avisos[0]
            continue
        hubo_exito = True
        guarda(filas)
    if fallo and not hubo_exito:
        sys.exit("No se pudo medir ninguna zona: " + fallo)


def guarda(filas):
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
