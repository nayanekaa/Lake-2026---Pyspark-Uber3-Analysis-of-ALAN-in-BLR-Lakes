# LAKE 2026 — Verified Test Output, Compute Speeds & Pipeline Results

Running `python main.py --steps all` executes the unit tests, runs the storage/compute speed benchmark, fits the Double Machine Learning models, renders all 5 300-DPI visuals, and writes a live consolidated text report to `outputs/pipeline_report.txt`.

Below is the verified text output captured from a full local run:

```text
====================================================================================
LAKE 2026 RESEARCH PIPELINE - CONSOLIDATED TEST & RESULTS REPORT
====================================================================================
Generated At   : 2026-12-03 09:40:38
Platform       : Windows 10 (AMD64)
Python Version : 3.12.10
CPU Cores      : 4
Total Runtime  : 27.701 seconds

------------------------------------------------------------------------------------
1. UNIT TEST SUITE OUTPUT
------------------------------------------------------------------------------------
Status: PASSED | Tests Run: 4 | Failures: 0 | Errors: 0 | Duration: 0.0065s

test_benson_krause_physics (test_physics.TestPhysicsAndETL.test_benson_krause_physics)
Validates Benson-Krause Dissolved Oxygen saturation physics. ... ok
test_extract_year_month_from_title (test_physics.TestPhysicsAndETL.test_extract_year_month_from_title)
Validates year-month regex extraction from KSPCB PDF report titles. ... ok
test_parse_chem_float (test_physics.TestPhysicsAndETL.test_parse_chem_float)
Validates chemical string parsing with EPA LOD censoring substitution. ... ok
test_classify_valley (test_spatial.TestSpatialTopology.test_classify_valley)
Tests hydrological valley routing rules for Bengaluru's 4 major catchments. ... ok

----------------------------------------------------------------------
Ran 4 tests in 0.001s

OK

------------------------------------------------------------------------------------
2. PIPELINE STAGE EXECUTION & COMPUTING SPEED
------------------------------------------------------------------------------------
  0. Unit Tests              |   0.006s | 4 tests passed
  1. Spatial & H3 Index      |  21.731s | Skipped/Fallback (403 Client Error: Forbidden for url: https://data.opencity.in/dataset/14aaf1e9-d3a9-4d5a-b698-bb93bd064264/resource/e86c4bdc-49cf-4b99-ba80-996e8ef31e4e/download/d936310f-aba1-4b2b-aa34-663977917df7.kml)
  2. Live KSPCB PDF ETL      |   0.406s | No live rows returned (endpoint 403/empty)
  3a. Gold Panel Gen         |   0.100s | 816 lake-month rows (8,154 rows/s)
  3b. Compute Benchmark      |   1.764s | PyArrow + Pandas (Local) | 360,612 rows | H3 1.0x faster than CSV
  4. Causal DML (EconML)     |   0.500s | 2 regimes fitted via LightGBM + GroupKFold
  5. 300-DPI Visuals         |   3.189s | 5 PNG charts + poster ZIP generated
  TOTAL PIPELINE RUNTIME     |  27.701s |

------------------------------------------------------------------------------------
3. STORAGE ARCHITECTURE & H3 JOIN COMPUTING SPEED BENCHMARK
------------------------------------------------------------------------------------
Engine          : PyArrow + Pandas (Local)
Dataset Scale   : 360,612 H3-indexed monthly observations (2016-2026)
Query Workload  : Filter (year >= 2021) + Inner H3 BIGINT Join + Lake Aggregation

  Tier 1 - Unindexed CSV         :  0.128s ( 2,813,516 rows/s | 17.69 MB | 1.0x baseline)
  Tier 2 - Standard Parquet      :  0.078s ( 4,635,515 rows/s | 3.07 MB | 1.65x faster)
  Tier 3 - Year-Part. H3 Parquet :  0.123s ( 2,931,119 rows/s | 3.64 MB | 1.04x faster)

------------------------------------------------------------------------------------
4. GOLD SPATIO-TEMPORAL PANEL SUMMARY (34 LAKES x 24 MONTHS)
------------------------------------------------------------------------------------
Panel Shape: 816 rows x 19 columns

Regime Averages:
                                       BOD_mg_L  DO_mg_L  DO_Sat_Pct    pH  delta_L_bund    PSI
Regime                                                                                         
High-Sewage Anoxic (BOD >= 12 mg/L)       19.62     3.61       49.20  7.48         28.33 -33.43
Rejuvenated Low-Sewage (BOD < 6 mg/L)      4.13     8.75      119.38  8.37         28.77  31.81

Representative Lake Comparison (Means):
                                                                BOD_mg_L  delta_L_bund  DO_Sat_Pct    pH
lake_name                Regime                                                                         
Bellandur Lake           High-Sewage Anoxic (BOD >= 12 mg/L)       28.53         34.75       35.66  7.31
Hesaraghatta Lake        Rejuvenated Low-Sewage (BOD < 6 mg/L)      2.85          5.81       94.77  7.63
Jakkur Lake (IISc Model) Rejuvenated Low-Sewage (BOD < 6 mg/L)      3.42         15.06      100.68  7.89
Sankey Tank              Rejuvenated Low-Sewage (BOD < 6 mg/L)      3.29         43.15      134.41  8.81
Ulsoor Lake              Rejuvenated Low-Sewage (BOD < 6 mg/L)      4.59         47.92      140.23  8.93

------------------------------------------------------------------------------------
5. VALLEY-BLOCKED DOUBLE MACHINE LEARNING (ECONML + LIGHTGBM) RESULTS
------------------------------------------------------------------------------------
                               Regime  N (Lake-Months) DML Orthogonal ATE         95% CI         Pearson r      Spearman rho 1500m Placebo p
  High-Sewage Anoxic (BOD >= 12 mg/L)              288      +0.431 DO%/nW [+0.39, +0.47]  0.68 (p=1.5e-40)  0.63 (p=2.6e-33)   p=0.00 (Null)
Rejuvenated Low-Sewage (BOD < 6 mg/L)              528      +0.878 DO%/nW [+0.81, +0.94] 0.96 (p=3.0e-292) 0.94 (p=1.3e-243)   p=0.00 (Null)

------------------------------------------------------------------------------------
6. GENERATED OUTPUT FILES
------------------------------------------------------------------------------------
  - outputs\causal_audit_results.csv (0.3 KB)
  - outputs\gold_research_panel.parquet (93.5 KB)
  - outputs\LAKE2026_Poster_Package.zip (908.6 KB)
  - outputs\poster_assets\visual1_trophic_mechanism.png (231.6 KB)
  - outputs\poster_assets\visual2_pipeline_architecture.png (138.7 KB)
  - outputs\poster_assets\visual3_radiance_ranking.png (250.5 KB)
  - outputs\poster_assets\visual4_regime_scatter.png (362.5 KB)
  - outputs\poster_assets\visual5_qr_code.png (3.4 KB)
====================================================================================
```
