# Vehicle tracking in mist

[Benchmark overview](../README.md) · [Recorded counts](../evidence/historical-benchmark.json) · [Databricks run](../evidence/databricks-pilot.json) · [Scoring example](../example/README.md)

The operator could follow the outline of a car through a succession of misty scans even when the controller reported a sudden change in position. Marking the outline on a replay gave each model a common reference. The test measured agreement with those marks. Measuring a jump would also require marks immediately before and after it.

## Recording decoder

Each NCR recording stores changes between frames. The Python decoder expands the run-length encoded data and applies a bytewise XOR with the previous frame to recover the next one. A decoding error can carry forward into later frames, so the check covers the entire sequence.

A second Python implementation followed the byte loop in the CODESYS Structured Text reader. The audit compared the two outputs byte for byte on one complete recording. It then checked each position field against the copy stored in the operator display snapshot.

| Check on one recording | Result |
| :--- | :--- |
| **Frame reconstruction** | All 2,666 frames matched across the two implementations. |
| **Record size** | 21,448 bytes per decoded frame, 57,180,368 bytes in total. |
| **Scanner inputs** | 401 beams per frame on each of two scanners, giving 1,069,066 beam observations per scanner. |
| **Position fields** | The front and rear positions matched their display copies in every frame. |

The [decoder checks](../evidence/replay-audit.json) support the interpretation of this recording’s layout. Matching the display copy confirms that the decoder recovered the controller’s value. The operator still had to judge where the vehicle actually appeared in the scan. Both implementations ran offline in Python. The test did not execute the CODESYS reader on a PLC.

## Operator marks

The browser tool queued one moment in each of three phases for two washes at each of four sites. The review times at the unseen site were fixed before the scans were inspected. The operator could play the surrounding frames, return to the queued instant and answer with the controller position hidden.

| Input | Operator action | Scoring rule |
| :--- | :--- | :--- |
| **Front** | Mark the furthest solid vehicle return towards the exit. | Compare both front estimates with this position. |
| **Rear** | Mark the furthest solid return towards the entrance. | Score the rear separately, even at the same instant. |
| **Not visible** | Record that the edge is out of view. | Count a reported position as a false detection. |
| **Can’t tell** | Leave an ambiguous edge unresolved. | Exclude it from position and false detection counts. |
| **Mist** | Record the condition separately. | An edge can have a valid position even when mist status is unknown. |

The [review screen](../evidence/annotation-review.png) shows both marks on a single scan. After the guided prompts the operator could browse the recordings and mark more frames. The tool exported the guided answers and extra marks together in one JSON file.

For the recorded trial, the operator completed all 24 prompts. The import checked each recording and frame identifier, timestamp and frame hash against the source. The 409 reviewed frames yielded **438 visible edges** because a frame could contribute both ends of the car.

## Wash split

Adjacent scans can show nearly identical beam patterns. Splitting individual frames at random could put the same vehicle movement on both sides of the comparison. The split kept every wash intact.

| Group | Washes | Marks |
| :--- | ---: | ---: |
| Development | 8 | 332 |
| New washes at familiar sites | 2 | 38 |
| Site excluded from development | 2 | 68 |

A mark is one visible edge at one instant. Several marks can come from the same vehicle and wash. The 106 evaluation marks come from just four washes, so they cannot be treated as 106 independent trials.

## Model selection

### Selecting a group of laser returns

The rule baseline required support from nearby returns and consistency with the previous scan. The first model used a regression tree to estimate each group’s distance from the operator’s mark. Features included range, return strength, neighbouring beams and movement since the previous scan.

**Training weights.** Of the 332 development marks, 320 had at least one candidate group. Each of those marks carried the same total weight during training. A mark with five candidates contributed one fifth of a unit per candidate. A mark with one candidate contributed a full unit. This kept dense scans from dominating the fit.

**Candidate coverage.** After training, a separate check compared every retained group with the reference. It used the operator’s mark to identify whether any available choice could have passed.

| Evaluation outcome | Marks |
| :--- | ---: |
| At least one candidate within tolerance | 97 |
| Candidates available, all outside tolerance | 2 |
| No candidate available | 7 |

Even a perfect choice among the retained candidates would have missed nine marks. On the other 97, the tree chose a group within tolerance 53 times. The [MLflow extract](../evidence/databricks-pilot.json) records the comparison with the PLC and the rule baseline.

| Method | Known sites | New site | Total |
| :--- | ---: | ---: | ---: |
| **PLC** | 28 / 38 | 55 / 68 | **83 / 106** |
| Rule | 22 / 38 | 44 / 68 | 66 / 106 |
| Decision tree | 24 / 38 | 29 / 68 | 53 / 106 |

The held-out site accounted for **26 of the 30 extra misses** the tree recorded against the PLC. In the next trial the PLC supplied the starting position for both edges.

### Correcting a PLC reading

| Phase | Edge | Decision |
| :--- | :--- | :--- |
| Underbody wash | Rear | A small tree could select another group of returns. |
| Unloading | Front | A movement rule could adjust the estimated position. |
| All other cases | Either | Keep the PLC estimate. |

Across the 332 development marks, leaving one wash out at a time gave the correction 285 passes against 262 for the PLC. Leaving one site out reduced that advantage to 275 against 262. The gain nearly halved when the model had to handle a site it had never seen.

The correction was fixed before scoring it on the four evaluation washes. By then the first tree’s performance on those washes was already known. **The second result is exploratory.** A fresh set of recordings would be needed to estimate performance independently.

## Results by wash

The [wash results](../evidence/replay-audit.json) count the same marked edges for both methods. A recovered miss moved inside the 100 mm window. A lost pass moved outside it.

| Wash | PLC passes | Correction passes |
| :--- | ---: | ---: |
| Familiar site A | 13/17 | 15/17 |
| Familiar site B | 15/21 | 15/21 |
| Unseen site, wash 1 | 23/31 | 24/31 |
| Unseen site, wash 2 | 32/37 | 31/37 |
| **Total** | **83/106** | **85/106** |

The correction recovered two misses at familiar site A. No outcomes changed at familiar site B. In the first wash at the unseen site, the correction recovered two misses and lost one pass. It lost another pass in the second wash. This left both methods at **55 of 68**, even though they missed different readings.

The count of errors above 500 nominal mm also shifted between sites. It fell by one at the familiar sites and rose by one at the unseen site. Looking only at the total of 13 for each method would hide that change.

## Errors by condition

| Mist review | PLC | Correction |
| :--- | ---: | ---: |
| Clear | 8/19 | 10/19 |
| Mist | 5/6 | 5/6 |
| Unknown | 70/81 | 70/81 |
| **Total** | **83/106** | **85/106** |

The operator revisited the seven changed estimates with both predictions hidden. All seven were on clear scans. The [paired results](../evidence/paired-outcomes.svg) show six changes in outcome because one estimate moved but stayed outside tolerance.

The [mist review](../evidence/replay-audit.json) covered six marked edges in five frames across two washes. The rule passed on three edges and the first tree on all six. The PLC and correction passed on the same five edges and missed the same sixth edge. All five frames came from familiar sites, so the trial gives no measure of performance in mist at the unseen site.

| Failure measure | PLC | Correction |
| :--- | ---: | ---: |
| No estimate for a visible edge | 6 / 106 | 6 / 106 |
| Error over 500 nominal mm | 13 / 106 | 13 / 106 |
| Estimate for an absent edge | 1 / 6 | 1 / 6 |

The first two rows describe misses within the visible set. The last uses a separate set of six absent edges. A false detection on an absent edge has no reference position against which to calculate distance.

## Databricks job and recovery

The first trial used a single-node Azure Databricks job with Runtime ML 16.4 and one task, `train_and_compare`. The job read both managed Delta inputs at version 0 and checked the rows against the staged inputs. The observations table holds one row per recorded end and instant. The 1,232 rows comprise 438 visible marks, 11 absent edges, four uncertain edges and 779 unreviewed observations from the surrounding replay windows. Only visible marks contributed to the position score. The second table holds 21,457 candidate groups linked to their observations.

| Run | Databricks job | MLflow status |
| :--- | :--- | :--- |
| First | Failed | Failed |
| Retry | Succeeded | Finished |

The first job had already logged scores when the MLflow version lookup raised `PackageNotFoundError`. The retry corrected the lookup and reproduced all 99 logged metric values. Both clusters terminated. The [job extract](../evidence/databricks-pilot.json) includes both terminal states and the 12 metrics needed to recalculate the first trial’s scores.

The later correction ran locally with Azure-hosted MLflow tracking. The [synthetic notebook](../databricks/replay.py) exercises Delta input checks and MLflow logging without the training data. Its [local verification](../example/README.md#local-spark-check) deliberately changes the latest table contents to check that a retry still scores the pinned version.

## Why the correction stayed offline

All seven adjustments fell on clear scans. At the unseen site, both methods passed on 55 of 68 edges, but the correction increased the number of errors over 500 nominal mm from eight to nine.

**Position jumps.** The evaluation set contained no consecutive marked frames for the same end and phase within 350 ms. Collect fresh mist-affected washes and mark the same edge immediately before, during and after each apparent jump. Retain surrounding clear sequences to check whether the correction creates new jumps.

**Physical error.** Compare the replay scale with an independent position measurement in the bay. The 100 mm window currently measures agreement with the operator’s display mark.

**Controller timing.** Measure the time available for a decision on the target PLC and the time the correction takes under load. The replay measured position error only.

## Client model in CODESYS

The client later developed a separate positioning model using his own scanner readings. The CODESYS Structured Text implementation he shared operated in **shadow mode**. It estimated vehicle position without controlling the wash.

Separate instances of a CODESYS function block tracked the front and rear of the car. Each kept its own scan history between updates. Both used the same learned weights, so a single trained model served both scanners.

The client’s Python replay and CODESYS simulation checked whether the model reproduced saved predictions. A prediction can repeat exactly and still put the edge in the wrong place. The 106-mark trial predates this model. To compare it with the PLC baseline, both methods would need to run on the same fresh recordings and be scored against independent operator marks.
