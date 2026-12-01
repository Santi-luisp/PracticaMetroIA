import json
import urllib.request
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import streamlit as st
try:
    import folium
    from streamlit_folium import st_folium
    FOLIUM_DISPONIBLE = True
except ImportError:
    FOLIUM_DISPONIBLE = False

from a_estrella import ESTACIONES, LINEAS, TRANSBORDOS, calcular_ruta_a_estrella, obtener_estaciones

FIG_SIZE = (10.5, 7.2)
FIG_DPI = 200
MAPA_ANCHO_PX = 780

FRANJAS_HORARIAS = {
    "06:00 - 09:30 (Hora punta)": True,
    "09:31 - 13:30 (Hora valle)": False,
    "13:31 - 17:00 (Hora valle)": False,
    "17:01 - 20:30 (Hora punta)": True,
    "20:31 - 23:30 (Hora valle)": False,
}
HORAS_FRANJA = {
    "06:00 - 09:30 (Hora punta)": range(6,10),
    "09:31 - 13:30 (Hora valle)": range(10,14),
    "13:31 - 17:00 (Hora valle)": range(14,18),
    "17:01 - 20:30 (Hora punta)": range(17,21),
    "20:31 - 23:30 (Hora valle)": range(21,24),
}

POS_ETIQUETAS = {
    "Cuauhtémoc": (-14, -14, "right"),
    "Félix U. Gómez": (14, -14, "left"),
    "General I. Zaragoza": (-14, 16, "right"),
}

st.set_page_config(page_title="Metrorrey - Ruta Óptima A*", layout="wide", initial_sidebar_state="expanded")
def _describir_wmo(codigo: int, precipitacion: float) -> tuple[str, bool]:
    """Traduce el código WMO de Open-Meteo e indica si corresponde a mal tiempo."""
    if precipitacion > 0 or codigo >= 51:
        if codigo >= 95:
            return "Tormenta", True
        if codigo >= 80:
            return "Chubascos", True
        if codigo >= 61:
            return "Lluvia", True
        return "Llovizna / Precipitación", True
    if codigo in {45, 48}:
        return "Niebla", False
    if codigo in {1, 2, 3}:
        return "Nublado", False
    return "Despejado", False


@st.cache_data(ttl=600)
def obtener_prevision_monterrey() -> dict | None:
    """Obtiene la previsión horaria de hoy en Monterrey mediante Open-Meteo (sin API key)."""
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=25.6866&longitude=-100.3161"
        "&hourly=temperature_2m,precipitation,weather_code"
        "&forecast_days=1&timezone=America%2FMonterrey"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Metrorrey-AStar-UPM/1.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            return json.loads(resp.read().decode("utf-8"))["hourly"]
    except Exception:
        return None


def _clima_para_franja(prevision: dict, franja: str) -> dict:
    horas = [h for h in HORAS_FRANJA[franja] if h < len(prevision["temperature_2m"])]
    temp = sum(prevision["temperature_2m"][h] for h in horas) / len(horas)
    prec = max(prevision["precipitation"][h] for h in horas)
    cod = max(prevision["weather_code"][h] for h in horas)
    desc, mal_tiempo = _describir_wmo(cod, prec)
    return {
        "temp": temp,
        "descripcion": desc,
        "clima_app": "Lluvia / Mal tiempo" if mal_tiempo else "Normal",
    }

def _color_estacion(info: dict) -> str:
    if info["subterranea"] and info["accesible"]:
        return "#8B5CF6"
    if info["subterranea"]:
        return "#4B5563"
    if info["accesible"]:
        return "#38BDF8"
    return "#FFFFFF"


def _offset_etiqueta(est: str) -> tuple[float, float, str]:
    if est in POS_ETIQUETAS:
        return POS_ETIQUETAS[est]
    if est in LINEAS["L2"] or est in {"Talleres", "San Bernabé", "Unidad Modelo", "Aztlán", "Penitenciaría", "Alfonso Reyes", "Mitras", "Simón Bolívar"}:
        return (-12, 0, "right")
    if est in {"Hospital", "Edison", "Central", "Del Golfo", "Parque Fundidora", "Y Griega", "Eloy Cavazos", "Lerdo de Tejada", "Exposición"}:
        return (0, 18, "center")
    return (12, 0, "left")


def mostrar_mapa(camino: list[str] | None = None):
    fig, ax = plt.subplots(figsize=FIG_SIZE, dpi=FIG_DPI)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    colores_linea = {"L1": "#F5B800", "L2": "#16A34A", "L3": "#EF4444"}
    for linea, estaciones_linea in LINEAS.items():
        ax.plot(
            [ESTACIONES[e]["x"] for e in estaciones_linea],
            [ESTACIONES[e]["y"] for e in estaciones_linea],
            color=colores_linea[linea],
            linewidth=5.5,
            solid_capstyle="round",
            solid_joinstyle="round",
            zorder=2,
        )

    if camino and len(camino) > 1:
        ax.plot(
            [ESTACIONES[e]["x"] for e in camino],
            [ESTACIONES[e]["y"] for e in camino],
            color="#2563EB",
            linewidth=11,
            alpha=0.45,
            solid_capstyle="round",
            solid_joinstyle="round",
            zorder=3,
        )

    for est, info in ESTACIONES.items():
        es_trans = est in TRANSBORDOS
        ax.scatter(
            info["x"],
            info["y"],
            s=145 if es_trans else 75,
            facecolor=_color_estacion(info),
            edgecolor="#111827",
            linewidth=2.5 if es_trans else 1.4,
            zorder=5,
        )
        dx, dy, ha = _offset_etiqueta(est)
        ax.text(
            info["x"] + dx,
            info["y"] + dy,
            est,
            fontsize=8.2,
            ha=ha,
            va="center",
            color="#111827",
            fontweight="bold" if es_trans else "normal",
            zorder=6,
        )

    ax.set_xlim(220, 1020)
    ax.set_ylim(170, 840)
    ax.invert_yaxis()
    ax.axis("off")

    leyenda = [
        Line2D([0], [0], color="#F5B800", lw=4, label="Línea 1 (Amarilla)"),
        Line2D([0], [0], color="#16A34A", lw=4, label="Línea 2 (Verde)"),
        Line2D([0], [0], color="#EF4444", lw=4, label="Línea 3 (Roja)"),
        Line2D([0], [0], color="#2563EB", lw=7, alpha=0.45, label="Ruta óptima A*"),
        Line2D([0], [0], marker="o", color="w", label="Normal (Elevada)", markerfacecolor="#FFFFFF", markeredgecolor="#111827", markersize=8),
        Line2D([0], [0], marker="o", color="w", label="Accesible (Elevada)", markerfacecolor="#38BDF8", markeredgecolor="#111827", markersize=8),
        Line2D([0], [0], marker="o", color="w", label="Subterránea", markerfacecolor="#4B5563", markeredgecolor="#111827", markersize=8),
        Line2D([0], [0], marker="o", color="w", label="Subterránea + Accesible", markerfacecolor="#8B5CF6", markeredgecolor="#111827", markersize=8),
    ]
    ax.legend(handles=leyenda, loc="lower left", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=8.5)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.97, bottom=0.03)
    st.pyplot(fig, clear_figure=True, width=MAPA_ANCHO_PX)
    plt.close(fig)

def mostrar_mapa_real(camino: list[str] | None = None):
    if not FOLIUM_DISPONIBLE:
        st.warning("Para ver el mapa geográfico real instala: `pip install folium streamlit-folium`.")
        return

    colores_linea = {"L1": "#F5B800", "L2": "#16A34A", "L3": "#EF4444"}
    mapa = folium.Map(location=[25.705, -100.310], zoom_start=12, tiles="OpenStreetMap")

    for linea, estaciones_linea in LINEAS.items():
        coords_linea = [[ESTACIONES[e]["lat"], ESTACIONES[e]["lon"]] for e in estaciones_linea]
        folium.PolyLine(
            coords_linea,
            color=colores_linea[linea],
            weight=5,
            opacity=0.85,
            tooltip=f"Línea {linea[-1]}",
        ).add_to(mapa)

    if camino and len(camino) > 1:
        coords_ruta = [[ESTACIONES[e]["lat"], ESTACIONES[e]["lon"]] for e in camino]
        folium.PolyLine(coords_ruta, color="#2563EB", weight=9, opacity=0.65, tooltip="Ruta óptima A*").add_to(mapa)
        mapa.fit_bounds(coords_ruta, padding=(30, 30))

    for est, info in ESTACIONES.items():
        es_trans = est in TRANSBORDOS
        en_ruta = bool(camino and est in camino)
        etiquetas = [
            "Transbordo" if es_trans else None,
            "Subterránea" if info["subterranea"] else "Elevada",
            "Accesible" if info["accesible"] else "No accesible",
        ]
        detalle = " · ".join(t for t in etiquetas if t)
        folium.CircleMarker(
            location=[info["lat"], info["lon"]],
            radius=8 if es_trans else (7 if en_ruta else 5),
            color="#2563EB" if en_ruta else "#111827",
            weight=2.5 if (es_trans or en_ruta) else 1.5,
            fill=True,
            fill_color=_color_estacion(info),
            fill_opacity=0.95,
            tooltip=f"{est} ({detalle})",
        ).add_to(mapa)

    st_folium(mapa, width=MAPA_ANCHO_PX, height=540, returned_objects=[])


def renderizar_panel_mapas(camino: list[str] | None = None):
    tab_esq, tab_real = st.tabs(["Mapa esquemático", "Mapa geográfico real (GPS)"])
    with tab_esq:
        mostrar_mapa(camino)
    with tab_real:
        mostrar_mapa_real(camino)
estaciones = obtener_estaciones()
st.title("Plano Metrorrey (Líneas 1, 2 y 3) — Búsqueda A*")

with st.sidebar:
    st.header("Seleccionar trayecto")
    origen = st.selectbox("Origen", estaciones, index=estaciones.index("Cuauhtémoc"))
    destino = st.selectbox("Destino", estaciones, index=estaciones.index("Hospital Metropolitano"))

    st.subheader("Criterios")
    franja = st.selectbox("Franja horaria", list(FRANJAS_HORARIAS.keys()))
    usar_clima_vivo = st.checkbox("Previsión real de Monterrey (según franja)")
    idx_clima = 0
    clave_clima = "clima_manual"
    if usar_clima_vivo:
        prevision = obtener_prevision_monterrey()
        if prevision:
            info_clima = _clima_para_franja(prevision, franja)
            idx_clima = 1 if info_clima["clima_app"] == "Lluvia / Mal tiempo" else 0
            clave_clima = f"clima_vivo_{franja}"
            st.caption(
                f"Monterrey ({franja.split(' (')[0]}): **{info_clima['temp']:.1f} °C** · {info_clima['descripcion']} "
                f"(sugerido: **{info_clima['clima_app']}**)"
            )
        else:
            st.warning("No se pudo consultar Open-Meteo. Selecciona el clima manualmente.")
    clima = st.selectbox("Clima", ["Normal", "Lluvia / Mal tiempo"], index=idx_clima, key=clave_clima)
    evitar_sub = st.checkbox("Evitar estaciones subterráneas")
    mov_red = st.checkbox("Ruta accesible (movilidad reducida)")
    calcular = st.button("Calcular ruta óptima", type="primary", use_container_width=True)

st.session_state.setdefault("resultado_ruta", None)
st.session_state.setdefault("trayecto_calculado", None)

if calcular:
    if origen == destino:
        st.warning("Elige un origen y un destino distintos.")
    else:
        st.session_state.resultado_ruta = calcular_ruta_a_estrella(
            origen,
            destino,
            {
                "es_hora_punta": FRANJAS_HORARIAS[franja],
                "clima": clima,
                "evitar_subterraneas": evitar_sub,
                "movilidad_reducida": mov_red,
            },
        )
        st.session_state.trayecto_calculado = (origen, destino)

col_izq, col_der = st.columns([1, 1.55], gap="medium")
res = st.session_state.resultado_ruta
trayecto = st.session_state.trayecto_calculado

if res and trayecto and trayecto[0] != trayecto[1]:
    with col_izq:
        st.subheader("Resultado")
        adaptado = False
        if res.get("origen_efectivo") != trayecto[0]:
            st.info(f"Origen adaptado por accesibilidad: **{trayecto[0]}** → **{res['origen_efectivo']}**")
            adaptado = True
        if res.get("destino_efectivo") != trayecto[1]:
            st.info(f"Destino adaptado por accesibilidad: **{trayecto[1]}** → **{res['destino_efectivo']}**")
            adaptado = True
        if adaptado:
            st.caption(
                "Nota: el tiempo estimado corresponde únicamente al trayecto en metro entre las estaciones accesibles.")

        if res.get("origen_efectivo") == res.get("destino_efectivo"):
            st.warning(f"Ambos extremos convergen en la estación accesible más cercana: **{res['origen_efectivo']}**.")
        else:
            c1, c2 = st.columns(2)
            c1.metric("Tiempo est.", f"{res['tiempo_real']:.1f} min")
            c2.metric("Distancia", f"{res.get('distancia_total_km', 0.0):.2f} km")
            c3, c4 = st.columns(2)
            c3.metric("Paradas", len(res["camino"]))
            c4.metric("Transbordos", res["transbordos"])

            with st.expander("Detalle técnico de A*"):
                tiempo_viaje = max(0.0, res["tiempo_real"] - res.get("espera_inicial_min", 0.0))
                h0 = res.get("heuristica_inicial_min", 0.0)
                st.write(f"- **Nodos explorados:** {res['nodos_explorados']}")
                st.write(f"- **Distancia en línea recta (Haversine):** {res.get('distancia_recta_km', 0.0):.2f} km")
                st.write(f"- **Heurística inicial $h(n_0)$:** {h0:.2f} min")
                st.write(
                    f"- **Tiempo de trayecto sin espera:** {tiempo_viaje:.2f} min ($h \\le h^*$ cumplido: {'Sí' if h0 <= tiempo_viaje + 1e-6 else 'No'})")
                st.write(f"- **Coste interno $g(n)$ (con penalizaciones):** {res['coste_interno']:.2f}")
            st.write("**Camino calculado:**")
            with st.container(height=300):
                for idx, est in enumerate(res["camino"], start=1):
                    tags = [t for cond, t in [(est in res.get("eventos_transbordo", set()), "Transbordo"), (ESTACIONES[est]["subterranea"], "Subterránea"), (ESTACIONES[est]["accesible"], "Accesible")] if cond]
                    st.write(f"{idx}. **{est}**" + (f" `[{', '.join(tags)}]`" if tags else ""))
    with col_der:
        renderizar_panel_mapas(res["camino"])
else:
    with col_izq:
        st.info("Selecciona origen y destino y pulsa **Calcular ruta óptima**.")
    with col_der:
        renderizar_panel_mapas()