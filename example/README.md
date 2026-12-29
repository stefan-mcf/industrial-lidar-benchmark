# Paired replay example

[Benchmark overview](../README.md) · [Example data](replay.csv) · [Python scorer](score.py) · [Spark notebook](../databricks/replay.py)

The CSV contains 12 invented observations across three wash cycles. Each row pairs two estimates with the same operator assessment. The estimates are already in the file, so scoring requires no training data or model.

## Run the scorer

Run these commands from the repository root with Python 3.10 or later. No packages are required.

```bash
python3 example/score.py example/replay.csv
python3 -m unittest discover -s example
python3 -m unittest discover -s evidence
```

The scorer writes JSON to standard output. The `all` section reports totals. The `by_recording` and `by_mist` sections report the same 15 counts for each group. Unknown mist status and uncertain edge visibility are independent.

Both methods pass on two of the nine visible edges. Five edges pass with only one method.

| Both pass | PLC only | Model only | Both miss |
| ---: | ---: | ---: | ---: |
| 2 | 2 | 3 | 2 |

The PLC passes on four visible edges and the model on five. Each method returns no position for two visible edges and makes two errors over 500 nominal mm. Each reports a position on one of the two absent edges. The single uncertain edge contributes only to the `unknown` count.

## Worked rows

All distances use the nominal replay scale. A prediction passes when its absolute error is at most 100 mm. An error must exceed 500 mm to count as large.

| Recording and time | Edge | Comparison |
| :--- | :--- | :--- |
| **run-01, 1000 ms** | Front | The mark is 1,500. The PLC reports 1,850 and the model reports 1,530. Only the model passes. |
| **run-01, 1300 ms** | Rear | The PLC matches the mark at 5,400. The model reports 5,901, a large error of 501. |
| **run-01, 1400 ms** | Rear | The estimates are 100 above and 100 below the mark. Both pass at the boundary. |
| **run-02, 300 ms** | Front | Both estimates are blank on a visible edge. Both miss. The rear at this instant has its own row. |

## CSV contract

| Columns | Rules |
| :--- | :--- |
| `recording_id`, `time_ms`, `edge` | Unique together. Use a trimmed recording ID, nonnegative integer milliseconds within a signed 64-bit integer and `front` or `rear`. |
| `phase` | `loading`, `underbody` or `unloading` |
| `visibility` | `visible` requires a target. `absent` and `unknown` require a blank target. |
| `mist` | `yes`, `no` or `unknown` |
| `target_mm`, `plc_mm`, `model_mm` | Nonnegative distances that fit Delta `DECIMAL(30,12)` exactly. Zero is valid. A blank estimate means no detection. |

The [tests](test_score.py) cover duplicate rows, numerical limits, missing detections and agreement between groups. The [evidence tests](../evidence/test_receipts.py) check the benchmark split, the chart and the saved run extracts. Neither test suite needs Spark.

## Local Spark check

The [local check](../databricks/check_local.py) runs the notebook twice with emulated widget inputs, a temporary Delta warehouse and SQLite-backed MLflow. The [GitHub Actions workflow](../.github/workflows/check.yml) runs the same check with Python 3.11, Java 21 and the [pinned Python dependencies](../databricks/requirements.txt). Set `JAVA_HOME` to the JDK and run in a clean shell. The first run downloads Python packages and Spark dependencies.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r databricks/requirements.txt
.venv/bin/python databricks/check_local.py
```

| Latest | Pinned | PLC | Model |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 4/9 | 5/9 |
| 1 | 0 | 4/9 | 5/9 |

The first run reads the original fixture at Delta version 0. Before the retry, the check sets each visible PLC estimate to its reference position in a disposable copy of the table. A reader using the latest version would report nine PLC passes. The test checks the version, both logged hashes, all 15 MLflow metrics and the full `paired_counts.json` report on each run. The temporary directory is removed on exit. [Recorded local result](../evidence/synthetic-delta-check.json)

## Databricks notebook

Open [replay.py](../databricks/replay.py) in a Databricks Git folder on Unity Catalog compute with Databricks Runtime ML 15.4 LTS or later. Run the widget cell, supply an existing catalog and scratch schema, then run the remaining cells. The job needs permission to create and read managed tables and log MLflow runs.

Each distinct CSV creates a small managed Delta table with a name derived from its SHA-256 hash. Repeated runs reuse that table and create new MLflow runs. The notebook compares the fixture and version 0 in both directions with `exceptAll`, preserving duplicate counts. It stops if the contents differ.

**Spark SQL** independently calculates the visible count and four paired outcomes overall, by recording and by observed mist category. The fixture yields seven groups. The notebook checks the complete set of groups against Python, including any groups with no visible edges.

**MLflow** records all 15 overall counts from Python, the full grouped report, the tolerance, the table name, the input version and hashes of the scorer and CSV. The local check uses the same notebook code. It does not exercise workspace permissions or train either historical model.
