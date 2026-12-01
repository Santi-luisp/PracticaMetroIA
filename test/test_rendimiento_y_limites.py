import sys
from pathlib import Path
import time

# Añadir la carpeta src al path por seguridad si no se usara el Sources Root de PyCharm
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

import a_estrella
from a_estrella import calcular_ruta_a_estrella


def test_origen_igual_destino():
    """Caso límite: Origen y destino idénticos."""
    origen = "Universidad"
    destino = "Universidad"

    resultado = calcular_ruta_a_estrella(origen, destino)

    assert resultado is not None
    assert resultado["tiempo_real"] == 0.0
    assert resultado["camino"] == ["Universidad"]
    assert resultado["transbordos"] == 0
    assert resultado["nodos_explorados"] == 1


def test_trayecto_con_transbordo():
    """Caso clave: Trayecto cruzando de L1 a L3 por transbordo oficial."""
    origen = "Talleres"
    destino = "Hospital Metropolitano"

    resultado = calcular_ruta_a_estrella(origen, destino)

    assert resultado["camino"][0] == origen
    assert resultado["camino"][-1] == destino
    assert resultado["transbordos"] > 0

    transbordos_oficiales = {"Cuauhtémoc", "General I. Zaragoza", "Félix U. Gómez"}
    pasa_transbordo = any(est in transbordos_oficiales for est in resultado["camino"])
    assert pasa_transbordo, "Debe pasar obligatoriamente por un punto de transbordo oficial"


def test_comparativa_rendimiento_a_estrella_vs_dijkstra():
    """Comparativa empírica para la memoria: Nodos expandidos A* frente a Dijkstra (h=0)."""
    origen = "Talleres"
    destino = "Exposición"

    # 1. Ejecución con A* (Heurística activa)
    t0 = time.perf_counter()
    res_a = calcular_ruta_a_estrella(origen, destino)
    t_a = (time.perf_counter() - t0) * 1000

    # 2. Simulación de Dijkstra (Forzando la heurística a 0)
    heuristica_original = a_estrella.heuristica
    a_estrella.heuristica = lambda a, b: 0.0

    t0 = time.perf_counter()
    res_dijkstra = calcular_ruta_a_estrella(origen, destino)
    t_dijkstra = (time.perf_counter() - t0) * 1000

    # Restaurar heurística original
    a_estrella.heuristica = heuristica_original

    # Mostrar métricas en la consola de PyCharm
    print(f"\n--- COMPARATIVA DE RENDIMIENTO ({origen} -> {destino}) ---")
    print(f"A*       -> Nodos explorados: {res_a['nodos_explorados']} | Tiempo: {t_a:.2f} ms")
    print(f"Dijkstra -> Nodos explorados: {res_dijkstra['nodos_explorados']} | Tiempo: {t_dijkstra:.2f} ms")
    print(f"Ahorro de nodos con A*: {res_dijkstra['nodos_explorados'] - res_a['nodos_explorados']} nodos\n")

    # Comprobaciones teóricas exigidas por la asignatura
    assert res_a["nodos_explorados"] <= res_dijkstra[
        "nodos_explorados"], "A* debe explorar menos o igual número de nodos"
    assert res_a["tiempo_real"] == res_dijkstra["tiempo_real"], "El coste óptimo de la ruta debe ser idéntico"
