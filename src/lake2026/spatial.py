"""Spatial topology, metric annuli generation, and Uber H3 indexing."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, List, Optional, Union
import numpy as np
import pandas as pd
try:
    import geopandas as gpd
except ImportError:
    gpd = None

try:
    import requests
except ImportError:
    requests = None

try:
    from shapely.geometry import Polygon, MultiPolygon, Point
except ImportError:
    Polygon = MultiPolygon = Point = None

try:
    import h3
except ImportError:
    h3 = None

from lake2026.config import Config


def classify_valley(lat: float, lon: float) -> str:
    """Classifies lake coordinates into Bengaluru's 4 major hydrological valleys.

    Why this matters for the project:
    Bengaluru's lakes are cascading chains connected along 4 natural drainage valleys.
    Lakes in the same valley share upstream sewage inflows, so we group by valley
    during Double ML cross-validation to prevent watershed data leakage.
    """
    if lat >= 13.01 and lon >= 77.54:
        return "Hebbal_Nagavara_Valley"
    elif lat < 13.01 and lon >= 77.59:
        return "Koramangala_Challaghatta_Valley"
    elif lon < 77.59 and lat >= 12.88:
        return "Vrishabhavathi_Valley"
    return "Arkavathi_Suvarnamukhi_Valley"


def load_lake_polygons(source: Union[str, Path, bytes]) -> gpd.GeoDataFrame:
    """Loads OpenCity / ATREE Lake KMLs from URL, local file path, or raw bytes,
    and projects to metric EPSG:32643 (UTM Zone 43N).
    """
    # Step 1: Fetch raw KML bytes from URL, memory buffer, or local disk
    if isinstance(source, (str, Path)) and str(source).startswith("http"):
        resp = requests.get(str(source), timeout=30)
        resp.raise_for_status()
        kml_data = io.BytesIO(resp.content)
    elif isinstance(source, bytes):
        kml_data = io.BytesIO(source)
    else:
        kml_data = source

    # Step 2: Read KML via pyogrio/GDAL, falling back to Fiona's explicit KML driver if needed
    try:
        raw_gdf = gpd.read_file(kml_data)
    except Exception:
        import fiona
        fiona.drvsupport.supported_drivers["KML"] = "rw"
        if isinstance(kml_data, io.BytesIO):
            kml_data.seek(0)
        raw_gdf = gpd.read_file(kml_data, driver="KML")

    # Step 3: Project to metric UTM Zone 43N (EPSG:32643), repair self-intersections with buffer(0),
    # and discard tiny ponds (< 0.5 hectares / 5,000 m²) below satellite resolution.
    valid_mask = raw_gdf.geometry.notnull() & ~raw_gdf.geometry.is_empty
    lakes_utm = raw_gdf[valid_mask].to_crs(epsg=32643).copy()
    lakes_utm["geometry"] = lakes_utm.geometry.buffer(0)
    lakes_utm = lakes_utm[lakes_utm.geometry.area > 5000].reset_index(drop=True)

    # Step 4: Standardize lake names and compute morphometric confounders:
    # - area_ha: Surface area in hectares
    # - sdi (Shoreline Development Index): Ratio of perimeter to a perfect circle (1.0 = circular);
    #   higher SDI means more convoluted bays/littoral zones susceptible to light spill.
    name_col = next(
        (c for c in ["Name", "NAME", "lake_name", "Lake_Name"] if c in lakes_utm.columns),
        None
    )
    lakes_utm["lake_id"] = [f"BLR_WL_{i:03d}" for i in range(len(lakes_utm))]
    lakes_utm["lake_name"] = (
        lakes_utm[name_col].fillna(lakes_utm["lake_id"]).astype(str).str.strip()
        if name_col else lakes_utm["lake_id"]
    )
    lakes_utm["area_ha"] = lakes_utm.geometry.area / 10000.0
    lakes_utm["perimeter_m"] = lakes_utm.geometry.length
    lakes_utm["sdi"] = lakes_utm["perimeter_m"] / (2.0 * np.sqrt(np.pi * lakes_utm.geometry.area))

    # Step 5: Compute WGS84 centroids to assign each lake to its hydrological valley
    centroids_wgs = gpd.GeoSeries(lakes_utm.geometry.centroid, crs=32643).to_crs(epsg=4326)
    lakes_utm["lat"] = centroids_wgs.y
    lakes_utm["lon"] = centroids_wgs.x
    lakes_utm["hydro_valley"] = [classify_valley(r.lat, r.lon) for _, r in lakes_utm.iterrows()]

    return lakes_utm


def generate_concentric_annuli(
    lakes_utm: gpd.GeoDataFrame,
    cfg: Optional[Config] = None
) -> gpd.GeoDataFrame:
    """Generates concentric buffer annuli in EPSG:32643 metric space:

    - Perimeter Bund (-20 m shoreline inset to +75 m): Direct lakeside walking-path lighting.
    - Urban Baseline (250 m to 500 m): Surrounding neighborhood ambient light control.
    - Far-field Placebo (1000 m to 1500 m): Negative control zone for falsification testing.
    """
    if cfg is None:
        cfg = Config()

    df = lakes_utm.copy()
    # Subtracting the inner buffer from the outer buffer produces a hollow donut (annulus)
    df["ring_bund_75m"] = df.geometry.buffer(cfg.bund_outer_m).difference(
        df.geometry.buffer(cfg.bund_inner_m)
    )
    df["ring_urban_500m"] = df.geometry.buffer(cfg.urban_outer_m).difference(
        df.geometry.buffer(cfg.urban_inner_m)
    )
    df["ring_placebo_1500m"] = df.geometry.buffer(cfg.placebo_outer_m).difference(
        df.geometry.buffer(cfg.placebo_inner_m)
    )
    return df


def ring_to_h3_signed_int64(geom, res: int = 10) -> List[int]:
    """Tessellates a geometry (in EPSG:4326) into signed 64-bit Uber H3 cells.

    Why signed 64-bit integers?
    Converting 15-character hex strings (e.g. '8a61892416fffff') to 64-bit integers
    (BIGINT) enables O(1) hash joins in Apache Spark and Parquet Z-ordering, avoiding
    slow polygon-in-polygon spatial joins across millions of satellite observations.
    """
    if h3 is None:
        raise ImportError("The 'h3' package is required for H3 tessellation.")
    if geom is None or geom.is_empty:
        return []

    polys = (
        [geom] if isinstance(geom, Polygon)
        else list(geom.geoms) if isinstance(geom, MultiPolygon)
        else []
    )
    hex_ids = set()
    for poly in polys:
        # Sample a 7x7 bounding-box grid over the annulus ring to capture intersecting H3 hexes
        minx, miny, maxx, maxy = poly.bounds
        for la in np.linspace(miny, maxy, 7):
            for lo in np.linspace(minx, maxx, 7):
                if poly.contains(Point(lo, la)):
                    # Support both H3 v4 (latlng_to_cell) and v3 (geo_to_h3) APIs
                    h_str = (
                        h3.latlng_to_cell(la, lo, res)
                        if hasattr(h3, "latlng_to_cell")
                        else h3.geo_to_h3(la, lo, res)
                    )
                    # Mask with 0x7FFFFFFFFFFFFFFF so the 64-bit unsigned H3 index fits signed BIGINT
                    hex_ids.add(int(h_str, 16) & 0x7FFFFFFFFFFFFFFF)

    # Fallback for very thin polygons: guarantee at least the centroid hex is indexed
    if not hex_ids:
        c = geom.centroid
        h_str = (
            h3.latlng_to_cell(c.y, c.x, res)
            if hasattr(h3, "latlng_to_cell")
            else h3.geo_to_h3(c.y, c.x, res)
        )
        hex_ids.add(int(h_str, 16) & 0x7FFFFFFFFFFFFFFF)

    return list(hex_ids)


def build_spatial_h3_index(
    lakes_utm: gpd.GeoDataFrame,
    res: int = 10,
    output_path: Optional[Union[str, Path]] = None
) -> pd.DataFrame:
    """Builds the signed 64-bit Uber H3 index table for lake annuli."""
    bund_wgs = gpd.GeoSeries(lakes_utm["ring_bund_75m"], crs=32643).to_crs(epsg=4326)
    urban_wgs = gpd.GeoSeries(lakes_utm["ring_urban_500m"], crs=32643).to_crs(epsg=4326)

    h3_rows = []
    for idx, r in lakes_utm.iterrows():
        for h_val in ring_to_h3_signed_int64(bund_wgs.iloc[idx], res=res):
            h3_rows.append((
                r["lake_id"], r["lake_name"], r["hydro_valley"],
                "BUND_75M", h_val, float(r["area_ha"]), float(r["sdi"])
            ))
        for h_val in ring_to_h3_signed_int64(urban_wgs.iloc[idx], res=res):
            h3_rows.append((
                r["lake_id"], r["lake_name"], r["hydro_valley"],
                "URBAN_500M", h_val, float(r["area_ha"]), float(r["sdi"])
            ))

    h3_df = pd.DataFrame(
        h3_rows,
        columns=["lake_id", "lake_name", "hydro_valley", "ring_zone", "h3_bigint", "area_ha", "sdi"]
    )
    if output_path is not None:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        h3_df.to_parquet(output_path, index=False)

    return h3_df
