# Method

## Study area

**Date of work:** 2026-10-07 (week 1). Municipality list confirmed by the project owner on the same day.

### Definition

The study area is the Rasuwagadhi (north end) to Trishuli Bazaar–Devighat (south end) section of the Bhote Koshi–Trishuli corridor in Nepal (Rasuwa and Nuwakot districts, Bagmati Province). It is defined at municipality (ADM3) level: the union of the municipalities listed below, dissolved into one polygon.

Guiding principle: data quality drops as the area widens, so the study area starts narrow. Municipalities that were ambiguous were **not** included and are listed under "On hold".

### Included municipalities (4)

| Municipality | P-code | District | Area (km²) | Why included |
|---|---|---|---|---|
| Gosaikunda | NP0329402 | Rasuwa | 976.70 | Contains Rasuwagadhi (north end), Dhunche and Syafru. Certain. Most of its area is high-mountain land inside Langtang with no roads. |
| Bidur | NP0328301 | Nuwakot | 130.00 | Contains Trishuli Bazaar (Bidur-01), Devighat (Bidur-05) and Betrawati. Certain. |
| Kalika | NP0329404 | Rasuwa | 42.49 | Contains Ramche and Dhaibung, settlements between Betrawati and Dhunche. Included on settlement evidence, not road evidence (see Open issues). |
| Uttargaya | NP0329403 | Rasuwa | 118.43 | Contains Mailung, a settlement between Kalika and Dhunche. Included on settlement evidence, not road evidence (see Open issues). |

Dissolved polygon: **1,267.63 km²**, one valid polygon with no holes. The sum of the four municipality areas is 1,267.62 km², so there are no overlaps or gaps (difference is rounding).

### On hold (not included)

| Municipality | P-code | Reason held |
|---|---|---|
| Aamachhodingmo | NP0329401 | Overlaps the straight-line approximation of the corridor, but Gatlang and Haku lie in side valleys. Whether Chilime is on the main road was not established. |
| Naukunda | NP0329405 | Touches the corridor; Bhorle (bus stop) is inside. Whether the main road passes through was not established. |
| Belkotgadhi | NP0328302 | Borders Bidur on the south. The corridor ends at Devighat, which is inside Bidur, so it is outside the section. Easy to add if wanted. |
| Kispang, Likhu, Tarakeshwor, Suryagadhi | NP0328402, NP0328406, NP0328403, NP0328404 | Border Bidur but judged unrelated to the main corridor road. Judgement made without road data. |

All other Rasuwa, Nuwakot and Dhading municipalities are more than about 4 km from the straight-line approximation of the corridor and were excluded.

### Boundary data source

| Item | Value |
|---|---|
| Dataset | Nepal – Subnational Administrative Boundaries (HDX id `cod-ab-npl`), file `npl_admin3.geojson` from `npl_admin_boundaries.geojson.zip` |
| URL | https://data.humdata.org/dataset/cod-ab-npl |
| Publisher | OCHA Field Information Services Section (FISS); source data from the Survey Department of Nepal, with processing by the UN Resident Coordinator's Office in Nepal |
| Validity | Valid for humanitarian use from 2024-03-14; reviewed 2025-10-30; HDX record modified 2026-08-14 |
| Content | Admin 1: 7, Admin 2: 77, **Admin 3: 775** (post-2015 federal structure) |
| Licence | CC BY-IGO |
| Downloaded | 2026-10-07; zip SHA-256 `9f6713c41d65396f611ddce5879faecf8e2d494edbd1d6611612445ad46b6707` |

Other Nepal boundary datasets found on HDX but not used: OCHA Nepal municipalities (2015, pre-federal), HRRP admin boundaries for the 31 earthquake districts, geoBoundaries (available admin levels were not checked in detail).
The raw download is kept locally in `data/raw/boundary/source/` and is not committed (about 230 MB including the zip).

### Anchor points and containment check

Coordinates were obtained by OSM Nominatim geocoding (single look-ups; no OSM data was downloaded) and compared with the dissolved polygon. Betrawati and Dhunche are intermediate points used only for the check.

| Point | Latitude, Longitude | Municipality | Inside | Distance to polygon edge |
|---|---|---|---|---|
| Rasuwagadhi (north end) | 28.2778, 85.3778 | Gosaikunda | yes | 83 m |
| Dhunche | 28.1128, 85.2961 | Gosaikunda | yes | 1,045 m |
| Betrawati | 27.9731, 85.1860 | Bidur | yes | 1,126 m |
| Trishuli Bazaar (south end) | 27.9232, 85.1480 | Bidur | yes | 2,548 m |
| Devighat (south end) | 27.8600, 85.1101 | Bidur | yes | 183 m |

Both ends of the corridor fall inside the polygon. Map: `docs/boundary_check.png` (static) and `docs/boundary_check.html` (interactive).

### Output files

- `data/raw/boundary/corridor_boundary.geojson`: the dissolved study-area polygon (EPSG:4326).
- `data/raw/boundary/corridor_municipalities.geojson`: the four member municipalities with P-code, district and area.
- `data/raw/boundary/corridor_boundary_check.json`: containment and geometry checks.
- Reproduce with `analysis/00_make_boundary.py` and `analysis/00_plot_boundary.py`. Areas and distances use UTM zone 45N (EPSG:32645).

### Open issues

1. **Corridor path not yet checked against roads.** The candidate search used a straight line through five geocoded points and the municipality of named road-side settlements. The OSM road network was deliberately not downloaded in week 1. Kalika and Uttargaya inclusion, and the on-hold items, should be checked against the road network in week 2.
2. **Boundary is tight at both ends.** Rasuwagadhi is 83 m and Devighat 183 m from the polygon edge (Rasuwagadhi is at the Tibet border). When the OSM network is clipped to this polygon in week 2, roads and bridges near the two ends may be cut. Whether to buffer the clip or handle the ends separately is undecided.
3. **Place-name coverage.** Syabrubesi and Pairebesi could not be geocoded, so only names that resolved were used.
4. **"Bhote Koshi" is ambiguous.** The name also refers to the Sindhupalchok river and the Kodari (Araniko Highway) crossing. This study follows the stated end points and therefore covers Rasuwa–Nuwakot only.
5. **Boundary vintage.** Boundaries are the 2024 federal local-level units. Facility and population data from other years may need matching to these units.

## Network (week 2)

**Date of work:** 2026-10-07. Code: `analysis/01_build_network.py` (also available as the Colab notebook `notebooks/week2_network_colab.ipynb`, generated from the same file). Tables: `data/processed/week2_tables/`. Figures: `docs/week2/`. Network: `data/processed/network_study_area.gpkg` (layers `edges`, `nodes`).

This step turns OSM into the road / trail / bridge network and tests the three open issues left by week 1. Facilities, settlements, access metrics and the simulation are **not** part of it. The municipality list was **not changed**; the results below are evidence for the project owner's decision.

### OSM download

| Item | Value |
|---|---|
| Source | OpenStreetMap through the Overpass API (`osmnx 2.1.1`, `network_type="all"`: every non-private way with a `highway` tag) |
| Area | the 4 confirmed municipalities with a 2 km margin, and the 7 on-hold municipalities without margin (so the on-hold ones can be judged against real roads) |
| Server | `maps.mail.ru` Overpass mirror (all 11 pieces). The main server `overpass-api.de` refused connections or returned HTTP 504 on the day, and two other mirrors timed out. |
| Time | 2026-10-07, 14:25–14:44 UTC. Server data timestamps recorded for two pieces: 14:24:21Z and 14:41:36Z (the others could not be read) |
| Size | 11 pieces, 312,566 nodes / 629,490 directed edges in total; 234,750 nodes / 473,259 edges after joining the pieces and removing duplicates |

The public **ohsome API cannot be used** for this: it refuses geometry downloads (HTTP 403 on `elements/geometry`); only aggregate counts work. Because OSM changes daily and Overpass servers are unreliable, the raw pieces are kept in `data/raw/osm/chunks/` (parquet, 32 MB) with `data/raw/osm/download_meta.json`, so the analysis can be repeated on exactly this snapshot.

### How the graph is built

1. Simplify (merge chains of degree-2 nodes) but never across a change of `bridge` or `highway`, so each bridge stays its own edge and each edge has one highway class.
2. Make the graph undirected (one-way rules are ignored: for access, a road or path can be used both ways).
3. Classify: **road** = motorway, trunk, primary, secondary, tertiary, unclassified, residential, service, living_street, road, track; **trail** = path, footway, bridleway, steps, pedestrian, cycleway, corridor. A **bridge** is any edge whose `bridge` tag is not `no`.
4. Saved network = every edge that touches the study-area polygon **buffered by 1 km** (decision D3 below). The column `in_polygon` marks the 5,829 edges that touch the polygon itself; `restricted` marks ways tagged `access=private` or `access=no`.

### What the network contains

| | Candidate area (11 municipalities) | Study area (polygon) |
|---|---|---|
| Edges | 15,116 | 5,829 |
| Length (km) | 4,072.8 | 1,490.5 |
| Road (km) | 2,290.7 | 814.2 |
| Trail (km) | 1,782.2 | 676.3 |
| Bridges (edges / km) | 193 / 9.6 | 78 / 3.8 |

Study area by class (km): unclassified 406.4, track 197.3, primary 74.6, residential 63.3, tertiary 39.3, service 15.5, secondary 12.4, trunk 5.3 (the Chinese G216 beyond the border), path 651.3, footway 23.5. Bridges are tagged on 22 unclassified, 10 primary, 3 track, 35 path and 8 footway edges. The edge list of the 78 bridges is `bridges_study_area.csv`.

### How complete is OSM? (km of way per km²)

| Municipality | Status | Area (km²) | Road | Trail |
|---|---|---|---|---|
| Bidur | confirmed | 130.0 | 3.69 | 1.94 |
| Kalika | confirmed | 42.5 | 2.15 | 0.70 |
| Uttargaya | confirmed | 118.4 | 0.74 | 0.59 |
| Gosaikunda | confirmed | 976.7 | 0.13 | 0.29 |
| Belkotgadhi, Likhu, Tarakeshwor, Suryagadhi | hold | 48–156 | 2.5–3.6 | 1.4–2.0 |
| Kispang | hold | 82.6 | 1.62 | 1.98 |
| Naukunda | hold | 116.3 | 0.89 | 1.09 |
| Aamachhodingmo | hold | 246.6 | 0.54 | 0.59 |

Density differs by a factor of about 30 between Bidur and Gosaikunda. Gosaikunda is mostly high mountain without roads, so a low value is expected there, but a low density can also mean unmapped roads. Later results for settlements in the sparse municipalities (Gosaikunda, Aamachhodingmo, Uttargaya, Naukunda) must be read with this in mind.

### Is the network connected?

**No.** Roads + trails form 476 connected pieces. The largest has 10,900 nodes (82% of all nodes). Inside the study polygon the network is split into 149 pieces; the largest has 3,173 nodes. Motor roads alone do not connect Trishuli Bazaar to the northern end. Where the anchors fall:

| Place | In the main piece? |
|---|---|
| Trishuli Bazaar, Devighat, Betrawati, Dhunche, Mailung, Ramche, Dhaibung | yes |
| Syafru, Chilime | no: a separate 612-node piece, 141 m from the main piece (at 85.3552°E 28.2091°N, both ends in Gosaikunda) |
| Rasuwagadhi | no: a 9-node piece containing the Chinese trunk road G216, which lies 2,776 m from the main piece. The nearest node of the main piece is 2,409 m from the Rasuwagadhi point. |

The national highway (trunk/primary/secondary, `hw_pieces`) is itself broken: the largest piece (81.2 km, 27.810–27.974°N) ends at Betrawati; the next (52.3 km, NH18 Pasang Lhamu Highway, 27.979–28.152°N) starts about 0.6 km further north. Between 28.152°N and the border only a 1.3 km NH42 fragment (28.232°N) is mapped, and the Chinese G216 starts at 28.287°N. Figure `fig4_gaps.png` shows the gaps.

### Where does the corridor route run? (week-1 open issue 1)

Fastest route from Trishuli Bazaar to the main piece's node nearest Rasuwagadhi, using **assumed** average speeds (road 25, track 12, trail 4 km/h; these are assumptions that only serve to prefer roads over footpaths).

| | A: as downloaded | D: OSM + imagery-checked bridges (reference) |
|---|---|---|
| Length / time | 124.3 km / 10.5 h | 116.6 km / 9.8 h |
| Trail share | 24.8 km | 22.9 km |
| Bridges on route | 7 | 12 (+ the Betrawati bridge, 220 m through its approaches) |
| Outside the polygon | 25.5 km | 0.0 km |
| Bidur / Kalika / Uttargaya / Gosaikunda (km) | 9.7 / 15.3 / 12.1 / 61.7 | 26.4 / 20.7 / 7.5 / 61.7 |
| On-hold municipalities (km) | Kispang 13.7 | none |
| Not a candidate municipality (km) | 11.7 (Myagang) | none |

* **As downloaded**, the 4-municipality network is cut at Betrawati: the Trishuli piece and the northern piece are 194 m apart (a track end at 85.18697°E 27.97470°N and a path end at 85.18676°E 27.97644°N). The only connection then detours 25.5 km out of the polygon, through Kispang (hold) and Myagang.
* In variant **B** a temporary 194 m link is added at the two track ends **for this test only**. The imagery check (below) later showed that this is **not** where the crossing is, so B is kept only as a record; the reference is variant **D**. The route then stays inside the 4 confirmed municipalities, uses Kalika (20.7 km) and Uttargaya (5.8 km), and touches no on-hold municipality.

Reading: the data support the week-1 choice of Kalika and Uttargaya and give no reason to add an on-hold municipality. With the two bridges that were seen in satellite imagery (variant D, below) the reference route is 116.6 km, stays inside the polygon, runs 26.4 km in Bidur, 20.7 km in Kalika, 7.5 km in Uttargaya and 61.7 km in Gosaikunda, and 0 km in any on-hold municipality.

### The two ends (week-1 open issue 2)

| Clip rule (polygon + buffer) | Edges | km | Bridges |
|---|---|---|---|
| keep edges completely inside, buffer 0 | 5,664 | 1,335.7 | 65 |
| keep edges touching, buffer 0 (polygon only) | 5,829 | 1,490.5 | 78 |
| touching, 500 m | 6,760 | 1,776.1 | 89 |
| touching, 1 km (**saved network**) | 7,664 | 2,057.5 | 96 |
| touching, 2 km | 9,477 | 2,580.7 | 117 |

* The reference route (variant D) is kept 100% at every buffer, so clipping does not break it.
* **Devighat:** of 187 edges within 1 km, 143 lie inside the polygon, 2 cross it and 42 (22%) lie outside it; 1 bridge. A tight clip therefore removes part of the local network, which matters if settlements or facilities near Devighat are analysed.
* **Rasuwagadhi:** only 1 edge lies within 1 km (and it crosses the boundary). The end is not a clipping problem: the network simply stops 2.4 km short (see above).

The rule chosen for the saved network is "touching, 1 km buffer" (decision D3 below).

### Why are there gaps? (checked 2026-10-09)

1. **Not a download filter artefact.** `osmnx` ("all") drops only `highway` = abandoned, construction, no, planned, platform, proposed, raceway, razed, rest_area, services. A raw Overpass query of the two gap areas (without that filter) found **no** such ways near Betrawati (94 ways) or between Syafru and the border (383 ways). Ways tagged `access=private/no` are kept by `osmnx`; the four found were all in the downloaded data.
2. **The two biggest gaps lie across rivers.** The straight link between the closest nodes crosses a mapped river in both cases (`gap_candidates.csv`):

| Gap | Size | River crossed | Meaning |
|---|---|---|---|
| Trishuli piece ↔ north piece, Betrawati (85.18697°E 27.9747°N) | 194 m | Falaakhu River | a bridge or crossing is missing in the data |
| Syafru piece ↔ main piece (85.35518°E 28.20907°N) | 141 m | Bhote Koshi | same |
| Rasuwagadhi piece ↔ main piece | 2,776 m | Bhote Koshi and the border river | the border crossing and its approach |
| four small pieces (23–39 nodes) ↔ main piece | 57–186 m | none mapped | probably untied ends of trails or tracks |

3. **Restricted ways.** 7 edges (15.9 km) of the study area are tagged `access=private/no`: the border road G216 (5.3 km, `private`), the NH42 stretch towards the border (1.3 km, `no`), 9.2 km of unclassified roads and two tiny footpaths. The reference route does **not** use any of them (variant C, public access only, is identical to B: 115.0 km).
4. **Not verified:** whether bridges exist at the two river crossings. Imagery or a bridge inventory is needed. The public Department of Roads list of main bridges and the Trail Bridge Sub-Sector Programme site could not be reached (HTTP 404 / expired certificate). `data/processed/week2_tables/gap_candidates.csv` lists all six candidates with OSM and satellite links and an `imagery_check` column (two seen in imagery, four not checked).

### Imagery check of the two river crossings (2026-10-09)

Satellite tiles (Esri World Imagery, zoom 18; **viewed only, not stored in the repository**, because of the provider's terms) were mosaicked around each gap with the OSM network drawn on top, and looked at by eye.

| Place | What the imagery shows | OSM |
|---|---|---|
| Syafru (85.3552°E 28.2091°N), Bhote Koshi | a **suspension footbridge** spans the river exactly between the two mapped trail ends (141 m) | the bridge is missing |
| Betrawati (85.1858°E 27.9743°N), Falaakhu River | a wide **concrete road bridge** joins the Betrawati bazaar on the north-west bank with the paved road to the south; no bridge is visible between the two track ends that were 194 m apart | no way on the bridge deck (no `bridge` or `highway` way within 90 m of it; the NH42 way ends at its south side) and its north-west approach is missing |
| Last 2.4 km before Rasuwagadhi | a road runs along the right bank of the river towards what looks like a dam / large construction site and the border | no connected public road (the restricted `access=no/private` ways are the only ones there) |

So the two key gaps are **bridges that exist but are not in OSM**. The 194 m test link of variant B was not at the real crossing. Both bridges are written to a separate layer `inferred_bridges` of `network_study_area.gpkg` with the evidence and are **never mixed into the OSM edges**. Variant **D = OSM + these two bridges** is the reference network: connected pieces 476 → 475, main piece 10,900 → 11,512 nodes, and the Syafru and Chilime settlements join the main piece. Rasuwagadhi stays outside.

Limits of this check: one imagery source; its acquisition date is not known (the bridges may be older or newer than the picture, and an earthquake or flood may have damaged them since); a visual check cannot tell whether a bridge is usable; the Rasuwagadhi stretch was only looked at, not added.

### Decisions taken for the open issues (judgement call, 2026-10-09)

The project owner asked for the remaining week-2 questions to be settled by judgement. These are working decisions and can be reverted; the reasons are given so that they can be checked.

* **D1, gaps: keep OSM unchanged and add the checked bridges as a separate, flagged layer.** The primary data are the OSM edges as downloaded (variant A). The two bridges seen in imagery (Betrawati, Syafru) are stored in the layer `inferred_bridges` with their evidence; the reference network for the next steps is **D = A + these bridges**, and every access result in week 3 is computed for A and D so that the effect of the missing bridges is visible. Further gaps are added only after a similar check; short gaps without a river (four pieces, 57–186 m) are likely untied trail ends and can be repaired after a quick look.
* **D2, Rasuwagadhi:** it remains the **name** of the north end, but it is not an analysis node. The analysis network ends at the northernmost node of the main piece (2.4 km short of the border point). Reasons: the final stretch to the border is not mapped, the approach is tagged `access=no`, and the border road on the other side is `access=private` (i.e. it is not public access) and lies in China.
* **D3, clipping: polygon + 1 km, with a flag.** The saved network keeps every edge touching the polygon buffered by 1 km (7,664 edges, 2,057.5 km, 96 bridges), and the column `in_polygon` identifies the 5,829 edges of the polygon itself. Reason: Devighat is 183 m from the edge and 22% of the edges within 1 km of it lie outside the polygon; a path to a facility just across the border should not be cut. The reference route is unaffected by any rule. Settlements and facilities are to be taken from the polygon only. 500 m would also do; 1 km was chosen because it keeps the roads just across the southern boundary near Devighat and costs little (+31% edges).

### Open issues carried to week 3

1. **The imagery check should be repeated with a second source** (another imagery date, or a bridge inventory) before the two bridges are treated as certain; the acquisition date of the imagery is unknown. Whether the bridges are intact and usable cannot be seen from imagery.
2. The OSM snapshot is of 2026-10-07 and keeps changing; the river data (`data/raw/osm/rivers.json`) were taken on 2026-10-09.
3. OSM completeness is uneven (road density 0.13–3.69 km/km²) and must be carried into the interpretation of results.
4. Travel times use assumed speeds (road 25, track 12, trail 4 km/h).

## Facilities, settlements and baseline access (week 3, started 2026-10-15)

Script: `analysis/02_access_metrics.py`. Tables `data/processed/week3_tables/`, figures `docs/week3/`, layers `data/processed/access_baseline.gpkg`. **Intact network only; no failure simulation yet.**

**Data (downloaded 2026-10-15, all open, stored in `data/raw/week3/`)**

| What | Source | Use |
|---|---|---|
| Health facilities | HDX "Health Facilities of Nepal" (HOT export of OSM, updated 2026-10-07, ODbL), `health_facilities.parquet` | 17 features inside the polygon; **hospital and clinic only** kept (decision of 2026-10-15; pharmacies, dentist dropped) → 13 features → **10 facilities** after merging features closer than 100 m (a point and a building outline of the same place) |
| Schools | HDX "Education Facilities of Nepal" (same source), `education_facilities.parquet` | `amenity` school/college/kindergarten or `building=school`; 148 features → **129 schools** after merging within 60 m |
| Settlements | WorldPop R2025A, 1 km constrained population counts, year 2025 (`npl_pop_2025_cn_1km.tif`) | **567 cells, 87,346 people** inside the polygon (decision of 2026-10-15). A modelled estimate, not a census. Each cell is labelled with the nearest named OSM place (`populated_places.parquet`, name only; OSM has just 85 place points in the polygon and a population value for 2 of them) |

**Method.** Undirected graph from the week-2 network (travel time with the assumed speeds of week 2). Cells and facilities are joined to their nearest mapped node by a straight walking leg (4 km/h, assumed); a virtual source connects all facilities of one kind, and one Dijkstra run gives the time from every cell to the nearest facility. Variants: **A** as downloaded; **D** = A + the two imagery-checked bridges (reference); **Dj** = D + every small disconnected piece within 250 m of the main piece joined (a *sensitivity* case that assumes such pieces are untied OSM ends; rivers were not checked for these joins).

**Baseline result (people-weighted; intact network)**

| Variant | To | ≤30 min | ≤60 min | ≤120 min | Median (min) | No path |
|---|---|---|---|---|---|---|
| A | health | 70.5% | 84.6% | 88.9% | 18.6 | 9.4% |
| D | health | 70.5% | 84.6% | 88.9% | 18.6 | 8.7% |
| Dj | health | 73.3% | 88.6% | 93.1% | 18.2 | 4.2% |
| A | school | 89.8% | 91.9% | 92.9% | 6.7 | 6.9% |
| D | school | 89.8% | 91.9% | 92.9% | 6.7 | 6.9% |
| Dj | school | 94.6% | 96.1% | 97.3% | 6.7 | 2.5% |

By municipality (D, health, ≤60 min): Bidur 93%, Kalika 88%, Uttargaya 59%, Gosaikunda 45% (median 123 min); `baseline_access_by_municipality.csv`.

**What to take from it, and what not**

* All 10 health facilities lie in the main connected piece of the network. The people with "no path" (7,562 in D) are in 122 cells that snap to small disconnected fragments of 2–86 nodes; about 4,400 of them are within 500 m of the main piece. Part of this is **OSM digitising (untied ends), not real isolation**: the headline "no path" share depends on how these fragments are treated (8.7% strict, 4.2% with the 250 m join). Before the failure simulation this has to be settled; the gap candidates of week 2 (`gap_candidates.csv`) are the starting list.
* The two imagery-checked bridges change the picture only a little at baseline (health "no path" 9.4% → 8.7%); their effect is expected to matter under failure.
* OSM health data have **no health posts/health centres** in the polygon (HOT export covers hospital, clinic, pharmacy, doctors, dentist). A direct OSM re-check was attempted on 2026-10-15 but the Overpass servers returned 413/502 and it is **not done**; the health count may be incomplete. 6 of the 10 facilities have no name in OSM.
* 1 km cells blur settlement structure (one cell may hold several villages); 42 cells (0.5% of people) are more than 1 km from any mapped path, so their time is dominated by the assumed straight walking leg.
* Facility and population data are of different vintages (OSM 2026-10-07, WorldPop modelled 2025); HOT's own admin labels follow a different boundary vintage than our four municipalities and were not used.

**Noted, not used yet:** HDX "Nepal Flood 2026 Flood Affected Area, Bhote Koshi and Trishuli" (HOT, published 2026-10-14; observed flood extent of 27 August 2026 and a bridge damage assessment). Candidate for `04_actual_event.py`; deliberately left out of week 3 (decision of 2026-10-15) and not yet read.

## Cutting the network: how does access fall? (week 4, 2026-10-17)

Script `analysis/03_simulation.py` (local notebook `notebooks/week4_simulation_local.ipynb`). Tables `data/processed/week4_tables/`, figures `docs/week4/`. Runs in about one minute.

**Method.** Segments (edges of the simplified network: 7,480 in A, 7,482 in D, 7,573 in Dj) are removed in steps of 2.5% (0 to 100%); after every step the week-3 access is recomputed (share of people within 30/60/120 min of the nearest hospital/clinic and school, share reaching one at all, median time; all people and the four municipalities). The cut fraction counts segments, not km. Four ways of choosing what is cut: `random` (100 orders), `bridges_first` (all bridges, then the rest at random; 100 orders), `cluster` (a disc around a random centre grows and removes the nearest segments, like a flood or landslide; 100 centres) and `important_first` (segments ranked by the number of people whose fastest route to the nearest health facility uses them; one order). The uncut result is checked against the week-3 table for A, D and Dj. Seed 20261017.

**Headline curve: share of people within 60 min (network D).**

| Cut by | Health: uncut | cut at which 90% / 75% / 50% of the uncut value is left | Largest loss within 10 points of cutting | School: 90% / 75% / 50% |
|---|---|---|---|---|
| random | 84.6% | 4.4% / 8.6% / 14.5% | 41.7% of the uncut value (at 7.5–17.5% cut; an even decline would lose 10%) | 9.3% / 18.1% / 28.8% |
| bridges first | 84.6% | 3.7% / 8.1% / 14.4% | 38.4% (5–15%) | 8.7% / 18.1% / 29.0% |
| cluster (flood-like) | 84.6% | 6.0% / 14.7% / 32.1% | 17.5% (5–15%) | 8.8% / 22.1% / 42.6% |
| most-used first | 84.6% | 0.9% / 2.2% / 5.0% | 85.0% (0–10%) | 3.6% / 7.3% / 15.1% |

Random cuts, D, health, share of people within 60 min: 84.6% uncut, 74.6% at 5% cut, 58.4% at 10%, 40.4% at 15%, 25.3% at 20%, 8.6% at 30%, 2.1% at 50% (10–90% range of the 100 draws: 69–79%, 50–66%, 31–50%, 18–33%, 4–13%, 0.5–4%).

**What the curves show (descriptive; no formal threshold test was run).**
* The decline is **neither slow and even nor a late cliff**: with random cuts it is S-shaped, fastest between about 7.5% and 17.5% of segments cut, followed by a long tail. Half of the people lose health access within 60 min when about one segment in seven is cut.
* Access to **schools falls more slowly** than access to health facilities (50% reached at 28.8% instead of 14.5%), probably because there are 129 schools against 10 health facilities (not tested).
* **Concentrated cuts** (cluster) lower access more slowly than random cuts at the same fraction, with a very wide spread between draws (the position of the centre matters). Cutting the **most-used segments first** halves health access after only 5% of the segments.
* Municipalities (random, D, health): half of the uncut access is lost at 10.3% cut in Uttargaya, 14.2% in Bidur, 14.3% in Gosaikunda, 19.9% in Kalika.
* The three network variants give almost the same cut fractions (health 50% point: A 14.2%, D 14.5%, Dj 14.0%).
* **Bridges are not more important than an average segment**: cutting all 98 bridges of D (1.3% of segments) lowers the health 60-min share from 84.6% to 81.8%; cutting 98 random segments gives 82.9% on average (10–90%: 81.2–84.1%). For Dj the bridge value (84.9%) lies just below the random band (85.1–88.0%). (`bridge_test.csv`)

**Limits.** Travel times use assumed speeds and a straight walking leg; people are a WorldPop estimate; health facilities are the 10 hospitals/clinics of week 3 (no health posts); random cuts remove every segment type with the same probability although a real flood does not; a segment is a stretch between two junctions, so one cut can remove a long stretch of road; the 100 draws per method are a sample (the bands show their spread). The four short gaps of week 2 that were not checked in imagery were not checked; variants D and Dj bracket them (their curves are almost the same).

## The actual event: the flood of 27 August 2026 (week 5, 2026-10-22)

Script `analysis/04_actual_event.py` (local notebook `notebooks/week5_event_local.ipynb`). Tables `data/processed/week5_tables/`, figures `docs/week5/`. About 20 seconds.

**Data (HDX dataset `hot_flood_npl`, HOT, ODbL; downloaded 2026-10-22; HOT rebuilds the layers from OpenStreetMap and field reports through the day, so the files change; sha256 prefixes are printed by the script).** Observed flood extent of 27 August 2026 (31.7 km², 15.1 km² inside the study polygon; an interpretation of imagery for a single date, not a surveyed boundary); bridge damage assessment (58 road bridges reported from the ground by volunteers: 39 washed out, 4 damaged, 15 intact; 36 inside the study polygon: 28 washed out, 8 intact); every OpenStreetMap feature recorded as destroyed or damaged (3,831; 3,414 destroyed; 331 roads and bridges near the study area, 294 of them tagged `2026NepalFlood`).

**Finding 1: the two bridges added in week 2 coincide with features that are recorded as destroyed.** At Betrawati two destroyed OSM bridges (67 m and 50 m, `bridge=yes`) lie on the bridge line, a destroyed primary road of 194 m touches its end, and the field assessment lists "Betrawati Old Bridge" and "Betrawati New Bridge" (70 m) as washed out 4 m from the bridge line (73 m from its midpoint); 10 destroyed roads/bridges are within 300 m. At Syafru a destroyed OSM bridge (`bridge=yes`, path) of **141 m — the length of the gap we bridged — touches both ends of our footbridge** (bearing 78° like ours); a destroyed primary road of 3.2 km runs along the river there. The assessment is a list of road bridges and has no entry for the footbridge (nearest entry 2 km away). So the week-2 reading "the bridges exist but are missing from OSM" is probably incomplete: they probably stood in the satellite tile we looked at (acquisition date unknown) and were destroyed on 27 August; OSM of 2026-10-07 (six weeks after the flood) no longer shows them. This is an inference from the layers, not a field observation.

**Finding 2: the OSM snapshot of weeks 2-4 is not a pre-event network.** It was taken after the flood. Destroyed ways that were re-tagged are absent from it (about 75 km of roads and bridges near the study area, roughly 4% of the length of the saved network; among them 14 primary and 14 trunk pieces); others that the assessment reports as washed out are still in it. The "intact baseline" of weeks 3-4 (A, D) is therefore a mixture, closer to the post-event state: A and Q give the same shares.

**Network states** (segments, shares of people within 60 min of the nearest hospital/clinic and school; people-weighted, assumed speeds):

| State | Definition | Segments | Main piece (nodes) | Health 60 min | School 60 min | Health: no path |
|---|---|---|---|---|---|---|
| A | OSM 2026-10-07 as downloaded | 7,480 | 3,939 | 84.6% | 91.9% | 9.4% |
| D | A + the two bridges of week 2 | 7,482 | 5,689 | 84.6% | 91.9% | 8.7% |
| P | pre-event: A + 233 destroyed OSM road/bridge chains (49.8 km) restored where they can be tied to the network (326 destroyed features, 74.8 km, merged into 371 chains; spurs that connect nothing removed; 30 chains tied at both ends; 22 network segments split) | 7,769 | 6,049 | 90.6% | 93.8% | 6.0% |
| Q | post-event: A minus the 8 segments matched (≤ 100 m to a bridge segment, else ≤ 30 m to a road segment) to the 10 washed-out assessed bridges that are still in OSM | 7,472 | 3,938 | 84.6% | 91.9% | 10.1% |

* **The restoration re-creates both hand-added links**: the ends of the Betrawati and Syafru bridges are connected in P and not in A or Q (`bridge_restoration_check.csv`). Two independent kinds of evidence (imagery and the flood layers) point to the same links.
* **Modelled loss P → Q, by municipality (health, 60 min):** Uttargaya 86.1% → 59.2%, Gosaikunda 64.2% → 44.9%, Bidur 95.2% → 93.3%, Kalika 88.7% → 87.5%. The loss is concentrated in the two upper (Rasuwa) municipalities along the river.
* **Event against random cuts.** The event removes 241 segments from P (3.1%: 233 restored chains + 8 washed-out segments). 200 random draws of 241 segments from P give 85.5% (10-90%: 82.4-88.1%) for health within 60 min; the event gives 84.6%, inside the band. Schools: 91.9% against 91.7% (90.2-92.8%). In this model the flood did not hit segments that matter more than an average segment (note that both the segment choice and the matching are uncertain).
* **Sensitivity:** SNAP_M 15/30/60 m and bridge matching 50/100/200 m: P health 60 min 89.6-90.6%, Q 84.6%, P main piece 6,037-6,052 nodes, Q 3,938.

**Limits.** No observed travel times or counts of people who lost access exist here: this is the model fed with real damage records, not a validation. Matching is geometric (18 of the 28 washed-out bridges in the polygon have no network segment near them: Bailey or hydropower bridges OSM never had, or already removed). Restored ways are tied to network nodes or edges within 30 m; 233 of 362 candidate chains are kept, only 30 are tied at both ends, so the restoration is partial. "Damaged" bridges and flood-extent intersections (551 segments touch the flood extent) were not cut. The flood extent is a single-date interpretation; the layers are volunteer work in progress. Population is WorldPop 2025 (pre-event), facilities the 10 hospitals/clinics and 129 schools of week 3 (6 of the 60 education features of the whole flood layer are recorded as destroyed; not handled). Travel times use the assumed speeds of week 3.

**What this changes in weeks 1-4.** The reference network D (week 2, decision D1) is better described as "OSM post-event plus two bridges that were probably destroyed in the event", and the "baseline" of weeks 3-4 is a post-event state. The week-4 curves remain valid as properties of the network as mapped, but they are not curves of an intact network. A pre-event baseline is P (or A plus a better restoration).

## Week 5b: the week-4 cuts on the pre-event network (2026-10-30)

Script `analysis/06_simulation_pre_event.py` (needs `04_actual_event.py`, which now also saves `data/processed/week5_tables/network_states_arrays.npz`; the week-5 tables are byte-identical after that change). Tables `data/processed/week5_tables/pre_event_curves_long.csv` and `pre_event_collapse_summary.csv`, figure `docs/week5/fig4_pre_event_curves.png`. About 45 seconds.

**Why.** Week 5 showed that the "uncut" network of weeks 3-4 (A, D) is closer to the post-event state. The week-4 cuts are therefore repeated on **P** (pre-event: A + the restored destroyed roads and bridges) and **Q** (post-event) with exactly the settings of week 4 (41 steps, 100 replicates, seed 20261017, assumed speeds). As a check, network D is run again with the same seed and reproduces the week-4 random curve (largest difference 0.0005 percentage points); the uncut P, Q and D reproduce the week-5 table.

**Result (people within 60 min of the nearest hospital/clinic, all people).**

| Cut by | P: uncut | P: cut at which 90% / 75% / 50% is left | P: largest loss within 10 points (cut %) | Q: 50% point | D (week 4): 50% point |
|---|---|---|---|---|---|
| random | 90.6% | 4.8% / 9.7% / 15.3% | 43.4% of the uncut value (10-20%) | 14.0% | 14.5% |
| bridges first | 90.6% | 3.3% / 8.4% / 14.4% | 40.1% (7.5-17.5%) | 13.8% | 14.4% |
| cluster (flood-like) | 90.6% | 7.0% / 17.1% / 35.1% | 15.2% (12.5-22.5%) | 30.5% | 32.1% |
| most-used first | 90.6% | 1.3% / 3.0% / 4.9% | 84.8% (0-10%) | 4.4% | 5.0% |

Random cuts on P, health: 81.1% at 5% cut (10-90% range 77.7-84.6%), 67.1% at 10% (61.9-72.2%), 46.5% at 15% (36.0-56.4%), 27.8% at 20% (19.1-36.7%), 8.8% at 30%, 1.9% at 50%. Schools (random): 50% point at 29.1% (P), 29.0% (Q), 28.8% (D). Half of the uncut access is lost at 8.4% cut in Uttargaya, 12.6% in Gosaikunda, 15.9% in Bidur and 19.4% in Kalika (random, health, P).

**What it shows.** The shape of the week-4 curves does not depend on whether the starting point is the post-event-like network (A, D, Q) or the pre-event network (P): the decline is S-shaped, fastest at about 10-20% cut (P) instead of 7.5-17.5% (D), cluster cuts fall more slowly, cutting the most-used segments first halves access after about 5% of the segments, and the order of the municipalities is almost the same (Uttargaya first). The cut fractions at which access is halved are 0.3-3 percentage points higher on P than on D (random 15.3 vs 14.5, cluster 35.1 vs 32.1, schools 29.1 vs 28.8), probably because P starts from a higher level and has more alternative routes (not tested). The differences between P and Q are the effect of the event itself (6 percentage points at 0% cut) and shrink as more segments are cut, because both networks end in the same fragmented state.

**Limits.** P is a partial restoration (233 of 362 candidate chains kept, 30 tied at both ends; week 5), so it is not a full reconstruction of the pre-event network; all assumptions of weeks 3-5 apply (speeds, walking leg, WorldPop, no health posts).

## Week 6: the web page (2026-11-05)

Script `analysis/07_make_web_data.py` (needs `04_actual_event.py` and `06_simulation_pre_event.py`) writes the data files that the static page `web/index.html` reads (`web/data/*.json`, about 2.4 MB in total). The page itself is three hand-written files, `web/index.html`, `web/style.css` and `web/app.js`; it uses Leaflet (map) and Chart.js (charts) from a CDN and needs no server-side code. The notebook `notebooks/week6_web_colab_drive.ipynb` (built by `docs/report/make_web_notebook.py`) rebuilds the data files, writes the three page files, shows the page inside Colab and zips it.

**What the page shows.** For the pre-flood (P) and post-flood (Q) network, four cutting methods (random, bridges first, clustered, most-used first) and hospitals/clinics or schools, a slider cuts 0-100% of the segments (41 steps of 2.5%). The map colors every 1 km people cell by its travel time to the nearest facility and draws the cut segments in red; a side panel gives the share of people within 60 minutes (and per municipality, before and after the cut); two charts show the mean and 10-90% curves of the 100 draws of week 5b and the four methods side by side. Korean and English text are switched in the page (`?lang=en` selects English).

**Design.** The browser does no network calculation. For every state and method `07_make_web_data.py` stores one example draw (the first draw of the random stream of `06_simulation_pre_event.py`): the order in which segments are cut and, for each of the 41 steps, the travel time of every cell (minutes rounded up, one byte; 255 = no path). The map and the side panel show this single draw; the curves are the 100-draw means and 10-90% bands of `pre_event_curves_long.csv`, so the page says explicitly which is which. The text numbers (half-points, municipality values, flood against random cuts, bridge share, people without a path) are written to `web/data/meta.json` from the week-5/5b tables, not typed into the page.

**Checks.** Driven in headless Chromium: the uncut values equal the week-5 tables (hospital within 60 min 90.60% P / 84.59% Q; school 93.83% / 91.86%); the number of segments cut equals Python's `int(round(f / 100 * E))` at all 41 steps for P and Q (JavaScript's `Math.round` would differ at 50% for P, where the product is 3884.5, so the page rounds halves to even); the percentages at four mid-range steps equal an independent recomputation (Dijkstra from the saved arrays, no byte packing) to 0.0001 percentage points; no console errors; one slider position redraws in about 8 ms; the layout has no horizontal scroll at 390 px width.

**Limits.** The map shows one of 100 draws, so it can sit at the edge of the band drawn in the chart. The page loads its data with `fetch`, so it must be served over HTTP (`python -m http.server`) and does not open from a double click. Map tiles (OpenStreetMap, Esri) and the two libraries come from the internet; the basemap can be switched off. The page is not deployed anywhere. All assumptions of weeks 3-5b apply (speeds, walking leg, WorldPop, no health posts, partial pre-flood restoration).

## Week 7: sanity checks, sensitivity and the isolated villages (2026-11-08)

Scripts `analysis/08_sensitivity.py` (about 4 minutes with 4 processes) and `analysis/09_sanity_checks.py` (about 30 seconds); both need `04_actual_event.py` and `06_simulation_pre_event.py`. Tables `data/processed/week7_tables/`, figures `docs/week7/` (fig1-3 sensitivity, fig4-5 isolated villages). This is step 7 of the design document (sanity check, sensitivity, look at the isolated places). Nothing new was downloaded.

**Checks (`09`).** (1) The population adds up to the 87,346 of week 3; 42 of the 567 cells lie more than 1 km from the nearest mapped node (largest 2.48 km, a walking leg of 37 min), so their time is mostly the walk. (2) Every saved curve (week 5b and week 7) is non-increasing, as it must be when the cutting order is fixed (largest increase 0.0000). (3) All 567 travel times in P and Q, hospitals and schools, were recomputed with networkx from the segment lengths and the speed class instead of the saved times: the largest difference is 3.4e-13 min once parallel segments are reduced to the fastest (next paragraph). (4) With every segment cut, exactly 3 cells (401 people, 0.46%, at most 15.3 min) still reach a hospital/clinic and 27 cells (3,946.6 people, 4.52%, at most 31.1 min) still reach a school, in P and Q alike; the test confirms that all of them are attached to a node that carries a facility, so they walk and do not travel. The remainder is expected, not an error; the page and the report should say that a 100% cut leaves 0.46% and 4.52%.

**Finding: parallel segments were summed (weeks 3-6).** In P, 16 pairs of nodes are joined by two segments (a restored way that runs parallel to an existing one). `scipy.sparse.csr_matrix` adds duplicate entries, so for those pairs the model used the sum of the two times instead of the smaller one. A, D and Q have no such pairs. Effect, from re-running week 5b with the minimum (`sensitivity_dedup_effect*.csv`): 87 cell-times in P change, by at most 0.32 min; the 60-minute and "reached at all" shares, the cut at which access halves and the flood-against-random table are unchanged to the printed precision; the largest change of any curve is 0.49 points (P, hospital, 30 minutes: 75.03% to 75.52%). The scripts 04, 06 and 07 still sum; the fix (keep the fastest segment per node pair) is in 08 and 09 and will be put into 04, 06 and 07 when weeks 3-5b are re-run (week 9), so that all numbers change together. `08` first reproduces the week-5b curves and the week-5 flood table with the old summing rule (largest difference 0.0005 points) and only then switches to the corrected rule.

**Sensitivity design (`08`).** Each speed is changed alone, then in a pessimistic and an optimistic combination, and the cells' attachment rule is varied (below); for each of the 14 scenarios the week-5b cuts (100 draws, same seed, 41 steps) are repeated on P and Q and the week-5 flood comparison (241 segments, 200 random draws from P) is repeated. Changing all speeds by the same factor is the same as changing the time limit, so the limits of 30, 60 and 120 minutes already cover it. The order of the random, bridges-first and clustered cuts does not depend on speeds and is drawn once; the most-used-first order is recomputed for every scenario. Five conclusions were written down with their criteria before the results were looked at: **C1** the steepest 10-point loss under random cuts starts at 5% cut or later (an S shape); **C2** most-used-first halves access with less than half of the cut that random needs, clustered needs more than random; **C3** bridges first is within 20% of random; **C4** the flood value lies inside the 10-90% range of the same number of random cuts; **C5** the two upper municipalities (Uttargaya, Gosaikunda) lose most between P and Q. The criteria were applied unchanged to hospitals and schools at 30, 60 and 120 minutes.

**Result (people within 60 min of the nearest hospital/clinic, all people).**

| Scenario | What changes (km/h) | P: 60 min | Q: 60 min | Loss P to Q | Random: 50% point P / Q | Most-used first P / Q | Clustered P / Q | Flood: share of random draws below it |
|---|---|---|---|---|---|---|---|---|
| `base` | weeks 3-5b (road 25, track 12, trail 4, walk 4 km/h) | 90.6% | 84.6% | 6.0 | 15.3% / 14.0% | 4.9% / 4.4% | 35.1% / 30.5% | 28% |
| `road_15` | road 15 | 86.9% | 81.1% | 5.8 | 14.4% / 13.3% | 3.4% / 2.7% | 33.8% / 29.9% | 56% |
| `road_40` | road 40 | 92.5% | 86.9% | 5.6 | 15.6% / 14.2% | 5.9% / 4.7% | 36.4% / 30.8% | 30% |
| `track_6` | track 6 | 89.6% | 83.8% | 5.8 | 15.0% / 13.7% | 4.9% / 4.3% | 34.9% / 30.4% | 40% |
| `track_20` | track 20 | 90.8% | 84.9% | 5.9 | 15.5% / 14.2% | 4.2% / 3.6% | 35.3% / 30.5% | 25% |
| `trail_2.5` | trail 2.5 | 89.6% | 82.5% | 7.1 | 14.7% / 13.7% | 4.9% / 4.3% | 34.4% / 30.1% | 28% |
| `trail_6` | trail 6 | 91.7% | 86.5% | 5.1 | 15.6% / 14.1% | 5.2% / 4.5% | 35.6% / 30.7% | 40% |
| `walk_3` | walking leg 3 | 90.3% | 84.5% | 5.8 | 15.2% / 14.0% | 4.9% / 4.3% | 34.9% / 30.4% | 32% |
| `walk_5` | walking leg 5 | 90.6% | 84.6% | 6.0 | 15.3% / 14.1% | 4.9% / 4.4% | 35.1% / 30.5% | 27% |
| `uniform_10` | all network speeds 10 | 81.5% | 75.9% | 5.6 | 14.4% / 13.4% | 2.2% / 2.5% | 32.8% / 29.8% | 60% |
| `pessimistic` | road 15, track 8, trail 2.5, walk 3 | 82.8% | 77.4% | 5.4 | 14.0% / 12.7% | 3.3% / 2.9% | 33.2% / 29.8% | 64% |
| `optimistic` | road 40, track 20, trail 5.5, walk 5 | 93.2% | 88.0% | 5.3 | 15.9% / 14.6% | 5.8% / 4.9% | 37.3% / 31.1% | 22% |
| `attach_500` | base speeds; cells may walk to any node within 500 m | 94.9% | 89.9% | 5.0 | 19.2% / 18.6% | 6.4% / 6.2% | 40.7% / 36.4% | 12% |
| `attach_1000` | base speeds; cells may walk to any node within 1 km | 96.0% | 92.0% | 3.9 | 23.7% / 23.7% | 8.5% / 8.5% | 50.1% / 49.2% | 15% |

**What stays, what moves.**

* **C2 and C3 hold for hospitals in all 28 cases (14 scenarios x P, Q).** The order most-used first < random < clustered and "bridges are not special" do not depend on the assumed speeds, the time limit or the attachment rule. The cut that halves access under random cuts is 14.0-15.9% (P) and 12.7-14.6% (Q) over the twelve speed scenarios, most-used first 2.2-5.9% and 2.5-4.9%, clustered 32.8-37.3% and 29.8-31.2%.
* **The level moves much more than the pattern.** Hospital access within 60 minutes is 81.5-93.2% (P) and 75.9-88.0% (Q) over the speeds; the loss from P to Q is 5.1-7.1 points (6.0 in the main run).
* **C1 (S shape) depends on the time limit and on the state.** For hospitals it holds in all 28 cases at 120 minutes, in 25 of 28 at 60 minutes (P always, Q in 11 of 14; it fails for Q when roads are slower: `road_15`, `uniform_10`, `pessimistic`, where the loss starts at 0-2.5% cut) and in 14 of 28 at 30 minutes (P always, Q never: access starts falling at once). For schools it holds in all cases (the steepest stretch starts at 17.5-40% cut, because there are 129 schools). So "falls slowly at first, then steeply" is a statement about the 60-minute and 120-minute limits; the robust part is that access has halved after 13-16% of the segments are cut at random (19-24% with the attachment rule below).
* **C4 (the flood is within the range of random cuts) holds for the four week-5 measures in all twelve speed scenarios; it weakens with the attachment rule.** In the main run the flood is at the 28th percentile of the random draws for hospitals within 60 minutes (22-64% over the speed scenarios). With cells allowed to walk to a connected node within 500 m or 1 km the flood is at the 11.5th and 15th percentile, and in each of the two scenarios two of the four week-5 measures lie just outside the random range: below it by 0.2-0.8 points (school within 60 minutes in both, hospital reached at all in `attach_500`) and above it by 0.01 points (school reached at all in `attach_1000`). For hospitals within 60 minutes the flood stays inside the range but on its lower side, so the destroyed segments are then slightly more damaging than random segments. For the other thresholds, 8 of 14 scenarios have all eight measures inside the range; the exceptions are marginal (flood milder than random by 0.4-0.6 points at 30 minutes under `road_15` and `trail_2.5`; below the range by 0.1 point at 120 minutes under `road_40` and `optimistic`).
* **C5 holds for hospitals in all 14 scenarios, but not the order and not for schools.** Uttargaya loses most in 10 scenarios and Gosaikunda in 4 (Uttargaya 5.6-36.4 points, Gosaikunda 8.1-37.4); the municipality values on the page are values of the main run. For schools the loss is in Gosaikunda alone (8.4 points in the main run; Uttargaya 0.0, Bidur 1.7, Kalika 0.4).
* **"Most-used first" is a hospital ranking.** `importance()` (weeks 4, 5b, 6 and here) ranks segments by the people whose route to the nearest hospital runs over them, and the same order is used for the school curves and on the page. For schools C2 fails (2 of 28 at 60 minutes) mainly because the school ratio in the main run is 15.0% / 29.1% = 0.51 (P) and 14.6% / 29.0% = 0.50 (Q), just above the 0.5 criterion; the order is still better than random but is not the most-used order for schools.

**The attachment rule moves the levels as much as the flood does.** Weeks 3-5b attach every cell to its nearest node, even if that node lies on a small piece of network that does not lead to a hospital; the cell then has "no path" although a connected road may be a few hundred metres away. When only the isolated cells are re-attached to the best connected node within R metres (straight walk at 4 km/h, `snap_sensitivity.csv`; shares are 60 minutes / reached at all):

| Re-attach isolated cells within | P hospital: 60 min / reached | Q hospital: 60 min / reached | P school: 60 min / reached | Q school: 60 min / reached |
|---|---|---|---|---|
| 0 (weeks 3-5b) | 90.6% / 94.0% | 84.6% / 89.9% | 93.8% / 94.5% | 91.9% / 93.0% |
| 500 m | 94.4% / 97.7% | 89.4% / 94.9% | 97.7% / 98.4% | 96.8% / 98.2% |
| 1 km | 95.3% / 98.9% | 91.3% / 97.4% | 98.4% / 99.2% | 97.7% / 99.2% |
| 2 km | 95.4% / 99.5% | 91.4% / 98.7% | 98.8% / 99.5% | 97.9% / 99.5% |
| 3 km | 95.4% / 99.9% | 91.5% / 99.8% | 99.1% / 99.9% | 98.1% / 99.9% |

The "no path" shares of the main run (6.0% before, 10.1% after the flood, hospitals) fall to 1.1% and 2.6% at 1 km. In `08` the scenarios `attach_500` and `attach_1000` let every cell use the best node within R, and the cuts and the flood comparison are repeated: hospital access within 60 minutes is then 94.9-96.0% (P) and 89.9-92.0% (Q), the loss from P to Q 5.0 and 3.9 points, the random-cut halving point 19-24%, most-used first 6.2-8.5%, clustered 36-50%. Which rule is right is not known; the straight walk ignores rivers and terrain, so it is an upper bound on what the missing links give. It is a sensitivity, not a correction, and it needs a decision in week 8-9.

**Isolated villages (cells without a path to a hospital, before any cut).** P: 109 cells, 5,278 people (6.0%); Q: 151 cells, 8,852 people (10.1%); for schools 99 cells (4,787 people) and 109 cells (6,073 people). Distance from the cell to the nearest mapped path that leads to a hospital (`isolated_summary.csv`): in Q 13 cells / 3,593 people (4.1% of all) lie within 250 m, 43 / 3,220 (3.7%) between 250 m and 1 km, 62 / 1,851 (2.1%) between 1 and 3 km and 33 / 188 (0.2%) further away; in P 92% of the isolated people are within 1 km of such a path, in Q 77%. Looking at the four largest isolated groups in Q (`fig5_isolated_zoom.png`; 3,199 people, 36% of Q's isolated): two sit on tiny fragments right next to the connected network (one cell of 909 people 17 m from it and beside a hospital; two cells of 601 people 200 m from it), which is an artifact of attaching to the nearest node; the other two are larger network pieces (1,035 and 654 people) that lie 552 m and 579 m from the connected network, which can be a real gap (river, destroyed bridge) or a missing link. The map data cannot tell the two apart; an image check of those two gaps would.

**What this changes.** (1) The report quotes ranges for levels (access within 60 minutes, loss from P to Q, half-points) and states the patterns (order of the methods, bridges not special, flood about as damaging as random cuts for the main measure) as robust; the S shape is stated for 60 and 120 minutes only. (2) For weeks 10-11 (page): the text "S shape" and the "most-used roads first" label for schools need a qualifier or a school-specific ranking; the isolated-people number needs the attachment caveat. (3) For weeks 8-9: decide the attachment rule (and show the other as a sensitivity), apply the node-pair fix in 04/06/07 and re-run.

**Limits.** Speeds are one value per class; the walking speed on the straight leg is the only walking speed; the attachment sensitivity uses original nodes only (the 320 nodes created by the restoration in P have no coordinates in the saved arrays, so P is slightly understated); in the `attach` scenarios the most-used order still uses the nearest-node attachment; the 4 failures of C3 for schools in those scenarios are cases where school access never falls to half (cells walk to a school without a road), so there is no ratio; the isolated-village distances are measured from the 1 km cell centre.

## Week 6b (syllabus week 6): distance to rivers and the slope of the terrain (2026-11-08)

Script `analysis/10_river_slope.py` (about 2 minutes with 4 processes; needs `04_actual_event.py`, `06_simulation_pre_event.py` and `data/raw/osm/rivers.json`). Tables `data/processed/week6b_tables/`, figures `docs/week6b/`. The same cells are section 8 of the week-6 Colab notebook (`notebooks/week6_web_colab_drive.ipynb`, on Drive as `colab/week6_web_colab_drive_v3.ipynb`); the page is not changed. The syllabus asks for two attributes (distance to the river, slope) and for a decision whether to use the slope.

**Distance to the nearest river.** For every segment of P and Q (`segment_attributes_P.csv`, `_Q.csv`, summary `river_distance_summary.csv`): the shortest distance from the segment to the 191 OpenStreetMap river and canal lines saved in week 2 (800 km; streams are not in that file). Of the network length of P, 14.0% lies within 100 m and 21.2% within 200 m of such a river (Q: 12.1% and 19.2%). Roads: median distance 522 m, 15.1% within 100 m; tracks 673 m, 9.9%; trails 922 m, 7.6%. Of the 124 bridge segments of P, 41% touch a river line, 49% lie within 50 m and the median distance is 65 m (the river lines are not digitized exactly under the bridges). 58 segments (23.6 km) of P touch or cross a river line without being a bridge (a ford, a culvert, or a position error in OpenStreetMap; Q: 42 segments, 16.9 km). This attribute is what a "river-proximity-first" way of cutting needs; that way of cutting has not been run.

**The DEM.** AWS Terrain Tiles (Terrarium PNG), zoom 12 (about 34 m per pixel at this latitude), 64 tiles, 3.9 MB, downloaded once into `data/raw/dem/terrarium_z12/` (no account). The tiles are a global composite; the source and the vertical error in this area were not checked. Alignment was tested with the river lines instead of remembered place heights (which turned out to be unreliable): a point on a river is lower than a point 300 m away in 81% of the cases, 66% if the DEM is shifted by 5 pixels (50% is chance), and 93% of the 71 rivers longer than 3 km fall from their first to their last point. The network lies between 440 m and 4,827 m.

**Slope along every segment.** Elevation is sampled every 30 m along the segment, smoothed with a 90 m moving average (segments shorter than 120 m are not smoothed), and the slope of each step is the rise over the run. Walking speed follows Tobler's hiking function, v = 6 exp(-3.5 |s + 0.05|) km/h; because the graph has no direction, the time of a step is the mean of the uphill and the downhill time, and the result is a **time factor** relative to flat ground (1 = flat), capped at 10 (46 of 7,769 segments in P). Mean absolute slope: trails 18.3%, tracks 12.5%, roads 10.3%; median time factor 1.48, 1.25, 1.16; 31% of the segments have a factor above 1.5. Bridges are not corrected (the DEM shows the gorge, not the deck). The straight walking leg from a cell to its node is not corrected.

**The analysis again with slope (hospital within 60 minutes, all people; `slope_effect.csv`).** The weeks 3-5b speeds are multiplied by the time factor in five ways: `slope_trail` (trails only, the realistic case), `slope_all` (roads and tracks too, an upper bound because vehicles slow down less than walkers), and `slope_trail_norm`, `slope_all_norm` (the factor divided by the class average, so every class keeps its average speed and only the choice of slow segments changes; this separates the level effect, which week 7 already tested with speeds, from the effect of the pattern). The cuts (100 draws, same seed) and the flood comparison (241 segments, 200 draws) are repeated. The flat run reproduces the week-5b curves (largest difference 0.054 points).

| Scenario | P: 60 min | Q: 60 min | Loss P to Q | Random: 50% point P / Q | Most-used first P / Q | Clustered P / Q | Uttargaya / Gosaikunda loss |
|---|---|---|---|---|---|---|---|
| flat (weeks 3-5b) | 90.6% | 84.6% | 6.0 | 15.3% / 14.0% | 4.9% / 4.4% | 35.1% / 30.5% | 26.9 / 19.3 |
| `slope_trail` | 88.7% | 81.9% | 6.8 | 14.7% / 13.6% | 5.1% / 4.7% | 34.3% / 30.2% | 34.6 / 18.1 |
| `slope_all` | 84.5% | 80.9% | 3.7 | 14.7% / 13.1% | 4.6% / 4.0% | 33.4% / 29.9% | 22.2 / 0.0 |
| `slope_trail_norm` | 91.0% | 84.9% | 6.2 | 15.4% / 14.1% | 5.2% / 4.6% | 35.0% / 30.5% | 30.1 / 17.5 |
| `slope_all_norm` | 90.8% | 85.4% | 5.5 | 15.5% / 14.1% | 5.4% / 4.8% | 35.0% / 30.5% | 26.9 / 15.0 |

**Decision rule (written down before the numbers were looked at).** The slope becomes part of the main model if, under `slope_trail`, hospital access within 60 minutes moves by more than 2 points before or after the flood, or one of the week-7 conclusions changes (C2 order of the cutting methods, C3 bridges are not special, C4 the flood lies inside the range of random cuts, C5 the two upper municipalities lose most).

**Result by the rule: use the slope, by a narrow margin.** Under `slope_trail` access moves by -1.9 points (P) and -2.7 points (Q); the 2-point limit is exceeded only after the flood. No conclusion changes under `slope_trail`, `slope_trail_norm` or `slope_all_norm`; under the upper bound `slope_all` C5 changes (Gosaikunda's loss falls from 19.3 to 0.0 points and Bidur replaces it among the two largest), and the flood stays inside the random range in all five scenarios for all four week-5 measures.

**Reading.** (1) The effect of the slope is almost only a **level** effect: with the class averages kept (`_norm`) hospital access moves by 0.2-0.8 points and nothing else changes, with the correction it falls by 2-3 points (trails) or 4-6 points (all); the level for `slope_trail` (88.7% and 81.9%) lies inside the range of the twelve speed scenarios of week 7 (81.5-93.2% and 75.9-88.0%). (2) The assumed trail speed (4 km/h) may already be an average over terrain; if it is, `slope_trail` counts the slope twice and the `_norm` rows are the fair comparison. Nothing in the data decides this. (3) The municipal values move with the assumption (Uttargaya 22.2-34.6 points). Whether to use the slope in the main model, and in which form, is a decision of the project; the tables allow either, and the rule's threshold (2 points) is the author's choice.

**Limits.** One DEM of unchecked source and error; slopes at the 30-90 m scale; Tobler's function is for walking and is applied to roads and tracks only in the upper bound; no correction of the walking leg or of bridge approaches; the river lines contain rivers and canals only; the river-proximity cut itself has not been run.

## Week 8 (prototype): a second web design, `web_v2/` (2026-11-14)

**What was built.** A dark "terrain" version of the page with a scroll-driven story (`web_v2/`, see its README); `web/` was not changed. The numbers, the text of the findings and the simulation files are those of week 6; new are the extra data of `analysis/11_web_v2_data.py` (shaded relief from the DEM of week 6b, the OSM river lines, the list of pre-flood segments that are not in the post-flood network) and the front end. No new download.

**Choices that affect what a reader sees.**
* **Breaking-point flag.** It is shown when the mean curve of the 100 draws is at or below half of its uncut value; the same "half" as the half-points of the text (15.3% random, 4.9% most-used first). The number in the panel is the map's single example draw, so the flag and the number can disagree; the panel therefore also prints the 100-draw average. The text of the bridges chapter quotes averages and says so.
* **Chapter ranges.** The random chapter drives the cut share from 0 to 40%, the most-used-first chapter from 0 to 20%, both in the 2.5% steps of the simulation files; the divider of the flood chapter moves from 90% to 10% of the screen width with the scroll position.
* **Flood chapter.** Left = P (pre-flood estimate), right = Q, both uncut, each with its own travel times. Orange lines = P segments whose pair of end nodes is not in Q: 319 rows (303 node pairs plus 16 parallel pieces), which is not the 241 segments of `event_vs_random.csv` (that count follows week 5's construction of Q); no count is printed next to the lines.
* **Bridges chapter.** Cutting every bridge first (1.6% of the segments) leaves 83.3% (100-draw average) at the 2.5% step against 86.4% for random cuts: slightly lower early on, while the half-points are 14.4% and 15.3%. The heading and text say "about the same half-point" rather than "not special" for this reason.
* **Cells as squares.** Size = 0.5 + 0.5 min(1, sqrt(pop)/20) of the 30 arc-second cell (at least 3.4 px); cells with population below 1 are drawn fainter. Cells with no path are hollow rings.

**Limits.** The DEM (about 69 x 69 km) covers little more than the study area; the picture fades at its edges and the eastern outline of the study area lies partly outside it. Tested only in headless Chromium (1440 x 900 and 390 x 844; no console errors; about 3 ms per canvas draw); contrast and screen-reader use were not tested beyond labels on the controls and keyboard use of the slider and the divider. Phones: no map dragging or zooming.

**Route of a clicked village (2026-11-14).** `route_graph.json` holds the network as numbers: the end nodes and minutes (64-bit) of every segment of P and Q, the node positions, the node and walking minutes of every village cell, and for each facility attachment node the walking minutes and the nearest facility at it. The page runs Dijkstra from the cell's node over the segments that are not cut (rank >= number cut) and stops at the first facility reached with its walking leg added; the route is the chain of segments, drawn with the lines of `network_P/Q.json`, plus the dotted legs between the cell, the nodes and the facility. Node positions come from the node layer of week 2; for the 187 nodes that week 5 added they come from the end points of the segment lines (the first point of a line is its node b, the last its node a: true for 14,922 of 14,924 segments, 2 ties).
* **Check.** For every state, method, destination and step (371,952 cell-times) the minutes from one run from all facilities were compared with `sim_P/Q.json`: 438 differ (0.12%, all on P, at most 2 min). The same 371,952 values recomputed in Python with the old rule (the times of parallel segments are added, as in `07_make_web_data.py`) reproduce the files with 0 differences, and with the correct rule (fastest parallel segment) give exactly the 438 differences, so the browser equals the correct rule and the differences are the known parallel-segment bug of weeks 3-6, not an error of the route. They disappear when weeks 3-5b are re-run with the fix. A sample of 3,024 single-cell routes shows 16 differences for the same reason.
* **Display.** Minutes are rounded up (as in the tooltip); "before the cut" is the same state with nothing cut; a village with no path left shows the route it had before, faint. In the flood chapter the route is found on both maps and each is clipped to its side of the divider. Zooming to the route is limited to zoom 14; the previous view is restored when the village is deselected.
* **Limits.** Mouse or touch only; the route is the model's fastest path under the assumed speeds, not an observed path; the walking legs are straight lines.

**Light and dark theme (2026-11-14).** All colors are tokens (`style.css`); the map canvases read them with `getComputedStyle`, so the same code draws both themes. The light theme has its own relief image (`terrain_light.webp`, the same shading with a pale palette). The choice is kept in `localStorage`, an explicit `data-theme` on the page root (for example from the host) is honored, and without either the system setting decides.

**Simulations in the browser (2026-11-14).** The shortest-path engine of the route feature now also runs whole simulations: for a network (P or Q) and a cutting method it draws n random orders (mulberry32, seed given by the reader), evaluates every one of the 41 steps for both destinations (minutes rounded up, people within 60 minutes) and stores the first draw as the example that the map shows and the mean and 10-90% band of all draws (percentiles as numpy's default). Orders: random; bridges first (bridges shuffled, then the rest); cluster (the segments nearest to a randomly chosen segment inside the study area, midpoints measured in km); most-used first (people beyond each segment on the shortest-path tree from the hospitals, ties broken at random, also used for schools as in `06_simulation_pre_event.py`).
* **Check against the stored runs.** (1) Most-used order: along the stored order of 7,769 (P) and 7,472 (Q) segments our loads are non-increasing except at 10 and 7 places (near ties; the page's population has one decimal, the Python one float32). (2) Fresh draws against the stored 100-draw mean of hospital access: P random n=200, mean absolute difference 0.23 percentage points (largest 1.3, at 15% cut where the band is 20 points wide); bridges first n=100 0.28 (2.2); cluster n=150 0.29 (1.3); most-used first n=60 0.16 (1.3, near ties in the top of the order); Q random n=100 0.24 (1.5). Two own samples of 200 draws (seeds 7 and 12345) differ by 0.1 to 0.4 points between 5% and 40% cut, so these differences are sampling noise. (3) Uncut values 90.60% (P) and 84.59% (Q) as stored. (4) The minutes of a given order equal the stored ones except for the known parallel-segment bug (438 of 371,952 cell-times, see the route check above).
* **Flood case: repair.** The union network U = post-flood network Q plus the 319 pre-flood rows that Q does not have (`flood_gone`); the 319 pieces are the ones to restore. Restoring n pieces is the cut limit K - n + 1 on ranks (Q pieces never fail), so the map, routes and charts use the same code as for cuts. Orders: random; most-used (loads on the fully restored U); largest gain (hospital access within 60 minutes gained when the piece alone is put back on Q, ties by load). Example run (seed 3; 20 random draws, 5 draws for the others), hospital access within 60 minutes: start 84.59%; after 10% of the pieces: random 84.68, most-used 87.26, largest gain 87.71; after 25%: 84.74, 90.52, 90.52; after all 319: 90.60 (pre-flood level 90.60%). Putting back 25% of the pieces in the right order recovers about 5.9 of the 6.0 points that the flood cost, in random order it recovers 0.2.
* **Flood case: cut more / by hand.** "If more is cut after the flood" runs the clustered method on Q; the manual tab cuts single pieces (rank -1) and recomputes both destinations at every click. Cutting all 90 bridges of Q takes hospital access from 84.6% to 81.8%; cutting the 319 pieces that Q lacks from P gives 83.7% (Q: 84.6%; 22 pieces exist only in Q).
* **Limits.** Fresh samples, not copies of the stored runs (another random number generator); repair assumes equal cost and independence of the pieces; the largest-gain order ignores pieces that work only together; U is not exactly P (22 Q-only pieces; same access to the first decimal when all pieces are back). Timing: 30 draws take about 1 s, 300 draws about 10 s in headless Chromium on the development server.

**The flood area on the map (2026-11-14).** The flood extent of the HOT data is one polygon of 18.8 km2 (610 vertices, lon 85.03-85.38, lat 27.85-28.28), about 300 m wide on average along about 60 km of valley, so at overview zoom it is a hairline; it is now drawn with a 16 px translucent band, a filled shape with a glow and a switch in the legend. Numbers shown on the card (computed in the browser, equal to an independent Python calculation): 17 cells with 7,671 people (8.8% of 87,346) have their centre inside the extent; 276 of the 319 pieces that Q lacks (86.5%) have their midpoint inside it; hospital access within 60 minutes was lost by 45 cells with 5,256 people (6.0%, as 90.6% -> 84.6%), of which only 4 cells lie inside the extent; for schools 22 cells with 1,721 people, 1 inside. Reading: the flood cut roads in a narrow strip, and most of the people who lost hospital access do not live in the strip. "Inside" means the cell centre or the segment midpoint is inside the simplified polygon; people are WorldPop cells of 1 km, so a cell can straddle the extent.

**The reader's own assumptions (2026-11-15).** A panel in the last chapter changes the speeds (road, track, trail; class of every segment recovered from length and time as in `08_sensitivity.py`), the walking speed (all walking legs scaled by 4/v), the attachment radius (each village uses its own node or any of the 6,615 original nodes within R, whichever reaches the facility first, as `attach` in `08_sensitivity.py`) and the slope correction of `10_river_slope.py` (time factors on trails or on all non-bridge segments). The minutes of every segment are t0 x (v0 / v of its class) x slope factor, at least 1e-9, as in Python. Two worlds are kept: the published one (story chapters) and the reader's (last chapter only), so the numbers quoted in the story never change.
* **Check.** Before any cut, the browser reproduces `sensitivity_uncut.csv` for all 14 scenarios of week 7 (within 30/60/120 min and reachable, P and Q, hospitals and schools: 224 numbers, largest difference 0.005 points, the rounding of the table) and `slope_effect.csv` for flat, slope on trails and slope everywhere (largest difference 0.005). The radius table `snap_sensitivity.csv` of the week-7 sanity checks differs by up to 1.1 points because it re-attaches only villages that have no path at all (at 1 km: 95.3% there, 96.0% with the week-7 rule for every village); the panel follows the week-7 sensitivity rule. Curves under changed assumptions are fresh draws (30 by default), about 5 s for all four methods on both networks.
* **Example.** The "pessimistic" set of week 7 (15/8/2.5 km/h, walking 3 km/h) lowers hospital access within 60 minutes before any cut from 90.6% to 82.8% (P) and from 84.6% to 77.4% (Q); attachment within 1 km with the slope on trails gives 89.4% and 86.8%.

**Tipping window, the actual flood on the curves, three access classes (2026-11-15).**
* **Tipping window (formal definition).** The 10%-wide stretch of the cut (4 steps of 2.5%) over which the mean curve loses the largest share of its uncut value: `j = argmax (y[j] - y[j+4]) / y[0]`, window = `steps[j]` to `steps[j+4]`. This is the C1 test of week 7 unchanged (written down before the week-7 results), so the page and the sensitivity use one definition. A second-difference (curvature) definition was tried and dropped: on 41 noisy steps it jumps between neighbouring steps. The page shades the window on both curves for every cutting method and on the repair tab not at all. Stored curves (hospital / school, within 60 min): random P 10-20% (loses 43.4% of the uncut value) / 20-30% (24.0%), Q 5-15% (40.9%) / 20-30% (23.4%); bridges first P 7.5-17.5% (40.1%), Q 5-15% (39.8%); clustered P 12.5-22.5% (15.2%), Q 0-10% (17.3%); most-used first P and Q 0-10% (85%), that is no slow start at all.
* **Robustness (random cuts, the 14 scenarios of week 7, `sensitivity_curves_long.csv`).** Hospitals within 60 min: the window starts at 7.5-12.5% (P) and 0-12.5% (Q) and loses 30-46% (P) and 26-43% (Q) of the uncut value; in the main run 10% and 5%. It starts earlier when roads are slower (Q: `road_15` and `pessimistic` 2.5%, `uniform_10` 0%) and later with the attachment rule (`attach_500` P 12.5%, Q 7.5%; `attach_1000` 12.5% and 12.5%). Within 30 min: P 5-7.5%, Q 0-2.5%; within 120 min: P 10-12.5%, Q 5-12.5%. Schools: 17.5-40% at every limit, losing only 1-24% (129 schools, so the fall is spread out). Reading: the window is a property of the 60- and 120-minute limits on P; on Q at 30 minutes and on the slow-road scenarios there is no slow start, as C1 already said.
* **The actual flood on the curves.** A blue diamond at (3.1, 84.6): the flood removed 241 segments, 3.1% of P (`meta.event`), and left 84.6% within 60 min of a hospital (the uncut value of Q). It is drawn on the pre-flood curves of the cutting methods (chart, comparison chart and the small curve in the HUD), not on Q or the repair tab. At 3.1% the random-cut mean is about 85.5% (the week-5 table: 85.5%, band 82.4-88.1%), so the diamond sits on the random curve: the picture of finding 4 ("the flood did about as much damage as average random cuts"). The x value uses the 241 of week 5, not the 319 pieces of `flood_gone` (see the flood chapter above).
* **Normal / delayed / isolated.** The HUD shows a stacked bar for the current map: normal = within 60 min, delayed = reached but over 60 min, isolated = no path (shares of all people, adding up to 100%; for hospitals uncut P 90.6 / 3.4 / 6.0, Q 84.6 / 5.3 / 10.1). "Isolated" carries the attachment caveat of week 7 (77-92% of the isolated people live within 1 km of a connected path). Hidden on phones.
* **Data schema frozen.** `docs/web_v2_data_schema.md` describes every file in `web_v2/data/` (schema v1, frozen 2026-11-15); `analysis/12_check_web_v2_data.py` checks it (296 checks on 16 files). Re-running weeks 3-5b may change the numbers but not the structure.

**Update from the user's list (2026-11-20).** Seven requests: check "no name", colors for color-blind readers, Nepali, make cut bridges visible, the September and October floods, mouse zoom, and past events with "where to watch out".
* **Names.** 6 of the 10 hospitals/clinics and 5 of the 129 schools have no OSM name. Each is now called after the nearest named place within 1.5 km (OSM populated places of week 3, 118 named places in the study area + 3 km): all 11 have one. 290 of the 567 cells get a place name too (route panel, tooltip). `names.json`, script 11 section 6.
* **Colors.** Travel time is an ordered scale, so the six-hue scale (teal-green-yellow-orange-red) became one hue (orange) in five lightness steps, darker = nearer on the dark map and lighter = nearer on the light map; no path stays a hollow square. Checked with the palette validator of the dataviz guide (`validate_palette.js --ordinal`: monotone lightness, steps ≥ 0.06, single hue, light end ≥ 2:1 against the page). Cut segments and lost pieces are magenta (not red); the map's line colors (flood blue, cut magenta, restored teal, the orange scale) and the chart's method colors pass the color-blind check for all pairs in both themes (worst ΔE 8.3–10.6). Bridges are no longer violet (too close to the flood blue for color-blind readers) but double lines (a dark casing under a light core).
* **Cut bridges.** A cut bridge, and a bridge the flood took away, gets a crossed circle at its middle. With the flood shown and in the new chapter, the 46 road bridges of the HOT damage assessment in the study area are marked: washed out (crossed circle, 35), damaged ("!", 1), intact (small ring, 10).
* **Nepali.** A third language (all page text, 266 keys, plus the new chapter). Translated by us, not by a native speaker; terms to review: assumptions मान्यता, tipping window टिपिङ अन्तराल, isolated सम्पर्कविहीन, delayed ढिलो, draws पटक, track कच्ची सडक, slope भिरालोपन, flood extent बाढी क्षेत्र, municipality पालिका, debris flood लेदोबाढी, glacial-lake flood हिमताल बाढी. Place names in Devanagari where the OSM data have them; Noto Sans Devanagari from Google Fonts.
* **Mouse zoom.** The wheel scrolls the story, so Ctrl/⌘ + wheel (and a trackpad pinch) zooms the map around the pointer; a magnifier button under the zoom buttons lets the plain wheel zoom as well.
* **September and October floods.** No separate September flood was found in this valley (the September reports are about the response to the August flood). The October flood (11 October 2026, a landslide dam that burst on the Budhi Gandaki in Gorkha) is in the neighboring valley, outside the study area and its road network, so it is listed among the past events but not mapped.
* **Where to watch out (new chapter 7 of 8).** Every segment of P and Q carries six flags (`caution.json`, script 11 section 7): touches the 2026 flood extent; within 20 m of a road or bridge recorded destroyed or damaged in 2026; within 300 m of the main river (the path of the July 2025 glacial-lake flood and the August 2026 debris flood); within 100 m of a river; hillside slope of 30° or more (median along the segment of the steepest DEM slope within about 100 m; landslide-prone, a proxy, not a landslide map); bridge. On the post-flood map with the published assumptions, the share of people whose fastest way to a hospital crosses such a segment: actual 2026 damage 28.3%, main-river path 40.2%, steep slopes 38.3%, within 100 m of a river 36.8%, a bridge 26.8%, any of the first four 61.6% (10.1% have no path at all). Road length flagged (Q, 1,970 km): 138, 258, 609, 240 and 833 km. The chapter lists the past events of the valley (2015 earthquake landslides, July 2025 glacial-lake flood, August 2026 debris flood, October 2026 Budhi Gandaki flood) with their sources.
* **Limits.** The thresholds (300 m, 100 m, 30°) are ours; the slope comes from a ~34 m DEM and underestimates local steepness; the 2015 landslides and the 2025 flood are not mapped (no data downloaded), only described; exposure counts a route that crosses a flagged segment, not the probability that it fails.

**Not done.** Share the setting as a link, save the map as an image, per-chapter zoom, the river-proximity cut, replacing `web/` by `web_v2/`, a repair order that accounts for pieces that work together, and repair costs; a "median" representative draw instead of the first draw; a Method page on the site.

## Week 9: the pre-flood network from the OSM state of 25 August 2026 (2026-12-03)

**Why.** Weeks 2-8 used OpenStreetMap as downloaded on 7 October 2026, six weeks after the flood, and built the pre-flood network P by restoring the roads and bridges that HOT recorded as destroyed (233 of 362 candidate chains, only 30 of them tied to the network at both ends). The syllabus (week 2) asks for the state of 25 August 2026, the day before the flood.

**Data.** OSM state of 2026-08-25T00:00Z from overpass-api.de (an "attic" query; the other public Overpass servers keep no history), the same 11 pieces as in week 2 (4 study municipalities with 2 km margin, 7 neighbors), 30 MB, `data/raw/osm_2026-08-25/` (`analysis/13_pre_flood_snapshot.py`; the server answered "at capacity" several times, the script backs off exponentially). OSM grew after the flood (592,472 raw edges on 25 August against 629,490 on 7 October; in a test box around Betrawati 609 against 676 highway ways): volunteers mapped new paths during the response, so the two dates cannot be compared directly.

**Construction (scripts 01 and 04, now the default).** P = the network of 25 August (01 with `BP_OSM_DATE` = 2026-08-25). On that date Trishuli Bazaar and Rasuwagadhi are connected and the two bridges that week 2 added from satellite imagery (Betrawati, Syafru) are in OSM, which confirms the week-5 inference that the flood destroyed them; no bridge is added (`bridges.json` is empty). Q = P minus every segment of a way that HOT recorded as a destroyed road or bridge of this flood, matched by OSM way id (211 segments) or, for ways split or re-created after the flood, by geometry (at least half of the segment within 10 m of a record: 56 more), minus the segments matched to washed-out assessed bridges (as in week 5). In all 269 segments (4.1% of P), 45 of them bridges. P has no restored ways, so the parallel-segment error of weeks 3-6 does not occur, and the browser routes equal all 371,952 stored travel times. The week-5 construction remains available (`BP_OSM_DATE=2026-10-07`, `BP_PREFLOOD=restore`). Weeks 2-8 were re-run in a separate folder, compared, and the results then replaced those of the repository (the old results are kept in a backup outside the repository and in git).

**Results (hospital/clinic within 60 min, all people; week-8 values in brackets).**

| | Week 9 (25 August) | Weeks 5-8 (7 October + restored) |
|---|---|---|
| P: segments / km / bridges | 6,492 / 1,932 / 112 | 7,769 / 2,066 / 124 |
| Access before -> after the flood | 88.8% -> 81.2% (-7.6) | 90.6% -> 84.6% (-6.0) |
| No path before -> after | 6.1% -> 11.8% | 6.0% -> 10.1% |
| People pushed beyond 60 min | 6,666 in 45 cells (Bidur 2,673, Uttargaya 2,548, Gosaikunda 1,308, Kalika 137) | 5,256 in 45 cells (Bidur 1,134) |
| Bidur / Kalika / Uttargaya / Gosaikunda | 95.3->90.8 / 88.8->87.5 / 72.9->44.5 / 58.8->42.8 | 95.2->93.3 / 88.7->87.5 / 86.1->59.2 / 64.2->44.9 |
| Flood against the same number of random cuts | 81.2% vs 82.3% (79.5-84.9) | 84.6% vs 85.5% (82.4-88.1) |
| Halving cut, random / most-used first (P) | 16.2% / 4.1% | 15.3% / 4.9% |
| Tipping window, random cuts P / Q | 10-20% (43%) / 5-15% (38%) | 10-20% (43%) / 5-15% (41%) |
| Lost pieces inside the flood extent | 246 of 269 (91%) | 276 of 319 (87%) |
| Repair, 25% of the lost pieces back: random / most-used / largest gain (pre-flood level) | 82.0 / 86.3 / 88.0% (88.8%) | 84.7 / 90.5 / 90.5% (90.6%) |
| Where to watch out (post-flood map): any phenomenon / actual 2026 damage / main-river path / steep slopes / river / bridges | 55.0 / 26.4 / 35.0 / 39.3 / 35.7 / 20.7% | 61.6 / 28.3 / 40.2 / 38.3 / 36.8 / 26.8% |

**Robustness (week-7 scenarios).** C2 (method order) and C3 (bridges not special) hold in 28 of 28 cases as before; C1 (S shape) in 24 of 28 at 60 minutes (25 before), 15 at 30 and 28 at 120; C4 (flood inside the 10-90% range of random cuts, four week-5 measures, 12 speed sets) in 46 of 48 (48 before): under `pessimistic` hospital access within 60 min after the flood is 74.9% against 67.5-74.6% (milder than random), under `optimistic` school access within 60 min is 89.0% against 89.1-92.2% (just below); C5 (the two upper municipalities lose most) in 12 of 14 (14 before): under `pessimistic` and `uniform_10` Bidur is among the two largest losses.

**Reading.** The pre-flood level is about 2 points lower (fewer paths were mapped before the flood than after it), the flood costs more (7.6 instead of 6.0 points, 6,666 instead of 5,256 people) and the loss now reaches Bidur (Trishuli), where the reports say every bridge between Trishuli and Betrawati was washed away. The patterns (order of the methods, bridges not special, the flood about as damaging as random cuts, the S shape at 60 and 120 minutes, repairs in the right order) are unchanged.

**Limits.** Q contains recorded damage only: roads blocked by unrecorded landslides or debris count as open, and temporary bridges built after the flood are not included; 56 segments were matched by geometry, not by id; facilities and population are those of week 3.

**Week 9, continued (2026-12-03): the remaining syllabus items that need no download.**
* **River-proximity-first cutting (syllabus week 9).** A fifth cutting order: segments in 50 m bands of distance to the nearest OSM river or canal line (the week-6b distance), nearest band first, at random within a band (100 draws, same seed rule). Hospital access within 60 min on the pre-flood map: 83.5% / 78.5% / 72.6% / 60.5% / 50.2% after 2.5 / 5 / 10 / 20 / 30% cut (random: 85.4 / 80.8 / 68.6 / 30.1 / 9.5%); halving point 31.2% (P) and 29.2% (Q) against 16.2% and 14.3% at random; steepest 10% window 27.5-37.5% (P). Reading: the first river-side pieces hurt more than random pieces (bridges and the valley-floor road), but beyond about 10% the damage stays in the valley floor and the rest of the network keeps working, as with clustered cuts. The real flood (4.1% cut, 81.2%) lies between random and river-first at the same share. The order is also in the browser (`caution.json` carries the distance of every segment, schema v3) and gives the same curve (20 fresh draws: 50.1% at 30% cut against 50.2% stored).
* **Median representative run (syllabus week 8).** The map's example is no longer the first of the 100 draws but the draw whose hospital-access curve is closest to the pointwise median curve (smallest mean absolute difference over the 41 steps; `representative_orders.npz` from `06`, used by `07`); fresh runs in the browser pick their example the same way. The curves themselves are unchanged (largest difference 0.000).
* **Isolated villages against imagery and news (syllabus week 14).** After the flood 10,303 people (152 cells, 88 groups) have no path to a hospital (5,355 before). The six groups with the most people (3,882) were looked at on Esri World Imagery with the pre- and post-flood networks (`analysis/14_isolated_imagery.py`, `docs/week9/isolated/`): two were isolated before the flood and are mapping gaps (Kalika 909 people, 17 m from the connected network beside Kalika Community Hospital; Naubisephat in Uttargaya 465, on a fragment 51 m from it); four are flood effects that match the damage records and the news: the riverside road and bridges lost at Syafrubesi (750; Syafrubesi bridges 481 and 907 m away washed out), Naubisephat in Bidur (611; Betrawati bridges 707 m) and Bhainse (596; Tupche bridge 266 m), and an upland network of 44 km near Dalphedi (559 in 13 cells) cut off by a 251 m gap (Ghatte Khola and Timure bridges washed out; Langtang valley reported cut off). In three of the four, a connected road is 130-680 m away, so walking access may remain; the isolation is real for vehicles. The imagery is Esri's current mosaic and shows paths, not the damage.
* **fAIr (syllabus week 4, decision).** HOT's AI-assisted detections (fAIr) were not used: they are not validated by people, and the destroyed roads come from OSM features tagged by mappers and the field assessment of bridges.
* **Method page (syllabus week 13).** `web_v2/method.html` in Korean, English and Nepali (data, travel time, before/after maps, cutting orders, repair, where to watch out, checks, limits, sources), linked from the top bar of the page.
* **Slope on the pre-flood map of 25 August (week 6b rule re-applied).** The trail slope moves hospital access within 60 min by -1.3 points before and -1.3 after the flood (88.8 -> 87.5%, 81.2 -> 79.9%; slope on all roads -4.1 / -3.0), no conclusion changes; below the rule's 2 points, so the rule now says: keep the main model flat and report the slope as a sensitivity (on the map of weeks 5-8 it was -1.9 / -2.7, a close call). The final choice stays with the user.
* **Checks.** `tests/check_web_v2_page.py`: all pass (routes equal all 464,940 stored travel times; flood card; watch chapter; fresh river-first run; median example; assumptions; no console errors in three languages; method page). `analysis/12_check_web_v2_data.py`: schema v3, 369 checks.

**Week 9, decisions and downloads (2026-12-03; user: "커밋 빼고 다 하자", i.e. everything except the commit).**
* **Slope (week 6b): the main model stays flat.** On the map of 25 August the pre-registered rule says so (-1.3 / -1.3 points, limit 2); the slope stays a sensitivity and an option of the assumption panel.
* **Attachment rule (week 7): villages keep joining their nearest road point.** Two of the six largest isolated groups are mapping gaps (Kalika 909 people, 17 m from the connected network; Naubisephat in Uttargaya 465 people, 51 m), but a walking radius large enough to remove them would also hide real flood isolation (the flood groups at Bhainse and Betrawati are 130 and 200 m from another road). The two gaps are named in the limits (Method page) instead.
* **The page: `web_v2/` replaces `web/`.** The week-6 page is kept in `archive/web_v1/`; `analysis/07_make_web_data.py` writes into `web_v2/data/` directly (regenerated files byte-identical to the copies, schema check passes). The week-6 notebook and deck builders read the archive.
* **Official list of health facilities (syllabus week 3, `analysis/16_official_facilities.py`).** Downloaded with approval: HDX "Nepal health facilities" (OCHA Nepal; Department of Health / WHO, Survey Department positions; files dated 21 September 2010, HDX date 2015; 8,975 points; 0.24 MB). In the study area 27 points: 8 health posts, 8 sub-health posts, 2 hospitals (Bidur N.P., Dhunche), 1 primary health centre (Jibjibe), and offices, stores and ayurvedic centres. The three hospital-level points are the places of OSM's Trishuli Hospital, Rasuwa District Hospital and (probably) Kalika Community Hospital, but 1.6, 4.2 and 2.6 km away from them: the 2010 positions are rough (median 376 m from the nearest mapped path, against 38 m for the OSM facilities; 11 of 27 over 500 m; the Syafru health post 5.2 km). The pre-registered 1 km match rule therefore flags all three, but adding them to the OSM destinations changes hospital access within 60 min by at most 0.2 points (88.8 / 81.2% unchanged; Gosaikunda after the flood 42.8 -> 43.0%). OSM has more hospital-level facilities than the 2010 list (10 against 3: private hospitals and clinics). Decision: the destinations stay the 10 OSM hospitals and clinics. As context, every official facility that treats patients (19, down to sub-health posts) as destinations gives 86.1% before and 81.3% after the flood, a result driven by the rough positions (lower before the flood because the list lacks the private hospitals of Bidur). Tables: `data/processed/week9_tables/official_facilities_*.csv`.
* **Population on the 100 m grid (syllabus week 3, `analysis/15_population_100m.py`).** Downloaded with approval: WorldPop 2025 100 m, constrained, R2025A (32.0 MB; at 100 m there is no UN-adjusted version). In the study area 22,126 cells with 86,055 people (1 km UN-adjusted: 87,346; ratio 0.985; shares of the municipalities within 0.3 points). Hospital access within 60 min before -> after the flood: (i) main model, 1 km cells 88.8 -> 81.2% (loss 7.6); (ii) 100 m people summed into the same 1 km cells 88.9 -> 81.7% (7.3); (iii) every 100 m cell walking from its own centre to its own nearest road point 89.7 -> 82.4% (7.3); no path 5.7 -> 10.4% (main 6.1 -> 11.8%); the two largest losses stay Uttargaya (28.6 points) and Gosaikunda (18.3). Schools: 94.1 -> 90.5% (main 93.7 -> 88.9%). The finer cells shorten the walk to the road (people-weighted 122 m against 148 m), and fewer people join an isolated fragment of the map (no path after the flood 10.4% against 11.8%). Pre-registered rule (switch if access moves by more than 2 points, the loss by more than 1 point, or the two largest losses change): +0.9 / +1.2 / -0.3, same two -> **keep the 1 km cells**; the 100 m grid is reported as a check. Table: `data/processed/week9_tables/population_100m_access.csv`.
* **GitHub Pages: prepared, not published.** `docs/report/make_pages_site.py` builds `dist/pages/` (the page plus `.nojekyll`, 23 files, 4.8 MB) and checks it in three languages (no console errors, Method page and back). Publishing needs a repository under the chosen account, a commit and a push, which the user has kept for later.

**Week 9, the 2015 landslides and the July 2025 flood on the map (2026-12-03, evening; user: "1, 2 받아서 진행해").** `analysis/17_past_events.py` (and `17b_landslide_imagery_check.py`). Downloaded with approval: (1) Thapa, Pradhan, Chamlagain, Jiang, Regmi (2025), Zenodo 10.5281/zenodo.17596537, CC BY 4.0: 890 coseismic landslide polygons of the 2015 Gorkha earthquake mapped by hand on high-resolution imagery (14 April and 10 June 2015), Rasuwa district only (`landslides_shapefiles.zip`, 0.94 MB, md5 as published); (2) EOS-RS Damage Proxy Map, Rasuwa District floods, 9 July 2025, v0.9 (HDX, CC BY): Sentinel-1 change before/after the glacial-lake flood, 30 m pixels coloured yellow to red (29.8 MB). Rules were fixed before running (header of 17).
* **Position of the landslides.** The shapefile is in a Nepal transverse Mercator projection on an Everest 1830 datum without a datum shift; the default reading (pyproj, no shift), the ellipsoid-only reading and the Nepal 1981 shift differ by 150-230 m. A grid search (25 m, +-500 m) for the offset that puts the polygons on the steepest terrain (DEM z12) gives 250 m east, 275 m north of the default reading in all six subsets (west/east, south/north, small/large; +-25 m), and raises the mean slope under the polygons from 37.0 to 41.4 degrees; on Esri imagery the shifted outlines lie on the bare scars of four of the six largest landslides (the other two are in shadow), while the standard readings fit at most one of them (`docs/week9/past_events/landslide_alignment_sheet.png`). Adopted: default + (250, 275) m. 766 landslides lie within 2 km of the study area (6.7 km2).
* **The radar map.** Of 6,378 coloured pixels in the study area, 740 lie within 300 m of the main river: 19.3 per km2 against 4.6 elsewhere (ratio 4.2, rule: at least 2) -> used, as a proxy.
* **Sites.** On the pre-flood map 134 road pieces (113 km) lie within 50 m of a 2015 landslide (Uttargaya 64, Gosaikunda 34, Kalika 21; none in Bidur, which the inventory does not cover) and 33 pieces (43 km) are 2025 flood sites (Gosaikunda 13, Uttargaya 9, Bidur 2, Kalika 1); on the post-flood map 116 and 18. 81% of the landslide sites carry the steep-slope proxy of the watch chapter (all pieces: 17%), and 129 of 134 carry the steep or riverside mark: the proxies of week 8 already marked almost all places where the 2015 landslides struck. Only 3 pieces are new to the "all" view (its numbers stay 740 km and 55.0%).
* **Replay on the pre-flood map (hospital within 60 min, uncut 88.8%).** Cutting the 134 landslide sites: 84.1% (-4.7 points; no path 13.8%; 4,116 people pushed beyond 60 min), inside the range of the same number of random cuts (83.5-87.7%). Cutting the 33 flood sites of 2025: 84.2% (-4.6), far below random cuts of the same number (87.5-88.8%); Uttargaya 44.5% and Gosaikunda 42.8%, exactly the values after the 2026 flood. Both together (155): 82.4%. 15 of the 33 sites of 2025 (45%) were lost again in the 2026 flood, against 4.1% of all pieces (landslide sites: 18 of 134, 13%). Reading: the river-side sites of the 2025 flood are the valley's chokepoints, and they broke again a year later.
* **On the page.** `caution.json` bits 6-7 and the landslide outlines (schema v4, 377 checks); two new buttons in the watch chapter, "2015 landslide sites" (outlines drawn) and "2025 flood sites (radar)"; on the post-flood map 6,773 people (7.8%) have a fastest way to a hospital across a 2015 landslide site and 3,805 (4.4%) across a 2025 flood site. Texts, sources and the Method page in three languages.
* **Limits.** The landslide inventory covers Rasuwa only; the position rests on a terrain fit and an imagery check, not on the original projection parameters; the radar map is a preliminary proxy that misses damage under vegetation and marks some false changes; today's network (August 2026) is not the network of 2015 or 2025, so the replays ask "if the same places broke today".
