(() => {
  "use strict";

  const DATA = window.DASHBOARD_DATA;
  if (!DATA || !DATA.airports) {
    console.error("No se encontró window.DASHBOARD_DATA");
    return;
  }

  const AIRPORTS = DATA.airports;
  const ROUTES = DATA.routes; // [src, dst, dist_km, num_airlines, is_intl, scope_code]
  const COUNTRIES = DATA.countries;
  const META = DATA.meta;

  const AIRPORT_BY_IATA = new Map();
  for (const ap of AIRPORTS) {
    AIRPORT_BY_IATA.set(ap.i, ap);
  }

  // Índice de rutas por aeropuerto para trazado instantáneo
  const ROUTES_BY_IATA = new Map();
  for (const r of ROUTES) {
    const [s, d] = r;
    if (!ROUTES_BY_IATA.has(s)) ROUTES_BY_IATA.set(s, []);
    if (!ROUTES_BY_IATA.has(d)) ROUTES_BY_IATA.set(d, []);
    ROUTES_BY_IATA.get(s).push(r);
    ROUTES_BY_IATA.get(d).push(r);
  }

  // Regiones y encuadres geográficos
  const REGION_BOUNDS = {
    WORLD: { bounds: [[-54, -170], [72, 175]], label: "Todo el Mundo" },
    LATAM: { bounds: [[-55, -118], [32, -32]], label: "América Latina y Caribe" },
    ANDES: { bounds: [[-24, -84], [12, -59]], label: "Corredor Andino (>1 500 m)" },
    NA: { bounds: [[7, -168], [72, -52]], label: "América del Norte" },
    EU: { bounds: [[35, -12], [71, 45]], label: "Europa" },
    AS: { bounds: [[-10, 26], [56, 150]], label: "Asia" },
    AF: { bounds: [[-36, -20], [38, 52]], label: "África" },
    OC: { bounds: [[-48, 110], [10, 180]], label: "Oceanía" },
  };

  // Estado reactivo
  const state = {
    region: "WORLD",
    tier: "ALL",
    alt: "ALL",
    minDest: 1,
    search: "",
    basemap: "dark",
    colorMode: "tier", // "tier" | "alt"
    showAirports: true,
    showRoutes: true,
    showCountries: false,
    selectedIata: null,
    sortKey: "d",
    sortDir: "desc",
    page: 1,
    pageSize: 25,
    filteredAirports: [],
    filteredRoutes: [],
  };

  // Utilitarios de formato
  const fmtInt = (n) => Math.round(n).toLocaleString("es-PE").replace(/,/g, " ");
  const fmtDec = (n, d = 1) => Number(n).toLocaleString("es-PE", { minimumFractionDigits: d, maximumFractionDigits: d }).replace(/,/g, " ");
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function median(arr) {
    if (!arr.length) return 0;
    const s = [...arr].sort((a, b) => a - b);
    const m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }

  function tierColor(tier) {
    if (tier.startsWith("Mega-Hub")) return "#fde047";
    if (tier.startsWith("Hub Principal")) return "#f59e0b";
    if (tier.startsWith("Hub Regional")) return "#22d3ee";
    return "#38bdf8";
  }

  function altColor(cat) {
    if (cat === "Gran altitud andina (>2500 m)") return "#ef4444";
    if (cat === "Altitud media-alta (1500-2500 m)") return "#facc15";
    if (cat === "Altitud baja (500-1500 m)") return "#4ade80";
    if (cat === "Nivel del mar (<500 m)") return "#38bdf8";
    return "#94a3b8";
  }

  function pointColor(ap) {
    return state.colorMode === "alt" ? altColor(ap.ac) : tierColor(ap.t);
  }

  function distColor(km) {
    if (km < 1500) return "#2dd4bf";
    if (km <= 4000) return "#f59e0b";
    return "#ef4444";
  }

  // Arcos geodésicos esféricos con división limpia en el antimeridiano ±180°
  function greatCircleSegments(lat1Deg, lon1Deg, lat2Deg, lon2Deg, steps = 20) {
    const toRad = Math.PI / 180;
    const toDeg = 180 / Math.PI;
    const lat1 = lat1Deg * toRad;
    const lon1 = lon1Deg * toRad;
    const lat2 = lat2Deg * toRad;
    const lon2 = lon2Deg * toRad;

    const x1 = Math.cos(lat1) * Math.cos(lon1);
    const y1 = Math.cos(lat1) * Math.sin(lon1);
    const z1 = Math.sin(lat1);
    const x2 = Math.cos(lat2) * Math.cos(lon2);
    const y2 = Math.cos(lat2) * Math.sin(lon2);
    const z2 = Math.sin(lat2);

    const dot = Math.max(-1, Math.min(1, x1 * x2 + y1 * y2 + z1 * z2));
    const omega = Math.acos(dot);
    if (omega < 0.002) return [[[lat1Deg, lon1Deg], [lat2Deg, lon2Deg]]];

    const sinO = Math.sin(omega);
    const pts = [];
    for (let i = 0; i <= steps; i++) {
      const f = i / steps;
      const a = Math.sin((1 - f) * omega) / sinO;
      const b = Math.sin(f * omega) / sinO;
      const x = a * x1 + b * x2;
      const y = a * y1 + b * y2;
      const z = a * z1 + b * z2;
      const lat = Math.atan2(z, Math.sqrt(x * x + y * y)) * toDeg;
      const lon = Math.atan2(y, x) * toDeg;
      pts.push([lat, lon]);
    }

    const segs = [[pts[0]]];
    for (let i = 1; i < pts.length; i++) {
      const [pLat, pLon] = pts[i - 1];
      const [cLat, cLon] = pts[i];
      if (Math.abs(cLon - pLon) > 180) {
        if (pLon > 0 && cLon < 0) {
          const dx = (cLon + 360) - pLon;
          const t = dx ? (180 - pLon) / dx : 0.5;
          const latCross = pLat + t * (cLat - pLat);
          segs[segs.length - 1].push([latCross, 180]);
          segs.push([[latCross, -180], [cLat, cLon]]);
        } else {
          const dx = (pLon + 360) - cLon;
          const t = dx ? (pLon + 180) / dx : 0.5;
          const latCross = pLat + t * (cLat - pLat);
          segs[segs.length - 1].push([latCross, -180]);
          segs.push([[latCross, 180], [cLat, cLon]]);
        }
      } else {
        segs[segs.length - 1].push([cLat, cLon]);
      }
    }
    return segs.filter((s) => s.length >= 2);
  }

  // Inicializar mapa Leaflet con Canvas renderer
  const canvasRenderer = L.canvas({ padding: 0.5 });
  const map = L.map("map", {
    center: [16, -20],
    zoom: 2,
    minZoom: 2,
    maxZoom: 17,
    worldCopyJump: false,
    preferCanvas: true,
    renderer: canvasRenderer,
  });

  const baseLayers = {
    dark: L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
      { maxZoom: 16, attribution: "© Esri World Dark Gray Canvas" }
    ),
    sat: L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      { maxZoom: 19, attribution: "Tiles © Esri, Maxar, Earthstar Geographics" }
    ),
    osm: L.tileLayer(
      "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      { maxZoom: 19, attribution: "© OpenStreetMap contributors" }
    ),
  };
  baseLayers.dark.addTo(map);

  const countryLayerGroup = L.layerGroup().addTo(map);
  const routesLayerGroup = L.layerGroup().addTo(map);
  const airportsLayerGroup = L.layerGroup().addTo(map);
  const selectionLayerGroup = L.layerGroup().addTo(map);

  // Coropleta de países
  function countryFill(r) {
    if (r === 0) return "#1e293b";
    if (r <= 25) return "#334155";
    if (r <= 100) return "#0c4a6e";
    if (r <= 400) return "#0369a1";
    if (r <= 1000) return "#0ea5e9";
    return "#f59e0b";
  }

  let countriesGeoJson = null;
  function renderCountriesLayer() {
    countryLayerGroup.clearLayers();
    if (!state.showCountries) return;
    if (!countriesGeoJson) {
      countriesGeoJson = L.geoJSON(COUNTRIES, {
        style: (feat) => ({
          fillColor: countryFill(feat.properties.routes),
          fillOpacity: 0.48,
          color: "#64748b",
          weight: 0.7,
        }),
        onEachFeature: (feat, layer) => {
          const p = feat.properties;
          layer.bindTooltip(
            `<strong>${esc(p.name)}</strong><br>` +
            `Aeropuertos activos: <b>${fmtInt(p.tot_ap)}</b><br>` +
            `Comerciales con rutas: <b>${fmtInt(p.comm_ap)}</b><br>` +
            `Rutas únicas: <b>${fmtInt(p.routes)}</b><br>` +
            `Densidad: ${fmtDec(p.ap_1m, 1)} / 1M hab.`,
            { sticky: true }
          );
        },
      });
    }
    countryLayerGroup.addLayer(countriesGeoJson);
  }

  function setBasemap(key) {
    state.basemap = key;
    Object.values(baseLayers).forEach((l) => {
      if (map.hasLayer(l)) map.removeLayer(l);
    });
    baseLayers[key].addTo(map);
    baseLayers[key].bringToBack();
    document.querySelectorAll("[data-basemap]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.basemap === key);
    });
  }

  // Filtrado de datos
  function matchesRegion(ap) {
    if (state.region === "WORLD") return true;
    if (state.region === "LATAM") return ap.lt === 1;
    if (state.region === "ANDES") {
      return ap.lt === 1 && ap.el !== null && ap.el >= 1500 && ap.lat >= -26 && ap.lat <= 12 && ap.lon <= -58;
    }
    return ap.ct === state.region;
  }

  function applyFilters(flyToRegion = false) {
    const q = state.search.trim().toLowerCase();
    const filteredAp = AIRPORTS.filter((ap) => {
      if (!matchesRegion(ap)) return false;
      if (state.tier !== "ALL" && ap.t !== state.tier) return false;
      if (state.alt !== "ALL" && ap.ac !== state.alt) return false;
      if (ap.d < state.minDest) return false;
      if (q) {
        const hay = `${ap.i} ${ap.n} ${ap.c} ${ap.co}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const visibleSet = new Set(filteredAp.map((a) => a.i));
    const filteredRt = ROUTES.filter((r) => {
      const [s, d] = r;
      if (state.region === "WORLD" && state.tier === "ALL" && state.alt === "ALL" && state.minDest <= 1 && !q) {
        return true;
      }
      return visibleSet.has(s) || visibleSet.has(d);
    });

    state.filteredAirports = filteredAp;
    state.filteredRoutes = filteredRt;
    state.page = 1;

    updateKPIs();
    renderMapLegend();
    renderMapLayers();
    updateCharts();
    renderTable();

    if (flyToRegion && REGION_BOUNDS[state.region]) {
      map.flyToBounds(REGION_BOUNDS[state.region].bounds, { duration: 0.7, padding: [20, 20] });
    }
  }

  function updateKPIs() {
    const aps = state.filteredAirports;
    const rts = state.filteredRoutes;

    document.getElementById("kpi-airports").textContent = fmtInt(aps.length);
    const pctAp = ((aps.length / AIRPORTS.length) * 100).toFixed(1);
    document.getElementById("kpi-airports-sub").textContent = `${pctAp}% de ${fmtInt(AIRPORTS.length)} comerciales`;

    document.getElementById("kpi-routes").textContent = fmtInt(rts.length);
    if (state.region === "LATAM" || state.region === "ANDES") {
      const intra = rts.filter((r) => r[5] === 1).length;
      const inter = rts.filter((r) => r[5] === 2).length;
      document.getElementById("kpi-routes-sub").textContent = `${fmtInt(intra)} intra-LATAM · ${fmtInt(inter)} intercont.`;
    } else {
      const intl = rts.filter((r) => r[4] === 1).length;
      const pctIntl = rts.length ? ((intl / rts.length) * 100).toFixed(1) : "0.0";
      document.getElementById("kpi-routes-sub").textContent = `${fmtInt(intl)} internacionales (${pctIntl}%)`;
    }

    if (rts.length) {
      const dists = rts.map((r) => r[2]);
      const avg = dists.reduce((a, b) => a + b, 0) / dists.length;
      const med = median(dists);
      document.getElementById("kpi-distance").textContent = `${fmtInt(avg)} km`;
      document.getElementById("kpi-distance-sub").textContent = `Mediana: ${fmtInt(med)} km`;
    } else {
      document.getElementById("kpi-distance").textContent = "—";
      document.getElementById("kpi-distance-sub").textContent = "Sin rutas en el filtro";
    }

    if (aps.length) {
      const sortedDest = [...aps].sort((a, b) => b.d - a.d);
      const top = sortedDest[0];
      const topN = Math.max(1, Math.round(aps.length * 0.1));
      const sumAll = sortedDest.reduce((s, a) => s + a.d, 0);
      const sumTop = sortedDest.slice(0, topN).reduce((s, a) => s + a.d, 0);
      const share = sumAll ? ((sumTop / sumAll) * 100).toFixed(1) : "0.0";
      document.getElementById("kpi-top-hub").textContent = `${top.i} · ${top.d}`;
      document.getElementById("kpi-top-hub-sub").textContent = `${top.c || top.n} | Top 10%: ${share}%`;

      const withElev = aps.filter((a) => a.el !== null);
      if (withElev.length) {
        const hi = withElev.reduce((m, a) => (a.el > m.el ? a : m), withElev[0]);
        document.getElementById("kpi-highest").textContent = `${fmtInt(hi.el)} m`;
        document.getElementById("kpi-highest-sub").textContent = `${hi.i} · ${hi.c || hi.n} (${hi.co})`;
      } else {
        document.getElementById("kpi-highest").textContent = "—";
        document.getElementById("kpi-highest-sub").textContent = "Sin dato de elevación";
      }
    } else {
      document.getElementById("kpi-top-hub").textContent = "—";
      document.getElementById("kpi-top-hub-sub").textContent = "Sin resultados";
      document.getElementById("kpi-highest").textContent = "—";
      document.getElementById("kpi-highest-sub").textContent = "Sin resultados";
    }
  }

  function renderMapLegend() {
    const el = document.getElementById("map-legend");
    if (state.colorMode === "alt") {
      el.innerHTML = `
        <span class="legend-item"><i class="legend-dot" style="background:#38bdf8"></i> &lt;500 m</span>
        <span class="legend-item"><i class="legend-dot" style="background:#4ade80"></i> 500–1 500 m</span>
        <span class="legend-item"><i class="legend-dot" style="background:#facc15"></i> 1 500–2 500 m</span>
        <span class="legend-item"><i class="legend-dot" style="background:#ef4444"></i> &gt;2 500 m (Andino)</span>
        <span class="legend-item"><i class="legend-line" style="background:#2dd4bf"></i> Ruta Intra-LATAM</span>
        <span class="legend-item"><i class="legend-line" style="background:#f97316"></i> Intercontinental</span>
      `;
    } else {
      el.innerHTML = `
        <span class="legend-item"><i class="legend-dot" style="background:#fde047"></i> Mega-Hub (≥100)</span>
        <span class="legend-item"><i class="legend-dot" style="background:#f59e0b"></i> Principal (50–99)</span>
        <span class="legend-item"><i class="legend-dot" style="background:#22d3ee"></i> Regional (15–49)</span>
        <span class="legend-item"><i class="legend-dot" style="background:#38bdf8"></i> Comercial (1–14)</span>
        <span class="legend-item"><i class="legend-line" style="background:#f59e0b"></i> Corredor denso (≥6 aerolíneas)</span>
        <span class="legend-item"><i class="legend-line" style="background:#38bdf8"></i> Ruta estándar</span>
      `;
    }
  }

  function renderMapLayers() {
    renderCountriesLayer();
    routesLayerGroup.clearLayers();
    airportsLayerGroup.clearLayers();

    // Dibujar rutas destacadas (limitadas por rendimiento en vista mundial)
    if (state.showRoutes && state.filteredRoutes.length) {
      const isRegional = state.region === "LATAM" || state.region === "ANDES";
      const maxRoutes = isRegional ? 1200 : 520;
      const toDraw = [...state.filteredRoutes]
        .sort((a, b) => b[3] - a[3] || b[2] - a[2])
        .slice(0, maxRoutes);

      for (const r of toDraw) {
        const a = AIRPORT_BY_IATA.get(r[0]);
        const b = AIRPORT_BY_IATA.get(r[1]);
        if (!a || !b) continue;
        const segs = greatCircleSegments(a.lat, a.lon, b.lat, b.lon, 14);
        let color = "#38bdf8";
        let opacity = 0.22;
        let weight = 0.9;
        if (isRegional) {
          color = r[5] === 1 ? "#2dd4bf" : "#f97316";
          opacity = r[5] === 1 ? 0.36 : 0.26;
          weight = r[5] === 1 ? 1.15 : 0.95;
        } else if (r[3] >= 10) {
          color = "#fde047";
          opacity = 0.55;
          weight = 1.6;
        } else if (r[3] >= 6) {
          color = "#f59e0b";
          opacity = 0.42;
          weight = 1.25;
        }
        for (const seg of segs) {
          L.polyline(seg, {
            color,
            weight,
            opacity,
            interactive: false,
            renderer: canvasRenderer,
          }).addTo(routesLayerGroup);
        }
      }
    }

    // Dibujar aeropuertos (de menor a mayor para que los mega-hubs queden encima)
    if (state.showAirports) {
      const ordered = [...state.filteredAirports].sort((a, b) => a.d - b.d);
      for (const ap of ordered) {
        const radius = Math.max(2.6, Math.min(10.5, 2.0 + Math.sqrt(ap.d) * 0.52));
        const marker = L.circleMarker([ap.lat, ap.lon], {
          radius,
          fillColor: pointColor(ap),
          fillOpacity: ap.d >= 50 ? 0.92 : 0.78,
          color: "#0b1220",
          weight: ap.d >= 50 ? 1.1 : 0.6,
          renderer: canvasRenderer,
        });
        marker.bindTooltip(
          `<strong>${esc(ap.i)} — ${esc(ap.c || ap.n)}</strong> (${esc(ap.co)})<br>` +
          `Destinos: <b>${ap.d}</b> (${ap.id} intl.) · Aerolíneas: <b>${ap.al}</b><br>` +
          `Altitud: <b>${ap.el !== null ? fmtInt(ap.el) + " m" : "s/d"}</b>`,
          { direction: "top" }
        );
        marker.on("click", () => selectAirport(ap.i, false));
        marker.addTo(airportsLayerGroup);
      }
    }

    // Re-dibujar selección activa si existe
    if (state.selectedIata) {
      drawSelectionOverlay(state.selectedIata);
    }
  }

  function drawSelectionOverlay(iata) {
    selectionLayerGroup.clearLayers();
    const ap = AIRPORT_BY_IATA.get(iata);
    if (!ap) return;

    const apRoutes = ROUTES_BY_IATA.get(iata) || [];
    for (const r of apRoutes) {
      const otherCode = r[0] === iata ? r[1] : r[0];
      const other = AIRPORT_BY_IATA.get(otherCode);
      if (!other) continue;
      const segs = greatCircleSegments(ap.lat, ap.lon, other.lat, other.lon, 20);
      const col = distColor(r[2]);
      for (const seg of segs) {
        L.polyline(seg, {
          color: col,
          weight: r[3] >= 4 ? 2.1 : 1.4,
          opacity: 0.85,
          renderer: canvasRenderer,
        })
          .bindTooltip(`${esc(ap.i)} ↔ ${esc(other.i)} (${esc(other.c || other.co)})<br>${fmtInt(r[2])} km · ${r[3]} aerolíneas`, { sticky: true })
          .addTo(selectionLayerGroup);
      }

      L.circleMarker([other.lat, other.lon], {
        radius: 3.4,
        fillColor: "#ffffff",
        fillOpacity: 0.9,
        color: col,
        weight: 1.4,
        renderer: canvasRenderer,
      })
        .bindTooltip(`<strong>${esc(other.i)}</strong> · ${esc(other.c || other.n)} (${fmtInt(r[2])} km)`)
        .on("click", () => selectAirport(other.i, true))
        .addTo(selectionLayerGroup);
    }

    L.circleMarker([ap.lat, ap.lon], {
      radius: 11,
      fillColor: "#fde047",
      fillOpacity: 0.95,
      color: "#ffffff",
      weight: 2.6,
      renderer: canvasRenderer,
    })
      .bindTooltip(`<strong>★ ${esc(ap.i)} — ${esc(ap.n)}</strong>`)
      .addTo(selectionLayerGroup);
  }

  function selectAirport(iata, panTo = true) {
    const ap = AIRPORT_BY_IATA.get(iata);
    if (!ap) return;
    state.selectedIata = iata;

    document.querySelectorAll(".chip").forEach((c) => {
      c.classList.toggle("active", c.dataset.iata === iata);
    });

    drawSelectionOverlay(iata);

    document.getElementById("inspector-empty").classList.add("hidden");
    document.getElementById("inspector-detail").classList.remove("hidden");
    document.getElementById("ins-iata").textContent = ap.i;
    document.getElementById("ins-tier").textContent = ap.t;
    document.getElementById("ins-name").textContent = ap.n;
    document.getElementById("ins-location").textContent = `${ap.c ? ap.c + ", " : ""}${ap.co}`;
    document.getElementById("ins-dest").textContent = fmtInt(ap.d);
    document.getElementById("ins-intl").textContent = fmtInt(ap.id);
    document.getElementById("ins-airlines").textContent = fmtInt(ap.al);
    document.getElementById("ins-elev").textContent = ap.el !== null ? `${fmtInt(ap.el)} m` : "Sin dato";
    document.getElementById("ins-avg").textContent = `${fmtInt(ap.avg)} km`;
    document.getElementById("ins-max").textContent = `${fmtInt(ap.max)} km`;
    document.getElementById("ins-coords").textContent = `Lat: ${ap.lat.toFixed(4)}°  |  Lon: ${ap.lon.toFixed(4)}°  |  CRS: WGS84`;

    const apRoutes = [...(ROUTES_BY_IATA.get(iata) || [])].sort((a, b) => b[3] - a[3] || b[2] - a[2]);
    document.getElementById("ins-routes-count").textContent = `${fmtInt(apRoutes.length)} conexiones`;

    const ul = document.getElementById("ins-routes-list");
    ul.innerHTML = "";
    for (const r of apRoutes.slice(0, 60)) {
      const otherCode = r[0] === iata ? r[1] : r[0];
      const other = AIRPORT_BY_IATA.get(otherCode);
      const li = document.createElement("li");
      const dotCls = r[2] < 1500 ? "dot-short" : r[2] <= 4000 ? "dot-mid" : "dot-long";
      li.innerHTML = `
        <div><i class="dot ${dotCls}"></i><strong>${esc(otherCode)}</strong> · ${esc(other ? (other.c || other.co) : otherCode)}</div>
        <div class="route-meta">${fmtInt(r[2])} km · ${r[3]} aerol.</div>
      `;
      li.addEventListener("click", () => selectAirport(otherCode, true));
      ul.appendChild(li);
    }

    if (panTo) {
      map.flyTo([ap.lat, ap.lon], Math.max(map.getZoom(), 4), { duration: 0.7 });
    }
    renderTable();
  }

  function clearSelection() {
    state.selectedIata = null;
    selectionLayerGroup.clearLayers();
    document.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
    document.getElementById("inspector-detail").classList.add("hidden");
    document.getElementById("inspector-empty").classList.remove("hidden");
    renderTable();
  }

  function fitSelectedRoutes() {
    if (!state.selectedIata) return;
    const ap = AIRPORT_BY_IATA.get(state.selectedIata);
    if (!ap) return;
    const pts = [[ap.lat, ap.lon]];
    for (const r of (ROUTES_BY_IATA.get(ap.i) || [])) {
      const other = AIRPORT_BY_IATA.get(r[0] === ap.i ? r[1] : r[0]);
      if (other) pts.push([other.lat, other.lon]);
    }
    if (pts.length > 1) {
      map.fitBounds(L.latLngBounds(pts), { padding: [30, 30], maxZoom: 6 });
    }
  }

  // Inicializar 4 gráficos Chart.js enlazados
  Chart.defaults.color = "#cbd5e1";
  Chart.defaults.borderColor = "rgba(51, 65, 85, 0.45)";
  Chart.defaults.font.family = '-apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif';

  const chartTopHubs = new Chart(document.getElementById("chart-top-hubs"), {
    type: "bar",
    data: { labels: [], datasets: [] },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      onClick: (_evt, elems) => {
        if (!elems.length) return;
        const idx = elems[0].index;
        const label = chartTopHubs.data.labels[idx] || "";
        const code = label.split(" ")[0];
        if (code) selectAirport(code, true);
      },
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 11, font: { size: 11 } } },
        tooltip: { mode: "index", intersect: false },
      },
      scales: {
        x: { stacked: true, title: { display: true, text: "Destinos únicos", font: { size: 11 } } },
        y: { stacked: true, ticks: { font: { size: 10.5 } } },
      },
    },
  });

  const chartAltScatter = new Chart(document.getElementById("chart-alt-scatter"), {
    type: "scatter",
    data: { datasets: [] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      onClick: (_evt, elems) => {
        if (!elems.length) return;
        const pt = chartAltScatter.data.datasets[elems[0].datasetIndex].data[elems[0].index];
        if (pt && pt.iata) selectAirport(pt.iata, true);
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const p = ctx.raw;
              return `${p.iata} (${p.city}): ${fmtInt(p.x)} m s.n.m. · ${p.y} destinos`;
            },
          },
        },
      },
      scales: {
        x: { title: { display: true, text: "Altitud (m s.n.m.)", font: { size: 11 } } },
        y: { title: { display: true, text: "Destinos únicos", font: { size: 11 } }, beginAtZero: true },
      },
    },
  });

  const chartDistances = new Chart(document.getElementById("chart-distances"), {
    type: "bar",
    data: { labels: [], datasets: [] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => `${fmtInt(ctx.raw)} rutas`,
          },
        },
      },
      scales: {
        y: { beginAtZero: true, title: { display: true, text: "Rutas únicas", font: { size: 11 } } },
      },
    },
  });

  const chartConc = new Chart(document.getElementById("chart-concentration"), {
    type: "bar",
    data: { labels: [], datasets: [] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 11, font: { size: 11 } } },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: ${ctx.raw.toFixed(1)}%`,
          },
        },
      },
      scales: {
        y: { beginAtZero: true, max: 100, title: { display: true, text: "Porcentaje (%)", font: { size: 11 } } },
      },
    },
  });

  function updateCharts() {
    const aps = state.filteredAirports;
    const rts = state.filteredRoutes;

    // 1. Top 10 Hubs
    const top10 = [...aps].sort((a, b) => b.d - a.d).slice(0, 10);
    chartTopHubs.data = {
      labels: top10.map((a) => `${a.i} · ${(a.c || a.n).slice(0, 14)}`),
      datasets: [
        {
          label: "Internacionales",
          data: top10.map((a) => a.id),
          backgroundColor: "#0ea5e9",
          borderRadius: 3,
        },
        {
          label: "Domésticos",
          data: top10.map((a) => Math.max(0, a.d - a.id)),
          backgroundColor: "#f59e0b",
          borderRadius: 3,
        },
      ],
    };
    chartTopHubs.update("none");

    // 2. Scatter Altitud vs Conectividad (máximo 700 puntos más relevantes para agilidad)
    const scatPts = [...aps]
      .filter((a) => a.el !== null)
      .sort((a, b) => b.d - a.d)
      .slice(0, 700)
      .map((a) => ({
        x: a.el,
        y: a.d,
        iata: a.i,
        city: a.c || a.co,
        color: altColor(a.ac),
      }));
    chartAltScatter.data = {
      datasets: [
        {
          label: "Aeropuertos",
          data: scatPts,
          backgroundColor: scatPts.map((p) => p.color + "cc"),
          borderColor: "#0f172a",
          borderWidth: 0.7,
          pointRadius: scatPts.map((p) => Math.max(3, Math.min(8.5, 2.5 + Math.sqrt(p.y) * 0.35))),
        },
      ],
    };
    chartAltScatter.update("none");

    // 3. Distribución de distancias de rutas
    let cShort = 0, cMid = 0, cLong = 0;
    for (const r of rts) {
      if (r[2] < 1500) cShort++;
      else if (r[2] <= 4000) cMid++;
      else cLong++;
    }
    chartDistances.data = {
      labels: ["Corta (<1 500 km)", "Media (1 500–4 000 km)", "Larga (>4 000 km)"],
      datasets: [
        {
          data: [cShort, cMid, cLong],
          backgroundColor: ["#2dd4bf", "#f59e0b", "#ef4444"],
          borderRadius: 6,
        },
      ],
    };
    chartDistances.update("none");

    // 4. Concentración Pareto por nivel de Hub
    const tiers = [
      { key: "Mega-Hub (>=100 dest.)", short: "Mega-Hub\n(≥100)" },
      { key: "Hub Principal (50-99)", short: "Principal\n(50–99)" },
      { key: "Hub Regional (15-49)", short: "Regional\n(15–49)" },
      { key: "Aeropuerto Comercial (1-14)", short: "Comercial\n(1–14)" },
    ];
    const totAp = aps.length || 1;
    const totConn = aps.reduce((s, a) => s + a.d, 0) || 1;
    chartConc.data = {
      labels: tiers.map((t) => t.short),
      datasets: [
        {
          label: "% de aeropuertos",
          data: tiers.map((t) => (aps.filter((a) => a.t === t.key).length / totAp) * 100),
          backgroundColor: "#38bdf8",
          borderRadius: 4,
        },
        {
          label: "% de conexiones",
          data: tiers.map((t) => (aps.filter((a) => a.t === t.key).reduce((s, a) => s + a.d, 0) / totConn) * 100),
          backgroundColor: "#f59e0b",
          borderRadius: 4,
        },
      ],
    };
    chartConc.update("none");
  }

  // Tabla interactiva
  function renderTable() {
    const k = state.sortKey;
    const dir = state.sortDir === "asc" ? 1 : -1;
    const sorted = [...state.filteredAirports].sort((a, b) => {
      const va = a[k] ?? (typeof a[k] === "number" ? -99999 : "");
      const vb = b[k] ?? (typeof b[k] === "number" ? -99999 : "");
      if (typeof va === "number" && typeof vb === "number") return (va - vb) * dir;
      return String(va).localeCompare(String(vb), "es") * dir;
    });

    const totalPages = Math.max(1, Math.ceil(sorted.length / state.pageSize));
    if (state.page > totalPages) state.page = totalPages;
    const start = (state.page - 1) * state.pageSize;
    const slice = sorted.slice(start, start + state.pageSize);

    document.getElementById("table-count").textContent = fmtInt(sorted.length);
    document.getElementById("page-info").textContent = `Página ${state.page} de ${totalPages}`;
    document.getElementById("page-prev").disabled = state.page <= 1;
    document.getElementById("page-next").disabled = state.page >= totalPages;

    const tbody = document.getElementById("table-body");
    tbody.innerHTML = "";
    for (const ap of slice) {
      const tr = document.createElement("tr");
      if (ap.i === state.selectedIata) tr.className = "selected-row";
      tr.innerHTML = `
        <td><strong>${esc(ap.i)}</strong></td>
        <td>${esc(ap.n)}</td>
        <td>${esc(ap.c || "—")}</td>
        <td>${esc(ap.co)}</td>
        <td class="num">${ap.el !== null ? fmtInt(ap.el) : "—"}</td>
        <td class="num"><strong>${fmtInt(ap.d)}</strong></td>
        <td class="num">${fmtInt(ap.id)}</td>
        <td class="num">${fmtInt(ap.al)}</td>
        <td class="num">${fmtInt(ap.avg)}</td>
        <td>${esc(ap.t.replace("Aeropuerto ", ""))}</td>
      `;
      tr.addEventListener("click", () => selectAirport(ap.i, true));
      tbody.appendChild(tr);
    }
  }

  function exportFilteredCsv() {
    const header = ["iata", "nombre", "ciudad", "pais", "continente", "latitud", "longitud", "altitud_m", "destinos_unicos", "destinos_intl", "aerolineas", "dist_media_km", "dist_max_km", "nivel_hub"];
    const lines = [header.join(",")];
    for (const a of state.filteredAirports) {
      const row = [a.i, a.n, a.c, a.co, a.ct, a.lat, a.lon, a.el ?? "", a.d, a.id, a.al, a.avg, a.max, a.t]
        .map((v) => `"${String(v).replace(/"/g, '""')}"`);
      lines.push(row.join(","));
    }
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `aeropuertos_${state.region.toLowerCase()}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  // Poblar mini-hallazgos iniciales en el panel inspector
  const conc = META.concentracion_red;
  document.getElementById("global-insights").innerHTML = `
    <div class="insight-box">
      <strong>Concentración Pareto:</strong> El 10% superior (<b>${conc.top_10_pct_aeropuertos_n}</b> aeropuertos) reúne el <b>${conc.top_10_pct_aeropuertos_cuota_pct}%</b> de las conexiones globales.
    </div>
    <div class="insight-box amber">
      <strong>Brecha de infraestructura:</strong> De <b>${fmtInt(META.ourairports_activos_validos)}</b> instalaciones activas en OurAirports, solo <b>${fmtInt(META.aeropuertos_comerciales)}</b> tienen rutas comerciales registradas en OpenFlights.
    </div>
    <div class="insight-box teal">
      <strong>Extremo andino:</strong> En América Latina, <b>20</b> aeropuertos comerciales operan sobre <b>2 500 m s.n.m.</b> Prueba el chip <b>LPB · El Alto (4 071 m)</b> y pulsa <i>Zoom satelital a pista</i>.
    </div>
  `;

  // Eventos de UI
  document.getElementById("filter-region").addEventListener("change", (e) => {
    state.region = e.target.value;
    if (state.region === "LATAM" || state.region === "ANDES") {
      state.colorMode = "alt";
      document.querySelectorAll("[data-color]").forEach((b) => b.classList.toggle("active", b.dataset.color === "alt"));
    }
    applyFilters(true);
  });

  document.getElementById("filter-tier").addEventListener("change", (e) => {
    state.tier = e.target.value;
    applyFilters(false);
  });

  document.getElementById("filter-alt").addEventListener("change", (e) => {
    state.alt = e.target.value;
    applyFilters(false);
  });

  const minDestSlider = document.getElementById("filter-min-dest");
  minDestSlider.addEventListener("input", (e) => {
    state.minDest = Number(e.target.value);
    document.getElementById("min-dest-val").textContent = String(state.minDest);
    applyFilters(false);
  });

  let searchTimer = null;
  document.getElementById("search-airport").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.search = e.target.value;
      applyFilters(false);
    }, 180);
  });

  document.getElementById("btn-reset").addEventListener("click", () => {
    state.region = "WORLD";
    state.tier = "ALL";
    state.alt = "ALL";
    state.minDest = 1;
    state.search = "";
    state.colorMode = "tier";
    document.getElementById("filter-region").value = "WORLD";
    document.getElementById("filter-tier").value = "ALL";
    document.getElementById("filter-alt").value = "ALL";
    document.getElementById("filter-min-dest").value = "1";
    document.getElementById("min-dest-val").textContent = "1";
    document.getElementById("search-airport").value = "";
    document.querySelectorAll("[data-color]").forEach((b) => b.classList.toggle("active", b.dataset.color === "tier"));
    clearSelection();
    applyFilters(true);
  });

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => selectAirport(chip.dataset.iata, true));
  });

  document.querySelectorAll("[data-basemap]").forEach((btn) => {
    btn.addEventListener("click", () => setBasemap(btn.dataset.basemap));
  });

  document.querySelectorAll("[data-color]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.colorMode = btn.dataset.color;
      document.querySelectorAll("[data-color]").forEach((b) => b.classList.toggle("active", b.dataset.color === state.colorMode));
      renderMapLegend();
      renderMapLayers();
    });
  });

  document.getElementById("toggle-airports").addEventListener("change", (e) => {
    state.showAirports = e.target.checked;
    renderMapLayers();
  });
  document.getElementById("toggle-routes").addEventListener("change", (e) => {
    state.showRoutes = e.target.checked;
    renderMapLayers();
  });
  document.getElementById("toggle-countries").addEventListener("change", (e) => {
    state.showCountries = e.target.checked;
    renderCountriesLayer();
  });

  document.getElementById("btn-clear-selection").addEventListener("click", clearSelection);
  document.getElementById("btn-fit-routes").addEventListener("click", fitSelectedRoutes);
  document.getElementById("btn-sat-zoom").addEventListener("click", () => {
    if (!state.selectedIata) return;
    const ap = AIRPORT_BY_IATA.get(state.selectedIata);
    if (!ap) return;
    setBasemap("sat");
    map.flyTo([ap.lat, ap.lon], 14, { duration: 1.0 });
  });

  document.querySelectorAll("#airports-table th[data-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const k = th.dataset.sort;
      if (state.sortKey === k) state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
      else {
        state.sortKey = k;
        state.sortDir = ["d", "id", "al", "el", "avg"].includes(k) ? "desc" : "asc";
      }
      renderTable();
    });
  });

  document.getElementById("page-prev").addEventListener("click", () => {
    if (state.page > 1) {
      state.page--;
      renderTable();
    }
  });
  document.getElementById("page-next").addEventListener("click", () => {
    state.page++;
    renderTable();
  });
  document.getElementById("btn-export-csv").addEventListener("click", exportFilteredCsv);

  // Render inicial
  applyFilters(false);
  map.fitBounds(REGION_BOUNDS.WORLD.bounds, { padding: [10, 10] });
})();
