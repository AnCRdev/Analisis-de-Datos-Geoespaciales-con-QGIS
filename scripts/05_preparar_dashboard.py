#!/usr/bin/env python3
"""
Prepara los datos y librerías locales para el Dashboard Geoespacial Interactivo
(`dashboard/index.html`), dejándolo 100% autocontenido (funciona por doble clic
`file://` o mediante servidor HTTP local, sin depender de CDNs para la interfaz).

Genera:
- dashboard/vendor/leaflet.js
- dashboard/vendor/leaflet.css
- dashboard/vendor/chart.umd.min.js
- dashboard/data/dashboard_data.js   (window.DASHBOARD_DATA = {...};)
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import mapping

ROOT = Path(__file__).resolve().parent.parent
GPKG = ROOT / "datos" / "procesados" / "aeropuertos_vuelos.gpkg"
SUMMARY = ROOT / "datos" / "procesados" / "resumen_estadistico.json"
DASH_DIR = ROOT / "dashboard"
DATA_DIR = DASH_DIR / "data"
VENDOR_DIR = DASH_DIR / "vendor"
OUT_JS = DATA_DIR / "dashboard_data.js"

VENDOR_FILES = {
    "leaflet.css": [
        "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.min.css",
        "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css",
    ],
    "leaflet.js": [
        "https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.min.js",
        "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js",
    ],
    "chart.umd.min.js": [
        "https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js",
        "https://unpkg.com/chart.js@4.4.7/dist/chart.umd.min.js",
    ],
}


def download_vendor() -> None:
    VENDOR_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "ProyectoFinalGIS-Dashboard/1.0"})

    for filename, urls in VENDOR_FILES.items():
        dest = VENDOR_DIR / filename
        if dest.exists() and dest.stat().st_size > 5000:
            print(f"[SKIP] vendor/{filename} ya existe ({dest.stat().st_size:,} bytes)")
            continue
        last_err: Exception | None = None
        for url in urls:
            try:
                print(f"[DOWN] {filename} <- {url}")
                resp = session.get(url, timeout=30)
                resp.raise_for_status()
                dest.write_bytes(resp.content)
                print(f"       OK ({len(resp.content):,} bytes)")
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                print(f"       WARN: falló {url}: {exc}")
        if last_err is not None:
            raise RuntimeError(f"No se pudo descargar {filename}: {last_err}")


def clean_num(val: Any, decimals: int = 1) -> float | int | None:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, decimals) if decimals > 0 else int(round(f))


def round_coords(obj: Any, ndigits: int = 2) -> Any:
    if isinstance(obj, list):
        if len(obj) >= 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
            return [round(float(obj[0]), ndigits), round(float(obj[1]), ndigits)]
        return [round_coords(item, ndigits) for item in obj]
    if isinstance(obj, tuple):
        return round_coords(list(obj), ndigits)
    return obj


def build_data_js() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))

    gdf_ap = gpd.read_file(GPKG, layer="aeropuertos_comerciales")
    gdf_rt = gpd.read_file(GPKG, layer="rutas_aereas_globales")
    gdf_co = gpd.read_file(GPKG, layer="paises_conectividad")

    airports = []
    for row in gdf_ap.itertuples(index=False):
        airports.append({
            "i": str(row.iata_code),
            "n": str(row.name),
            "c": str(row.municipality) if not pd.isna(row.municipality) else "",
            "co": str(row.country_name) if not pd.isna(row.country_name) else "",
            "iso": str(row.iso_country) if not pd.isna(row.iso_country) else "",
            "ct": str(row.continent) if not pd.isna(row.continent) else "",
            "lt": 1 if bool(row.is_latam) else 0,
            "lat": round(float(row.latitude_deg), 4),
            "lon": round(float(row.longitude_deg), 4),
            "el": clean_num(row.elevation_m, 1),
            "ac": str(row.altitud_cat) if not pd.isna(row.altitud_cat) else "Sin dato",
            "d": int(row.unique_destinations),
            "id": int(row.intl_destinations),
            "al": int(row.num_airlines),
            "avg": clean_num(row.avg_route_km, 1) or 0,
            "max": clean_num(row.max_route_km, 1) or 0,
            "t": str(row.hub_tier),
        })

    # Scope code: 0 = Resto del mundo, 1 = Intra-LATAM, 2 = Intercontinental LATAM
    scope_map = {
        "Resto del mundo": 0,
        "Intra-LATAM": 1,
        "Intercontinental (conecta LATAM)": 2,
    }
    routes = []
    for row in gdf_rt.itertuples(index=False):
        routes.append([
            str(row.src_iata),
            str(row.dst_iata),
            round(float(row.distance_km), 1),
            int(row.num_airlines),
            1 if bool(row.is_international) else 0,
            scope_map.get(str(row.latam_scope), 0),
        ])

    # Simplificar polígonos de países para mantener el JS ágil y ligero
    features = []
    for row in gdf_co.itertuples(index=False):
        geom = row.geometry.simplify(0.25, preserve_topology=True)
        if geom is None or geom.is_empty:
            continue
        geo_dict = mapping(geom)
        geo_dict["coordinates"] = round_coords(geo_dict["coordinates"], 2)
        features.append({
            "type": "Feature",
            "properties": {
                "name": str(row.NAME),
                "iso": str(row.iso_a2_clean),
                "cont": str(row.CONTINENT),
                "latam": 1 if bool(row.is_latam) else 0,
                "tot_ap": int(row.total_airports),
                "comm_ap": int(row.commercial_airports),
                "routes": int(row.total_routes),
                "ap_1m": clean_num(row.airports_per_1m_pop, 2) or 0,
                "ap_10k": clean_num(row.airports_per_10k_km2, 2) or 0,
            },
            "geometry": geo_dict,
        })

    payload = {
        "meta": {
            "generado_en_utc": summary["generado_en_utc"],
            "ourairports_activos_validos": summary["limpieza_y_calidad"]["ourairports_activos_validos"],
            "ourairports_crudos": summary["limpieza_y_calidad"]["ourairports_registros_crudos"],
            "ourairports_cerrados": summary["limpieza_y_calidad"]["ourairports_cerrados_excluidos"],
            "aeropuertos_comerciales": summary["limpieza_y_calidad"]["aeropuertos_comerciales_con_rutas"],
            "rutas_unicas": summary["limpieza_y_calidad"]["rutas_unicas_no_dirigidas"],
            "aeropuertos_latam": summary["limpieza_y_calidad"]["aeropuertos_latam_comerciales"],
            "rutas_latam": summary["rutas_estadisticas"]["latam_total"],
            "distribucion_tipos": summary["distribucion_tipos"],
            "distribucion_continentes": summary["distribucion_continentes"],
            "concentracion_red": summary["concentracion_red"],
        },
        "airports": airports,
        "routes": routes,
        "countries": {
            "type": "FeatureCollection",
            "features": features,
        },
    }

    js_text = "window.DASHBOARD_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    OUT_JS.write_text(js_text, encoding="utf-8")
    print(f"[SAVE] {OUT_JS} ({OUT_JS.stat().st_size:,} bytes)")
    print(f"       airports={len(airports):,} | routes={len(routes):,} | countries={len(features):,}")


def main() -> None:
    download_vendor()
    build_data_js()
    print("[DONE] Dashboard data y librerías locales listas.")


if __name__ == "__main__":
    main()
