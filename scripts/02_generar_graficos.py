#!/usr/bin/env python3
"""
Genera 4 gráficos analíticos en alta resolución (200 DPI) a partir de
`datos/procesados/aeropuertos_vuelos.gpkg` y `resumen_estadistico.json`.
"""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
GPKG = ROOT / "datos" / "procesados" / "aeropuertos_vuelos.gpkg"
SUMMARY = ROOT / "datos" / "procesados" / "resumen_estadistico.json"
OUT_DIR = ROOT / "mapas" / "graficos"

# Paleta editorial coherente con los mapas de QGIS
BG = "#F8FAFC"
CARD_BG = "#FFFFFF"
TEXT = "#0F172A"
MUTED = "#475569"
GRID = "#E2E8F0"
BLUE = "#0284C7"
NAVY = "#0F3D5E"
AMBER = "#D97706"
CORAL = "#DC2626"
TEAL = "#0D9488"
SLATE = "#64748B"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "figure.facecolor": BG,
    "axes.facecolor": CARD_BG,
    "text.color": TEXT,
    "axes.labelcolor": TEXT,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
})


def fmt_thousands(x, _pos=None):
    return f"{int(x):,}".replace(",", " ")


def chart_01_tipos_y_continentes(summary: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.6), dpi=200)
    fig.patch.set_facecolor(BG)

    # Panel A: Tipos de aeropuerto
    df_types = pd.DataFrame(summary["distribucion_tipos"]).sort_values("count", ascending=True)
    colors_t = [SLATE] * (len(df_types) - 1) + [NAVY]
    # Destacar aeropuertos grandes y medianos
    palette_map = {
        "small_airport": NAVY,
        "heliport": "#38BDF8",
        "medium_airport": TEAL,
        "seaplane_base": "#64748B",
        "large_airport": AMBER,
        "balloonport": "#94A3B8",
    }
    colors_t = [palette_map.get(t, SLATE) for t in df_types["type"]]
    bars1 = ax1.barh(df_types["type_es"], df_types["count"], color=colors_t, height=0.62, edgecolor="none")
    ax1.set_title("A. Infraestructura activa por tipo", fontsize=12, fontweight="bold", loc="left", pad=12)
    ax1.set_xlabel("Número de instalaciones (OurAirports)")
    ax1.xaxis.set_major_formatter(mticker.FuncFormatter(fmt_thousands))
    ax1.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    max_t = df_types["count"].max()
    ax1.set_xlim(0, max_t * 1.24)
    for bar, pct in zip(bars1, df_types["pct"]):
        w = bar.get_width()
        ax1.text(w + max_t * 0.015, bar.get_y() + bar.get_height() / 2,
                 f"{int(w):,} ({pct:.1f}%)".replace(",", " "),
                 va="center", fontsize=8.5, fontweight="bold", color=TEXT)

    # Panel B: Continentes
    cont_short = {
        "NA": "Norteamérica\n(incl. CA y Caribe)",
        "SA": "América del Sur",
        "EU": "Europa",
        "AS": "Asia",
        "AF": "África",
        "OC": "Oceanía",
        "AN": "Antártida",
    }
    df_cont = pd.DataFrame(summary["distribucion_continentes"]).sort_values("total_airports", ascending=True)
    df_cont["label"] = df_cont["continent"].map(cont_short).fillna(df_cont["continent_name"])
    colors_c = [AMBER if c in ("SA",) else (BLUE if c in ("NA", "EU", "AS") else "#94A3B8") for c in df_cont["continent"]]
    bars2 = ax2.barh(df_cont["label"], df_cont["total_airports"], color=colors_c, height=0.62)
    ax2.set_title("B. Distribución geográfica por continente", fontsize=12, fontweight="bold", loc="left", pad=12)
    ax2.set_xlabel("Número de instalaciones activas")
    ax2.xaxis.set_major_formatter(mticker.FuncFormatter(fmt_thousands))
    ax2.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    max_c = df_cont["total_airports"].max()
    ax2.set_xlim(0, max_c * 1.28)
    for bar, pct in zip(bars2, df_cont["pct_total"]):
        w = bar.get_width()
        ax2.text(w + max_c * 0.015, bar.get_y() + bar.get_height() / 2,
                 f"{int(w):,} ({pct:.1f}%)".replace(",", " "),
                 va="center", fontsize=8.5, fontweight="bold", color=TEXT)

    total_act = summary["limpieza_y_calidad"]["ourairports_activos_validos"]
    fig.suptitle(
        "Composición y asimetría territorial de la infraestructura aeroportuaria mundial",
        fontsize=14.5, fontweight="bold", y=0.98
    )
    fig.text(
        0.5, 0.015,
        f"Fuente: OurAirports (N = {total_act:,} instalaciones activas con coordenadas válidas; excluye aeropuertos cerrados). Elaboración propia.".replace(",", " "),
        ha="center", fontsize=8.5, color=MUTED, style="italic"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(OUT_DIR / "01_distribucion_tipos_y_continentes.png", dpi=200)
    plt.close(fig)


def clean_city_country(city: str, country: str, name: str) -> str:
    c = (city or name or "").split("(")[0].split("/")[0].strip()
    c_map = {
        "United States": "EE. UU.",
        "United Kingdom": "R. Unido",
        "United Arab Emirates": "EAU",
        "Dominican Republic": "Rep. Dom.",
        "Netherlands": "Países Bajos",
        "Germany": "Alemania",
        "France": "Francia",
        "Turkey": "Turquía",
        "Russia": "Rusia",
        "Brazil": "Brasil",
        "Mexico": "México",
        "Peru": "Perú",
        "Panama": "Panamá",
        "Puerto Rico": "P. Rico",
    }
    country_short = c_map.get(country, country)
    if len(c) > 16:
        c = c[:15].rstrip() + "…"
    return f"{c} ({country_short})"


def chart_02_top_hubs(summary: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 6.4), dpi=200)
    fig.patch.set_facecolor(BG)

    g12 = pd.DataFrame(summary["rankings"]["top_15_hubs_mundiales"][:12]).iloc[::-1]
    l12 = pd.DataFrame(summary["rankings"]["top_15_hubs_latam"][:12]).iloc[::-1]

    labels_g = [f"{r['iata_code']} — {clean_city_country(r['municipality'], r['country_name'], r['name'])}" for _, r in g12.iterrows()]
    labels_l = [f"{r['iata_code']} — {clean_city_country(r['municipality'], r['country_name'], r['name'])}" for _, r in l12.iterrows()]

    b1 = ax1.barh(labels_g, g12["unique_destinations"], color=BLUE, height=0.65, label="Total destinos")
    ax1.barh(labels_g, g12["intl_destinations"], color=NAVY, height=0.65, label="Destinos internacionales")
    ax1.set_title("A. Top 12 Mega-Hubs Mundiales", fontsize=12, fontweight="bold", loc="left", pad=26)
    ax1.set_xlabel("Destinos únicos conectados")
    ax1.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.set_xlim(0, g12["unique_destinations"].max() * 1.29)
    ax1.legend(loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, frameon=False, fontsize=8.5)
    for bar, tot, intl in zip(b1, g12["unique_destinations"], g12["intl_destinations"]):
        ax1.text(tot + 3.5, bar.get_y() + bar.get_height() / 2,
                 f"{int(tot)} ({int(intl)} intl.)", va="center", fontsize=8, fontweight="bold", color=TEXT)

    b2 = ax2.barh(labels_l, l12["unique_destinations"], color="#F59E0B", height=0.65, label="Total destinos")
    ax2.barh(labels_l, l12["intl_destinations"], color="#B45309", height=0.65, label="Destinos internacionales")
    ax2.set_title("B. Top 12 Hubs de América Latina", fontsize=12, fontweight="bold", loc="left", pad=26)
    ax2.set_xlabel("Destinos únicos conectados")
    ax2.grid(axis="x", color=GRID, linestyle="--", linewidth=0.7)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.set_xlim(0, l12["unique_destinations"].max() * 1.32)
    ax2.legend(loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, frameon=False, fontsize=8.5)
    for bar, tot, intl in zip(b2, l12["unique_destinations"], l12["intl_destinations"]):
        ax2.text(tot + 1.5, bar.get_y() + bar.get_height() / 2,
                 f"{int(tot)} ({int(intl)} intl.)", va="center", fontsize=8, fontweight="bold", color=TEXT)

    c = summary["concentracion_red"]
    fig.suptitle(
        "Arquitectura Hub-and-Spoke: principales nodos mundiales vs América Latina",
        fontsize=14.5, fontweight="bold", y=0.975
    )
    fig.text(
        0.5, 0.015,
        f"Nota: A escala global, el 10% de los aeropuertos comerciales ({c['top_10_pct_aeropuertos_n']}) concentra el {c['top_10_pct_aeropuertos_cuota_pct']}% de las conexiones. "
        "Fuente: OpenFlights + OurAirports.",
        ha="center", fontsize=8.5, color=MUTED, style="italic"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.92])
    fig.savefig(OUT_DIR / "02_top_hubs_mundiales_y_latam.png", dpi=200)
    plt.close(fig)


def chart_03_altitud_latam(summary: dict) -> None:
    gdf_latam = gpd.read_file(GPKG, layer="aeropuertos_latam")
    df = gdf_latam.dropna(subset=["elevation_m"]).copy()

    fig, ax = plt.subplots(figsize=(12.6, 6.9), dpi=200)
    fig.patch.set_facecolor(BG)

    # Bandas de altitud como fondo sutil
    ax.axvspan(-100, 500, color="#E0F2FE", alpha=0.35, label="Nivel del mar (<500 m)")
    ax.axvspan(500, 1500, color="#CCFBF1", alpha=0.30, label="Altitud baja (500–1 500 m)")
    ax.axvspan(1500, 2500, color="#FEF3C7", alpha=0.40, label="Media-alta (1 500–2 500 m)")
    ax.axvspan(2500, 4450, color="#FEE2E2", alpha=0.45, label="Gran altitud andina (>2 500 m)")

    sizes = 22 + (df["unique_destinations"] ** 1.15) * 4.2
    sc = ax.scatter(
        df["elevation_m"],
        df["unique_destinations"],
        s=sizes,
        c=df["intl_destinations"],
        cmap="viridis",
        alpha=0.82,
        edgecolor="#0F172A",
        linewidth=0.5,
        zorder=4,
    )
    cbar = plt.colorbar(sc, ax=ax, pad=0.02)
    cbar.set_label("Destinos internacionales", fontsize=9.5)

    # Offsets en puntos tipográficos (x, y) cuidadosamente ubicados para cero solapes
    annotations = {
        "GRU": (24, 14),
        "MEX": (20, 14),
        "CUN": (20, 12),
        "PTY": (22, -4),
        "BOG": (18, 14),
        "LIM": (36, 12),
        "GIG": (118, 14),
        "SCL": (30, 8),
        "SJO": (-26, -30),
        "EZE": (118, -10),
        "UIO": (14, 18),
        "MDE": (-72, 16),
        "AQP": (-92, 34),
        "CUZ": (-36, 40),
        "JUL": (-46, 30),
        "LPB": (-70, 28),
    }
    city_override = {
        "MEX": "CDMX",
        "EZE": "Buenos Aires",
        "GIG": "Río de Janeiro",
        "SJO": "San José",
        "LPB": "La Paz",
        "BOG": "Bogotá",
        "GRU": "São Paulo",
        "SCL": "Santiago",
        "LIM": "Lima",
        "PTY": "Panamá",
        "CUN": "Cancún",
        "UIO": "Quito",
        "MDE": "Medellín",
        "AQP": "Arequipa",
        "CUZ": "Cusco",
        "JUL": "Juliaca",
    }
    for code, (ox, oy) in annotations.items():
        row = df[df["iata_code"] == code]
        if row.empty:
            continue
        r = row.iloc[0]
        x, y = float(r["elevation_m"]), float(r["unique_destinations"])
        city = city_override.get(code, str(r["municipality"] or r["name"]).split("/")[0][:13])
        ax.annotate(
            f"{code} · {city} ({int(round(x)):,} m)".replace(",", " "),
            xy=(x, y),
            xytext=(ox, oy),
            textcoords="offset points",
            fontsize=7.6,
            fontweight="bold",
            color=TEXT,
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CBD5E1", alpha=0.92),
            arrowprops=dict(arrowstyle="-", color="#475569", lw=0.75, shrinkA=0, shrinkB=4),
            zorder=5,
        )

    ax.set_xlim(-100, 4450)
    ax.set_ylim(-4, 114)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(fmt_thousands))
    ax.set_xlabel("Altitud del aeropuerto (m s.n.m.)", fontsize=11)
    ax.set_ylabel("Número de destinos únicos conectados", fontsize=11)
    ax.grid(True, color=GRID, linestyle="--", linewidth=0.6, zorder=1)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=4, fontsize=8.5, frameon=False)

    r_corr = summary["latam_altitud"]["correlacion_altitud_destinos"]
    n_high = summary["latam_altitud"]["aeropuertos_sobre_2500m_n"]
    fig.suptitle(
        "Altitud vs conectividad aérea en América Latina y el Caribe",
        fontsize=14.5, fontweight="bold", y=0.975
    )
    fig.text(
        0.5, 0.015,
        f"N = {len(df)} aeropuertos comerciales con elevación registrada | {n_high} operan por encima de 2 500 m s.n.m. | "
        f"Correlación altitud–destinos: r = {r_corr:.3f}. Fuente: OurAirports + OpenFlights.",
        ha="center", fontsize=8.5, color=MUTED, style="italic"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.91])
    fig.savefig(OUT_DIR / "03_altitud_vs_conectividad_latam.png", dpi=200)
    plt.close(fig)


def chart_04_distancias_rutas(summary: dict) -> None:
    gdf_routes = gpd.read_file(GPKG, layer="rutas_aereas_globales")
    g_dist = gdf_routes["distance_km"].dropna().to_numpy()
    intra = gdf_routes[gdf_routes["intra_latam"]]["distance_km"].dropna().to_numpy()
    inter = gdf_routes[gdf_routes["touches_latam"] & (~gdf_routes["intra_latam"])]["distance_km"].dropna().to_numpy()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4), dpi=200, gridspec_kw={"width_ratios": [1.45, 1.0]})
    fig.patch.set_facecolor(BG)

    bins = np.linspace(0, 14000, 42)
    ax1.hist(g_dist, bins=bins, density=True, color=BLUE, alpha=0.45, edgecolor=NAVY, linewidth=0.35, label=f"Red global (n={len(g_dist):,})".replace(",", " "))
    ax1.hist(intra, bins=bins, density=True, color=TEAL, alpha=0.52, edgecolor="#115E59", linewidth=0.35, label=f"Intra-LATAM (n={len(intra):,})".replace(",", " "))
    ax1.hist(inter, bins=bins, density=True, color=CORAL, alpha=0.48, edgecolor="#991B1B", linewidth=0.35, label=f"Intercontinental LATAM (n={len(inter):,})".replace(",", " "))

    ax1.axvline(np.median(g_dist), color=NAVY, linestyle="--", linewidth=1.4, label=f"Mediana global: {np.median(g_dist):,.0f} km".replace(",", " "))
    ax1.axvline(np.median(inter), color="#991B1B", linestyle="--", linewidth=1.4, label=f"Mediana intercont. LATAM: {np.median(inter):,.0f} km".replace(",", " "))

    ax1.set_title("A. Distribución de densidad de distancias (km)", fontsize=12, fontweight="bold", loc="left", pad=10)
    ax1.set_xlabel("Distancia geodésica WGS84 (km)")
    ax1.set_ylabel("Densidad relativa")
    ax1.xaxis.set_major_formatter(mticker.FuncFormatter(fmt_thousands))
    ax1.grid(axis="y", color=GRID, linestyle="--", linewidth=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(fontsize=8.2, frameon=True, facecolor="white", edgecolor=GRID)

    # Panel B: Proporción por clase de distancia global vs LATAM
    order = ["Corta (<1500 km)", "Media (1500-4000 km)", "Larga (>4000 km)"]
    short_labels = ["Corta\n(<1 500 km)", "Media\n(1 500–4 000 km)", "Larga\n(>4 000 km)"]

    def pcts(arr):
        tot = len(arr)
        return [
            (arr < 1500).sum() / tot * 100,
            ((arr >= 1500) & (arr <= 4000)).sum() / tot * 100,
            (arr > 4000).sum() / tot * 100,
        ]

    p_g = pcts(g_dist)
    p_in = pcts(intra)
    p_ex = pcts(inter)

    x = np.arange(len(order))
    w = 0.25
    b_g = ax2.bar(x - w, p_g, width=w, color=BLUE, label="Global")
    b_in = ax2.bar(x, p_in, width=w, color=TEAL, label="Intra-LATAM")
    b_ex = ax2.bar(x + w, p_ex, width=w, color=CORAL, label="Intercont. LATAM")
    for bars in (b_g, b_in, b_ex):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.0f}%",
                     ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=TEXT)

    ax2.set_xticks(x)
    ax2.set_xticklabels(short_labels, fontsize=9.2)
    ax2.set_ylim(0, 88)
    ax2.set_ylabel("Porcentaje de rutas únicas (%)")
    ax2.set_title("B. Composición por rango de distancia", fontsize=12, fontweight="bold", loc="left", pad=10)
    ax2.grid(axis="y", color=GRID, linestyle="--", linewidth=0.6)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(fontsize=8.5, frameon=True, facecolor="white", edgecolor=GRID)

    fig.suptitle(
        "Estructura de distancias geodésicas: dominio de rutas cortas vs puentes intercontinentales",
        fontsize=14.2, fontweight="bold", y=0.98
    )
    fig.text(
        0.5, 0.015,
        "Distancias calculadas sobre el elipsoide WGS84 para pares únicos de aeropuertos (OpenFlights + OurAirports). Elaboración propia.",
        ha="center", fontsize=8.5, color=MUTED, style="italic"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(OUT_DIR / "04_distancias_rutas_distribucion.png", dpi=200)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    chart_01_tipos_y_continentes(summary)
    chart_02_top_hubs(summary)
    chart_03_altitud_latam(summary)
    chart_04_distancias_rutas(summary)
    print("[DONE] 4 gráficos generados en", OUT_DIR)


if __name__ == "__main__":
    main()
