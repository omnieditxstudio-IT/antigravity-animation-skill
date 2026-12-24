# Documentary Map Data (`world_110m.json`)

`world_110m.json` is an enriched, compact subset of **Natural Earth** *Admin 0 - Countries* (`1:110m`, public domain — https://www.naturalearthdata.com/about/terms-of-use/), compiled from `skills/brief2mp4/data/ne_110m_countries.json.gz`.

Each entry includes:
- `n` / `a` / `i` / `c`: short name, admin name, ISO-A3 code, continent
- `b`: precomputed `[minLon, minLat, maxLon, maxLat]` bounding box of main landmass(es)
- `p`: `[centerLon, centerLat]` centroid of the primary landmass
- `g`: `{ t: "Polygon" | "MultiPolygon", c: [...] }` coordinates rounded to 2 decimal places

For higher-detail close-up maps (islands, small nations, regional coastlines), pass a finer Natural Earth GeoJSON (e.g. `ne_50m_admin_0_countries.geojson`) through `scripts/map_tools.py --geojson <file.geojson> --out <project>/assets/maps/region.json` and register it under `"assets": { "customMap": "assets/maps/region.json" }` in `beats.json`.
