# Week 9: visual check of the position of the 2015 landslides (analysis/17_past_events.py, rule 1). The six largest landslides in the study area are drawn on
# Esri World Imagery under four readings of the shapefile's coordinates: default (pyproj, no datum shift; yellow), ellipsoid only (cyan), Nepal 1981 datum shift
# (magenta), and default + the terrain shift adopted in 17 (250 m east, 275 m north; white). Writes docs/week9/past_events/landslide_alignment_sheet.png.
# Usage: python analysis/17b_landslide_imagery_check.py   (needs the internet for the imagery tiles)
import io, math, time
from pathlib import Path
import numpy as np, geopandas as gpd, pyproj, requests, shapely
from pyproj import Transformer
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[1]; OUT = R / "docs/week9/past_events"; OUT.mkdir(parents=True, exist_ok=True)
g = gpd.read_file(R / "data/raw/landslides_2015_zenodo/unz/landslides_shapefiles/Landslides.shp")
poly = gpd.read_file(R / "data/raw/boundary/corridor_boundary.geojson").to_crs(32645).geometry.union_all()
cands = {"default": (g.crs, (0, 0), (255, 220, 0)), "ellipsoid": (pyproj.CRS("+proj=tmerc +lat_0=0 +lon_0=84 +k=0.9999 +x_0=500000 +y_0=0 +a=6377276.345 +rf=300.8017 +towgs84=0,0,0 +units=m +no_defs"), (0, 0), (0, 230, 255)),
         "nepal1981": (pyproj.CRS("+proj=tmerc +lat_0=0 +lon_0=84 +k=0.9999 +x_0=500000 +y_0=0 +a=6377276.345 +rf=300.8017 +towgs84=293.17,726.10,245.36 +units=m +no_defs"), (0, 0), (255, 60, 200)),
         "slopebest": (g.crs, (250, 275), (255, 255, 255))}
u = g.to_crs(32645); u = u[u.within(poly.buffer(2000))]; big = u.assign(a=u.area).sort_values("a", ascending=False).head(6)
Z = 16; n = 2 ** Z
def px(lon, lat): return (lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256
to_ll = Transformer.from_crs(32645, 4326, always_xy=True)
tiles_img = []
S = requests.Session(); S.headers["User-Agent"] = "research-map-check"
for k, (idx, row) in enumerate(big.iterrows()):
    cx, cy = row.geometry.centroid.x, row.geometry.centroid.y; lo, la = to_ll.transform(cx, cy); X, Y = px(lo, la)
    tx, ty = int(X // 256), int(Y // 256); img = Image.new("RGB", (768, 768))
    for i in range(-1, 2):
        for j in range(-1, 2):
            r = S.get(f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{Z}/{ty + j}/{tx + i}", timeout=60); r.raise_for_status()
            img.paste(Image.open(io.BytesIO(r.content)).convert("RGB"), ((i + 1) * 256, (j + 1) * 256)); time.sleep(0.2)
    d = ImageDraw.Draw(img); ox, oy = (tx - 1) * 256, (ty - 1) * 256
    for name, (crs, (dx, dy), col) in cands.items():
        geom = g.loc[idx].geometry
        P = shapely.get_coordinates(geom.exterior); ll = Transformer.from_crs(crs, 4326, always_xy=True).transform(P[:, 0], P[:, 1])
        if dx or dy:
            U = Transformer.from_crs(4326, 32645, always_xy=True).transform(*ll); ll = to_ll.transform(np.asarray(U[0]) + dx, np.asarray(U[1]) + dy)
        pts = [(px(a, b)[0] - ox, px(a, b)[1] - oy) for a, b in zip(*ll)]
        d.line(pts + [pts[0]], fill=col, width=3)
    tiles_img.append(img); print(k, round(row.a), "m2 at", round(lo, 4), round(la, 4))
from PIL import ImageFont
F = ImageFont.truetype("/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc", 22)
sheet = Image.new("RGB", (3 * 768 + 40, 2 * 768 + 150), (255, 255, 255)); d = ImageDraw.Draw(sheet)
for k, im in enumerate(tiles_img):
    sheet.paste(im, (10 + (k % 3) * 778, 10 + (k // 3) * 778))
y = 2 * 778 + 20; x = 10
for name, col in (("default reading", (255, 220, 0)), ("ellipsoid only", (0, 230, 255)), ("Nepal 1981 datum shift", (255, 60, 200)), ("default + terrain shift (adopted)", (120, 120, 120))):
    d.rectangle([x, y + 6, x + 40, y + 16], fill=col); d.text((x + 50, y - 4), name, fill=(30, 30, 30), font=F); x += 560
d.text((10, y + 40), "The six largest 2015 landslides in the study area (Thapa et al. 2025) on Esri World Imagery; the adopted outline is drawn white on the images.", fill=(30, 30, 30), font=F)
d.text((10, y + 75), "Imagery: Esri, Maxar, Earthstar Geographics, and the GIS User Community.", fill=(90, 90, 90), font=F)
sheet.save(OUT / "landslide_alignment_sheet.png"); print("wrote", OUT / "landslide_alignment_sheet.png")
