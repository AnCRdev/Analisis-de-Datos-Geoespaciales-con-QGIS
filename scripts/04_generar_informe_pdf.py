#!/usr/bin/env python3
"""
Compila `docs/informe_analisis_geografico.md` a PDF profesional usando
Markdown -> HTML estilizado -> Google Chrome headless (--print-to-pdf).
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "docs" / "informe_analisis_geografico.md"
PDF_PATH = ROOT / "docs" / "informe_analisis_geografico.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page {
  size: A4 portrait;
  margin: 18mm 16mm 18mm 16mm;
  @bottom-center {
    content: "Página " counter(page);
    font-size: 9px;
    color: #64748b;
  }
}

* { box-sizing: border-box; }

body {
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", "Segoe UI", Arial, sans-serif;
  color: #1e293b;
  line-height: 1.52;
  font-size: 10.2pt;
  margin: 0;
  padding: 0;
}

.cover {
  background: linear-gradient(135deg, #0b192c 0%, #0f3d5e 58%, #0284c7 100%);
  color: #f8fafc;
  padding: 36mm 18mm 28mm 18mm;
  border-radius: 6px;
  margin-bottom: 18px;
  page-break-after: always;
}
.cover .badge {
  display: inline-block;
  background: rgba(56, 189, 248, 0.22);
  border: 1px solid rgba(125, 211, 252, 0.55);
  color: #bae6fd;
  font-size: 8.5pt;
  font-weight: 700;
  letter-spacing: 1.2px;
  text-transform: uppercase;
  padding: 4px 10px;
  border-radius: 999px;
  margin-bottom: 14px;
}
.cover h1 {
  color: #ffffff;
  font-size: 25pt;
  line-height: 1.18;
  margin: 0 0 12px 0;
  border: none;
  padding: 0;
}
.cover .subtitle {
  font-size: 12.2pt;
  color: #e2e8f0;
  margin: 0 0 26px 0;
  max-width: 92%;
}
.cover .meta {
  border-top: 1px solid rgba(226, 232, 240, 0.35);
  padding-top: 14px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px 20px;
  font-size: 9.2pt;
  color: #cbd5e1;
}
.cover .meta strong { color: #ffffff; }

h1 {
  font-size: 18pt;
  color: #0f3d5e;
  border-bottom: 2.5px solid #0284c7;
  padding-bottom: 4px;
  margin-top: 22px;
  margin-bottom: 10px;
  page-break-after: avoid;
}
h2 {
  font-size: 13.2pt;
  color: #0f3d5e;
  border-bottom: 1px solid #cbd5e1;
  padding-bottom: 3px;
  margin-top: 18px;
  margin-bottom: 8px;
  page-break-after: avoid;
}
h3 {
  font-size: 11pt;
  color: #0369a1;
  margin-top: 14px;
  margin-bottom: 6px;
  page-break-after: avoid;
}

p {
  margin: 0 0 8.5px 0;
  text-align: justify;
}

ul, ol {
  margin: 4px 0 10px 0;
  padding-left: 20px;
}
li { margin-bottom: 3.5px; }

table {
  width: 100%;
  border-collapse: collapse;
  margin: 10px 0 14px 0;
  font-size: 8.6pt;
  page-break-inside: avoid;
}
th {
  background: #0f3d5e;
  color: #ffffff;
  font-weight: 700;
  text-align: left;
  padding: 5.5px 7px;
  border: 1px solid #0f3d5e;
}
td {
  padding: 4.5px 7px;
  border: 1px solid #cbd5e1;
  vertical-align: top;
}
tbody tr:nth-child(even) { background: #f8fafc; }

blockquote {
  background: #f0f9ff;
  border-left: 4px solid #0284c7;
  margin: 10px 0 12px 0;
  padding: 8px 12px;
  color: #0c4a6e;
  font-size: 9.4pt;
  border-radius: 0 4px 4px 0;
  page-break-inside: avoid;
}

code {
  background: #f1f5f9;
  padding: 1px 4px;
  border-radius: 3px;
  font-family: "SF Mono", Menlo, Monaco, Consolas, monospace;
  font-size: 8.6pt;
  color: #0f172a;
}

img {
  display: block;
  max-width: 100%;
  height: auto;
  margin: 10px auto 4px auto;
  border: 1px solid #cbd5e1;
  border-radius: 3px;
  page-break-inside: avoid;
}
em {
  color: #475569;
}
hr {
  border: none;
  border-top: 1px solid #e2e8f0;
  margin: 16px 0;
}
"""


def main() -> None:
    if not MD_PATH.exists():
        raise FileNotFoundError(f"No existe {MD_PATH}")
    if not Path(CHROME).exists():
        raise FileNotFoundError(f"No se encontró Google Chrome en {CHROME}")

    raw_md = MD_PATH.read_text(encoding="utf-8")

    # Reemplazar rutas relativas ../mapas/ por rutas absolutas file:// para Chrome
    mapas_uri = (ROOT / "mapas").resolve().as_uri()
    raw_md = raw_md.replace("../mapas/", f"{mapas_uri}/")

    body_html = markdown.markdown(
        raw_md,
        extensions=["tables", "fenced_code", "toc", "attr_list"],
    )

    cover_html = """
    <div class="cover">
      <div class="badge">Proyecto Final · Sistemas de Información Geográfica (QGIS)</div>
      <h1>Distribución Mundial de Aeropuertos y Rutas Aéreas</h1>
      <p class="subtitle">
        Análisis geoespacial, visualización cartográfica sobre mapas base e imágenes satelitales,
        y estudio regional de conectividad y altitud en América Latina.
      </p>
      <div class="meta">
        <div><strong>Herramienta SIG:</strong> QGIS 4.4.0 (PyQGIS + GeoPackage)</div>
        <div><strong>Alcance:</strong> Mundial + Zoom América Latina / Andes</div>
        <div><strong>Datasets:</strong> OurAirports, OpenFlights, Natural Earth</div>
        <div><strong>Mapas base:</strong> Esri World Dark Gray &amp; World Imagery</div>
        <div><strong>Proyección de trabajo:</strong> WGS84 (EPSG:4326) / Web Mercator (EPSG:3857)</div>
        <div><strong>Entregables:</strong> Proyecto .qgz, .gpkg, .qml, 3 mapas 300 DPI, 4 gráficos</div>
      </div>
    </div>
    """

    full_html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Informe de Análisis Geográfico — Aeropuertos y Rutas Aéreas</title>
  <style>{CSS}</style>
</head>
<body>
  {cover_html}
  {body_html}
</body>
</html>
"""

    with tempfile.NamedTemporaryFile(suffix=".html", delete=False, mode="w", encoding="utf-8") as tmp:
        tmp.write(full_html)
        tmp_path = Path(tmp.name)

    try:
        cmd = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--allow-file-access-from-files",
            "--no-pdf-header-footer",
            f"--print-to-pdf={PDF_PATH}",
            tmp_path.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not PDF_PATH.exists():
            # Fallback a --headless clásico
            cmd[1] = "--headless"
            res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(f"[DONE] PDF generado: {PDF_PATH} ({PDF_PATH.stat().st_size:,} bytes)")
    finally:
        tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
