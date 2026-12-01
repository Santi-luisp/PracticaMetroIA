import heapq
import json
import math
from pathlib import Path

RUTA_JSON = Path(__file__).resolve().parent.parent / "data" / "red_metrorrey.json"
with open(RUTA_JSON, "r", encoding="utf-8") as f:
    DATOS = json.load(f)

LINEAS: dict[str, list[str]] = DATOS["lineas"]
TRANSBORDOS: dict[str, float] = DATOS["transbordos"]
ESTACIONES: dict[str, dict] = DATOS["estaciones"]
PARAMETROS: dict[str, float] = DATOS["parametros"]
TRAMOS: list[dict] = DATOS["tramos"]


def _construir_grafo() -> dict[str, list[dict]]:
    grafo: dict[str, list[dict]] = {est: [] for est in ESTACIONES}
    for t in TRAMOS:
        base = {"linea": t["linea"], "tiempo": float(t["tiempo_base_min"]), "distancia": float(t["distancia_km"])}
        grafo[t["origen"]].append({"vecino": t["destino"], **base})
        grafo[t["destino"]].append({"vecino": t["origen"], **base})
    return grafo


GRAFO = _construir_grafo()


def obtener_estaciones() -> list[str]:
    return list(ESTACIONES.keys())


def _distancia_km(est1: str, est2: str) -> float:
    e1, e2 = ESTACIONES[est1], ESTACIONES[est2]
    r_tierra = 6371.0
    p1, p2 = math.radians(e1["lat"]), math.radians(e2["lat"])
    dp = math.radians(e2["lat"] - e1["lat"])
    dl = math.radians(e2["lon"] - e1["lon"])
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r_tierra * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def estacion_accesible_mas_cercana(estacion: str) -> str:
    """Devuelve la propia estación si es accesible, o la estación accesible más cercana."""
    if ESTACIONES[estacion]["accesible"]:
        return estacion
    accesibles = [e for e, info in ESTACIONES.items() if info["accesible"]]
    return min(accesibles, key=lambda e: _distancia_km(estacion, e))


def heuristica(actual: str, destino: str) -> float:
    """Heurística admisible h(n) en minutos usando distancia Haversine y velocidad máxima."""
    return (_distancia_km(actual, destino) / PARAMETROS["velocidad_max_kmh"]) * 60.0


def calcular_ruta_a_estrella(origen: str, destino: str, criterios: dict | None = None) -> dict:
    criterios = criterios or {}
    lluvia = criterios.get("clima") == "Lluvia / Mal tiempo"
    evitar_sub = bool(criterios.get("evitar_subterraneas", False))
    mov_red = bool(criterios.get("movilidad_reducida", False))

    origen_ef = estacion_accesible_mas_cercana(origen) if mov_red else origen
    destino_ef = estacion_accesible_mas_cercana(destino) if mov_red else destino

    if origen_ef == destino_ef:
        return {
            "camino": [origen_ef],
            "origen_efectivo": origen_ef,
            "destino_efectivo": destino_ef,
            "tiempo_real": 0.0,
            "coste_interno": 0.0,
            "transbordos": 0,
            "nodos_explorados": 1,
            "eventos_transbordo": set(),
            "distancia_total_km": 0.0,
            "distancia_recta_km": 0.0,
            "heuristica_inicial_min": 0.0,
            "espera_inicial_min": 0.0,
        }

    espera_ini = PARAMETROS["espera_hora_punta_min"] if criterios.get("es_hora_punta") else PARAMETROS["espera_hora_valle_min"]
    if criterios.get("es_hora_punta"):
        espera_ini += 4.0
    pen_clima = PARAMETROS["penalizacion_clima_elevada_min"] * 0.35 if lluvia else 0.0
    pen_acc = max(PARAMETROS["penalizacion_no_accesible_min"], 500.0) if mov_red else 0.0
    pen_sub = 60.0 if evitar_sub else 0.0
    h_inicial = heuristica(origen_ef, destino_ef)
    dist_recta = _distancia_km(origen_ef, destino_ef)

    abierta = [(espera_ini + h_inicial, espera_ini, espera_ini, 0.0, origen_ef, [origen_ef], 0, None, frozenset())]
    mejor_g: dict[tuple[str, str | None], float] = {(origen_ef, None): espera_ini}
    cerrada: set[tuple[str, str | None]] = set()
    explorados = 0

    while abierta:
        _, g_act, t_act, dist_act, actual, camino, trans, linea_act, est_trans = heapq.heappop(abierta)
        estado = (actual, linea_act)
        if g_act > mejor_g.get(estado, float("inf")) or estado in cerrada:
            continue

        cerrada.add(estado)
        explorados += 1

        if actual == destino_ef:
            return {
                "camino": camino,
                "origen_efectivo": origen_ef,
                "destino_efectivo": destino_ef,
                "tiempo_real": round(t_act, 2),
                "coste_interno": round(g_act, 2),
                "transbordos": trans,
                "nodos_explorados": explorados,
                "eventos_transbordo": set(est_trans),
                "distancia_total_km": round(dist_act, 2),
                "distancia_recta_km": round(dist_recta, 2),
                "heuristica_inicial_min": round(h_inicial, 2),
                "espera_inicial_min": round(espera_ini, 2),
            }

        for arista in GRAFO.get(actual, []):
            vecino = arista["vecino"]
            if vecino in camino:
                continue

            cambio = linea_act is not None and arista["linea"] != linea_act and actual in TRANSBORDOS
            t_tramo = arista["tiempo"] + (TRANSBORDOS[actual] if cambio else 0.0)
            if not ESTACIONES[vecino]["subterranea"]:
                t_tramo += pen_clima

            # En movilidad reducida se exige accesibilidad en el transbordo (al cambiar de tren) y en el destino
            pen_pref = (pen_sub if evitar_sub and ESTACIONES[vecino]["subterranea"] else 0.0) + (
                pen_acc if mov_red and ((cambio and not ESTACIONES[actual]["accesible"]) or (vecino == destino_ef and not ESTACIONES[vecino]["accesible"])) else 0.0
            )
            nuevo_t = t_act + t_tramo
            nuevo_g = g_act + t_tramo + pen_pref
            nueva_dist = dist_act + arista['distancia']
            nuevo_estado = (vecino, arista["linea"])

            if nuevo_g < mejor_g.get(nuevo_estado, float("inf")):
                mejor_g[nuevo_estado] = nuevo_g
                cerrada.discard(nuevo_estado)
                f_vec = nuevo_g + heuristica(vecino, destino_ef)
                heapq.heappush(
                    abierta,
                    (
                        f_vec,
                        nuevo_g,
                        nuevo_t,
                        nueva_dist,
                        vecino,
                        camino + [vecino],
                        trans + (1 if cambio else 0),
                        arista["linea"],
                        est_trans | ({actual} if cambio else set()),
                    ),
                )

    return {
        "camino": [],
        "origen_efectivo": origen_ef,
        "destino_efectivo": destino_ef,
        "tiempo_real": float("inf"),
        "coste_interno": float("inf"),
        "transbordos": 0,
        "nodos_explorados": explorados,
        "eventos_transbordo": set(),
        "distancia_total_km": 0.0,
        "distancia_recta_km": round(dist_recta, 2),
        "heuristica_inicial_min": round(h_inicial, 2),
        "espera_inicial_min": round(espera_ini, 2),
    }
