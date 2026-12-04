# Data schema of the web page `web_v2/` (schema v4, frozen 2026-12-03)

This file describes every file in `web_v2/data/` that the page reads: keys, types, encodings, lengths, units and meaning. **Schema v4 is frozen as of 2026-12-03 (evening)** (v3 plus bits 6-7 of `caution.P/Q`, `caution.past` and `caution.landslides2015`, for the 2015 landslides and the 2025 flood; v3 of 2026-12-03 was v2 plus `caution.river_dist_m` and the cutting method `river_first` in `sim_*.json`; v2 was v1 of 2026-11-15 plus `names.json` and `caution.json`). On 2026-12-03 (week 9) the files were regenerated from the OSM of 25 August 2026: the numbers changed, the structure did not. From now on the files may be regenerated with new numbers (for example when weeks 3-5b are re-run with the parallel-segment fix), but their structure may not change: same files, same keys, same encodings, same lengths derived from the same counts.

**Check.** `analysis/12_check_web_v2_data.py` tests all of it (377 checks on 18 files: keys, types, lengths, value ranges, and the files against each other). Run it after every regeneration and before publishing:

```bash
PYTHONNOUSERSITE=1 python analysis/12_check_web_v2_data.py
```

**Changing the schema.** A change of structure (a new key the page relies on, a new file, a different encoding) is schema v2: change `app.js`, this file and the checker together, and write the change into `docs/cas_log.md`.

## Conventions

* **Indices.** Segment `i` is row `i` of every per-segment array of the same state (`network_*`, `sim_*`, `route_graph.*`, `assume.*`, `flood_gone`). Cell `c` is row `c` of `places.cells` and of every per-cell array. Node indices run over all nodes (`route_graph.n` = 5,800 since week 9, the node layer of the network; weeks 5-8 had 6,935, of which 320 were added for the restored ways).
* **States.** `P` = pre-flood network (OpenStreetMap of 25 August 2026, since week 9), `Q` = post-flood network (P without the ways HOT recorded as destroyed and the washed-out bridges). `U` (repair) exists only in the browser: Q plus the rows of `flood_gone.P` (269 since week 9).
* **Kinds.** `health` = hospitals and clinics, `school` = schools.
* **Coordinates.** Longitude, latitude (EPSG:4326), 5 decimals (about 1 m), rivers 4 decimals. Lines are flat lists `[lon, lat, lon, lat, ...]`; the parts of a multi-part segment are joined into one list.
* **Binary arrays.** Base64 strings of little-endian arrays: `u1` (uint8), `u2` (uint16), `i4` (int32), `f4` (float32), `f8` (float64). Length in values, not bytes, below.
* **Minutes in the simulation files.** One byte per cell and step: minutes rounded **up** (so that "within 60" is exact), at most 250; 255 = no path.
* **Cut steps.** 41 steps, 0 to 100% in 2.5% steps. At step `f` the first `round(f / 100 × E)` segments of the order are cut, that is segment `i` is cut when `rank[i] < round(f / 100 × E)`.
* **Percentages** are of all 87,346 people (WorldPop 2020, 567 cells).

## Files

| File | Size | Made by | Loaded |
|---|---|---|---|
| `meta.json` | 1 KB | `analysis/07_make_web_data.py` (copied from `web/data/`) | at start |
| `places.json` | 45 KB | 07 | at start |
| `boundary.json` | 28 KB | 07 | at start |
| `flood.json` | 12 KB | 07 | at start |
| `bridges.json` | 0 KB | 07 | at start (empty since week 9: the imagery-checked bridges are in the OSM of 25 August) |
| `network_P.json`, `network_Q.json` | 689 KB, 667 KB | 07 | at start |
| `sim_P.json`, `sim_Q.json` | 379 KB, 374 KB | 07 | at start |
| `terrain.json`, `terrain.webp`, `terrain_light.webp` | 0.1 KB, 277 KB, 444 KB | `analysis/11_web_v2_data.py` | at start (one image per theme) |
| `rivers.json` | 253 KB | 11 | at start |
| `flood_gone.json` | 1 KB | 11 | at start |
| `route_graph.json` | 345 KB | 11 | at start |
| `assume.json` | 675 KB | 11 | only when the assumptions panel is opened |
| `names.json` | 12 KB | 11 (section 6) | at start |
| `caution.json` | 160 KB | 11 (section 7) | at start |

The nine files of 07 are byte-identical copies of `web/data/`; when `web_v2/` replaces `web/`, point both scripts at one folder.

## `meta.json`: numbers quoted in the text

| Key | Type | Meaning |
|---|---|---|
| `people`, `cells`, `hospitals`, `schools` | int | 87,346 people in 567 cells; 10 hospitals/clinics, 129 schools |
| `health60.{P,Q}`, `school60.{P,Q}` | float, % | people within 60 min of the nearest facility, nothing cut |
| `health_no_path.{P,Q}` | float, % | people with no path to any hospital/clinic |
| `muni_health60.{P,Q}.{Bidur,Kalika,Uttargaya,Gosaikunda}` | float, % | the same by municipality |
| `event.{health,school}.{Q,random_mean,p10,p90}` | float, % | the flood (Q) against the same number of random cuts on P (200 draws), within 60 min |
| `event.segments_cut` | int | 241 segments cut by the flood (week-5 construction of Q) |
| `event["share_of_P_%"]` | float, % | 3.1: the same as a share of the P segments; the x position of the flood mark on the curves |
| `bridge_share.{P,Q}` | float, % | bridges among the segments |
| `half_health.{P,Q}_{method}` | float, % | cut share at which the 100-draw mean of hospital access halves |
| `segments.{P,Q}` | int | 6,492 and 6,223 segments (week 9; 7,769 and 7,472 before) |
| `n_rep` | int | 100 draws behind the curves |

## `places.json`

| Key | Type | Meaning |
|---|---|---|
| `cells[c].lon`, `.lat` | float | cell centre (30 arc-second WorldPop cell) |
| `cells[c].pop` | float, 1 decimal | people |
| `cells[c].muni` | string | one of the four municipalities |
| `facilities[j].lon`, `.lat`, `.kind`, `.name` | float, float, `health`/`school`, string (may be empty) | facility `j`; `route_graph.fac.*.fi` points here |

## `boundary.json`, `flood.json`, `bridges.json`

* `boundary.json`: GeoJSON FeatureCollection with one Polygon, the study area (simplified 15 m).
* `flood.json`: the same for the HOT flood extent, clipped to 3 km around the study area (simplified 20 m; 18.8 km²).
* `bridges.json`: list of `{name, lon, lat}`, the two bridges added from imagery in week 2.

## `network_P.json`, `network_Q.json`

| Key | Type | Length | Meaning |
|---|---|---|---|
| `lines[i]` | list of float | ≥ 4, even | shape of segment `i` (simplified 8 m); first point = node `b`, last = node `a` |
| `trail[i]` | 0/1 | E | path class trail |
| `bridge[i]` | 0/1 | E | bridge |
| `restored[i]` | 0/1 | E | restored way (pre-flood estimate, week 5) |

## `sim_P.json`, `sim_Q.json`: the stored example draw and the 100-draw curves

| Key | Type | Length | Meaning |
|---|---|---|---|
| `steps` | list of float | 41 | 0, 2.5, ..., 100 (% of segments cut) |
| `E` | int | | number of segments |
| `methods.{m}.rank` | list of int | E | position of segment `i` in the cutting order of the example draw (a permutation of 0..E-1) |
| `methods.{m}.{health,school}` | base64 `u1` | 41 × 567 | minutes of every cell at every step, step-major (`[step × 567 + cell]`) |
| `curves.{m}.{health,school}.{mean,p10,p90}` | list of float | 41 | share of people within 60 min: mean, 10th and 90th percentile of 100 draws (week 5b) |

`m` is one of `random`, `bridges_first`, `cluster`, `important_first`, `river_first` (since schema v3). The example draw (`rank`, minutes) is the draw closest to the median curve since week 9 (the first draw before). The mean can lie above p90 near the end of the cut (skewed distribution: a few draws keep a facility node). Since week 9 there are no parallel segments in P (no restored ways), and the browser routes equal all 464,940 stored cell-times (five methods; 371,952 with four); in weeks 5-8, 438 of them differed by up to 2 min because the times of parallel segments were added (`docs/method.md`, week 8). The "most-used first" order is a hospital ranking and is used for schools as well.

## `terrain.json`, `terrain.webp`, `terrain_light.webp`

| Key | Type | Meaning |
|---|---|---|
| `file`, `file_light` | string | image names for the dark and light theme |
| `bounds` | `[[south, west], [north, east]]` | where the image lies (Web Mercator tiles, so it matches Leaflet exactly) |
| `zoom_source` | int | 12, the zoom of the AWS Terrain Tiles used |

Images: WebP with alpha, the edge fades over 90 pixels.

## `rivers.json`

`lines`: list of flat `[lon, lat, ...]` lists, the 191 OSM river and canal lines of week 2 (decoration only).

## `flood_gone.json`

`P`: list of segment indices of P whose pair of end nodes is not in Q: the pieces the repair tab restores. Since week 9 (P and Q from one map) they are exactly the segments the flood removed, 269 = `meta.event.segments_cut`; in weeks 5-8 there were 319 against 241, because Q was then the OSM of October and P a reconstruction.

## `route_graph.json`: the network as numbers

| Key | Encoding | Length | Unit | Meaning |
|---|---|---|---|---|
| `n` | int | | | number of nodes, N |
| `xy` | `f4` | 2N | degrees | node positions, `[lon0, lat0, lon1, lat1, ...]` (unused nodes may be 0) |
| `{P,Q}.a`, `{P,Q}.b` | `i4` | E | | end nodes of every segment |
| `{P,Q}.t` | `f8` | E | min | time to traverse every segment (64-bit, so the browser reproduces Python) |
| `cell.node` | `i4` | 567 | | node each cell walks to (nearest node) |
| `cell.leg` | `f8` | 567 | min | straight walk from the cell centre to that node at 4 km/h |
| `fac.{health,school}.node` | list of int | F | | attachment node of each facility node (10 and 128) |
| `fac.{health,school}.leg` | `f8` | F | min | walk from that node to the facility |
| `fac.{health,school}.fi` | list of int | F | | index into `places.facilities` of the nearest facility at that node |

## `assume.json`: what the reader can change

| Key | Encoding | Length | Meaning |
|---|---|---|---|
| `r_max_m` | int | | 2,000: largest attachment radius offered |
| `classes`, `v0` | list | 3 | `road`, `track`, `trail` at 25, 12, 4 km/h (the speeds behind `t`) |
| `{P,Q}.cls` | `u1` | E | speed class of every segment (index into `classes`) |
| `{P,Q}.sf` | `f8` | E | slope time factor of week 6b (1 = flat, at most 10; bridges 1) |
| `cand.off` | `i4` | 568 | offsets: the candidates of cell `c` are rows `off[c]` to `off[c+1] - 1` |
| `cand.node` | `u2` | 64,899 | node of the node layer within `r_max_m` of the cell (74,202 before week 9) |
| `cand.dist` | `f4` | 64,899 | straight distance in metres |

Minutes under the reader's assumptions: `t × (v0[cls] / v[cls]) × (slope ? sf : 1)`, at least 1e-9; walking legs × 4 / walking speed.

## `names.json`: a name for every cell and facility (schema v2)

| Key | Type | Length | Meaning |
|---|---|---|---|
| `near_max_m` | int | | 1,500: a place farther away is not used |
| `places[j].en`, `.ne` | string | 118 | named places of the study area (+3 km) from the OSM populated places of week 3, in Latin and Devanagari letters (Latin if no Devanagari name) |
| `cells.place`, `cells.m` | list of int | 567 | nearest place of every cell (index into `places`, -1 if none within `near_max_m`) and its distance in m |
| `facilities.type` | list of string | 139 | OSM type (hospital, clinic, school, college; empty if unknown) |
| `facilities.place`, `facilities.m` | list of int | 139 | as for cells |

The page calls a facility without an OSM name after its place ("Hospital near Dhunche") and shows the place of a cell in the route panel and tooltip.

## `caution.json`: where to watch out (schema v2; bits 6-7, `past` and `landslides2015` since v4)

| Key | Encoding | Length | Meaning |
|---|---|---|---|
| `flags` | list | 8 | names of the bits, in bit order |
| `main_m`, `river_m`, `steep_deg`, `hit_m` | number | | thresholds: 300 m, 100 m, 30°, 20 m |
| `P`, `Q` | `u1` | E | bit field of every segment: bit 0 touches the August 2026 flood extent; bit 1 within `hit_m` of a road or bridge HOT recorded as destroyed or damaged; bit 2 within `main_m` of the main river (Bhote Koshi–Trishuli with its Tibetan headwaters: the path of the glacial-lake flood of 2025 and the debris flood of 2026); bit 3 within `river_m` of a river (week 6b distance); bit 4 median hillside slope (steepest DEM slope within about 100 m, sampled every 30 m) of `steep_deg` or more (landslide-prone; a proxy); bit 5 bridge (equals `network_*.bridge`); bit 6 within `past.ls_m` (50 m) of a landslide of the 2015 earthquake (Thapa et al. 2025, Rasuwa district only); bit 7 a likely damage site of the July 2025 glacial-lake flood: within `main_m` of the main river and at least `past.dpm_min` (2) coloured pixels of the EOS-RS damage proxy map within `past.dpm_hit_m` (30 m) (bit 7 implies bit 2). Bits 6-7 come from `analysis/17_past_events.py` |
| `past` | object | | settings of bits 6-7: `shift_m` [250, 275] (east, north shift applied to the landslide file, found from the terrain), `ls_m`, `main_m`, `dpm_hit_m`, `dpm_min`, `dpm_used` |
| `landslides2015[k]` | list of numbers | 766 | outline of every 2015 landslide within 2 km of the study area, as lon, lat, lon, lat, ... (5 decimals, simplified to about 10 m) |
| `river_dist_m.{P,Q}` | `u2` | E | distance of every segment to the nearest OSM river or canal line, in m (rounded; schema v3), for the cutting order `river_first` |
| `bridges[k]` | `{lon, lat, name, status}` | 46 | road bridges of the HOT damage assessment of August 2026 within the study area (+2 km); status `Washed out`, `Damaged` or `Intact` |

## What the page derives (not stored)

* **Tipping window.** The 10%-wide stretch of the cut (4 steps) over which the mean curve loses most, as a share of its uncut value; the same definition as conclusion C1 of week 7 (`08_sensitivity.py`). Drawn on the curves for the cutting methods, not for repair.
* **Actual-flood mark.** The point (`meta.event["share_of_P_%"]`, uncut value of Q) on the pre-flood curves.
* **Normal / delayed / isolated.** For the current map: within 60 min, more than 60 min, no path (shares of all people; they add up to 100%).
* **Where to watch out.** For the post-flood map with the published assumptions, the fastest route of every cell to a hospital (as for a clicked village) and whether it crosses a segment with the chosen bits; the people of those cells and the km of such segments.
