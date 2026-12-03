# Lake Analysis Pipeline

A modular Python framework for geospatial wetland topology, water quality data processing, and causal inference.

## Project Structure

```text
├── main.py                  # CLI entrypoint
├── pyproject.toml           # Package configuration
├── requirements.txt         # Dependencies
├── src/
│   └── lake2026/            # Core package
│       ├── config.py        # Settings and constants
│       ├── spatial.py       # Spatial buffers & H3 indexing
│       ├── etl.py           # Data extraction & water chemistry
│       ├── lakehouse.py     # Panel synthesis & storage benchmarks
│       ├── causal.py        # Double ML and causal checks
│       └── visuals.py       # Visualizations & figures
├── notebooks/               # Interactive analysis notebooks
├── tests/                   # Unit test suite
├── RESULTS.md               # Verified test output, compute speeds & results summary
└── data/                    # Data directory
```

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Run the unit tests:
   ```bash
   python -m unittest discover -s tests -p "test_*.py"
   ```

3. Run the full pipeline & generate the consolidated text report (`outputs/pipeline_report.txt`):
   ```bash
   python main.py --steps all
   ```

   See [`RESULTS.md`](RESULTS.md) for a snapshot of the full test output, storage/compute speed benchmarks, and Double ML findings.
