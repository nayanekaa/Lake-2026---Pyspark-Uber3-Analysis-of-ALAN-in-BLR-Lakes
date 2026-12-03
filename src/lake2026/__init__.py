"""LAKE 2026: IISc-Grade Research Pipeline.

Blinded by the Light: A PySpark & NASA VIIRS (VNP46A2) Analysis of Nocturnal Radiance
and Top-Down Eutrophication in Bengaluru’s Rejuvenated Lakes.

Author: Nayaneka Krishnaa Yalavarthy | School of Engineering, Chanakya University
Symposium: 15th Biennial Lake Conference (LAKE 2026), Chanakya University & IISc EWRG
"""

__version__ = "1.0.0"
__author__ = "Nayaneka Krishnaa Yalavarthy"
__email__ = "research@chanakyauniversity.edu.in"

from lake2026.config import Config
from lake2026.spatial import (
    load_lake_polygons,
    classify_valley,
    generate_concentric_annuli,
    build_spatial_h3_index,
)
from lake2026.etl import (
    benson_krause_do_sat,
    parse_chem_float,
    fetch_kspcb_pdf_reports,
)
from lake2026.lakehouse import (
    generate_benchmark_panel,
    run_pyspark_benchmark,
    run_storage_benchmark,
)
from lake2026.causal import (
    run_valley_blocked_dml,
)
from lake2026.visuals import (
    generate_all_visuals,
)

__all__ = [
    "Config",
    "load_lake_polygons",
    "classify_valley",
    "generate_concentric_annuli",
    "build_spatial_h3_index",
    "benson_krause_do_sat",
    "parse_chem_float",
    "fetch_kspcb_pdf_reports",
    "generate_benchmark_panel",
    "run_pyspark_benchmark",
    "run_storage_benchmark",
    "run_valley_blocked_dml",
    "generate_all_visuals",
]
