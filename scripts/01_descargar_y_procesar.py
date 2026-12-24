#!/usr/bin/env python3
"""
Descarga datasets oficiales (OurAirports, OpenFlights y Natural Earth),
limpia y enriquece la información geográfica, calcula arcos geodésicos
(Great Circle) sin artefactos en el antimeridiano ±180°, construye el
GeoPackage para QGIS y exporta el resumen estadístico en JSON.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from pyproj import Geod
from shapely.geometry import LineString, MultiLineString, Point

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "datos" / "raw"
PROC_DIR = ROOT / "datos" / "procesados"
GPKG_PATH = PROC_DIR / "aeropuertos_vuelos.gpkg"
SUMMARY_PATH = PROC_DIR / "resumen_estadistico.json"
SOURCES_MD_PATH = RAW_DIR / "FUENTES.md"

DATASETS = {
    "ourairports_airports.csv": {
        "url": "https://davidmegginson.github.io/ourairports-data/airports.csv",
        "fuente": "OurAirports (Dominio público / CC0)",
        "descripcion": "Base global de aeropuertos, aeródromos, helipuertos y bases de hidroaviones con coordenadas, elevación, país y códigos ICAO/IATA.",
    },
    "ourairports_countries.csv": {
        "url": "https://davidmegginson.github.io/ourairports-data/countries.csv",
        "fuente": "OurAirports (Dominio público / CC0)",
        "descripcion": "Catálogo de países y territorios con códigos ISO-2, continente y nombre oficial.",
    },
    "openflights_routes.dat": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/routes.dat",
        "fuente": "OpenFlights (ODbL v1.0)",
        "descripcion": "Rutas aéreas comerciales globales (origen, destino, aerolínea, escalas, equipos). Nota: snapshot histórico ampliamente usado para análisis estructural de red (actualizado hasta 2014).",
    },
    "openflights_airports.dat": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat",
        "fuente": "OpenFlights (ODbL v1.0)",
        "descripcion": "Catálogo de aeropuertos de OpenFlights con Airport ID, código IATA/ICAO, coordenadas y huso horario.",
    },
    "openflights_airlines.dat": {
        "url": "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airlines.dat",
        "fuente": "OpenFlights (ODbL v1.0)",
        "descripcion": "Catálogo de aerolíneas con Airline ID, nombre, alias, códigos IATA/ICAO y país.",
    },
    "ne_110m_admin_0_countries.geojson": {
        "url": "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson",
        "fuente": "Natural Earth 1:110m (Dominio público)",
        "descripcion": "Polígonos de límites nacionales mundiales con población estimada, continente y subregión.",
    },
}

LATAM_ISO2 = {
    "AR", "BO", "BR", "BZ", "CL", "CO", "CR", "CU", "DO", "EC",
    "GT", "GY", "HN", "HT", "JM", "MX", "NI", "PA", "PE", "PR",
    "PY", "SR", "SV", "TT", "UY", "VE", "BS", "BB", "AG", "DM",
    "GD", "KN", "LC", "VC",
}

CONTINENT_NAMES = {
    "AF": "África",
    "AN": "Antártida",
    "AS": "Asia",
    "EU": "Europa",
    "NA": "América del Norte (incl. Caribe y Centroamérica)",
    "OC": "Oceanía",
    "SA": "América del Sur",
}

TYPE_NAMES = {
    "small_airport": "Aeropuerto pequeño",
    "heliport": "Helipuerto",
    "medium_airport": "Aeropuerto mediano",
    "large_airport": "Aeropuerto grande",
    "seaplane_base": "Base de hidroaviones",
    "balloonport": "Puerto de globos",
}

GEOD = Geod(ellps="WGS84")


def download_datasets() -> dict[str, dict[str, Any]]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    metadata: dict[str, dict[str, Any]] = {}
    session = requests.Session()
    session.headers.update({"User-Agent": "ProyectoFinalGIS-QGIS/1.0"})

    for filename, info in DATASETS.items():
        dest = RAW_DIR / filename
        if dest.exists() and dest.stat().st_size > 1000:
            print(f"[SKIP] {filename} ya existe ({dest.stat().st_size:,} bytes)")
        else:
            print(f"[DOWN] Descargando {filename} ...")
            resp = session.get(info["url"], timeout=60)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
            print(f"       OK ({len(resp.content):,} bytes)")
        metadata[filename] = {
            **info,
            "bytes": dest.stat().st_size,
        }
    return metadata


def great_circle_geometry(
    lon1: float, lat1: float, lon2: float, lat2: float, n_points: int = 24
) -> tuple[float, LineString | MultiLineString]:
    """Calcula la distancia geodésica WGS84 y un arco dividido en el antimeridiano ±180°."""
    _, _, dist_m = GEOD.inv(lon1, lat1, lon2, lat2)
    dist_km = dist_m / 1000.0

    # Si son prácticamente idénticos, evitar npts con error
    if dist_km < 0.5:
        return round(dist_km, 2), LineString([(lon1, lat1), (lon2, lat2)])

    inner = GEOD.npts(lon1, lat1, lon2, lat2, n_points)
    pts = [(lon1, lat1)] + list(inner) + [(lon2, lat2)]

    segments: list[list[tuple[float, float]]] = [[pts[0]]]
    for p_prev, p_curr in zip(pts[:-1], pts[1:]):
        x1, y1 = p_prev
        x2, y2 = p_curr
        if abs(x2 - x1) > 180.0:
            # Cruce del antimeridiano: interpolar latitud exacta en ±180°
            if x1 > 0 and x2 < 0:
                dx = (x2 + 360.0) - x1
                t = (180.0 - x1) / dx if dx != 0 else 0.5
                y_cross = y1 + t * (y2 - y1)
                segments[-1].append((180.0, y_cross))
                segments.append([(-180.0, y_cross), (x2, y2)])
            else:
                dx = (x1 + 360.0) - x2
                t = (x1 + 180.0) / dx if dx != 0 else 0.5
                y_cross = y1 + t * (y2 - y1)
                segments[-1].append((-180.0, y_cross))
                segments.append([(180.0, y_cross), (x2, y2)])
        else:
            segments[-1].append((x2, y2))

    clean_segs = [LineString(s) for s in segments if len(s) >= 2]
    if len(clean_segs) == 1:
        return round(dist_km, 2), clean_segs[0]
    return round(dist_km, 2), MultiLineString(clean_segs)


def classify_distance(km: float) -> str:
    if km < 1500:
        return "Corta (<1500 km)"
    if km <= 4000:
        return "Media (1500-4000 km)"
    return "Larga (>4000 km)"


def classify_hub_tier(dest_count: int) -> str:
    if dest_count >= 100:
        return "Mega-Hub (>=100 dest.)"
    if dest_count >= 50:
        return "Hub Principal (50-99)"
    if dest_count >= 15:
        return "Hub Regional (15-49)"
    return "Aeropuerto Comercial (1-14)"


def classify_altitude_latam(elev_m: float | None) -> str:
    if elev_m is None or pd.isna(elev_m):
        return "Sin dato"
    if elev_m < 500:
        return "Nivel del mar (<500 m)"
    if elev_m < 1500:
        return "Altitud baja (500-1500 m)"
    if elev_m < 2500:
        return "Altitud media-alta (1500-2500 m)"
    return "Gran altitud andina (>2500 m)"


def safe_str(val: Any) -> str:
    if pd.isna(val):
        return ""
    s = str(val).strip()
    return "" if s in ("\\N", "nan", "None") else s


def to_native(obj: Any) -> Any:
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return None if math.isnan(v) or math.isinf(v) else v
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, dict):
        return {str(k): to_native(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [to_native(v) for v in obj]
    return obj


def process_all() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    meta = download_datasets()

    # 1. Cargar OurAirports (keep_default_na=False para evitar que 'NA' de Norteamérica sea NaN!)
    countries_df = pd.read_csv(
        RAW_DIR / "ourairports_countries.csv",
        keep_default_na=False,
        dtype=str,
    )
    country_map = dict(zip(countries_df["code"], countries_df["name"]))

    oa_raw = pd.read_csv(
        RAW_DIR / "ourairports_airports.csv",
        keep_default_na=False,
        na_values=[""],
        low_memory=False,
    )
    oa_total_raw = len(oa_raw)
    oa_raw["latitude_deg"] = pd.to_numeric(oa_raw["latitude_deg"], errors="coerce")
    oa_raw["longitude_deg"] = pd.to_numeric(oa_raw["longitude_deg"], errors="coerce")
    oa_raw["elevation_ft"] = pd.to_numeric(oa_raw["elevation_ft"], errors="coerce")

    oa_closed_count = int((oa_raw["type"] == "closed").sum())
    oa_no_coords = int(
        oa_raw["latitude_deg"].isna().sum()
        + oa_raw.loc[oa_raw["latitude_deg"].notna(), "longitude_deg"].isna().sum()
    )
    oa_out_of_bounds = int(
        (
            oa_raw["latitude_deg"].abs().gt(90)
            | oa_raw["longitude_deg"].abs().gt(180)
        ).sum()
    )

    oa = oa_raw[
        (oa_raw["type"] != "closed")
        & oa_raw["latitude_deg"].notna()
        & oa_raw["longitude_deg"].notna()
        & oa_raw["latitude_deg"].between(-90, 90)
        & oa_raw["longitude_deg"].between(-180, 180)
    ].copy()

    oa["elevation_m"] = (oa["elevation_ft"] * 0.3048).round(1)
    oa["iso_country"] = oa["iso_country"].fillna("").astype(str).str.strip()
    oa["continent"] = oa["continent"].fillna("XX").astype(str).str.strip()
    oa["continent_name"] = oa["continent"].map(CONTINENT_NAMES).fillna("Otro / Sin asignar")
    oa["country_name"] = oa["iso_country"].map(country_map).fillna(oa["iso_country"])
    oa["type_es"] = oa["type"].map(TYPE_NAMES).fillna(oa["type"])
    oa["iata_code"] = oa["iata_code"].fillna("").astype(str).str.strip().str.upper()
    oa["icao_code"] = oa["icao_code"].fillna("").astype(str).str.strip().str.upper()
    oa["municipality"] = oa["municipality"].fillna("").astype(str).str.strip()
    oa["is_latam"] = oa["iso_country"].isin(LATAM_ISO2)
    oa["scheduled_service"] = oa["scheduled_service"].fillna("no").astype(str).str.strip()

    # 2. Cargar OpenFlights
    of_airports = pd.read_csv(
        RAW_DIR / "openflights_airports.dat",
        header=None,
        names=[
            "airport_id", "name", "city", "country", "iata", "icao",
            "latitude", "longitude", "altitude_ft", "timezone", "dst",
            "tz_db", "type", "source",
        ],
        na_values=["\\N", ""],
        keep_default_na=True,
        low_memory=False,
    )
    of_airports["iata"] = of_airports["iata"].fillna("").astype(str).str.strip().str.upper()
    of_airports["latitude"] = pd.to_numeric(of_airports["latitude"], errors="coerce")
    of_airports["longitude"] = pd.to_numeric(of_airports["longitude"], errors="coerce")
    of_airports["altitude_ft"] = pd.to_numeric(of_airports["altitude_ft"], errors="coerce")

    of_airlines = pd.read_csv(
        RAW_DIR / "openflights_airlines.dat",
        header=None,
        names=["airline_id", "name", "alias", "iata", "icao", "callsign", "country", "active"],
        na_values=["\\N", ""],
        keep_default_na=True,
        low_memory=False,
    )

    of_routes = pd.read_csv(
        RAW_DIR / "openflights_routes.dat",
        header=None,
        names=[
            "airline", "airline_id", "src_iata", "src_id",
            "dst_iata", "dst_id", "codeshare", "stops", "equipment",
        ],
        na_values=["\\N", ""],
        keep_default_na=True,
        low_memory=False,
    )
    routes_raw_count = len(of_routes)
    of_routes["src_iata"] = of_routes["src_iata"].fillna("").astype(str).str.strip().str.upper()
    of_routes["dst_iata"] = of_routes["dst_iata"].fillna("").astype(str).str.strip().str.upper()
    of_routes["airline"] = of_routes["airline"].fillna("").astype(str).str.strip().str.upper()

    # Diccionario de coordenadas / metadatos por IATA (priorizando OurAirports)
    oa_with_iata = oa[oa["iata_code"].str.len() == 3].copy()
    type_priority = {
        "large_airport": 0,
        "medium_airport": 1,
        "small_airport": 2,
        "seaplane_base": 3,
        "heliport": 4,
        "balloonport": 5,
    }
    oa_with_iata["_prio"] = oa_with_iata["type"].map(type_priority).fillna(9)
    oa_with_iata = oa_with_iata.sort_values(["_prio", "scheduled_service"], ascending=[True, False])
    oa_iata_unique = oa_with_iata.drop_duplicates(subset=["iata_code"], keep="first")

    iata_info: dict[str, dict[str, Any]] = {}
    for row in oa_iata_unique.itertuples(index=False):
        iata_info[row.iata_code] = {
            "name": safe_str(row.name),
            "city": safe_str(row.municipality),
            "country": safe_str(row.country_name),
            "iso_country": safe_str(row.iso_country),
            "continent": safe_str(row.continent),
            "lat": float(row.latitude_deg),
            "lon": float(row.longitude_deg),
            "elev_m": None if pd.isna(row.elevation_m) else float(row.elevation_m),
            "is_latam": bool(row.is_latam),
            "type": safe_str(row.type),
            "source": "OurAirports",
        }

    # Respaldo con OpenFlights airports.dat si algún IATA no está en OurAirports
    country_name_to_iso = {v.lower(): k for k, v in country_map.items()}
    of_fallback_added = 0
    for row in of_airports.dropna(subset=["latitude", "longitude"]).itertuples(index=False):
        code = safe_str(row.iata)
        if len(code) == 3 and code not in iata_info:
            cname = safe_str(row.country)
            iso = country_name_to_iso.get(cname.lower(), "")
            iata_info[code] = {
                "name": safe_str(row.name),
                "city": safe_str(row.city),
                "country": cname,
                "iso_country": iso,
                "continent": "",
                "lat": float(row.latitude),
                "lon": float(row.longitude),
                "elev_m": None if pd.isna(row.altitude_ft) else round(float(row.altitude_ft) * 0.3048, 1),
                "is_latam": iso in LATAM_ISO2,
                "type": "airport",
                "source": "OpenFlights",
            }
            of_fallback_added += 1

    # Filtrar rutas con IATA válido y coordenadas disponibles, sin bucles propios
    valid_routes = of_routes[
        (of_routes["src_iata"].str.len() == 3)
        & (of_routes["dst_iata"].str.len() == 3)
        & (of_routes["src_iata"] != of_routes["dst_iata"])
        & (of_routes["src_iata"].isin(iata_info))
        & (of_routes["dst_iata"].isin(iata_info))
    ].copy()
    routes_valid_records = len(valid_routes)

    # Agregar por par no dirigido para evitar doble superposición A->B y B->A
    pair_agg: dict[tuple[str, str], dict[str, Any]] = {}
    # Métricas por aeropuerto
    ap_dests: dict[str, set[str]] = {}
    ap_intl_dests: dict[str, set[str]] = {}
    ap_airlines: dict[str, set[str]] = {}
    ap_flight_records: dict[str, int] = {}
    ap_route_dists: dict[str, list[float]] = {}

    for row in valid_routes.itertuples(index=False):
        s, d, al = row.src_iata, row.dst_iata, row.airline
        a, b = (s, d) if s < d else (d, s)
        key = (a, b)
        if key not in pair_agg:
            pair_agg[key] = {"records": 0, "airlines": set(), "directions": set()}
        pair_agg[key]["records"] += 1
        if al:
            pair_agg[key]["airlines"].add(al)
        pair_agg[key]["directions"].add((s, d))

        ap_dests.setdefault(s, set()).add(d)
        ap_dests.setdefault(d, set()).add(s)
        if al:
            ap_airlines.setdefault(s, set()).add(al)
            ap_airlines.setdefault(d, set()).add(al)
        ap_flight_records[s] = ap_flight_records.get(s, 0) + 1
        ap_flight_records[d] = ap_flight_records.get(d, 0) + 1
        if iata_info[s]["iso_country"] != iata_info[d]["iso_country"]:
            ap_intl_dests.setdefault(s, set()).add(d)
            ap_intl_dests.setdefault(d, set()).add(s)

    print(f"[INFO] Construyendo {len(pair_agg):,} arcos geodésicos WGS84 ...")
    route_rows = []
    for (a, b), agg in pair_agg.items():
        ia, ib = iata_info[a], iata_info[b]
        dist_km, geom = great_circle_geometry(ia["lon"], ia["lat"], ib["lon"], ib["lat"], n_points=24)
        ap_route_dists.setdefault(a, []).append(dist_km)
        ap_route_dists.setdefault(b, []).append(dist_km)

        is_intl = bool(ia["iso_country"] and ib["iso_country"] and ia["iso_country"] != ib["iso_country"])
        touches_latam = bool(ia["is_latam"] or ib["is_latam"])
        intra_latam = bool(ia["is_latam"] and ib["is_latam"])
        if intra_latam:
            latam_scope = "Intra-LATAM"
        elif touches_latam:
            latam_scope = "Intercontinental (conecta LATAM)"
        else:
            latam_scope = "Resto del mundo"

        route_rows.append({
            "pair_key": f"{a}-{b}",
            "src_iata": a,
            "dst_iata": b,
            "src_name": ia["name"],
            "dst_name": ib["name"],
            "src_city": ia["city"],
            "dst_city": ib["city"],
            "src_country": ia["country"],
            "dst_country": ib["country"],
            "src_iso": ia["iso_country"],
            "dst_iso": ib["iso_country"],
            "distance_km": dist_km,
            "distance_class": classify_distance(dist_km),
            "num_airlines": len(agg["airlines"]),
            "total_flights_records": agg["records"],
            "is_bidirectional": len(agg["directions"]) == 2,
            "is_international": is_intl,
            "touches_latam": touches_latam,
            "intra_latam": intra_latam,
            "latam_scope": latam_scope,
            "geometry": geom,
        })

    gdf_routes = gpd.GeoDataFrame(route_rows, crs="EPSG:4326")
    gdf_routes_latam = gdf_routes[gdf_routes["touches_latam"]].copy()

    # 3. Enriquecer capa de todos los aeropuertos activos (OurAirports)
    oa["unique_destinations"] = oa["iata_code"].map(lambda c: len(ap_dests.get(c, ())) if c else 0)
    oa["intl_destinations"] = oa["iata_code"].map(lambda c: len(ap_intl_dests.get(c, ())) if c else 0)
    oa["num_airlines"] = oa["iata_code"].map(lambda c: len(ap_airlines.get(c, ())) if c else 0)
    oa["flight_records"] = oa["iata_code"].map(lambda c: ap_flight_records.get(c, 0) if c else 0)
    oa["avg_route_km"] = oa["iata_code"].map(
        lambda c: round(float(np.mean(ap_route_dists[c])), 1) if c and c in ap_route_dists else 0.0
    )
    oa["max_route_km"] = oa["iata_code"].map(
        lambda c: round(float(np.max(ap_route_dists[c])), 1) if c and c in ap_route_dists else 0.0
    )
    oa["has_routes"] = oa["unique_destinations"] > 0
    oa["hub_tier"] = oa["unique_destinations"].apply(classify_hub_tier)
    oa["altitud_cat"] = oa["elevation_m"].apply(classify_altitude_latam)

    keep_cols = [
        "ident", "type", "type_es", "name", "municipality", "iso_country",
        "country_name", "continent", "continent_name", "elevation_ft",
        "elevation_m", "altitud_cat", "scheduled_service", "icao_code",
        "iata_code", "latitude_deg", "longitude_deg", "is_latam",
        "unique_destinations", "intl_destinations", "num_airlines",
        "flight_records", "avg_route_km", "max_route_km", "has_routes",
        "hub_tier",
    ]
    gdf_all_airports = gpd.GeoDataFrame(
        oa[keep_cols].copy(),
        geometry=[Point(lon, lat) for lon, lat in zip(oa["longitude_deg"], oa["latitude_deg"])],
        crs="EPSG:4326",
    )

    # Capa de aeropuertos comerciales con rutas (evita duplicados por IATA)
    comm_mask = (gdf_all_airports["unique_destinations"] > 0) & (
        gdf_all_airports["iata_code"].str.len() == 3
    )
    gdf_comm_temp = gdf_all_airports[comm_mask].copy()
    gdf_comm_temp["_prio"] = gdf_comm_temp["type"].map(type_priority).fillna(9)
    gdf_comm_temp = gdf_comm_temp.sort_values(
        ["unique_destinations", "_prio"], ascending=[False, True]
    ).drop_duplicates(subset=["iata_code"], keep="first").drop(columns=["_prio"])
    gdf_commercial = gdf_comm_temp.copy()

    # Incluir aeropuertos comerciales presentes solo en OpenFlights fallback (si hay alguno con rutas)
    existing_iata = set(gdf_commercial["iata_code"])
    extra_comm_rows = []
    for code, dests in ap_dests.items():
        if code not in existing_iata and len(dests) > 0 and code in iata_info:
            info = iata_info[code]
            dists = ap_route_dists.get(code, [0.0])
            extra_comm_rows.append({
                "ident": code,
                "type": "medium_airport",
                "type_es": "Aeropuerto (OpenFlights)",
                "name": info["name"],
                "municipality": info["city"],
                "iso_country": info["iso_country"],
                "country_name": info["country"],
                "continent": info["continent"],
                "continent_name": CONTINENT_NAMES.get(info["continent"], "Otro / Sin asignar"),
                "elevation_ft": None if info["elev_m"] is None else round(info["elev_m"] / 0.3048, 0),
                "elevation_m": info["elev_m"],
                "altitud_cat": classify_altitude_latam(info["elev_m"]),
                "scheduled_service": "yes",
                "icao_code": "",
                "iata_code": code,
                "latitude_deg": info["lat"],
                "longitude_deg": info["lon"],
                "is_latam": info["is_latam"],
                "unique_destinations": len(dests),
                "intl_destinations": len(ap_intl_dests.get(code, ())),
                "num_airlines": len(ap_airlines.get(code, ())),
                "flight_records": ap_flight_records.get(code, 0),
                "avg_route_km": round(float(np.mean(dists)), 1),
                "max_route_km": round(float(np.max(dists)), 1),
                "has_routes": True,
                "hub_tier": classify_hub_tier(len(dests)),
                "geometry": Point(info["lon"], info["lat"]),
            })
    if extra_comm_rows:
        gdf_extra = gpd.GeoDataFrame(extra_comm_rows, crs="EPSG:4326")
        gdf_commercial = pd.concat([gdf_commercial, gdf_extra], ignore_index=True)
        gdf_commercial = gpd.GeoDataFrame(gdf_commercial, crs="EPSG:4326")

    gdf_commercial = gdf_commercial.sort_values("unique_destinations", ascending=False).reset_index(drop=True)
    gdf_latam_airports = gdf_commercial[gdf_commercial["is_latam"]].copy().reset_index(drop=True)

    # 4. Capa de países Natural Earth enriquecida
    ne = gpd.read_file(RAW_DIR / "ne_110m_admin_0_countries.geojson")
    # Corregir ISO_A2 == '-99' usando ISO_A2_EH (ej. Francia, Noruega)
    iso_col = ne["ISO_A2"].astype(str).str.strip()
    iso_eh = ne["ISO_A2_EH"].astype(str).str.strip() if "ISO_A2_EH" in ne.columns else iso_col
    ne["iso_a2_clean"] = np.where((iso_col == "-99") | (iso_col == ""), iso_eh, iso_col)

    all_by_country = gdf_all_airports.groupby("iso_country").agg(
        total_airports=("ident", "count"),
        large_airports=("type", lambda s: int((s == "large_airport").sum())),
        medium_airports=("type", lambda s: int((s == "medium_airport").sum())),
    ).reset_index()
    comm_by_country = gdf_commercial.groupby("iso_country").agg(
        commercial_airports=("iata_code", "count"),
        sum_airport_connections=("unique_destinations", "sum"),
        max_hub_destinations=("unique_destinations", "max"),
    ).reset_index()

    # Contar rutas únicas que tocan cada país (origen o destino)
    country_routes: dict[str, set[str]] = {}
    for row in gdf_routes.itertuples(index=False):
        if row.src_iso:
            country_routes.setdefault(row.src_iso, set()).add(row.pair_key)
        if row.dst_iso:
            country_routes.setdefault(row.dst_iso, set()).add(row.pair_key)
    routes_country_df = pd.DataFrame(
        [{"iso_country": k, "total_routes": len(v)} for k, v in country_routes.items()]
    )

    ne_keep = [
        c for c in ["NAME", "NAME_ES", "ADMIN", "CONTINENT", "REGION_UN", "SUBREGION", "POP_EST", "iso_a2_clean", "geometry"]
        if c in ne.columns
    ]
    ne_clean = ne[ne_keep].copy()
    ne_clean = ne_clean.merge(all_by_country, left_on="iso_a2_clean", right_on="iso_country", how="left").drop(columns=["iso_country"], errors="ignore")
    ne_clean = ne_clean.merge(comm_by_country, left_on="iso_a2_clean", right_on="iso_country", how="left").drop(columns=["iso_country"], errors="ignore")
    ne_clean = ne_clean.merge(routes_country_df, left_on="iso_a2_clean", right_on="iso_country", how="left").drop(columns=["iso_country"], errors="ignore")

    for col in ["total_airports", "large_airports", "medium_airports", "commercial_airports", "sum_airport_connections", "max_hub_destinations", "total_routes"]:
        ne_clean[col] = ne_clean[col].fillna(0).astype(int)

    ne_clean["POP_EST"] = pd.to_numeric(ne_clean["POP_EST"], errors="coerce").fillna(0)
    # Calcular área geodésica real en km²
    areas_km2 = []
    for geom in ne_clean.geometry:
        if geom is None or geom.is_empty:
            areas_km2.append(0.0)
        else:
            area_m2, _ = GEOD.geometry_area_perimeter(geom)
            areas_km2.append(round(abs(area_m2) / 1e6, 1))
    ne_clean["area_km2"] = areas_km2
    ne_clean["airports_per_1m_pop"] = np.where(
        ne_clean["POP_EST"] > 0,
        (ne_clean["total_airports"] / (ne_clean["POP_EST"] / 1e6)).round(2),
        0.0,
    )
    ne_clean["airports_per_10k_km2"] = np.where(
        ne_clean["area_km2"] > 0,
        (ne_clean["total_airports"] / (ne_clean["area_km2"] / 1e4)).round(2),
        0.0,
    )
    ne_clean["is_latam"] = ne_clean["iso_a2_clean"].isin(LATAM_ISO2)
    gdf_countries = gpd.GeoDataFrame(ne_clean, crs="EPSG:4326")

    # 5. Guardar en GeoPackage (sobrescribiendo limpio)
    if GPKG_PATH.exists():
        GPKG_PATH.unlink()

    print(f"[SAVE] Escribiendo GeoPackage en {GPKG_PATH} ...")
    layers = {
        "aeropuertos_todos": gdf_all_airports,
        "aeropuertos_comerciales": gdf_commercial,
        "rutas_aereas_globales": gdf_routes,
        "aeropuertos_latam": gdf_latam_airports,
        "rutas_latam": gdf_routes_latam,
        "paises_conectividad": gdf_countries,
    }
    for name, gdf in layers.items():
        gdf.to_file(GPKG_PATH, layer=name, driver="GPKG")
        print(f"       capa '{name}': {len(gdf):,} entidades")

    # 6. Calcular estadísticas completas y verificadas para el informe y gráficos
    type_counts = (
        gdf_all_airports["type"].value_counts()
        .rename_axis("type")
        .reset_index(name="count")
    )
    type_counts["type_es"] = type_counts["type"].map(TYPE_NAMES).fillna(type_counts["type"])
    type_counts["pct"] = (type_counts["count"] / len(gdf_all_airports) * 100).round(2)

    cont_counts = (
        gdf_all_airports.groupby("continent").agg(
            total_airports=("ident", "count"),
            large_airports=("type", lambda s: int((s == "large_airport").sum())),
            medium_airports=("type", lambda s: int((s == "medium_airport").sum())),
            commercial_with_routes=("has_routes", "sum"),
        ).reset_index()
    )
    cont_counts["continent_name"] = cont_counts["continent"].map(CONTINENT_NAMES).fillna("Otro")
    cont_counts["pct_total"] = (cont_counts["total_airports"] / len(gdf_all_airports) * 100).round(2)
    cont_counts = cont_counts.sort_values("total_airports", ascending=False)

    # Concentración (Pareto) de conexiones en aeropuertos comerciales
    total_conn_sum = int(gdf_commercial["unique_destinations"].sum())
    top10_conn = int(gdf_commercial.head(10)["unique_destinations"].sum())
    top50_conn = int(gdf_commercial.head(50)["unique_destinations"].sum())
    top100_conn = int(gdf_commercial.head(100)["unique_destinations"].sum())
    n_comm = len(gdf_commercial)
    top10_pct_airports = max(1, int(round(n_comm * 0.10)))
    top10_pct_conn = int(gdf_commercial.head(top10_pct_airports)["unique_destinations"].sum())

    hub_tier_global = (
        gdf_commercial.groupby("hub_tier").agg(
            aeropuertos=("iata_code", "count"),
            conexiones=("unique_destinations", "sum"),
        ).reset_index()
    )
    hub_tier_global["pct_aeropuertos"] = (hub_tier_global["aeropuertos"] / n_comm * 100).round(2)
    hub_tier_global["pct_conexiones"] = (hub_tier_global["conexiones"] / total_conn_sum * 100).round(2)

    # Rutas globales y LATAM
    intra_latam_routes = gdf_routes_latam[gdf_routes_latam["intra_latam"]]
    inter_latam_routes = gdf_routes_latam[~gdf_routes_latam["intra_latam"]]

    top_cols = [
        "iata_code", "name", "municipality", "country_name", "continent",
        "elevation_m", "unique_destinations", "intl_destinations",
        "num_airlines", "avg_route_km", "max_route_km", "hub_tier",
    ]
    top15_global = gdf_commercial.head(15)[top_cols].to_dict(orient="records")
    top15_latam = gdf_latam_airports.head(15)[top_cols].to_dict(orient="records")
    highest_latam = (
        gdf_latam_airports.dropna(subset=["elevation_m"])
        .sort_values("elevation_m", ascending=False)
        .head(12)[top_cols]
        .to_dict(orient="records")
    )

    longest_routes = (
        gdf_routes.sort_values("distance_km", ascending=False)
        .head(10)[[
            "src_iata", "dst_iata", "src_city", "dst_city",
            "src_country", "dst_country", "distance_km", "num_airlines", "latam_scope",
        ]]
        .to_dict(orient="records")
    )
    busiest_corridors = (
        gdf_routes.sort_values(["num_airlines", "total_flights_records"], ascending=[False, False])
        .head(10)[[
            "src_iata", "dst_iata", "src_city", "dst_city",
            "src_country", "dst_country", "distance_km", "num_airlines", "total_flights_records",
        ]]
        .to_dict(orient="records")
    )

    top_countries_airports = (
        gdf_countries.sort_values("total_airports", ascending=False)
        .head(12)[["NAME", "iso_a2_clean", "CONTINENT", "POP_EST", "area_km2", "total_airports", "large_airports", "commercial_airports", "total_routes", "airports_per_1m_pop", "airports_per_10k_km2"]]
        .to_dict(orient="records")
    )
    top_countries_routes = (
        gdf_countries.sort_values("total_routes", ascending=False)
        .head(12)[["NAME", "iso_a2_clean", "CONTINENT", "total_airports", "commercial_airports", "total_routes"]]
        .to_dict(orient="records")
    )
    top_latam_countries = (
        gdf_countries[gdf_countries["is_latam"]]
        .sort_values("total_routes", ascending=False)
        .head(12)[["NAME", "iso_a2_clean", "POP_EST", "area_km2", "total_airports", "large_airports", "commercial_airports", "total_routes", "airports_per_1m_pop"]]
        .to_dict(orient="records")
    )

    dist_class_global = (
        gdf_routes["distance_class"].value_counts()
        .rename_axis("distance_class")
        .reset_index(name="count")
    )
    dist_class_global["pct"] = (dist_class_global["count"] / len(gdf_routes) * 100).round(2)

    latam_alt_counts = (
        gdf_latam_airports.groupby("altitud_cat").agg(
            aeropuertos=("iata_code", "count"),
            destinos_sum=("unique_destinations", "sum"),
            destinos_avg=("unique_destinations", "mean"),
        ).reset_index()
    )
    latam_alt_counts["destinos_avg"] = latam_alt_counts["destinos_avg"].round(1)

    # Correlación altitud vs conectividad en LATAM
    latam_alt_valid = gdf_latam_airports.dropna(subset=["elevation_m"])
    corr_alt_dest = float(latam_alt_valid["elevation_m"].corr(latam_alt_valid["unique_destinations"]))

    # Detalle de aeropuertos andinos clave (para mapa satelital)
    key_andes_iata = ["BOG", "LIM", "UIO", "CUZ", "LPB", "MDE", "CLO", "AQP", "VVI", "SCL"]
    andes_key = (
        gdf_latam_airports[gdf_latam_airports["iata_code"].isin(key_andes_iata)][top_cols]
        .sort_values("elevation_m", ascending=False)
        .to_dict(orient="records")
    )

    summary = {
        "generado_en_utc": datetime.now(timezone.utc).isoformat(),
        "limpieza_y_calidad": {
            "ourairports_registros_crudos": oa_total_raw,
            "ourairports_cerrados_excluidos": oa_closed_count,
            "ourairports_sin_coordenadas": oa_no_coords,
            "ourairports_fuera_rango": oa_out_of_bounds,
            "ourairports_activos_validos": int(len(gdf_all_airports)),
            "ourairports_con_iata": int((gdf_all_airports["iata_code"].str.len() == 3).sum()),
            "ourairports_sin_elevacion": int(gdf_all_airports["elevation_m"].isna().sum()),
            "openflights_aeropuertos_raw": int(len(of_airports)),
            "openflights_fallback_agregados": of_fallback_added,
            "openflights_aerolineas_raw": int(len(of_airlines)),
            "openflights_rutas_raw": routes_raw_count,
            "openflights_rutas_validas_registros": routes_valid_records,
            "rutas_unicas_no_dirigidas": int(len(gdf_routes)),
            "aeropuertos_comerciales_con_rutas": int(len(gdf_commercial)),
            "aeropuertos_latam_comerciales": int(len(gdf_latam_airports)),
            "aeropuertos_latam_todos_activos": int(gdf_all_airports["is_latam"].sum()),
            "paises_natural_earth": int(len(gdf_countries)),
            "paises_con_aeropuertos_en_oa": int(gdf_all_airports["iso_country"].nunique()),
        },
        "distribucion_tipos": type_counts.to_dict(orient="records"),
        "distribucion_continentes": cont_counts.to_dict(orient="records"),
        "concentracion_red": {
            "total_conexiones_suma": total_conn_sum,
            "top_10_hubs_conexiones": top10_conn,
            "top_10_hubs_pct": round(top10_conn / total_conn_sum * 100, 2),
            "top_50_hubs_conexiones": top50_conn,
            "top_50_hubs_pct": round(top50_conn / total_conn_sum * 100, 2),
            "top_100_hubs_conexiones": top100_conn,
            "top_100_hubs_pct": round(top100_conn / total_conn_sum * 100, 2),
            "top_10_pct_aeropuertos_n": top10_pct_airports,
            "top_10_pct_aeropuertos_cuota_pct": round(top10_pct_conn / total_conn_sum * 100, 2),
            "mediana_destinos_global": float(gdf_commercial["unique_destinations"].median()),
            "media_destinos_global": round(float(gdf_commercial["unique_destinations"].mean()), 2),
            "mediana_destinos_latam": float(gdf_latam_airports["unique_destinations"].median()),
            "media_destinos_latam": round(float(gdf_latam_airports["unique_destinations"].mean()), 2),
            "por_nivel_hub": hub_tier_global.to_dict(orient="records"),
        },
        "rutas_estadisticas": {
            "globales_total": int(len(gdf_routes)),
            "globales_internacionales": int(gdf_routes["is_international"].sum()),
            "globales_internacionales_pct": round(float(gdf_routes["is_international"].mean() * 100), 2),
            "globales_distancia_media_km": round(float(gdf_routes["distance_km"].mean()), 1),
            "globales_distancia_mediana_km": round(float(gdf_routes["distance_km"].median()), 1),
            "globales_distancia_p90_km": round(float(gdf_routes["distance_km"].quantile(0.90)), 1),
            "globales_distancia_max_km": round(float(gdf_routes["distance_km"].max()), 1),
            "globales_distancia_min_km": round(float(gdf_routes["distance_km"].min()), 1),
            "globales_por_clase": dist_class_global.to_dict(orient="records"),
            "latam_total": int(len(gdf_routes_latam)),
            "latam_intra_n": int(len(intra_latam_routes)),
            "latam_intra_pct": round(len(intra_latam_routes) / len(gdf_routes_latam) * 100, 2),
            "latam_intra_media_km": round(float(intra_latam_routes["distance_km"].mean()), 1),
            "latam_intra_mediana_km": round(float(intra_latam_routes["distance_km"].median()), 1),
            "latam_intercontinental_n": int(len(inter_latam_routes)),
            "latam_intercontinental_pct": round(len(inter_latam_routes) / len(gdf_routes_latam) * 100, 2),
            "latam_intercontinental_media_km": round(float(inter_latam_routes["distance_km"].mean()), 1),
            "latam_intercontinental_mediana_km": round(float(inter_latam_routes["distance_km"].median()), 1),
            "rutas_mas_largas": longest_routes,
            "corredores_mas_aerolineas": busiest_corridors,
        },
        "latam_altitud": {
            "por_banda": latam_alt_counts.to_dict(orient="records"),
            "correlacion_altitud_destinos": round(corr_alt_dest, 3),
            "aeropuertos_mas_altos": highest_latam,
            "corredor_andino_clave": andes_key,
            "aeropuertos_sobre_2500m_n": int((latam_alt_valid["elevation_m"] > 2500).sum()),
        },
        "rankings": {
            "top_15_hubs_mundiales": top15_global,
            "top_15_hubs_latam": top15_latam,
            "top_12_paises_aeropuertos": top_countries_airports,
            "top_12_paises_rutas": top_countries_routes,
            "top_12_paises_latam": top_latam_countries,
        },
    }

    SUMMARY_PATH.write_text(json.dumps(to_native(summary), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SAVE] Resumen estadístico guardado en {SUMMARY_PATH}")

    # Generar FUENTES.md
    lines = [
        "# Fuentes de Datos Originales (`datos/raw/`)",
        "",
        f"Fecha de descarga y procesamiento: `{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}`",
        "",
        "| Archivo | Fuente y licencia | Tamaño | URL oficial | Descripción |",
        "| :--- | :--- | ---: | :--- | :--- |",
    ]
    for fn, m in meta.items():
        lines.append(
            f"| `{fn}` | {m['fuente']} | {m['bytes']:,} bytes | {m['url']} | {m['descripcion']} |"
        )
    lines.extend([
        "",
        "## Nota metodológica sobre la temporalidad",
        "- **OurAirports** se mantiene continuamente por la comunidad y refleja infraestructura aeroportuaria actualizada (activos vs cerrados).",
        "- **OpenFlights** (`routes.dat`) corresponde a un snapshot histórico global de rutas comerciales (corte principal ~2014). Es el estándar abierto de referencia para estudiar la topología estructural de la red aérea mundial (concentración *hub-and-spoke*, distancias geodésicas y brechas regionales), y sus limitaciones temporales se documentan explícitamente en el informe final.",
        "- **Natural Earth 1:110m** provee polígonos de países simplificados para análisis contextual y cálculo de densidad por población y área.",
    ])
    SOURCES_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[SAVE] Documentación de fuentes en {SOURCES_MD_PATH}")
    print("[DONE] Procesamiento completado correctamente.")


if __name__ == "__main__":
    process_all()
