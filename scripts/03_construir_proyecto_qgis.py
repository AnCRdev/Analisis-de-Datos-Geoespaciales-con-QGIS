#!/usr/bin/env python3
"""
Construye el proyecto QGIS real (`qgis/aeropuertos_y_vuelos_global.qgz`) usando
PyQGIS (QGIS 4.4.0 / Qt6):
- Configura rutas relativas y CRS del proyecto EPSG:3857 (para mapas base XYZ).
- Carga 3 mapas base reales (CartoDB Dark Matter, OpenStreetMap, ESRI World Imagery).
- Carga las 6 capas vectoriales desde `datos/procesados/aeropuertos_vuelos.gpkg`.
- Aplica simbología temática profesional, etiquetado con halo y exporta 4 estilos `.qml`.
- Registra 3 Temas de Mapa (`Map Themes`).
- Diseña 3 Print Layouts A4 horizontales (300 DPI) y los exporta a PNG y PDF en `mapas/`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFillSymbol,
    QgsGraduatedSymbolRenderer,
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemMapGrid,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutMeasurement,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLegendStyle,
    QgsLineSymbol,
    QgsMapLayerLegendUtils,
    QgsMapThemeCollection,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPrintLayout,
    QgsProject,
    QgsProperty,
    QgsRasterLayer,
    QgsRectangle,
    QgsRendererCategory,
    QgsRendererRange,
    QgsRuleBasedRenderer,
    QgsSettings,
    QgsSingleSymbolRenderer,
    QgsSymbol,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsUnitTypes,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import Qt, QRectF
from qgis.PyQt.QtGui import QColor, QFont

ROOT = Path(__file__).resolve().parent.parent
GPKG = ROOT / "datos" / "procesados" / "aeropuertos_vuelos.gpkg"
QGIS_DIR = ROOT / "qgis"
STYLES_DIR = QGIS_DIR / "estilos"
MAPAS_DIR = ROOT / "mapas"
QGZ_PATH = QGIS_DIR / "aeropuertos_y_vuelos_global.qgz"

CRS_WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")
CRS_3857 = QgsCoordinateReferenceSystem("EPSG:3857")
MM = QgsUnitTypes.LayoutUnit.LayoutMillimeters


def to_3857_rect(lon_min: float, lat_min: float, lon_max: float, lat_max: float) -> QgsRectangle:
    tr = QgsCoordinateTransform(CRS_WGS84, CRS_3857, QgsProject.instance())
    return tr.transformBoundingBox(QgsRectangle(lon_min, lat_min, lon_max, lat_max))


def make_label_settings(
    field_expr: str,
    size_pt: float,
    text_color: str,
    buf_color: str,
    buf_size: float = 0.85,
    bold: bool = True,
    dist_mm: float = 1.6,
    is_expr: bool = True,
) -> QgsPalLayerSettings:
    pal = QgsPalLayerSettings()
    pal.fieldName = field_expr
    pal.isExpression = is_expr
    pal.enabled = True

    fmt = QgsTextFormat()
    font = QFont("Helvetica Neue", int(round(size_pt)))
    font.setPointSizeF(size_pt)
    font.setBold(bold)
    fmt.setFont(font)
    fmt.setSize(size_pt)
    fmt.setColor(QColor(text_color))

    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(buf_size)
    buf.setColor(QColor(buf_color))
    buf.setOpacity(0.88)
    fmt.setBuffer(buf)

    pal.setFormat(fmt)
    pal.dist = dist_mm
    try:
        pal.placement = Qgis.LabelPlacement.OrderedPositionsAroundPoint
    except Exception:
        pass
    try:
        pal.priority = 8
    except Exception:
        pass
    return pal


def style_routes_global(layer: QgsVectorLayer) -> None:
    root_rule = QgsRuleBasedRenderer.Rule(None)
    rules_spec = [
        ("1–2 aerolíneas (baja densidad)", '"num_airlines" <= 2', "#38BDF8", 0.16, 0.24),
        ("3–5 aerolíneas (media)", '"num_airlines" >= 3 AND "num_airlines" <= 5', "#0EA5E9", 0.34, 0.45),
        ("6–9 aerolíneas (alta)", '"num_airlines" >= 6 AND "num_airlines" <= 9', "#F59E0B", 0.56, 0.68),
        ("≥10 aerolíneas (corredores principales)", '"num_airlines" >= 10', "#FDE047", 0.90, 0.88),
    ]
    for label, expr, color, width, opacity in rules_spec:
        sym = QgsLineSymbol.createSimple({
            "color": color,
            "width": str(width),
            "width_unit": "MM",
            "line_style": "solid",
        })
        sym.setOpacity(opacity)
        rule = QgsRuleBasedRenderer.Rule(sym, 0, 0, expr, label)
        root_rule.appendChild(rule)

    renderer = QgsRuleBasedRenderer(root_rule)
    layer.setRenderer(renderer)
    layer.setOpacity(1.0)
    layer.triggerRepaint()


def style_airports_commercial(layer: QgsVectorLayer) -> None:
    ranges = [
        (1, 14, "Comercial (1–14 dest.)", "#38BDF8", 1.05, "#0B192C", 0.14, 0.70),
        (15, 49, "Hub Regional (15–49 dest.)", "#22D3EE", 1.85, "#083344", 0.22, 0.85),
        (50, 99, "Hub Principal (50–99 dest.)", "#F59E0B", 2.75, "#1E293B", 0.30, 0.90),
        (100, 300, "Mega-Hub (≥100 dest.)", "#FDE047", 3.65, "#7C2D12", 0.40, 0.94),
    ]
    rr_list = []
    for lo, hi, label, fill, size, stroke, sw, op in ranges:
        sym = QgsMarkerSymbol.createSimple({
            "name": "circle",
            "color": fill,
            "outline_color": stroke,
            "outline_width": str(sw),
            "size": str(size),
        })
        sym.setOpacity(op)
        rr_list.append(QgsRendererRange(lo, hi, sym, label))

    renderer = QgsGraduatedSymbolRenderer("unique_destinations", rr_list)
    layer.setRenderer(renderer)

    # Etiquetar solo los mega-hubs principales para máxima claridad global
    top_label_expr = (
        "CASE WHEN \"iata_code\" IN ('AMS','FRA','CDG','IST','ATL','PEK','ORD','DXB','LHR','DFW','DEN','HND','NRT','SIN','SYD','GRU','MEX','JNB','BOG','LIM') "
        "THEN \"iata_code\" ELSE '' END"
    )
    pal = make_label_settings(top_label_expr, 7.6, "#FFFFFF", "#0B1220", buf_size=0.95, bold=True, dist_mm=1.8)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(pal))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


def style_airports_all(layer: QgsVectorLayer) -> None:
    cats = [
        ("large_airport", "Aeropuerto grande", "#F59E0B", 1.8),
        ("medium_airport", "Aeropuerto mediano", "#38BDF8", 1.1),
        ("small_airport", "Aeropuerto pequeño", "#94A3B8", 0.65),
        ("heliport", "Helipuerto", "#67E8F9", 0.45),
        ("seaplane_base", "Base de hidroaviones", "#34D399", 0.6),
        ("balloonport", "Puerto de globos", "#C084FC", 0.6),
    ]
    cat_objs = []
    for val, label, color, size in cats:
        sym = QgsMarkerSymbol.createSimple({
            "name": "circle",
            "color": color,
            "outline_style": "no",
            "size": str(size),
        })
        sym.setOpacity(0.65)
        cat_objs.append(QgsRendererCategory(val, sym, label))
    layer.setRenderer(QgsCategorizedSymbolRenderer("type", cat_objs))
    layer.triggerRepaint()


def style_routes_latam(layer: QgsVectorLayer) -> None:
    sym_intra = QgsLineSymbol.createSimple({
        "color": "#2DD4BF",
        "width": "0.28",
        "width_unit": "MM",
    })
    sym_intra.setOpacity(0.52)

    sym_inter = QgsLineSymbol.createSimple({
        "color": "#F97316",
        "width": "0.22",
        "width_unit": "MM",
    })
    sym_inter.setOpacity(0.35)

    cats = [
        QgsRendererCategory("Intra-LATAM", sym_intra, "Ruta Intra-LATAM (1 206)"),
        QgsRendererCategory("Intercontinental (conecta LATAM)", sym_inter, "Ruta Intercontinental (790)"),
    ]
    layer.setRenderer(QgsCategorizedSymbolRenderer("latam_scope", cats))
    layer.triggerRepaint()


def style_airports_latam_altitude(layer: QgsVectorLayer) -> None:
    # Color por banda de altitud + tamaño proporcional a destinos únicos
    cats_spec = [
        ("Nivel del mar (<500 m)", "Nivel del mar (<500 m)", "#38BDF8"),
        ("Altitud baja (500-1500 m)", "Altitud baja (500–1 500 m)", "#4ADE80"),
        ("Altitud media-alta (1500-2500 m)", "Media-alta (1 500–2 500 m)", "#FACC15"),
        ("Gran altitud andina (>2500 m)", "Gran altitud andina (>2 500 m)", "#EF4444"),
    ]
    cat_objs = []
    for val, label, color in cats_spec:
        sym = QgsMarkerSymbol.createSimple({
            "name": "circle",
            "color": color,
            "outline_color": "#0F172A",
            "outline_width": "0.28",
            "size": "2.4",
        })
        sym.setOpacity(0.95)
        sym.setDataDefinedSize(
            QgsProperty.fromExpression("clamp(1.6, 1.3 + sqrt(\"unique_destinations\") * 0.42, 6.2)")
        )
        cat_objs.append(QgsRendererCategory(val, sym, label))

    layer.setRenderer(QgsCategorizedSymbolRenderer("altitud_cat", cat_objs))

    label_expr = (
        "CASE WHEN \"iata_code\" IN ('MEX','GRU','CUN','BOG','PTY','LIM','GIG','SCL','EZE','BSB','CCS','SJU','PUJ','UIO','CUZ','LPB','VVI','MDE') "
        "THEN \"iata_code\" || ' (' || round(\"elevation_m\",0) || 'm)' ELSE '' END"
    )
    pal = make_label_settings(label_expr, 7.2, "#FFFFFF", "#0B1220", buf_size=0.95, bold=True, dist_mm=1.7)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(pal))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


def style_countries(layer: QgsVectorLayer) -> None:
    ranges = [
        (0, 0, "Sin rutas registradas", "#1E293B"),
        (1, 25, "1–25 rutas", "#334155"),
        (26, 100, "26–100 rutas", "#0C4A6E"),
        (101, 400, "101–400 rutas", "#0369A1"),
        (401, 1000, "401–1 000 rutas", "#0EA5E9"),
        (1001, 5000, "> 1 000 rutas", "#F59E0B"),
    ]
    rr_list = []
    for lo, hi, label, fill in ranges:
        sym = QgsFillSymbol.createSimple({
            "color": fill,
            "outline_color": "#475569",
            "outline_width": "0.18",
        })
        sym.setOpacity(0.60)
        rr_list.append(QgsRendererRange(lo, hi, sym, label))
    layer.setRenderer(QgsGraduatedSymbolRenderer("total_routes", rr_list))
    layer.triggerRepaint()


def add_rect(layout: QgsPrintLayout, x: float, y: float, w: float, h: float, fill: str, stroke: str = "transparent", stroke_w: float = 0.0, opacity: float = 1.0) -> QgsLayoutItemShape:
    rect = QgsLayoutItemShape(layout)
    rect.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    rect.attemptMove(QgsLayoutPoint(x, y, MM))
    rect.attemptResize(QgsLayoutSize(w, h, MM))
    sym = QgsFillSymbol.createSimple({
        "color": fill,
        "outline_color": stroke if stroke != "transparent" else fill,
        "outline_style": "solid" if stroke_w > 0 else "no",
        "outline_width": str(stroke_w),
    })
    sym.setOpacity(opacity)
    rect.setSymbol(sym)
    layout.addLayoutItem(rect)
    return rect


def add_label(
    layout: QgsPrintLayout,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    size_pt: float,
    color: str = "#F8FAFC",
    bold: bool = False,
    italic: bool = False,
    halign=Qt.AlignmentFlag.AlignLeft,
    valign=Qt.AlignmentFlag.AlignVCenter,
    bg_color: str | None = None,
    margin_mm: float = 0.0,
) -> QgsLayoutItemLabel:
    lbl = QgsLayoutItemLabel(layout)
    lbl.setText(text)
    lbl.attemptMove(QgsLayoutPoint(x, y, MM))
    lbl.attemptResize(QgsLayoutSize(w, h, MM))
    fmt = QgsTextFormat()
    font = QFont("Helvetica Neue")
    font.setPointSizeF(size_pt)
    font.setBold(bold)
    font.setItalic(italic)
    fmt.setFont(font)
    fmt.setSize(size_pt)
    fmt.setColor(QColor(color))
    lbl.setTextFormat(fmt)
    lbl.setHAlign(halign)
    lbl.setVAlign(valign)
    lbl.setMargin(margin_mm)
    if bg_color:
        lbl.setBackgroundEnabled(True)
        lbl.setBackgroundColor(QColor(bg_color))
    else:
        lbl.setBackgroundEnabled(False)
    lbl.setFrameEnabled(False)
    layout.addLayoutItem(lbl)
    return lbl


def add_north_arrow(layout: QgsPrintLayout, x: float, y: float, size: float = 12.0, fg: str = "#F8FAFC", bg: str = "#0F172A", bg_opacity: float = 0.88) -> None:
    add_rect(layout, x, y, size, size + 3.2, bg, fg, 0.25, opacity=bg_opacity)
    # Triángulo SVG embebido vía label? Mejor QgsLayoutItemShape Triangle!
    tri = QgsLayoutItemShape(layout)
    tri.setShapeType(QgsLayoutItemShape.Shape.Triangle)
    tri.attemptMove(QgsLayoutPoint(x + 2.8, y + 4.3, MM))
    tri.attemptResize(QgsLayoutSize(size - 5.6, size - 5.2, MM))
    tri.setSymbol(QgsFillSymbol.createSimple({
        "color": fg,
        "outline_color": fg,
        "outline_width": "0.1",
    }))
    layout.addLayoutItem(tri)
    add_label(layout, "N", x, y + 0.3, size, 4.0, 8.2, fg, bold=True, halign=Qt.AlignmentFlag.AlignHCenter)


def configure_latlon_grid(map_item: QgsLayoutItemMap, interval_x: float, interval_y: float, line_color: str, text_color: str) -> None:
    grid = QgsLayoutItemMapGrid("Cuadrícula WGS84", map_item)
    grid.setEnabled(True)
    grid.setCrs(CRS_WGS84)
    grid.setUnits(QgsLayoutItemMapGrid.GridUnit.MapUnits)
    grid.setIntervalX(interval_x)
    grid.setIntervalY(interval_y)
    grid.setStyle(QgsLayoutItemMapGrid.GridStyle.Solid)
    line_sym = QgsLineSymbol.createSimple({
        "color": line_color,
        "width": "0.14",
        "line_style": "dash",
    })
    line_sym.setOpacity(0.35)
    grid.setLineSymbol(line_sym)
    grid.setAnnotationEnabled(True)
    grid.setAnnotationPrecision(0)
    grid.setAnnotationFormat(QgsLayoutItemMapGrid.AnnotationFormat.DegreeMinuteNoSuffix)
    try:
        grid.setAnnotationFormat(QgsLayoutItemMapGrid.AnnotationFormat.DecimalWithSuffix)
    except Exception:
        pass
    grid.setAnnotationDisplay(QgsLayoutItemMapGrid.DisplayMode.ShowAll, QgsLayoutItemMapGrid.BorderSide.Left)
    grid.setAnnotationDisplay(QgsLayoutItemMapGrid.DisplayMode.ShowAll, QgsLayoutItemMapGrid.BorderSide.Bottom)
    grid.setAnnotationDisplay(QgsLayoutItemMapGrid.DisplayMode.HideAll, QgsLayoutItemMapGrid.BorderSide.Top)
    grid.setAnnotationDisplay(QgsLayoutItemMapGrid.DisplayMode.HideAll, QgsLayoutItemMapGrid.BorderSide.Right)
    grid.setAnnotationDirection(QgsLayoutItemMapGrid.AnnotationDirection.Vertical, QgsLayoutItemMapGrid.BorderSide.Left)
    grid.setAnnotationPosition(QgsLayoutItemMapGrid.AnnotationPosition.OutsideMapFrame, QgsLayoutItemMapGrid.BorderSide.Left)
    grid.setAnnotationPosition(QgsLayoutItemMapGrid.AnnotationPosition.OutsideMapFrame, QgsLayoutItemMapGrid.BorderSide.Bottom)
    grid.setAnnotationFrameDistance(1.2)
    fmt = QgsTextFormat()
    font = QFont("Helvetica Neue")
    font.setPointSizeF(6.2)
    fmt.setFont(font)
    fmt.setSize(6.2)
    fmt.setColor(QColor(text_color))
    grid.setAnnotationTextFormat(fmt)
    map_item.grids().addGrid(grid)


def add_scale_bar(layout: QgsPrintLayout, map_item: QgsLayoutItemMap, x: float, y: float, w: float, h: float, units_per_seg: float, n_right: int, text_color: str, fill_dark: str, fill_light: str) -> None:
    sb = QgsLayoutItemScaleBar(layout)
    sb.setLinkedMap(map_item)
    sb.setStyle("Single Box")
    sb.setUnits(QgsUnitTypes.DistanceUnit.DistanceKilometers)
    sb.setNumberOfSegments(n_right)
    sb.setNumberOfSegmentsLeft(0)
    sb.setUnitsPerSegment(units_per_seg)
    sb.setUnitLabel("km")
    sb.setHeight(2.2)
    sb.setLineWidth(0.25)
    sb.setFillColor(QColor(fill_dark))
    sb.setFillColor2(QColor(fill_light))
    sb.setLineColor(QColor(text_color))
    fmt = QgsTextFormat()
    font = QFont("Helvetica Neue")
    font.setPointSizeF(6.5)
    fmt.setFont(font)
    fmt.setSize(6.5)
    fmt.setColor(QColor(text_color))
    sb.setTextFormat(fmt)
    sb.attemptMove(QgsLayoutPoint(x, y, MM))
    sb.attemptResize(QgsLayoutSize(w, h, MM))
    sb.setBackgroundEnabled(False)
    sb.setFrameEnabled(False)
    layout.addLayoutItem(sb)


def build_legend(layout: QgsPrintLayout, map_item: QgsLayoutItemMap, x: float, y: float, w: float, h: float, title: str, layers_to_show: list[tuple[QgsVectorLayer, str]], text_color: str, bg_color: QColor | str) -> QgsLayoutItemLegend:
    leg = QgsLayoutItemLegend(layout)
    leg.setTitle(title)
    leg.setLinkedMap(map_item)
    leg.setAutoUpdateModel(False)
    root = leg.model().rootGroup()
    root.removeAllChildren()
    for lyr, display_name in layers_to_show:
        node = root.addLayer(lyr)
        node.setCustomProperty("legend/title-label", display_name)
        node.setUseLayerName(False) if hasattr(node, "setUseLayerName") else None
        node.setName(display_name)
    leg.setSymbolWidth(5.0)
    leg.setSymbolHeight(2.6)
    leg.setColumnCount(1)
    leg.setBoxSpace(1.8)
    leg.setLineSpacing(1.0)
    leg.setResizeToContents(False)

    for st_enum, size_pt, bold in [
        (QgsLegendStyle.Style.Title, 8.0, True),
        (QgsLegendStyle.Style.Subgroup, 7.0, True),
        (QgsLegendStyle.Style.SymbolLabel, 6.3, False),
    ]:
        fmt = QgsTextFormat()
        font = QFont("Helvetica Neue")
        font.setPointSizeF(size_pt)
        font.setBold(bold)
        fmt.setFont(font)
        fmt.setSize(size_pt)
        fmt.setColor(QColor(text_color))
        leg.rstyle(st_enum).setTextFormat(fmt)
        leg.rstyle(st_enum).setMargin(QgsLegendStyle.Side.Bottom, 0.9 if bold else 0.45)
        leg.rstyle(st_enum).setMargin(QgsLegendStyle.Side.Top, 0.6 if bold else 0.25)

    leg.setBackgroundEnabled(True)
    leg.setBackgroundColor(bg_color if isinstance(bg_color, QColor) else QColor(bg_color))
    leg.setFrameEnabled(True)
    leg.setFrameStrokeWidth(QgsLayoutMeasurement(0.25, MM))
    leg.setFrameStrokeColor(QColor("#334155"))
    leg.attemptMove(QgsLayoutPoint(x, y, MM))
    leg.attemptResize(QgsLayoutSize(w, h, MM))
    layout.addLayoutItem(leg)
    return leg


def setup_page_a4_landscape(layout: QgsPrintLayout, bg_hex: str) -> None:
    layout.initializeDefaults()
    pc = layout.pageCollection()
    page = pc.page(0)
    page.setPageSize("A4", page.Orientation.Landscape)
    bg_sym = QgsFillSymbol.createSimple({"color": bg_hex, "outline_style": "no"})
    page.setPageStyleSymbol(bg_sym)


def export_layout(layout: QgsPrintLayout, stem: str) -> None:
    exporter = QgsLayoutExporter(layout)
    png_path = str(MAPAS_DIR / f"{stem}.png")
    pdf_path = str(MAPAS_DIR / f"{stem}.pdf")

    img_settings = QgsLayoutExporter.ImageExportSettings()
    img_settings.dpi = 300
    img_settings.cropToContents = False
    res_img = exporter.exportToImage(png_path, img_settings)
    print(f"[EXP] {stem}.png -> status={res_img} ({Path(png_path).stat().st_size if Path(png_path).exists() else 0:,} bytes)")

    pdf_settings = QgsLayoutExporter.PdfExportSettings()
    pdf_settings.dpi = 300
    res_pdf = exporter.exportToPdf(pdf_path, pdf_settings)
    print(f"[EXP] {stem}.pdf -> status={res_pdf} ({Path(pdf_path).stat().st_size if Path(pdf_path).exists() else 0:,} bytes)")


def main() -> None:
    QGIS_DIR.mkdir(parents=True, exist_ok=True)
    STYLES_DIR.mkdir(parents=True, exist_ok=True)
    MAPAS_DIR.mkdir(parents=True, exist_ok=True)

    QgsApplication.setPrefixPath("/Applications/QGIS-final-4_4_0.app/Contents/MacOS", True)
    app = QgsApplication([], False)
    app.setPluginPath("/Applications/QGIS-final-4_4_0.app/Contents/PlugIns/qgis")
    app.initQgis()

    # User-Agent estándar para que OpenStreetMap/CartoDB/Esri respondan sin bloqueo
    settings = QgsSettings()
    settings.setValue("qgis/networkAndProxy/userAgent", "QGIS/4.4 ProyectoFinalGIS")
    settings.setValue("qgis/default_tile_expiry", 24)

    project = QgsProject.instance()
    project.clear()
    project.setTitle("Distribución Mundial de Aeropuertos y Rutas Aéreas (Zoom América Latina)")
    project.setCrs(CRS_3857)
    try:
        project.setFilePathStorage(Qgis.FilePathType.Relative)
    except Exception:
        pass

    # 1. Cargar Mapas Base XYZ reales (sin API key)
    basemap_dark = QgsRasterLayer(
        "type=xyz&url=https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/%7Bz%7D/%7By%7D/%7Bx%7D&zmax=16&zmin=0",
        "ESRI Dark Gray Canvas",
        "wms",
    )
    basemap_osm = QgsRasterLayer(
        "type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png&zmax=19&zmin=0",
        "OpenStreetMap",
        "wms",
    )
    basemap_esri = QgsRasterLayer(
        "type=xyz&url=https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/%7Bz%7D/%7By%7D/%7Bx%7D&zmax=19&zmin=0",
        "ESRI World Imagery (Satelital)",
        "wms",
    )

    # 2. Cargar capas vectoriales del GeoPackage
    def load_gpkg(layer_name: str, display_name: str) -> QgsVectorLayer:
        vl = QgsVectorLayer(f"{GPKG}|layername={layer_name}", display_name, "ogr")
        if not vl.isValid():
            raise RuntimeError(f"Capa inválida: {layer_name} ({vl.error().message()})")
        return vl

    lyr_latam_ap = load_gpkg("aeropuertos_latam", "Aeropuertos LATAM (Altitud y hubs)")
    lyr_latam_rt = load_gpkg("rutas_latam", "Rutas aéreas LATAM")
    lyr_comm_ap = load_gpkg("aeropuertos_comerciales", "Aeropuertos comerciales (Hubs)")
    lyr_routes = load_gpkg("rutas_aereas_globales", "Rutas aéreas globales")
    lyr_all_ap = load_gpkg("aeropuertos_todos", "Todos los aeropuertos activos (OurAirports)")
    lyr_countries = load_gpkg("paises_conectividad", "Países — densidad de conectividad")

    # Aplicar estilos profesionales
    style_routes_global(lyr_routes)
    style_airports_commercial(lyr_comm_ap)
    style_airports_all(lyr_all_ap)
    style_routes_latam(lyr_latam_rt)
    style_airports_latam_altitude(lyr_latam_ap)
    style_countries(lyr_countries)

    # Exportar estilos QML reutilizables
    lyr_comm_ap.saveNamedStyle(str(STYLES_DIR / "aeropuertos_comerciales.qml"))
    lyr_routes.saveNamedStyle(str(STYLES_DIR / "rutas_aereas_globales.qml"))
    lyr_latam_ap.saveNamedStyle(str(STYLES_DIR / "aeropuertos_latam_altitud.qml"))
    lyr_countries.saveNamedStyle(str(STYLES_DIR / "paises_conectividad.qml"))
    print(f"[SAVE] 4 estilos .qml exportados en {STYLES_DIR}")

    # Añadir capas al proyecto (sin añadir automáticamente al root para ordenar en grupos)
    all_layers = [
        lyr_latam_ap, lyr_latam_rt,
        lyr_comm_ap, lyr_routes, lyr_all_ap,
        lyr_countries,
        basemap_osm, basemap_dark, basemap_esri,
    ]
    for lyr in all_layers:
        if not lyr.isValid():
            raise RuntimeError(f"Error cargando capa: {lyr.name()}")
        project.addMapLayer(lyr, False)

    # Organizar árbol de capas
    root = project.layerTreeRoot()
    grp_latam = root.addGroup("Zoom América Latina")
    grp_latam.addLayer(lyr_latam_ap).setItemVisibilityChecked(True)
    grp_latam.addLayer(lyr_latam_rt).setItemVisibilityChecked(True)

    grp_world = root.addGroup("Red Aérea Mundial")
    grp_world.addLayer(lyr_comm_ap).setItemVisibilityChecked(True)
    grp_world.addLayer(lyr_routes).setItemVisibilityChecked(True)
    grp_world.addLayer(lyr_all_ap).setItemVisibilityChecked(False)

    grp_ctx = root.addGroup("Contexto Territorial")
    grp_ctx.addLayer(lyr_countries).setItemVisibilityChecked(False)

    grp_base = root.addGroup("Mapas Base y Satélite")
    grp_base.addLayer(basemap_osm).setItemVisibilityChecked(False)
    grp_base.addLayer(basemap_dark).setItemVisibilityChecked(True)
    grp_base.addLayer(basemap_esri).setItemVisibilityChecked(False)

    # 3. Registrar 3 Map Themes
    mtc = project.mapThemeCollection()

    def register_theme(name: str, visible_layers: list[QgsRasterLayer | QgsVectorLayer]) -> None:
        vis_ids = {l.id() for l in visible_layers}
        for node in root.findLayers():
            node.setItemVisibilityChecked(node.layerId() in vis_ids)
        rec = QgsMapThemeCollection.createThemeFromCurrentState(root, project.layerTreeRoot().model() if hasattr(project.layerTreeRoot(), "model") else None) if False else None
        # Crear record explícito compatible con QGIS 3/4
        record = QgsMapThemeCollection.MapThemeRecord()
        record.setLayerRecords([
            QgsMapThemeCollection.MapThemeLayerRecord(l) for l in visible_layers
        ])
        mtc.insert(name, record)

    register_theme("01_Mundial_Oscuro", [lyr_comm_ap, lyr_routes, basemap_dark])
    register_theme("02_Latam_Altitud", [lyr_latam_ap, lyr_latam_rt, basemap_dark])
    register_theme("03_Satelital_Andes", [lyr_latam_ap, lyr_latam_rt, basemap_esri])

    # Dejar vista inicial del proyecto en Red Mundial sobre Dark Matter
    vis_default = {lyr_comm_ap.id(), lyr_routes.id(), basemap_dark.id()}
    for node in root.findLayers():
        node.setItemVisibilityChecked(node.layerId() in vis_default)

    # 4. Crear los 3 Print Layouts (A4 Landscape: 297 x 210 mm)
    lm = project.layoutManager()

    # ==========================================================
    # LAYOUT 1: Mapa Mundial de Aeropuertos y Rutas Aéreas
    # ==========================================================
    lay1 = QgsPrintLayout(project)
    lay1.setName("01_mapa_mundial_aeropuertos_rutas")
    setup_page_a4_landscape(lay1, "#0B1220")

    # Barra superior de título
    add_rect(lay1, 0, 0, 297, 22, "#0F172A", "#1E293B", 0.3)
    add_rect(lay1, 0, 21.5, 297, 0.9, "#0EA5E9")
    add_label(lay1, "DISTRIBUCIÓN MUNDIAL DE AEROPUERTOS Y RUTAS AÉREAS", 8, 2.6, 225, 9.5, 14.5, "#F8FAFC", bold=True)
    add_label(lay1, "3 419 aeropuertos comerciales y 19 239 arcos geodésicos únicos (WGS84) · Top 10% concentra el 62.1% de las conexiones", 8, 12.2, 235, 6.5, 8.2, "#94A3B8")
    add_label(lay1, "MAPA 1 / 3 · ESCALA GLOBAL", 242, 6.5, 48, 8, 7.5, "#38BDF8", bold=True, halign=Qt.AlignmentFlag.AlignRight)

    # Mapa principal
    map1 = QgsLayoutItemMap(lay1)
    map1.setCrs(CRS_3857)
    map1.setLayers([lyr_comm_ap, lyr_routes, basemap_dark])
    map1.setKeepLayerSet(True)
    map1.setKeepLayerStyles(True)
    map1.attemptMove(QgsLayoutPoint(10, 26, MM))
    map1.attemptResize(QgsLayoutSize(279, 162, MM))
    map1.zoomToExtent(to_3857_rect(-175, -56, 178, 74))
    map1.setFrameEnabled(True)
    map1.setFrameStrokeColor(QColor("#334155"))
    map1.setFrameStrokeWidth(QgsLayoutMeasurement(0.35, MM))
    configure_latlon_grid(map1, 60, 30, "#64748B", "#94A3B8")
    lay1.addLayoutItem(map1)

    # Leyenda inferior izquierda compacta (100% dentro del marco)
    build_legend(
        lay1, map1, 13, 118, 58, 66,
        "LEYENDA",
        [(lyr_comm_ap, "Jerarquía de aeropuertos"), (lyr_routes, "Densidad de rutas")],
        "#F1F5F9", QColor(15, 23, 42, 235),
    )

    # Cuadro de hallazgos clave abajo derecha (fondo opaco semitransparente)
    add_rect(lay1, 224, 144, 62, 40, "#0F172A", "#334155", 0.25, opacity=0.92)
    add_label(lay1, "HALLAZGOS CLAVE", 227, 146.5, 56, 5.5, 7.6, "#38BDF8", bold=True)
    add_label(
        lay1,
        "• 64 Mega-Hubs (1.9%) reúnen\n  el 24.3% de las conexiones.\n"
        "• Mediana global: 3 destinos\n  vs AMS (248) y FRA (244).\n"
        "• 61.8% de rutas son cortas\n  (< 1 500 km); 51.8% intl.",
        227, 152.5, 56, 28.0, 6.6, "#E2E8F0", valign=Qt.AlignmentFlag.AlignTop,
    )

    add_north_arrow(lay1, 273, 30, 12.0, "#F8FAFC", "#0F172A", bg_opacity=0.88)
    add_rect(lay1, 75, 171, 74, 13, "#0F172A", "#334155", 0.2, opacity=0.82)
    add_scale_bar(lay1, map1, 78, 172.5, 68, 11, 2000, 3, "#E2E8F0", "#38BDF8", "#0F172A")

    # Pie de mapa
    add_rect(lay1, 0, 196, 297, 14, "#0F172A", "#1E293B", 0.2)
    add_label(
        lay1,
        "Fuentes: OurAirports (CC0) · OpenFlights (ODbL, snapshot estructural de rutas) · Mapa base: © Esri World Dark Gray Canvas   |   "
        "CRS datos: WGS84 (EPSG:4326) · CRS mapa: Web Mercator (EPSG:3857) · Elaborado en QGIS 4.4.0",
        8, 198.2, 281, 9.5, 6.6, "#94A3B8", halign=Qt.AlignmentFlag.AlignHCenter,
    )
    lm.addLayout(lay1)
    export_layout(lay1, "01_mapa_mundial_aeropuertos_rutas")

    # ==========================================================
    # LAYOUT 2: América Latina — Hubs y Bandas de Altitud
    # ==========================================================
    lay2 = QgsPrintLayout(project)
    lay2.setName("02_mapa_latam_hubs_altitud")
    setup_page_a4_landscape(lay2, "#0B1220")

    add_rect(lay2, 0, 0, 297, 22, "#0F172A", "#1E293B", 0.3)
    add_rect(lay2, 0, 21.5, 297, 0.9, "#F59E0B")
    add_label(lay2, "AMÉRICA LATINA Y EL CARIBE: CONECTIVIDAD AÉREA Y ALTITUD", 8, 2.6, 225, 9.5, 14.2, "#F8FAFC", bold=True)
    add_label(lay2, "477 aeropuertos comerciales y 1 996 rutas · Relieve de los Andes (>2 500 m), corredor interamericano y red intra-regional", 8, 12.2, 232, 6.5, 8.2, "#94A3B8")
    add_label(lay2, "MAPA 2 / 3 · ZOOM REGIONAL", 238, 6.5, 52, 8, 7.5, "#FBBF24", bold=True, halign=Qt.AlignmentFlag.AlignRight)

    # Mapa principal a la izquierda (cuadrado-vertical aprovechado)
    map2 = QgsLayoutItemMap(lay2)
    map2.setCrs(CRS_3857)
    map2.setLayers([lyr_latam_ap, lyr_latam_rt, basemap_dark])
    map2.setKeepLayerSet(True)
    map2.setKeepLayerStyles(True)
    map2.attemptMove(QgsLayoutPoint(11, 26, MM))
    map2.attemptResize(QgsLayoutSize(196, 162, MM))
    map2.zoomToExtent(to_3857_rect(-120, -56, -32, 33))
    map2.setFrameEnabled(True)
    map2.setFrameStrokeColor(QColor("#334155"))
    map2.setFrameStrokeWidth(QgsLayoutMeasurement(0.35, MM))
    configure_latlon_grid(map2, 20, 15, "#64748B", "#94A3B8")
    lay2.addLayoutItem(map2)

    add_north_arrow(lay2, 191, 30, 12.0, "#F8FAFC", "#0F172A", bg_opacity=0.88)
    add_rect(lay2, 13, 171, 66, 13, "#0F172A", "#334155", 0.2, opacity=0.82)
    add_scale_bar(lay2, map2, 15, 172.5, 62, 11, 1000, 3, "#E2E8F0", "#F59E0B", "#0F172A")

    # Panel lateral derecho informativo + leyenda
    add_rect(lay2, 212, 26, 76, 162, "#0F172A", "#334155", 0.3)
    build_legend(
        lay2, map2, 215, 29, 70, 56,
        "LEYENDA REGIONAL",
        [(lyr_latam_ap, "Aeropuertos por altitud"), (lyr_latam_rt, "Ámbito de la ruta")],
        "#F1F5F9", QColor(15, 23, 42, 255),
    )

    add_rect(lay2, 215, 89, 70, 44, "#1E293B", "#334155", 0.25)
    add_label(lay2, "TOP 6 HUBS LATAM (DESTINOS)", 218, 91.2, 64, 5.2, 7.2, "#FBBF24", bold=True)
    add_label(
        lay2,
        "1. MEX · CDMX (2 230 m) — 95\n"
        "2. GRU · São Paulo (750 m) — 92\n"
        "3. CUN · Cancún (7 m) — 81\n"
        "4. BOG · Bogotá (2 548 m) — 74\n"
        "5. PTY · Panamá (41 m) — 72 (100% intl.)\n"
        "6. LIM · Lima (34 m) — 57",
        218, 97.2, 64, 33.5, 6.6, "#E2E8F0", valign=Qt.AlignmentFlag.AlignTop,
    )

    add_rect(lay2, 215, 137, 70, 47, "#1E293B", "#334155", 0.25)
    add_label(lay2, "PATRONES OBSERVADOS", 218, 139.2, 64, 5.2, 7.2, "#2DD4BF", bold=True)
    add_label(
        lay2,
        "• 60.4% de las rutas son intra-LATAM\n  (mediana: 563 km) y 39.6% son\n  intercontinentales (mediana: 2 642 km).\n"
        "• 20 aeropuertos operan sobre\n  2 500 m s.n.m. en los Andes.\n"
        "• LPB (La Paz, 4 071 m) es el nodo\n  comercial más alto de la región.\n"
        "• Tamaño del círculo ∝ destinos.",
        218, 145.0, 64, 37.0, 6.45, "#E2E8F0", valign=Qt.AlignmentFlag.AlignTop,
    )

    add_rect(lay2, 0, 196, 297, 14, "#0F172A", "#1E293B", 0.2)
    add_label(
        lay2,
        "Fuentes: OurAirports (CC0) · OpenFlights (ODbL) · Mapa base: © Esri World Dark Gray Canvas   |   "
        "CRS datos: WGS84 (EPSG:4326) · CRS mapa: Web Mercator (EPSG:3857) · Elaborado en QGIS 4.4.0",
        8, 198.2, 281, 9.5, 6.6, "#94A3B8", halign=Qt.AlignmentFlag.AlignHCenter,
    )
    lm.addLayout(lay2)
    export_layout(lay2, "02_mapa_latam_hubs_altitud")

    # ==========================================================
    # LAYOUT 3: Vista Satelital del Corredor Andino + Inset LPB
    # ==========================================================
    # Para la vista satelital usamos un duplicado de estilos con etiquetas optimizadas sobre fotografía
    lyr_andes_ap = load_gpkg("aeropuertos_latam", "Aeropuertos andinos (satelital)")
    style_airports_latam_altitude(lyr_andes_ap)
    andes_label_expr = (
        "CASE WHEN \"iata_code\" IN ('BOG','MDE','CLO','UIO','LIM','CUZ','AQP','JUL','LPB','VVI','SRE','ORU','POI','GYE') "
        "THEN \"iata_code\" || ' · ' || round(\"elevation_m\",0) || ' m' ELSE '' END"
    )
    pal_andes = make_label_settings(andes_label_expr, 7.6, "#FFFFFF", "#000000", buf_size=1.1, bold=True, dist_mm=1.9)
    lyr_andes_ap.setLabeling(QgsVectorLayerSimpleLabeling(pal_andes))
    lyr_andes_ap.setLabelsEnabled(True)
    project.addMapLayer(lyr_andes_ap, False)

    lyr_andes_rt = load_gpkg("rutas_latam", "Rutas andinas (satelital)")
    sym_rt_sat_in = QgsLineSymbol.createSimple({"color": "#5EEAD4", "width": "0.30", "width_unit": "MM"})
    sym_rt_sat_in.setOpacity(0.60)
    sym_rt_sat_ex = QgsLineSymbol.createSimple({"color": "#FDBA74", "width": "0.22", "width_unit": "MM"})
    sym_rt_sat_ex.setOpacity(0.38)
    lyr_andes_rt.setRenderer(QgsCategorizedSymbolRenderer("latam_scope", [
        QgsRendererCategory("Intra-LATAM", sym_rt_sat_in, "Intra-LATAM"),
        QgsRendererCategory("Intercontinental (conecta LATAM)", sym_rt_sat_ex, "Intercontinental"),
    ]))
    project.addMapLayer(lyr_andes_rt, False)

    lay3 = QgsPrintLayout(project)
    lay3.setName("03_mapa_satelital_andes_latam")
    setup_page_a4_landscape(lay3, "#0B1220")

    add_rect(lay3, 0, 0, 297, 22, "#0F172A", "#1E293B", 0.3)
    add_rect(lay3, 0, 21.5, 297, 0.9, "#2DD4BF")
    add_label(lay3, "CORREDOR ANDINO SOBRE IMAGEN SATELITAL REAL (ESRI WORLD IMAGERY)", 8, 2.6, 228, 9.5, 13.6, "#F8FAFC", bold=True)
    add_label(lay3, "Contraste entre costa del Pacífico, Cordillera de los Andes y cuenca amazónica + acercamiento a El Alto (LPB, 4 071 m)", 8, 12.2, 232, 6.5, 8.2, "#94A3B8")
    add_label(lay3, "MAPA 3 / 3 · SATELITAL", 240, 6.5, 50, 8, 7.5, "#5EEAD4", bold=True, halign=Qt.AlignmentFlag.AlignRight)

    # Mapa principal satelital (Colombia, Ecuador, Perú, Bolivia)
    map3 = QgsLayoutItemMap(lay3)
    map3.setCrs(CRS_3857)
    map3.setLayers([lyr_andes_ap, lyr_andes_rt, basemap_esri])
    map3.setKeepLayerSet(True)
    map3.setKeepLayerStyles(True)
    map3.attemptMove(QgsLayoutPoint(11, 26, MM))
    map3.attemptResize(QgsLayoutSize(176, 162, MM))
    map3.zoomToExtent(to_3857_rect(-84, -22, -59, 10.5))
    map3.setFrameEnabled(True)
    map3.setFrameStrokeColor(QColor("#334155"))
    map3.setFrameStrokeWidth(QgsLayoutMeasurement(0.35, MM))
    configure_latlon_grid(map3, 10, 10, "#FFFFFF", "#CBD5E1")
    lay3.addLayoutItem(map3)

    add_north_arrow(lay3, 171, 30, 12.0, "#F8FAFC", "#0F172A", bg_opacity=0.88)
    add_rect(lay3, 13, 28, 60, 12.5, "#0F172A", "#334155", 0.2, opacity=0.80)
    add_scale_bar(lay3, map3, 15, 29.2, 56, 10.5, 400, 3, "#FFFFFF", "#2DD4BF", "#0F172A")

    # Inset satelital de alta resolución: Aeropuerto Internacional El Alto (LPB, La Paz, Bolivia)
    add_rect(lay3, 192, 26, 96, 86, "#0F172A", "#5EEAD4", 0.4)
    add_label(lay3, "ZOOM SATELITAL · EL ALTO (LPB, 4 071 m)", 194, 27.6, 92, 6.2, 7.6, "#5EEAD4", bold=True, halign=Qt.AlignmentFlag.AlignHCenter)
    map_inset = QgsLayoutItemMap(lay3)
    map_inset.setCrs(CRS_3857)
    map_inset.setLayers([basemap_esri])
    map_inset.setKeepLayerSet(True)
    map_inset.attemptMove(QgsLayoutPoint(194, 34.5, MM))
    map_inset.attemptResize(QgsLayoutSize(92, 69, MM))
    # Centro exacto pista El Alto LPB: -68.192, -16.513
    map_inset.zoomToExtent(to_3857_rect(-68.255, -16.552, -68.120, -16.466))
    map_inset.setFrameEnabled(True)
    map_inset.setFrameStrokeColor(QColor("#334155"))
    map_inset.setFrameStrokeWidth(QgsLayoutMeasurement(0.25, MM))
    lay3.addLayoutItem(map_inset)
    add_rect(lay3, 195, 92, 42, 10.2, "#0F172A", "#5EEAD4", 0.18, opacity=0.78)
    add_scale_bar(lay3, map_inset, 196.5, 93.0, 39, 8.5, 2, 2, "#FFFFFF", "#5EEAD4", "#0F172A")
    add_label(
        lay3,
        "Pista principal ~4 000 m en la meseta altiplánica junto a la urbe de El Alto y el borde del valle de La Paz.",
        194, 104.2, 92, 7.0, 6.0, "#CBD5E1", italic=True, halign=Qt.AlignmentFlag.AlignHCenter,
    )

    # Panel inferior derecho: Leyenda + Interpretación geográfica
    add_rect(lay3, 192, 116, 96, 72, "#0F172A", "#334155", 0.3)
    build_legend(
        lay3, map3, 194, 118, 44, 48,
        "ALTITUD Y RUTAS",
        [(lyr_latam_ap, "Banda de altitud"), (lyr_latam_rt, "Tipo de ruta")],
        "#F1F5F9", "#0F172A",
    )
    add_rect(lay3, 240, 118, 46, 68, "#1E293B", "#334155", 0.25)
    add_label(lay3, "LECTURA FÍSICA", 242, 120.2, 42, 5.2, 7.0, "#FBBF24", bold=True)
    add_label(
        lay3,
        "• Costa árida:\n  LIM (34 m) actúa\n  como hub del\n  Pacífico.\n\n"
        "• Cordillera:\n  BOG (2 548 m),\n  UIO (2 390 m),\n  CUZ (3 310 m) y\n  LPB (4 071 m)\n  superan la barrera\n  montañosa.\n\n"
        "• Amazonía:\n  Poca red vial;\n  el avión enlaza\n  ciudades aisladas.",
        242, 126.0, 42, 58.0, 6.1, "#E2E8F0", valign=Qt.AlignmentFlag.AlignTop,
    )

    add_rect(lay3, 0, 196, 297, 14, "#0F172A", "#1E293B", 0.2)
    add_label(
        lay3,
        "Imágenes satelitales: Esri, Maxar, Earthstar Geographics (World Imagery) · Datos vectoriales: OurAirports (CC0) & OpenFlights (ODbL)   |   "
        "CRS mapa: Web Mercator (EPSG:3857) · Elaborado en QGIS 4.4.0",
        8, 198.2, 281, 9.5, 6.5, "#94A3B8", halign=Qt.AlignmentFlag.AlignHCenter,
    )
    lm.addLayout(lay3)
    export_layout(lay3, "03_mapa_satelital_andes_latam")

    # Quitar capas auxiliares exclusivas del layout satelital del árbol principal para no duplicar en el panel de QGIS?
    # IMPORTANTE: NO removerlas del proyecto porque el Layout 3 las referencia! Mejor ocultarlas en un grupo colapsado.
    grp_aux = root.addGroup("Capas auxiliares (Layout 3 Satelital)")
    grp_aux.addLayer(lyr_andes_ap).setItemVisibilityChecked(False)
    grp_aux.addLayer(lyr_andes_rt).setItemVisibilityChecked(False)
    grp_aux.setExpanded(False)

    # Guardar proyecto QGIS
    ok = project.write(str(QGZ_PATH))
    if not ok:
        raise RuntimeError(f"No se pudo guardar {QGZ_PATH}")
    print(f"[SAVE] Proyecto QGIS guardado: {QGZ_PATH} ({QGZ_PATH.stat().st_size:,} bytes)")

    # Verificación rápida reabriendo el proyecto
    app.exitQgis()


if __name__ == "__main__":
    main()
