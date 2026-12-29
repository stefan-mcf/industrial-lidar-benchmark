# Vehicle tracking in mist

[Benchmark overview](../README.md) · [Recorded counts](../evidence/historical-benchmark.json) · [Databricks run](../evidence/databricks-pilot.json) · [Scoring example](../example/README.md)

A reflection in front of a vehicle could move the reported front edge even when the car had barely moved. A person watching the replay could often follow the solid outline through several scans. That gave the trial a reference independent of the controller’s estimate for a particular frame.

Two questions mattered for the wash bay. Could a model locate the vehicle more reliably than the PLC on a marked frame? Could it suppress a sudden jump across successive frames? The available marks supported the first comparison. The second needs a sequence of closely spaced marks around each incident.

## Operator marks

The browser tool queued one moment in each of three phases for two washes at each of four sites. For the evaluation site, the choice of review times preceded inspection of the scans. The operator could play the surrounding frames, return to the queued instant and answer with the controller position hidden.

| Input | Operator action | Scoring consequence |
| :--- | :--- | :--- |
| **Front** | Mark the furthest solid vehicle return towards the exit. | Compare both front estimates with this position. |
| **Rear** | Mark the furthest solid return towards the entrance. | Score the rear separately, even at the same instant. |
| **Not visible** | Record that the edge is out of view. | Count a reported position as a false detection. |
| **Can’t tell** | Leave an ambiguous edge unresolved. | Exclude it from position and false detection counts. |
| **Mist** | Record the condition separately. | An edge can have a valid position even when mist status is unknown. |

The [review screen](../evidence/annotation-review.png) shows both marks on a single scan. After the guided prompts the operator could browse the recordings and mark more frames. The [export screen](../evidence/annotation-export.png) shows the JSON download for an illustrative three-prompt batch.

For the recorded trial, the operator completed all 24 prompts. The import checked each recording and frame identifier, timestamp and frame hash against the source. The 409 reviewed frames yielded **438 visible edges** because a frame could contribute both ends of the car.

## Wash split

Adjacent scans can show nearly identical beam patterns. Splitting individual frames at random could put the same vehicle movement on both sides of the comparison. The split kept every wash intact.

| Group | Washes | Marks | Use |
| :--- | ---: | ---: | :--- |
| Development | 8 | 332 | Compare candidate methods while holding back a wash or a site at a time. |
| Held-out washes | 2 | 38 | Check performance on further cycles. |
| Held-out site | 2 | 68 | Check a location absent from development. |

A mark is one visible edge at one instant. Several marks can come from the same vehicle and wash. The 106 evaluation marks come from just four washes, so they cannot be treated as 106 independent trials.

## Model selection

### Selecting a group of laser returns

The first tree scored groups of neighbouring returns using range, return strength, nearby beams and the previous scan. The [MLflow extract](../evidence/databricks-pilot.json) records the number of marked edges and the number within tolerance for each method in each evaluation group.

| Method | Held-out washes | Held-out site | Total |
| :--- | ---: | ---: | ---: |
| **PLC** | 28 / 38 | 55 / 68 | **83 / 106** |
| Rule | 22 / 38 | 44 / 68 | 66 / 106 |
| Decision tree | 24 / 38 | 29 / 68 | 53 / 106 |

The held-out site accounted for **26 of the 30 extra misses** the tree recorded against the PLC. The run extract includes the rule’s scores but omits its implementation, so it supports a numerical comparison only.

### Correcting a PLC reading

The second trial narrowed the cases in which a model could change a reading.

| Phase | Edge | Decision |
| :--- | :--- | :--- |
| Underbody wash | Rear | A small tree could select another group of returns. |
| Unloading | Front | A movement rule could adjust the estimated position. |
| Other phase and edge combinations | Either | Keep the PLC estimate. |

Across the 332 development marks, leaving one wash out at a time gave the correction 285 passes against 262 for the PLC. Leaving one site out reduced that advantage to 275 against 262. The gain nearly halved when the model had to handle a site it had never seen.

The correction was fixed before scoring it on the four evaluation washes. By then the first tree’s performance on those washes was already known. **The second result is an exploratory comparison.** The saved summary gives no wash-by-wash score for the correction, so it cannot establish whether the gap at the held-out site closed.

## Errors by condition

| Operator assessment | Marks | PLC passes | Correction passes |
| :--- | ---: | ---: | ---: |
| Confirmed clear | 19 | 8 | 10 |
| Confirmed mist | 6 | 5 | 5 |
| Mist status unknown | 81 | 70 | 70 |
| **Total** | **106** | **83** | **85** |

The [paired results](../evidence/paired-outcomes.svg) show six changes in outcome. Four misses became passes and two passes became misses. A position can move without crossing the tolerance limit, so the paired counts alone cannot tell us how many positions changed.

The original project account describes a second review with both predictions hidden. The operator judged conditions clear at all seven positions that changed. That account also records that both methods missed the same mist reading and that the six mist readings came from only two washes. The [published counts](../evidence/historical-benchmark.json) omit individual predictions and wash identifiers, so those details cannot be checked independently.

| Failure measure | PLC | Correction |
| :--- | ---: | ---: |
| No estimate for a visible edge | 6 / 106 | 6 / 106 |
| Error over 500 nominal mm | 13 / 106 | 13 / 106 |
| Estimate for an absent edge | 1 / 6 | 1 / 6 |

The first two rows describe misses within the visible set. The last uses a separate set of six absent edges. A false detection on an absent edge has no reference position against which to calculate distance.

## Databricks job and recovery

The first trial used a single-node Azure Databricks job with Runtime ML 16.4 and one task, `train_and_compare`. The job read both managed Delta inputs at version 0 and checked the rows against the staged inputs. The 1,232 observations and 21,457 candidate groups describe the training pipeline. The evaluation denominator comes from the operator’s visible marks.

| Attempt | Databricks job | MLflow run | Cluster |
| :--- | :--- | :--- | :--- |
| First | Failed | Failed | Terminated |
| Retry | Succeeded | Finished | Terminated |

The original project account attributes the first failure to a package metadata lookup after scoring. The [saved job extract](../evidence/databricks-pilot.json) contains the status of each attempt but omits the error log. It records 99 matching metric values across attempts and publishes the 12 values needed to recalculate the first trial’s scores.

The later correction ran locally with Azure-hosted MLflow tracking. The [synthetic notebook](../databricks/replay.py) exercises Delta input checks and MLflow logging without the training data. Its [local verification](../example/README.md#local-spark-check) deliberately changes the latest table contents to check that a retry still scores the pinned version.

## Measurements needed before a live trial

**Position jumps.** Collect fresh mist-affected washes and mark the same edge immediately before, during and after each apparent jump. Retain surrounding clear sequences to check whether the correction creates new jumps.

**Physical error.** Compare the replay scale with an independent position measurement in the bay. The 100 mm window currently measures agreement with the operator’s display mark.

**Controller timing.** Measure the time available for a decision on the target PLC and the time the correction takes under load. The replay measured position error only.
