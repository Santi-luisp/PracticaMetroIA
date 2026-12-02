# Metrorrey A* — Cálculo de Rutas Óptimas

Aplicación web interactiva en Python y Streamlit para calcular rutas óptimas en las Líneas 1, 2 y 3 del Metro de Monterrey (Metrorrey) mediante el algoritmo de búsqueda heurística A*.

## Estructura del proyecto
- `data/red_metrorrey.json`: Base de datos unificada de estaciones, tramos, transbordos y parámetros.
- `data/raw/`: Archivos CSV originales y fuentes de datos.
- `scripts/generar_json.py`: Script ETL de validación y generación del JSON final.
- `src/a_estrella.py`: Motor de grafo, heurística admisible (Haversine) y algoritmo A*.
- `src/interfaz.py`: Interfaz gráfica y representación del plano en Streamlit, Matplotlib, Folium y Open-Mateo.
- `test/`: Archivos py con pruebas sobre el a_estrella y el rendimiento y los límites.
- `main.py`: Punto de entrada principal.

## Instalación y ejecución en local
```bash
pip install -r requirements.txt
python main.py
```

## Enlace a la aplicación
https://practica-metrorrey-ia-g7.streamlit.app/
