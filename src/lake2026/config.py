"""Configuration and project paths for LAKE2026 Research Pipeline."""

from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Tuple

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Default data and output paths
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
ASSETS_DIR = OUTPUT_DIR / "poster_assets"


@dataclass
class Config:
    """Pipeline configuration settings and environmental constants."""

    # -------------------------------------------------------------------------
    # 1. Remote OpenCity Data Sources
    # -------------------------------------------------------------------------
    # ATREE/BBMP KML boundary polygons for Bengaluru's lakes
    atree_kml_url: str = (
        "https://data.opencity.in/dataset/14aaf1e9-d3a9-4d5a-b698-bb93bd064264/"
        "resource/e86c4bdc-49cf-4b99-ba80-996e8ef31e4e/download/d936310f-aba1-4b2b-aa34-663977917df7.kml"
    )
    # OpenCity CKAN API endpoint hosting monthly KSPCB water quality PDF reports
    ckan_api_url: str = (
        "https://data.opencity.in/api/3/action/package_show?id=bengaluru-lake-monthly-water-quality-reports"
    )

    # -------------------------------------------------------------------------
    # 2. Spatial Coordinate Reference Systems (CRS) & H3 Indexing
    # -------------------------------------------------------------------------
    # EPSG:32643 (UTM Zone 43N) gives exact metric distances (meters/m²) around Bengaluru,
    # avoiding distortion from lat/lon degree buffers.
    target_crs: str = "EPSG:32643"
    # EPSG:4326 (WGS84) is required by Uber H3 for lat/lon-to-hexagon tessellation.
    geographic_crs: str = "EPSG:4326"
    # H3 Resolution 10 creates ~15,000 m² hexagons (~66 m edge), fine enough to capture 75 m bunds.
    h3_resolution: int = 10

    # -------------------------------------------------------------------------
    # 3. Concentric Radiance Annuli (Buffer Rings in Meters)
    # -------------------------------------------------------------------------
    # Bund Ring (-20m to +75m): captures shoreline floodlights & littoral light spill on water.
    bund_outer_m: float = 75.0
    bund_inner_m: float = -20.0
    # Urban Baseline (250m to 500m): measures surrounding neighborhood ambient skyglow so
    # ΔL_bund = L_75m - L_500m isolates *local bund lighting* from general city brightness.
    urban_outer_m: float = 500.0
    urban_inner_m: float = 250.0
    # Far-Field Placebo (1000m to 1500m): distant light should NOT affect lake Daphnia/DO;
    # used as a negative control (falsification test) in causal inference.
    placebo_outer_m: float = 1500.0
    placebo_inner_m: float = 1000.0

    # -------------------------------------------------------------------------
    # 4. Physical & Chemical Constants
    # -------------------------------------------------------------------------
    # Bengaluru sits on the Deccan Plateau (~920 m ASL), lowering atmospheric pressure (~0.898 atm)
    # and reducing the 100% Dissolved Oxygen saturation threshold compared to sea level.
    bengaluru_elevation_m: float = 920.0
    default_water_temp_c: float = 25.5
    # Standard US EPA substitution rule for censored "Below Detection Limit" (BDL) lab values: LOD / sqrt(2).
    default_chem_lod: float = 0.2

    # Paths
    project_root: Path = PROJECT_ROOT
    data_dir: Path = DATA_DIR
    output_dir: Path = OUTPUT_DIR
    assets_dir: Path = ASSETS_DIR

    # Benchmark Lake Definitions:
    # (lake_name, valley, area_ha, sdi, mean_bod, mean_no3, mean_do, mean_ph, l_bund75, l_urban500, l_placebo1500)
    benchmark_lakes: List[Tuple] = field(
        default_factory=lambda: [
            ("Sankey Tank", "Vrishabhavathi_Valley", 15.2, 1.32, 3.2, 1.4, 9.85, 8.80, 68.4, 26.0, 27.1),
            ("Ulsoor Lake", "Koramangala_Challaghatta_Valley", 42.8, 1.41, 4.5, 1.9, 10.25, 8.92, 74.8, 28.0, 26.8),
            ("Agara Lake", "Koramangala_Challaghatta_Valley", 38.6, 1.28, 3.8, 1.6, 9.35, 8.61, 61.2, 23.0, 24.2),
            ("Kaikondrahalli Lake", "Koramangala_Challaghatta_Valley", 19.4, 1.35, 4.1, 1.7, 9.08, 8.52, 53.5, 22.0, 21.5),
            ("Yediyur Lake", "Vrishabhavathi_Valley", 6.8, 1.18, 3.5, 1.5, 10.04, 8.81, 71.1, 27.0, 28.0),
            ("Madiwala Lake", "Koramangala_Challaghatta_Valley", 114.3, 1.52, 4.8, 2.1, 9.12, 8.58, 57.0, 24.0, 25.1),
            ("Hebbal Lake", "Hebbal_Nagavara_Valley", 62.5, 1.44, 5.1, 2.3, 9.58, 8.70, 64.5, 25.0, 24.0),
            ("Puttenahalli Lake", "Koramangala_Challaghatta_Valley", 5.4, 1.25, 3.9, 1.5, 8.74, 8.42, 49.4, 21.0, 22.1),
            ("Doddabommasandra Lake", "Hebbal_Nagavara_Valley", 50.2, 1.38, 5.4, 2.4, 9.88, 8.72, 60.9, 24.0, 23.5),
            ("Allalasandra Lake", "Hebbal_Nagavara_Valley", 17.8, 1.29, 4.9, 2.0, 9.31, 8.60, 58.2, 23.0, 24.4),
            ("Herohalli Lake", "Vrishabhavathi_Valley", 11.6, 1.22, 4.2, 1.6, 8.89, 8.48, 48.8, 19.0, 19.8),
            ("Devasandra Lake", "Koramangala_Challaghatta_Valley", 8.9, 1.26, 5.2, 2.2, 9.54, 8.68, 57.6, 23.0, 22.4),
            ("Chinnappanahalli Lake", "Koramangala_Challaghatta_Valley", 13.1, 1.31, 4.6, 1.8, 8.96, 8.50, 51.1, 21.0, 21.9),
            ("Kempambudhi Lake", "Vrishabhavathi_Valley", 19.0, 1.24, 5.0, 2.1, 9.65, 8.71, 66.2, 26.0, 25.2),
            ("Halagevaderahalli Lake", "Vrishabhavathi_Valley", 7.5, 1.20, 3.7, 1.4, 8.62, 8.39, 45.5, 19.0, 20.1),
            ("Jakkur Lake (IISc Model)", "Hebbal_Nagavara_Valley", 64.8, 1.88, 3.4, 1.1, 7.35, 7.88, 31.2, 17.0, 18.2),
            ("Rachenahalli Lake", "Hebbal_Nagavara_Valley", 54.0, 1.74, 4.0, 1.3, 7.78, 7.98, 34.8, 18.0, 17.5),
            ("Saul Kere", "Koramangala_Challaghatta_Valley", 32.1, 1.81, 4.3, 1.5, 7.51, 7.82, 29.5, 17.0, 18.1),
            ("Muthanallur Lake", "Arkavathi_Suvarnamukhi_Valley", 240.0, 2.15, 3.1, 0.9, 7.05, 7.70, 18.4, 10.0, 10.5),
            ("Hesaraghatta Lake", "Arkavathi_Suvarnamukhi_Valley", 380.0, 2.32, 2.8, 0.8, 6.93, 7.62, 12.2, 7.0, 7.4),
            ("Thippagondanahalli", "Arkavathi_Suvarnamukhi_Valley", 450.0, 2.45, 2.5, 0.7, 6.82, 7.58, 10.8, 6.0, 6.2),
            ("Gunjur Lake", "Koramangala_Challaghatta_Valley", 24.5, 1.69, 4.7, 1.4, 7.62, 7.96, 29.1, 14.0, 14.8),
            ("Bellandur Lake", "Koramangala_Challaghatta_Valley", 361.0, 1.92, 28.5, 8.4, 2.60, 7.30, 56.0, 22.0, 23.1),
            ("Varthur Lake", "Koramangala_Challaghatta_Valley", 180.4, 1.85, 24.0, 7.6, 2.95, 7.38, 40.5, 18.0, 17.9),
            ("Byramangala Lake", "Vrishabhavathi_Valley", 412.0, 2.10, 32.0, 9.8, 1.92, 7.18, 22.4, 11.0, 11.5),
            ("Kengeri Lake", "Vrishabhavathi_Valley", 13.5, 1.36, 18.5, 5.9, 3.68, 7.48, 52.0, 21.0, 20.4),
            ("Subramanyapura Lake", "Vrishabhavathi_Valley", 8.2, 1.30, 16.2, 5.2, 3.98, 7.56, 46.5, 19.0, 19.9),
            ("Hulimavu Lake", "Koramangala_Challaghatta_Valley", 51.0, 1.42, 14.8, 4.9, 4.52, 7.68, 58.2, 22.0, 21.2),
            ("Singasandra Lake", "Koramangala_Challaghatta_Valley", 14.8, 1.33, 19.4, 6.1, 3.37, 7.42, 49.0, 20.0, 20.8),
            ("Rampura Lake", "Hebbal_Nagavara_Valley", 76.0, 1.62, 21.0, 6.8, 3.14, 7.32, 34.5, 16.0, 16.5),
            ("Begur Lake", "Koramangala_Challaghatta_Valley", 55.4, 1.48, 15.6, 5.1, 4.21, 7.60, 53.4, 20.0, 19.4),
            ("Vibuthipura Lake", "Koramangala_Challaghatta_Valley", 17.2, 1.34, 13.5, 4.5, 4.75, 7.71, 58.8, 23.0, 23.8),
            ("Ambalipura Lake", "Koramangala_Challaghatta_Valley", 6.9, 1.27, 14.2, 4.8, 4.44, 7.62, 51.2, 21.0, 20.5),
            ("Margondanahalli Lake", "Hebbal_Nagavara_Valley", 19.8, 1.45, 17.8, 5.6, 3.56, 7.49, 35.8, 16.0, 16.7),
        ]
    )

    def ensure_directories(self) -> None:
        """Create necessary project directories if they don't exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir.mkdir(parents=True, exist_ok=True)
