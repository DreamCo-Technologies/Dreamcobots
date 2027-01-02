/* Real City core: pick any city/state/country, fetch real OpenStreetMap
   roads + buildings, convert to a playable/buildable grid.
   Data: © OpenStreetMap contributors, ODbL. Pure conversion logic here. */
(function (root) {
  "use strict";
  function geocodeUrl(query) {
    return "https://nominatim.openstreetmap.org/search?format=json&limit=5&q=" + encodeURIComponent(String(query || "").trim());
  }
  function overpassQuery(lat, lon, radiusM) {
    var r = Math.max(200, Math.min(2000, radiusM || 700));
    return "[out:json][timeout:25];(way[highway](around:" + r + "," + lat + "," + lon +
      ");way[building](around:" + r + "," + lat + "," + lon + "););out geom 600;";
  }
  function overpassUrl(lat, lon, radiusM) {
    return "https://overpass-api.de/api/interpreter?data=" + encodeURIComponent(overpassQuery(lat, lon, radiusM));
  }
  /* Convert OSM ways (with geometry) to a grid: 0 empty, 1 road, 2 building */
  function toGrid(elements, lat, lon, size, spanM) {
    size = size || 64; spanM = spanM || 1400;
    var grid = [], roads = 0, buildings = 0, names = [];
    for (var y = 0; y < size; y++) { grid.push(new Array(size).fill(0)); }
    var mPerDegLat = 111320, mPerDegLon = 111320 * Math.cos(lat * Math.PI / 180);
    function cell(p) {
      var dx = (p.lon - lon) * mPerDegLon, dy = (lat - p.lat) * mPerDegLat;
      return { x: Math.floor(size / 2 + dx / spanM * size), y: Math.floor(size / 2 + dy / spanM * size) };
    }
    function plot(x, y, v) {
      if (x < 0 || y < 0 || x >= size || y >= size) return;
      if (v === 1 || grid[y][x] === 0) grid[y][x] = v;
    }
    function line(a, b, v) {
      var steps = Math.max(Math.abs(b.x - a.x), Math.abs(b.y - a.y), 1);
      for (var i = 0; i <= steps; i++) plot(Math.round(a.x + (b.x - a.x) * i / steps), Math.round(a.y + (b.y - a.y) * i / steps), v);
    }
    (elements || []).forEach(function (el) {
      if (!el.geometry || el.geometry.length < 2) return;
      var isRoad = !!(el.tags && el.tags.highway), isBuilding = !!(el.tags && el.tags.building);
      if (!isRoad && !isBuilding) return;
      if (isRoad) roads++; else buildings++;
      if (el.tags && el.tags.name && names.length < 40) names.push(el.tags.name);
      for (var i = 1; i < el.geometry.length; i++) line(cell(el.geometry[i - 1]), cell(el.geometry[i]), isRoad ? 1 : 2);
      if (isBuilding) { /* fill footprint roughly */
        var pts = el.geometry.map(cell);
        var xs = pts.map(function (p) { return p.x; }), ys = pts.map(function (p) { return p.y; });
        for (var yy = Math.min.apply(null, ys); yy <= Math.max.apply(null, ys); yy++)
          for (var xx = Math.min.apply(null, xs); xx <= Math.max.apply(null, xs); xx++) plot(xx, yy, 2);
      }
    });
    var roadCells = 0, buildingCells = 0;
    grid.forEach(function (row) { row.forEach(function (v) { if (v === 1) roadCells++; if (v === 2) buildingCells++; }); });
    return { grid: grid, size: size, roads: roads, buildings: buildings, roadCells: roadCells,
      buildingCells: buildingCells, names: names, attribution: "Data © OpenStreetMap contributors, ODbL" };
  }
  function spawnOnRoad(result) {
    var mid = Math.floor(result.size / 2), best = null, bestD = 1e9;
    result.grid.forEach(function (row, y) { row.forEach(function (v, x) {
      if (v === 1) { var d = Math.hypot(x - mid, y - mid); if (d < bestD) { bestD = d; best = { x: x + 0.5, y: y + 0.5 }; } }
    }); });
    return best || { x: mid, y: mid };
  }
  root.DreamRealCity = { geocodeUrl: geocodeUrl, overpassQuery: overpassQuery, overpassUrl: overpassUrl, toGrid: toGrid, spawnOnRoad: spawnOnRoad };
})(typeof window !== "undefined" ? window : globalThis);
