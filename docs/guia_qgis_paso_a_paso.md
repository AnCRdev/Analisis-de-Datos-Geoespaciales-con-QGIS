# Guía Rápida: Cómo Abrir y Explorar el Proyecto en QGIS

Esta guía te permite abrir, recorrer y presentar en clase el proyecto **`qgis/aeropuertos_y_vuelos_global.qgz`** en QGIS 4.4.0.

---

## 1. Abrir el proyecto
1. Abre la aplicación **QGIS** desde `/Applications` (o Spotlight: `QGIS`).
2. En el menú superior ve a **Proyecto → Abrir...** (o presiona `Cmd + O`).
3. Selecciona:
   ```text
   /Users/andreeandree/Documents/ProyectoFinal/qgis/aeropuertos_y_vuelos_global.qgz
   ```
4. Como el proyecto usa **rutas relativas**, todas las capas vectoriales (`datos/procesados/aeropuertos_vuelos.gpkg`) se cargarán automáticamente sin enlaces rotos. Si tienes conexión a internet, también se mostrarán en vivo los mapas base y satelitales.

---

## 2. Capas organizadas en el panel «Capas»
El panel izquierdo agrupa las capas en 4 bloques lógicos:

- **Zoom América Latina**
  - `aeropuertos_latam`: 477 aeropuertos comerciales de América Latina y el Caribe coloreados por banda de altitud (`altitud_cat`) y escalados por destinos únicos.
  - `rutas_latam`: 1 996 rutas que conectan la región, diferenciadas entre *Intra-LATAM* e *Intercontinental (conecta LATAM)*.
- **Red Aérea Mundial**
  - `aeropuertos_comerciales`: 3 419 aeropuertos con rutas comerciales, graduados por número de destinos únicos.
  - `rutas_aereas_globales`: 19 239 arcos geodésicos WGS84 estilizados por número de aerolíneas.
  - `aeropuertos_todos` *(desactivada por defecto para fluidez)*: 72 796 instalaciones activas de OurAirports (incluye helipuertos, bases de hidroaviones y aeródromos pequeños).
- **Contexto Territorial**
  - `paises_conectividad` *(desactivada por defecto para no tapar el mapa base)*: 177 países con total de aeropuertos, rutas y densidad por población/superficie.
- **Mapas Base y Satélite**
  - `ESRI Dark Gray Canvas`: fondo oscuro de alto contraste (ideal para redes de rutas).
  - `OpenStreetMap`: mapa cartográfico general (calles, fronteras, ciudades).
  - `ESRI World Imagery (Satelital)`: imagen satelital real de alta resolución (ideal para explorar relieve andino y pistas de aeropuertos).

---

## 3. Cambiar rápidamente entre las 3 vistas (Temas de Mapa)
En la barra superior del panel **Capas**, haz clic en el icono del **ojo** (*Gestionar temas de mapa*):
1. **`01_Mundial_Oscuro`**: red mundial y mega-hubs sobre ESRI World Dark Gray Canvas.
2. **`02_Latam_Altitud`**: América Latina y el Caribe con bandas de altitud y rutas intra/intercontinentales.
3. **`03_Satelital_Andes`**: Corredor Andino sobre imagen satelital real ESRI World Imagery.

---

## 4. Explorar datos reales con la herramienta «Identificar»
1. Selecciona `aeropuertos_latam` o `aeropuertos_comerciales` en el panel **Capas**.
2. Pulsa el icono **Identificar objetos espaciales** (`Ctrl/Cmd + Shift + I` o icono `i` con flecha).
3. Haz clic sobre cualquier punto (por ejemplo **LPB**, **BOG**, **LIM**, **MEX**, **GRU** o **AMS**) para inspeccionar su país, altitud en metros, destinos únicos, destinos internacionales, número de aerolíneas y distancia media/máxima de ruta.
4. Para ver la tabla completa o filtrar registros (por ejemplo, `"elevation_m" > 2500`), haz clic derecho en la capa → **Abrir tabla de atributos**.

---

## 5. Abrir y re-exportar los 3 Diseños de Impresión (Layouts)
1. Ve a **Proyecto → Composiciones** (o **Diseñador de impresión → ...**) y elige cualquiera de los 3 diseños listos:
   - `01_mapa_mundial_aeropuertos_rutas`
   - `02_mapa_latam_hubs_altitud`
   - `03_mapa_satelital_andes_latam` (incluye mapa *inset* satelital de El Alto, La Paz)
2. Desde cada ventana puedes exportar nuevamente a PNG/PDF con **Diseño → Exportar como imagen...** o **Exportar como PDF...**.

---

## 6. Ideas extra para mostrar en vivo en clase
- Activa `paises_conectividad` y baja su opacidad a ~55 % para comparar visualmente los países con mayor número de aeropuertos y rutas.
- Haz zoom sobre `LPB` (La Paz, `-68.192, -16.513`), `CUZ` (Cusco, `-71.939, -13.536`) o `BOG` (Bogotá, `-74.147, 4.702`) con **ESRI World Imagery** activo para mostrar las pistas reales en medio de la topografía andina.
- Activa momentáneamente `aeropuertos_todos` en América del Sur o Estados Unidos para evidenciar cuántos miles de pequeños aeródromos y helipuertos existen fuera de las rutas comerciales principales.
