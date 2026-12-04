# Breaking Point: when roads and bridges fail, can villages still reach a hospital?

**Live simulator: https://bychoi28.github.io/breakingpoint/** (Korean, English, Nepali)

Breaking Point is a research simulator for the Bhote Koshi–Trishuli valley in Nepal (the municipalities of Bidur, Kalika, Uttargaya and Gosaikunda, Nuwakot and Rasuwa districts). It cuts the road, trail and bridge network piece by piece and recomputes, for about 87,000 people, how many minutes it takes to reach the nearest hospital or clinic and the nearest school. The question is whether access declines gradually or collapses at a tipping point, and how the debris flood of 26 August 2026 compares with that picture.

> The numbers are model estimates for research and teaching. They are not meant for real travel, evacuation or relief decisions.

## What the page does

* **Map of the corridor**: municipality boundaries, shaded relief, rivers, every road, track, trail and bridge piece, and the 567 village cells (WorldPop 2025, 1 km), colored by the travel time to the nearest facility.
* **Cut the network**: with a slider (at random, bridges first, clustered like a flood or landslide, most-used roads first, nearest to a river first), **by hand** (click road pieces to cut or restore them; every click is recalculated in the browser), or **repair** the flood damage in different orders.
* **See what changes**: the share of people within 60 minutes, villages pushed beyond 60 minutes, curves of access against the share cut (with the 10–90% range of 100 random draws), a comparison of the cutting methods, a breakdown by municipality, and the route from any village to its nearest facility.
* **Overlay real disasters**: the network before and after the August 2026 flood (side-by-side swipe), the flood extent and the damage records of the Humanitarian OpenStreetMap Team (HOT), and, as "where to watch out", the 2015 earthquake landslides and the July 2025 glacial-lake flood.
* A **Method** page in three languages explains the data, the model, the checks and the limits.

## Main results (hospital or clinic within 60 minutes)

| | Share of people |
|---|---|
| Before the flood (OpenStreetMap of 25 August 2026) | 88.8% |
| After the flood (roads HOT recorded as destroyed and washed-out bridges removed) | 81.2% |
| The same number of pieces (269, 4.1%) cut at random, 200 draws | 82.3% on average (10–90% range 79.5–84.9%) |

* The loss falls mostly on the two upstream municipalities, Uttargaya and Gosaikunda.
* Under random cuts, access to hospitals halves once 16.2% of the pieces are cut; cutting the most-used pieces first halves it at 4.1%, cutting clustered like a flood or landslide only at 34.7%.
* The 33 riverside pieces that a satellite-radar damage proxy marks for the July 2025 flood are chokepoints. Cutting only them lowers access as much as cutting the 134 pieces at 2015 landslide sites, and 15 of the 33 broke again in 2026 (4.1% of all pieces did).

Details, checks and every number: [`docs/method.md`](docs/method.md).

## Run the page locally

The page is static (HTML, JavaScript, JSON). Browsers block `file://` reads, so serve the folder:

```bash
cd web_v2
python -m http.server 8000
# open http://localhost:8000
```

Leaflet, Chart.js and a Nepali web font are loaded from public CDNs, so an internet connection is needed.

## How the live page is updated

The page data (`web_v2/data/*.json`, `*.webp`) also lives in a shared Google Drive folder. Every six hours the workflow [`.github/workflows/site.yml`](.github/workflows/site.yml) downloads the folder (its id is the repository secret `DRIVE_FOLDER_ID`), runs the schema check `analysis/12_check_web_v2_data.py`, and, if the files changed, commits them to `main` and deploys the page. If any check fails, nothing changes and the page stays as it was. It can also be started by hand: Actions → "Update the page from Drive" → Run workflow. A push that changes `web_v2/` deploys the page as well.

To update the data, replace files in the Drive folder with new versions made by `analysis/07_make_web_data.py` and `analysis/11_web_v2_data.py` (same names). Note that GitHub pauses scheduled workflows after 60 days without activity in the repository; re-enable it on the Actions tab.

## Reproduce the analysis

```bash
conda env create -f environment.yml      # environment "breaking-point" (Python 3.12, conda-forge)
conda activate breaking-point
```

The scripts in `analysis/` run in this order; each one explains itself at the top (some comments are in Korean):

| Step | Script | What it does |
|---|---|---|
| 1 | `00_make_boundary.py` | Study-area boundary from the OCHA administrative boundaries |
| 2 | `01_build_network.py` | Road, trail and bridge network from OpenStreetMap (state of 2026-08-25 by default; set `BP_OSM_DATE` to change) |
| 3 | `02_access_metrics.py` | Facilities and population, baseline access (downloads missing inputs) |
| 4 | `03_simulation.py`, `04_actual_event.py`, `06_simulation_pre_event.py` | Progressive cuts, the August 2026 flood, cuts on the pre-flood network |
| 5 | `07_make_web_data.py` | Data files of the page (`web_v2/data/`) |
| 6 | `08_sensitivity.py`, `09_sanity_checks.py` | Sensitivity to the assumed speeds and attachment rules; independent checks |
| 7 | `10_river_slope.py`, `17_past_events.py` | Distance to rivers, slope; the 2015 landslides and the 2025 flood |
| 8 | `11_web_v2_data.py`, `12_check_web_v2_data.py` | Extra page data (relief, rivers, watch marks) and the schema check |

`13_pre_flood_snapshot.py` documents how the pre-flood OpenStreetMap state was downloaded. `05`, `14`, `15`, `16` and `17b` are side analyses and checks. The browser tests are in `tests/`, and `docs/report/make_pages_site.py` builds the folder published on GitHub Pages.

### Data that is not in this repository

To keep the repository small, these inputs are left out; the scripts say where they come from:

* OpenStreetMap pieces (`data/raw/osm_2026-08-25/`, about 31 MB): downloaded by `01_build_network.py` from the Overpass API.
* OSM place names (`data/raw/week3/populated_places.parquet`, 31 MB): downloaded by `02_access_metrics.py` from HDX (HOT).
* WorldPop 2025, 100 m, constrained (`data/raw/worldpop_100m/`, 32 MB): used only by the check `15_population_100m.py`.
* EOS-RS damage proxy map of the July 2025 flood, Rasuwa (`data/raw/glof_2025_eos_dpm/`, 30 MB zip): used by `17_past_events.py`.
* The Department of Health / WHO facility list on HDX: used only by the check `16_official_facilities.py`.

The processed outputs (`data/processed/`) and the page data (`web_v2/data/`) are included, so the page and most tables are available without downloading anything.

## Data sources and credits

* Roads, trails, bridges and facilities: © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/). Data derived from OpenStreetMap in this repository is available under the ODbL.
* Flood extent, destroyed features and bridge damage of August 2026: Humanitarian OpenStreetMap Team (HOT), HDX `hot_flood_npl` (ODbL).
* Population: WorldPop 2025 (CC BY 4.0).
* Administrative boundaries: OCHA / HDX `cod-ab-npl` (CC BY-IGO).
* Elevation: AWS Terrain Tiles (Mapzen terrarium; sources include SRTM and others).
* 2015 earthquake landslides (Rasuwa): Thapa et al. (2025), Zenodo [10.5281/zenodo.17596537](https://doi.org/10.5281/zenodo.17596537) (CC BY 4.0).
* July 2025 flood damage proxy: Earth Observatory of Singapore – Remote Sensing Lab (EOS-RS), contains modified Copernicus Sentinel-1 data.
* Satellite imagery in the page: Esri, Maxar, Earthstar Geographics and the GIS User Community.

## License

Code: MIT (see [`LICENSE`](LICENSE)). Data keep the licenses of their sources listed above.
