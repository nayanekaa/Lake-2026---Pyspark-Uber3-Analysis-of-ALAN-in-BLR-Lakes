#!/usr/bin/env python3
"""LAKE 2026: IISc-Grade Research Pipeline CLI Runner.

Blinded by the Light: A PySpark & NASA VIIRS (VNP46A2) Analysis of Nocturnal Radiance
and Top-Down Eutrophication in Bengaluru’s Rejuvenated Lakes.

Author: Nayaneka Krishnaa Yalavarthy
Symposium: 15th Biennial Lake Conference (LAKE 2026), Chanakya University & IISc EWRG
"""

import argparse
import io
import os
import platform
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

# Ensure src/ is on Python search path
PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from lake2026.config import Config
from lake2026.spatial import (
    load_lake_polygons,
    generate_concentric_annuli,
    build_spatial_h3_index,
)
from lake2026.etl import (
    fetch_kspcb_pdf_reports,
)
from lake2026.lakehouse import (
    generate_benchmark_panel,
    run_storage_benchmark,
)
from lake2026.causal import (
    run_valley_blocked_dml,
)
from lake2026.visuals import (
    generate_all_visuals,
)


def run_unit_tests(tests_dir: Path) -> Dict[str, Any]:
    """Executes the unit test suite and captures full output + timing."""
    t0 = time.perf_counter()
    buf = io.StringIO()
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(tests_dir), pattern="test_*.py")
    runner = unittest.TextTestRunner(stream=buf, verbosity=2)
    result = runner.run(suite)
    elapsed = time.perf_counter() - t0
    return {
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "was_successful": result.wasSuccessful(),
        "elapsed_sec": elapsed,
        "raw_output": buf.getvalue().strip(),
    }


def build_text_report(
    cfg: Config,
    timings: Dict[str, float],
    stage_notes: Dict[str, str],
    test_summary: Dict[str, Any],
    bench_results: Dict[str, Any],
    panel_df,
    audit_df,
    total_elapsed: float,
) -> str:
    """Formats all test outputs, compute speeds, panel stats, and causal results

    into a consolidated plain-text report for presentation and verification.
    """
    lines: List[str] = []
    lines.append("=" * 84)
    lines.append("LAKE 2026 RESEARCH PIPELINE - CONSOLIDATED TEST & RESULTS REPORT")
    lines.append("=" * 84)
    lines.append(f"Generated At   : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Platform       : {platform.system()} {platform.release()} ({platform.machine()})")
    lines.append(f"Python Version : {platform.python_version()}")
    lines.append(f"CPU Cores      : {os.cpu_count()}")
    lines.append(f"Total Runtime  : {total_elapsed:.3f} seconds")
    lines.append("")

    # 1. Unit Test Results
    lines.append("-" * 84)
    lines.append("1. UNIT TEST SUITE OUTPUT")
    lines.append("-" * 84)
    if test_summary:
        status_lbl = "PASSED" if test_summary["was_successful"] else "FAILED"
        lines.append(
            f"Status: {status_lbl} | Tests Run: {test_summary['tests_run']} | "
            f"Failures: {test_summary['failures']} | Errors: {test_summary['errors']} | "
            f"Duration: {test_summary['elapsed_sec']:.4f}s"
        )
        lines.append("")
        lines.append(test_summary["raw_output"])
    else:
        lines.append("Unit tests skipped (--skip-tests).")
    lines.append("")

    # 2. Stage-by-Stage Computing Speeds
    lines.append("-" * 84)
    lines.append("2. PIPELINE STAGE EXECUTION & COMPUTING SPEED")
    lines.append("-" * 84)
    for stage_name, sec in timings.items():
        note = stage_notes.get(stage_name, "")
        lines.append(f"  {stage_name:<26} | {sec:>7.3f}s | {note}")
    lines.append(f"  {'TOTAL PIPELINE RUNTIME':<26} | {total_elapsed:>7.3f}s |")
    lines.append("")

    # 3. Storage & H3 Join Computing Speed Benchmark
    lines.append("-" * 84)
    lines.append("3. STORAGE ARCHITECTURE & H3 JOIN COMPUTING SPEED BENCHMARK")
    lines.append("-" * 84)
    if bench_results:
        total_rows = int(bench_results.get("total_rows", 0))
        t_csv = float(bench_results.get("csv_sec", 0.0))
        t_pq = float(bench_results.get("parquet_sec", 0.0))
        t_h3 = float(bench_results.get("h3_zorder_sec", 0.0))
        lines.append(f"Engine          : {bench_results.get('engine', 'N/A')}")
        lines.append(f"Dataset Scale   : {total_rows:,} H3-indexed monthly observations (2016-2026)")
        lines.append(f"Query Workload  : Filter (year >= 2021) + Inner H3 BIGINT Join + Lake Aggregation")
        lines.append("")
        lines.append(
            f"  Tier 1 - Unindexed CSV         : {t_csv:>6.3f}s "
            f"({total_rows / max(t_csv, 1e-4):>10,.0f} rows/s | {bench_results.get('csv_mb', 0):.2f} MB | 1.0x baseline)"
        )
        lines.append(
            f"  Tier 2 - Standard Parquet      : {t_pq:>6.3f}s "
            f"({total_rows / max(t_pq, 1e-4):>10,.0f} rows/s | {bench_results.get('parquet_mb', 0):.2f} MB | {bench_results.get('parquet_speedup', 1.0):.2f}x faster)"
        )
        lines.append(
            f"  Tier 3 - Year-Part. H3 Parquet : {t_h3:>6.3f}s "
            f"({total_rows / max(t_h3, 1e-4):>10,.0f} rows/s | {bench_results.get('h3_zorder_mb', 0):.2f} MB | {bench_results.get('h3_speedup', 1.0):.2f}x faster)"
        )
    else:
        lines.append("Storage benchmark skipped.")
    lines.append("")

    # 4. Gold Panel Summary & Key Lake Contrasts
    lines.append("-" * 84)
    lines.append("4. GOLD SPATIO-TEMPORAL PANEL SUMMARY (34 LAKES x 24 MONTHS)")
    lines.append("-" * 84)
    if panel_df is not None and not panel_df.empty:
        lines.append(f"Panel Shape: {panel_df.shape[0]} rows x {panel_df.shape[1]} columns")
        lines.append("\nRegime Averages:")
        regime_means = panel_df.groupby("Regime")[
            ["BOD_mg_L", "DO_mg_L", "DO_Sat_Pct", "pH", "delta_L_bund", "PSI"]
        ].mean().round(2)
        lines.append(regime_means.to_string())

        lines.append("\nRepresentative Lake Comparison (Means):")
        sample = panel_df[
            panel_df["lake_name"].str.contains("Jakkur|Sankey|Ulsoor|Hesaraghatta|Bellandur")
        ]
        sample_means = sample.groupby(["lake_name", "Regime"])[
            ["BOD_mg_L", "delta_L_bund", "DO_Sat_Pct", "pH"]
        ].mean().round(2)
        lines.append(sample_means.to_string())
    lines.append("")

    # 5. Causal Inference & Falsification Output
    lines.append("-" * 84)
    lines.append("5. VALLEY-BLOCKED DOUBLE MACHINE LEARNING (ECONML + LIGHTGBM) RESULTS")
    lines.append("-" * 84)
    if audit_df is not None and not audit_df.empty:
        lines.append(audit_df.to_string(index=False))
    else:
        lines.append("Causal DML stage not executed in this run.")
    lines.append("")

    # 6. Output Artifacts
    lines.append("-" * 84)
    lines.append("6. GENERATED OUTPUT FILES")
    lines.append("-" * 84)
    if cfg.output_dir.exists():
        for p in sorted(cfg.output_dir.rglob("*")):
            if p.is_file() and "benchmarks" not in p.parts:
                size_kb = p.stat().st_size / 1024.0
                lines.append(f"  - {p} ({size_kb:,.1f} KB)")
    lines.append("=" * 84)
    return "\n".join(lines) + "\n"


def run_pipeline(
    steps: list,
    data_dir: Path,
    output_dir: Path,
    skip_spark: bool = False,
    skip_live_pdf: bool = False,
    skip_tests: bool = False,
) -> Path:
    """Executes the selected pipeline stages in Medallion Lakehouse order:
    Tests -> Bronze (Spatial H3) -> Silver (KSPCB PDF ETL) -> Gold (Panel & Benchmark) -> Causal DML -> Visuals -> Report.
    """
    pipeline_t0 = time.perf_counter()
    cfg = Config(
        data_dir=data_dir,
        output_dir=output_dir,
        assets_dir=output_dir / "poster_assets"
    )
    cfg.ensure_directories()

    timings: Dict[str, float] = {}
    stage_notes: Dict[str, str] = {}
    test_summary: Dict[str, Any] = {}
    bench_results: Dict[str, Any] = {}
    audit_df = None

    print("=" * 78)
    print("🌊 LAKE 2026 Research Pipeline: Radiance & Eutrophication Analysis")
    print(f"📁 Data Directory:   {cfg.data_dir}")
    print(f"📁 Output Directory: {cfg.output_dir}")
    print("=" * 78)

    run_all = "all" in steps

    # Stage 0: Unit Tests
    if not skip_tests:
        print("\n[Stage 0/5] Running Unit Test Suite...")
        test_summary = run_unit_tests(PROJECT_ROOT / "tests")
        timings["0. Unit Tests"] = test_summary["elapsed_sec"]
        stage_notes["0. Unit Tests"] = f"{test_summary['tests_run']} tests passed" if test_summary["was_successful"] else "FAILED"
        print(f"  {stage_notes['0. Unit Tests']} in {test_summary['elapsed_sec']:.3f}s")

    # Stage 1: Spatial Topology & Uber H3 Indexing
    h3_path = cfg.output_dir / "bronze_h3_index.parquet"
    h3_df = None
    if run_all or "spatial" in steps:
        t_s1 = time.perf_counter()
        print("\n[Stage 1/5] Running Spatial Annuli & Uber H3 Tessellation...")
        try:
            lakes_utm = load_lake_polygons(cfg.atree_kml_url)
            lakes_annuli = generate_concentric_annuli(lakes_utm, cfg)
            h3_df = build_spatial_h3_index(lakes_annuli, res=cfg.h3_resolution, output_path=h3_path)
            stage_notes["1. Spatial & H3 Index"] = f"Indexed {len(lakes_utm)} lakes -> {len(h3_df):,} H3 cells"
            print(f"  {stage_notes['1. Spatial & H3 Index']} -> {h3_path}")
        except Exception as e:
            stage_notes["1. Spatial & H3 Index"] = f"Skipped/Fallback ({e})"
            print(f"  Spatial step warning (network/driver): {e}")
        timings["1. Spatial & H3 Index"] = time.perf_counter() - t_s1

    # Stage 2: KSPCB Live PDF ETL
    pdf_out_path = cfg.output_dir / "silver_kspcb_clean.csv"
    if (run_all or "etl" in steps) and not skip_live_pdf:
        t_s2 = time.perf_counter()
        print("\n[Stage 2/5] Running Live KSPCB PDF Scraper & Benson-Krause Physics...")
        try:
            kspcb_df = fetch_kspcb_pdf_reports(cfg.ckan_api_url, max_reports=6)
            if not kspcb_df.empty:
                kspcb_df.to_csv(pdf_out_path, index=False)
                stage_notes["2. Live KSPCB PDF ETL"] = f"Parsed {len(kspcb_df)} rows -> {pdf_out_path}"
                print(f"  {stage_notes['2. Live KSPCB PDF ETL']}")
            else:
                stage_notes["2. Live KSPCB PDF ETL"] = "No live rows returned (endpoint 403/empty)"
                print("  No records parsed from current live endpoint.")
        except Exception as e:
            stage_notes["2. Live KSPCB PDF ETL"] = f"Warning: {e}"
            print(f"  ETL live stream note: {e}")
        timings["2. Live KSPCB PDF ETL"] = time.perf_counter() - t_s2

    # Stage 3: Panel Harmonization & Storage Benchmark
    t_s3 = time.perf_counter()
    gold_panel_path = cfg.output_dir / "gold_research_panel.parquet"
    print("\n[Stage 3/5] Generating Gold Spatio-Temporal Benchmark Panel...")
    panel_df = generate_benchmark_panel(cfg.benchmark_lakes, output_path=gold_panel_path)
    timings["3a. Gold Panel Gen"] = time.perf_counter() - t_s3
    stage_notes["3a. Gold Panel Gen"] = f"{len(panel_df):,} lake-month rows ({len(panel_df)/max(timings['3a. Gold Panel Gen'],1e-4):,.0f} rows/s)"
    print(f"  Created gold panel with {len(panel_df):,} lake-month observations -> {gold_panel_path}")

    if (run_all or "benchmark" in steps) and not skip_spark:
        t_bench = time.perf_counter()
        print("\n[Benchmark] Evaluating Storage & Compute Speed (CSV vs Parquet vs H3 Partitioned)...")
        if h3_df is None and h3_path.exists():
            import pandas as pd
            h3_df = pd.read_parquet(h3_path)
        bench_results = run_storage_benchmark(cfg.output_dir / "benchmarks", h3_df=h3_df)
        timings["3b. Compute Benchmark"] = time.perf_counter() - t_bench
        stage_notes["3b. Compute Benchmark"] = (
            f"{bench_results['engine']} | {bench_results['total_rows']:,} rows | "
            f"H3 {bench_results['h3_speedup']:.1f}x faster than CSV"
        )
        print(f"  Engine:        {bench_results['engine']} ({bench_results['total_rows']:,} rows)")
        print(f"  CSV Time:      {bench_results['csv_sec']:.3f}s")
        print(f"  Parquet Time:  {bench_results['parquet_sec']:.3f}s ({bench_results['parquet_speedup']:.2f}x)")
        print(f"  H3 Partitioned:{bench_results['h3_zorder_sec']:.3f}s ({bench_results['h3_speedup']:.2f}x)")

    # Stage 4: Valley-Blocked Double Machine Learning & Placebo Falsification
    if run_all or "causal" in steps:
        t_s4 = time.perf_counter()
        print("\n[Stage 4/5] Running Valley-Blocked Double Machine Learning (DML)...")
        causal_audit_path = cfg.output_dir / "causal_audit_results.csv"
        audit_df = run_valley_blocked_dml(panel_df, output_path=causal_audit_path)
        timings["4. Causal DML (EconML)"] = time.perf_counter() - t_s4
        stage_notes["4. Causal DML (EconML)"] = f"{len(audit_df)} regimes fitted via LightGBM + GroupKFold"
        print("  DML & Falsification Summary:")
        for _, row in audit_df.iterrows():
            print(f"   • {row['Regime']}: ATE = {row['DML Orthogonal ATE']} | 95% CI {row['95% CI']} | Placebo p = {row['1500m Placebo p']}")
        print(f"  Saved causal audit table -> {causal_audit_path}")

    # Stage 5: 300-DPI Poster Visual Generation
    if run_all or "visuals" in steps:
        t_s5 = time.perf_counter()
        print("\n[Stage 5/5] Rendering Print-Ready 300-DPI Poster Visuals & QR Code...")
        assets_dir = generate_all_visuals(panel_df, cfg.assets_dir)
        timings["5. 300-DPI Visuals"] = time.perf_counter() - t_s5
        stage_notes["5. 300-DPI Visuals"] = "5 PNG charts + poster ZIP generated"
        print(f"  All 5 visual assets saved to: {assets_dir}")

    # Write consolidated text output report
    total_elapsed = time.perf_counter() - pipeline_t0
    report_path = cfg.output_dir / "pipeline_report.txt"
    report_text = build_text_report(
        cfg=cfg,
        timings=timings,
        stage_notes=stage_notes,
        test_summary=test_summary,
        bench_results=bench_results,
        panel_df=panel_df,
        audit_df=audit_df,
        total_elapsed=total_elapsed,
    )
    report_path.write_text(report_text, encoding="utf-8")

    print("\n" + "=" * 78)
    print(f" Pipeline execution finished in {total_elapsed:.2f}s.")
    print(f" Consolidated text report saved to: {report_path}")
    print("=" * 78)
    return report_path


def main():
    parser = argparse.ArgumentParser(
        description="LAKE 2026: IISc-Grade Research Pipeline CLI"
    )
    parser.add_argument(
        "--steps",
        nargs="+",
        default=["all"],
        choices=["all", "spatial", "etl", "benchmark", "causal", "visuals"],
        help="Pipeline step(s) to execute. Defaults to 'all'."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("./data"),
        help="Path to raw/intermediate data directory (default: ./data)"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("./outputs"),
        help="Path to output artifacts directory (default: ./outputs)"
    )
    parser.add_argument(
        "--skip-spark",
        action="store_true",
        help="Skip storage/compute benchmark execution."
    )
    parser.add_argument(
        "--skip-live-pdf",
        action="store_true",
        help="Skip live CKAN web scraping of KSPCB PDF reports."
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip running the unit test suite before the pipeline."
    )

    args = parser.parse_args()
    run_pipeline(
        steps=args.steps,
        data_dir=args.data_dir,
        output_dir=args.output_dir,
        skip_spark=args.skip_spark,
        skip_live_pdf=args.skip_live_pdf,
        skip_tests=args.skip_tests,
    )


if __name__ == "__main__":
    main()
