# Industrial LiDAR Tracking

[![Replay checks](https://github.com/stefan-mcf/industrial-lidar-benchmark/actions/workflows/check.yml/badge.svg)](https://github.com/stefan-mcf/industrial-lidar-benchmark/actions/workflows/check.yml)

**Machine learning evaluation for vehicle positioning with Python and Azure Databricks**

Two laser scanners track the front and rear of a vehicle as it moves through a wash bay. On cold days, the programmable logic controller (PLC) could mistake a reflection in the mist for the front of the car. A tighter filter sometimes lost the car altogether.

The trial used the recorded PLC positions as a baseline. A decision tree ranked groups of laser returns to locate each end of the car. A second model corrected selected PLC readings and placed **85 of 106 vehicle edges** within tolerance of the operator’s marks, compared with 83 for the PLC.

**The correction stayed offline.** Clear scans from one wash accounted for the net gain. In confirmed mist, the correction and the PLC missed the same edge.

[Engineering case study](docs/case-study.md) · [Replay results](#replay-results) · [Databricks pilot](#databricks-pilot) · [Run the demo](#run-the-synthetic-demo)

## Scanner recordings and evaluation

| Role | Contribution |
| :--- | :--- |
| **Project author** | Built the Python decoder and browser review tool, trained the first tree on Azure Databricks and tested the selective correction locally. |
| **Operator** | Marked both ends of the car on replay and checked for mist at all seven positions the correction changed. |
| **Client** | Later developed and refined a separate [CODESYS model](docs/case-study.md#client-model-in-codesys) using his own scanner readings. The benchmark covers the earlier trial only. |

![Eight washes supplied 332 development marks. On 106 marks from four other washes the Azure Databricks tree passed 53, the local correction 85 and the PLC baseline 83. The correction stayed offline.](evidence/replay-workflow.svg)

Each scanner records **401 beams per frame**. A Python decoder reconstructed a sample of 2,666 frames and checked every byte against a second implementation of the CODESYS reader’s decoding loop. The front and rear positions also matched the copies stored in every operator display snapshot.

[Decoder checks](docs/case-study.md#recording-decoder) · [Recorded evidence](evidence/replay-audit.json)

## Replay results

A pass means the estimate fell within **100 nominal mm** of the operator’s mark on the replay display. Missing estimates counted as misses. The trial had no independent measurement of the vehicle’s physical position in the bay.

| Method | Overall | In mist |
| :--- | ---: | ---: |
| **PLC baseline** | 83/106 (78.3%) | 5/6 |
| Rule baseline | 66/106 (62.3%) | 3/6 |
| Decision tree | 53/106 (50.0%) | 6/6 |
| **Selective correction** | 85/106 (80.2%) | 5/6 |

The tree picked up the sixth mist reading but missed half the evaluation marks overall. All six mist readings came from just two washes. A further 81 marks had no confirmed mist assessment.

![Of 106 marks, both methods passed on 81. The correction alone passed on four, the PLC alone on two, and both missed on 19.](evidence/paired-outcomes.svg)

The correction changed seven estimates. **Four misses became passes and two passes became misses.** The seventh stayed outside tolerance. In a second review with both predictions hidden, the operator judged conditions clear at all seven positions.

### Performance at the unseen site

| Evaluation group | PLC | Correction |
| :--- | ---: | ---: |
| Two washes at familiar sites | 28 / 38 | 30 / 38 |
| Two washes at an unseen site | 55 / 68 | 55 / 68 |

At the unseen site, the correction recovered two misses and lost two passes. Nine estimates missed by more than 500 nominal mm with the correction, compared with eight for the PLC. Across all four washes, both methods made 13 such errors. The overall gain of **1.9 percentage points** came entirely on clear scans.

[Results by wash](docs/case-study.md#results-by-wash) · [Errors by condition](docs/case-study.md#errors-by-condition) · [Historical counts](evidence/historical-benchmark.json)

## Operator review

The operator could play the scans around a selected frame, return to that frame and mark each end of the car. The review tool hid the PLC estimate during the initial guided pass.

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

The **decision tree** estimated the position error for each group of neighbouring laser returns. It selected the group with the lowest predicted error. At least one group was within tolerance for 97 of the 106 marks. The tree chose correctly on 53 of those 97 marks. [Candidate selection](docs/case-study.md#selecting-a-group-of-laser-returns)

The **selective correction** kept the PLC reading by default. During the underbody wash, a small tree could switch the rear estimate to another group of returns. During unloading, a movement rule could adjust the front estimate.

| Development check | PLC | Correction |
| :--- | ---: | ---: |
| Leave one wash out at a time | 262 / 332 | 285 / 332 |
| Leave one site out at a time | 262 / 332 | 275 / 332 |

These comparisons informed the choice of correction. The [engineering case study](docs/case-study.md#model-selection) compares those gains with the four evaluation washes and sets out the measurements needed before a live trial.

## Databricks pilot

**Azure Databricks** trained the first tree on a single CPU node. The job read version 0 of two Unity Catalog managed Delta tables, checked their contents against the staged inputs and logged the model, input hashes and scores in MLflow.

| Delta table | Contents |
| :--- | :--- |
| **Observations** | 1,232 rows, each describing one end of a vehicle at a recorded instant. The table includes unmarked scans around the reviewed frames. |
| **Candidates** | 21,457 groups of neighbouring laser returns available for selection. |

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

[GitHub Actions](.github/workflows/check.yml) also runs a [two-pass Spark check](example/README.md#local-spark-check). After the first run, the test updates the Delta table so the PLC would pass all nine visible edges. The second run must still report four passes because the notebook reads version 0. The test compares both MLflow reports and all 15 logged metrics.

## Review in 2, 5 or 15 minutes

| Time | Review path |
| :--- | :--- |
| **2 minutes** | Compare the [overall score](#replay-results) with the [unseen site](#performance-at-the-unseen-site). |
| **5 minutes** | Follow a [recorded scan](docs/case-study.md#recording-decoder) through operator review and inspect the [model comparison](docs/case-study.md#model-selection). |
| **15 minutes** | [Run the demo](#run-the-synthetic-demo), inspect the [boundary tests](example/test_score.py) and trace the [Delta version check](databricks/replay.py). |

## Evidence and reuse

The [historical benchmark](evidence/historical-benchmark.json), [replay audit](evidence/replay-audit.json) and [Databricks extract](evidence/databricks-pilot.json) preserve aggregate results. The raw scans, operator labels, training code and fitted models are outside this repository. The public example reproduces the scoring rules and [version check](evidence/synthetic-delta-check.json) on invented observations. It cannot recreate the historical trial.
