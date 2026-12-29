"""Check agreement between the published result tables and the cloud metric extract."""
import hashlib
import json
import unittest
from pathlib import Path
from xml.etree import ElementTree


HERE = Path(__file__).resolve().parent
BENCHMARK = json.loads((HERE / "historical-benchmark.json").read_text())
PILOT = json.loads((HERE / "databricks-pilot.json").read_text())
AUDIT = json.loads((HERE / "replay-audit.json").read_text())


class PublishedResults(unittest.TestCase):
    def test_version_pin_receipt_matches_public_inputs(self):
        receipt = json.loads((HERE / "synthetic-delta-check.json").read_text())
        self.assertEqual(set(receipt["sha256"]), {"databricks/replay.py", "example/replay.csv", "example/score.py"})
        self.assertIs(receipt["paired_counts_artifacts_match_python_scorer"], True)
        for name, expected in receipt["sha256"].items():
            self.assertEqual(hashlib.sha256((HERE.parent / name).read_bytes()).hexdigest(), expected)
        self.assertEqual([run["latest_table_version"] for run in receipt["runs"]], [0, 1])
        for run in receipt["runs"]:
            self.assertEqual((run["input_version"], run["mlflow_status"]), (0, "FINISHED"))
            self.assertEqual(run["logged_metrics"], 15)
            self.assertEqual((run["plc_within"], run["model_within"], run["visible"]), (4, 5, 9))

    def test_cloud_metrics_match_benchmark(self):
        benchmark = BENCHMARK["historical_evaluation"]
        metrics = {item["key"]: item["value"] for item in PILOT["mlflow_metrics"]}
        self.assertEqual(len(PILOT["mlflow_metrics"]), 12)
        self.assertEqual(len(metrics), 12)
        totals = {"plc": 0, "rule": 0, "tree": 0}
        for split in ("held_out_wash", "held_out_site"):
            for method in totals:
                prefix = f"{split}.{method}."
                self.assertEqual(metrics[prefix + "marked"], BENCHMARK["split"][split]["marked_edges"])
                totals[method] += metrics[prefix + "within_nominal_100mm"]
        self.assertEqual(totals, {"plc": benchmark["plc_within"], "rule": 66,
                                  "tree": benchmark["azure_tree_within"]})

    def test_job_recovery(self):
        attempts = [(a["jobs_result_state"], a["mlflow_status"], a["terminal_cluster_state"])
                    for a in PILOT["attempts"]]
        self.assertEqual(attempts, [("FAILED", "FAILED", "TERMINATED"),
                                    ("SUCCESS", "FINISHED", "TERMINATED")])
        self.assertEqual(PILOT["mlflow_metrics_matching_across_attempts"], 99)

    def test_split_covers_recordings_and_marks(self):
        review, split = BENCHMARK["annotation"], BENCHMARK["split"]
        self.assertEqual(review["guided_completed"], review["guided_prompts"])
        self.assertEqual(sum(group["cycles"] for group in split.values()), review["recordings_reviewed"])
        marks = review["visible_front_marks"] + review["visible_rear_marks"]
        self.assertEqual(sum(group["marked_edges"] for group in split.values()), marks)
        self.assertEqual(marks - split["development"]["marked_edges"],
                         BENCHMARK["historical_evaluation"]["marked_edges"])
        for group in BENCHMARK["development_by_held_out_group"].values():
            self.assertEqual(group["marked_edges"], split["development"]["marked_edges"])

    def test_decoder_sample_and_workflow_figure(self):
        sample = AUDIT["decoder_sample"]
        self.assertEqual(sample["decoded_bytes"], sample["frames"] * sample["bytes_per_frame"])
        self.assertEqual(sample["observations_per_scanner"],
                         sample["frames"] * sample["beams_per_scanner_per_frame"])
        self.assertEqual(sample["frames_matching_source_loop_port"], sample["frames"])
        self.assertEqual(sample["snapshot_position_mismatches"], 0)
        self.assertIs(sample["original_codesys_reader_executed"], False)

        figure = ElementTree.parse(HERE / "replay-workflow.svg")
        split = BENCHMARK["split"]
        data = BENCHMARK["historical_evaluation"]
        labels = {
            "recordings_reviewed": BENCHMARK["annotation"]["recordings_reviewed"],
            "beams_per_scanner": sample["beams_per_scanner_per_frame"],
            "total_marks": sum(group["marked_edges"] for group in split.values()),
            "development_marks": split["development"]["marked_edges"],
            "development_washes": split["development"]["cycles"],
            "evaluation_marks": data["marked_edges"],
            "evaluation_washes": split["held_out_wash"]["cycles"] + split["held_out_site"]["cycles"],
            "plc_within": data["plc_within"],
            "azure_tree_within": data["azure_tree_within"],
            "local_correction_within": data["local_correction_within"],
        }
        for key, count in labels.items():
            matches = figure.findall(f".//*[@id='{key}']")
            self.assertEqual([label.text for label in matches], [str(count)], key)

    def test_candidate_coverage(self):
        trial = AUDIT["first_trial"]
        self.assertEqual(sum(trial["observation_rows"].values()),
                         PILOT["managed_delta_inputs"]["observations"]["rows"])
        self.assertEqual(trial["observation_rows"]["marked"],
                         sum(group["marked_edges"] for group in BENCHMARK["split"].values()))
        self.assertLessEqual(trial["development_marks_with_candidates"],
                             BENCHMARK["split"]["development"]["marked_edges"])
        data = BENCHMARK["historical_evaluation"]
        self.assertEqual(sum(trial["evaluation_marks"].values()), data["marked_edges"])
        self.assertGreaterEqual(trial["evaluation_marks"]["candidate_within_100"], data["azure_tree_within"])

    def test_wash_scores_and_large_errors(self):
        data = BENCHMARK["historical_evaluation"]
        metrics = {item["key"]: item["value"] for item in PILOT["mlflow_metrics"]}
        groups = AUDIT["evaluation_by_wash"]
        self.assertEqual(set(groups), {"held_out_wash", "held_out_site"})
        for group, washes in groups.items():
            self.assertEqual(len(washes), BENCHMARK["split"][group]["cycles"])
            self.assertEqual(sum(w["marks"] for w in washes), BENCHMARK["split"][group]["marked_edges"])
            self.assertEqual(sum(w["plc_within"] for w in washes),
                             metrics[f"{group}.plc.within_nominal_100mm"])
            for wash in washes:
                self.assertEqual(wash["plc_within"] + wash["recovered"] - wash["lost"],
                                 wash["correction_within"])
                for method in ("plc", "correction"):
                    self.assertLessEqual(wash[f"{method}_within"] + wash[f"{method}_over_500"], wash["marks"])

        pairs = data["paired_plc_and_correction"]
        rows = [wash for group in groups.values() for wash in group]
        self.assertEqual(sum(w["recovered"] for w in rows), pairs["only_correction_within"])
        self.assertEqual(sum(w["lost"] for w in rows), pairs["only_plc_within"])
        for method in ("plc", "correction"):
            self.assertEqual(sum(w[f"{method}_over_500"] for w in rows), data["over_nominal_500_mm"][method])

        for role, expected in (("held_out_wash", (30, 5, 4)), ("held_out_site", (55, 8, 9))):
            columns = ("correction_within", "plc_over_500", "correction_over_500")
            self.assertEqual(tuple(sum(w[k] for w in groups[role]) for k in columns), expected)

    def test_operator_follow_up(self):
        data = BENCHMARK["historical_evaluation"]
        pairs = data["paired_plc_and_correction"]
        review = AUDIT["operator_follow_up"]
        self.assertEqual(review["changed_estimates"], review["changed_estimates_confirmed_clear"])
        crossings = pairs["only_plc_within"] + pairs["only_correction_within"]
        self.assertEqual(review["changed_estimates"] - crossings, review["changed_but_still_outside"])
        mist = review["confirmed_mist"]
        self.assertEqual(mist["marks"], mist["both_within"] + mist["both_missed"])
        self.assertEqual(mist["held_out_site_marks"], 0)
        condition = data["condition"]["confirmed_mist"]
        self.assertEqual(mist["marks"], condition["marks"])
        self.assertLessEqual(AUDIT["first_trial"]["confirmed_mist_rule_within"], mist["marks"])
        self.assertEqual(mist["both_within"], condition["plc_within"])
        self.assertEqual(mist["both_within"], condition["correction_within"])

    def test_paired_figure_matches_counts(self):
        figure = ElementTree.parse(HERE / "paired-outcomes.svg")
        for key, count in BENCHMARK["historical_evaluation"]["paired_plc_and_correction"].items():
            labels = figure.findall(f".//*[@id='{key}']")
            self.assertEqual([label.text for label in labels], [str(count)], key)

    def test_paired_counts_and_conditions_account_for_all_marks(self):
        data = BENCHMARK["historical_evaluation"]
        pairs = data["paired_plc_and_correction"]
        self.assertEqual(sum(pairs.values()), data["marked_edges"])
        self.assertEqual(pairs["both_within"] + pairs["only_plc_within"], data["plc_within"])
        self.assertEqual(pairs["both_within"] + pairs["only_correction_within"], data["local_correction_within"])
        conditions = list(data["condition"].values())
        for field, total in [("marks", "marked_edges"), ("plc_within", "plc_within"),
                             ("correction_within", "local_correction_within")]:
            self.assertEqual(sum(row[field] for row in conditions), data[total])


if __name__ == "__main__":
    unittest.main()
