# Industrial LiDAR Benchmark

[![Replay checks](https://github.com/stefan-mcf/industrial-lidar-benchmark/actions/workflows/check.yml/badge.svg)](https://github.com/stefan-mcf/industrial-lidar-benchmark/actions/workflows/check.yml)

**Vehicle tracking in a wash bay with LiDAR, Python and Azure Databricks**

Laser scanners at the entrance and exit of a wash bay track the front and rear of each vehicle. On cold days, the programmable logic controller (PLC) could pick up a reflection from mist and report a sudden jump in the car’s position. A tighter filter sometimes lost the car altogether.

The benchmark compares the PLC and two tracking models against positions an operator marked on recorded scans. **The recommendation was to keep the existing PLC in service.** The best correction put 85 of 106 vehicle edges within tolerance, two more than the PLC. Both methods passed on the same five of six edges in confirmed mist.

[Engineering case study](docs/case-study.md) · [Replay results](#replay-results) · [Databricks pilot](#databricks-pilot) · [Run the demo](#run-the-synthetic-demo)

## Replay results

A reading passed if it fell within **100 nominal mm** of the operator’s mark, including either boundary. A missing reading on a visible edge counted as a miss. The distance comes from the replay display. The trial had no independent measurement of the vehicle’s physical position in the bay.

![Of 106 marks, both methods passed on 81. The correction alone passed on four, the PLC alone on two, and both missed on 19.](evidence/paired-outcomes.svg)

The correction changed seven estimated positions. **Four misses became passes and two passes became misses.** The seventh estimate stayed on the same side of the tolerance limit. In a second review with both predictions hidden, the operator judged conditions clear at all seven positions.

| Method | Passes | Pass rate | Confirmed mist |
| :--- | ---: | ---: | ---: |
| **Existing PLC** | 83 / 106 | 78.3% | 5 / 6 |
| Rule baseline | 66 / 106 | 62.3% | Unreported |
| Decision tree | 53 / 106 | 50.0% | 6 / 6 |
| **Selective correction** | 85 / 106 | 80.2% | 5 / 6 |

The tree picked up the sixth mist reading but missed half the evaluation marks overall. The six mist readings came from just two washes. A further 81 marks had no confirmed mist assessment.

The correction gained **1.9 percentage points** overall. It left the count of errors over 500 nominal mm unchanged at 13. The marks were too far apart in time to measure how often the reported position jumped.

[Results by condition](docs/case-study.md#errors-by-condition) · [Historical counts](evidence/historical-benchmark.json) · [Databricks metrics](evidence/databricks-pilot.json)

## Operator review

The recordings contain the laser returns and the position reported by the controller. A browser tool let the operator replay the scans around a selected frame, return to that frame and mark each end of the car. The tool hid the PLC position during the initial guided review.

<img src="evidence/annotation-review.png" width="560" alt="Operator review screen with the front and rear of the vehicle marked in magenta and teal on a LiDAR scan. The operator has recorded mist.">

*Original review tool with an illustrative scan. The three prompts on screen use invented data.*

The operator completed **24 guided prompts** across loading, the underbody wash and unloading, then marked additional frames. Each saved mark had to match the recording, frame identifier, timestamp and frame hash before scoring.

| Review stage | Coverage |
| :--- | :--- |
| **Source recordings** | 12 washes across four sites |
| **Operator marks** | 409 frames with 189 visible front edges and 249 visible rear edges |
| **Development** | 332 marks across eight complete washes |
| **Evaluation** | 38 marks in two further washes and 68 in two washes at a site outside development |

Keeping whole washes together prevented neighbouring frames from crossing the split. The correction used the same four evaluation washes as the first tree. An independent estimate of its performance would need fresh recordings.

## Tracking models

The **decision tree** chose a group of neighbouring laser returns for each vehicle edge. It used the distance and strength of the returns, nearby beams and the previous scan. The PLC beat the tree on both evaluation groups, with the largest gap at the site outside development.

The **selective correction** kept the PLC reading by default. During the underbody wash, a small tree could switch the rear estimate to another group of returns. During unloading, a movement rule could adjust the front estimate.

| Development check | PLC passes | Correction passes |
| :--- | ---: | ---: |
| Leave one wash out at a time | 262 / 332 | 285 / 332 |
| Leave one site out at a time | 262 / 332 | 275 / 332 |

These comparisons informed the choice of correction. The [engineering case study](docs/case-study.md#model-selection) compares those gains with the four evaluation washes and sets out the measurements needed before a live trial.

## Databricks pilot

**Azure Databricks** trained the first tree on a single CPU node. The job read version 0 of two Unity Catalog managed Delta tables, checked their contents against the staged inputs and logged the model, input hashes and scores in MLflow.

| Input | Rows | Purpose |
| :--- | ---: | :--- |
| **Observations** | 1,232 | Inputs for comparing the PLC, rule and tree |
| **Candidates** | 21,457 | Groups of neighbouring laser returns available for selection |

The first job failed while reading package metadata after scoring. A retry with the lookup fixed reproduced all 99 recorded metric values. The [run extract](evidence/databricks-pilot.json) includes 12 of those metrics and the final status of both attempts.

Training and evaluation for the correction ran **locally**. Azure-hosted MLflow recorded the results. The [public notebook](databricks/replay.py) demonstrates the data checks and scoring workflow with synthetic inputs.

## Run the synthetic demo

Use Python 3.10 or later from the repository root. The scorer and unit tests use the standard library.

```bash
python3 example/score.py example/replay.csv
python3 -m unittest discover -s example
python3 -m unittest discover -s evidence
```

The [12 example observations](example/replay.csv) include nine visible edges, two absent edges and one uncertain edge. Expect **four PLC passes and five model passes**. The [worked example](example/README.md) traces individual rows through the scorer.

The optional [local Spark check](example/README.md#local-spark-check) changes the latest Delta table so the PLC would pass all nine visible edges. A second run must still report four passes because the notebook reads version 0.

## Review in 2, 5 or 15 minutes

| Time | Review path |
| :--- | :--- |
| **2 minutes** | Compare the [paired results](#replay-results) with the [mist readings](docs/case-study.md#errors-by-condition). |
| **5 minutes** | Follow a [reviewed edge](docs/case-study.md#operator-marks) through the wash split and compare [the two model trials](docs/case-study.md#model-selection). |
| **15 minutes** | [Run the demo](#run-the-synthetic-demo), inspect the [boundary tests](example/test_score.py) and trace the [Delta version check](databricks/replay.py). |

## Evidence and reuse

The [historical benchmark](evidence/historical-benchmark.json) and [Databricks extract](evidence/databricks-pilot.json) preserve aggregate results. The raw scans, operator labels, training code and fitted models are outside this repository. The public example reproduces the scoring rules and [version check](evidence/synthetic-delta-check.json) on invented observations. It cannot recreate the historical trial.
