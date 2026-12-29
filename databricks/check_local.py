"""Run the public notebook twice in a disposable local Spark and MLflow workspace."""
import hashlib
import json
import os
import runpy
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from delta import configure_spark_with_delta_pip
from pyspark.sql import SparkSession


ROOT = Path(__file__).resolve().parents[1]


def replay_twice(spark, scratch):
    import mlflow

    experiment = mlflow.create_experiment("replay", artifact_location=(scratch / "artifacts").as_uri())
    mlflow.set_experiment(experiment_id=experiment)
    client = mlflow.MlflowClient()
    widgets = SimpleNamespace(text=lambda *args: None,
                              get={"catalog": "spark_catalog", "schema": "default"}.__getitem__)
    inputs = {"spark": spark, "dbutils": SimpleNamespace(widgets=widgets)}
    for latest in (0, 1):
        state = runpy.run_path("replay.py", init_globals=inputs)
        table = state["table"]
        run = client.get_run(state["run"].info.run_id)
        version = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first().version
        assert version == latest and run.data.params["delta_version"] == "0"
        assert run.info.status == "FINISHED" and run.data.tags["data_origin"] == "synthetic"
        for name, file in (("fixture", "replay.csv"), ("scorer", "score.py")):
            digest = hashlib.sha256((scratch / "example" / file).read_bytes()).hexdigest()
            assert run.data.params[name + "_sha256"] == digest
        artifact = client.download_artifacts(run.info.run_id, "paired_counts.json")
        report = json.loads(Path(artifact).read_text())
        assert report == state["reference"]
        counts = report["all"]
        assert run.data.metrics == counts and len(counts) == 15
        assert (counts["plc_within"], counts["model_within"], counts["visible"]) == (4, 5, 9)
        print(f"Latest version {latest}, read version 0. PLC 4/9, model 5/9. MLflow report verified.")
        if latest == 0:
            original = report
            spark.sql(f"UPDATE {table} SET plc_mm = target_mm WHERE visibility = 'visible'")
            perfect = spark.sql(f"SELECT count(*) FROM {table} WHERE visibility = 'visible' "
                                "AND plc_mm = target_mm").first()[0]
            assert perfect == 9
        else:
            assert report == original


def check(scratch):
    for file in ("databricks/replay.py", "example/replay.csv", "example/score.py"):
        (scratch / file).parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / file, scratch / file)
    os.chdir(scratch / "databricks")
    os.environ.update(PYSPARK_PYTHON=sys.executable, SPARK_LOCAL_IP="127.0.0.1",
                      MLFLOW_TRACKING_URI="sqlite:///" + str(scratch / "tracking.db"),
                      MLFLOW_DISABLE_TELEMETRY="true")
    builder = (SparkSession.builder.master("local[2]").appName("Paired replay")
               .config("spark.ui.enabled", "false")
               .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
               .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
               .config("spark.sql.warehouse.dir", str(scratch / "warehouse"))
               .config("spark.sql.shuffle.partitions", "2")
               .config("spark.databricks.delta.snapshotPartitions", "2"))
    spark = configure_spark_with_delta_pip(builder).getOrCreate()
    try:
        replay_twice(spark, scratch)
    finally:
        spark.stop()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimisation so assertions are active.")
    start = Path.cwd()
    with TemporaryDirectory() as folder:
        try:
            check(Path(folder).resolve())
        finally:
            os.chdir(start)
