"""Run the offline pipeline on invented traces, then check the submitted weights."""

import argparse
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run_pipeline(work):
    rng = random.Random(479)
    raw = work / "raw"
    classes = work / "classes"
    classes.mkdir()
    experiments = []
    for subset in ("early", "late"):
        experiments.append({"test_name": subset, "subset": subset, "train": subset == "early"})
        for label, outgoing_probability in (("site-a", 0.25), ("site-b", 0.75)):
            for trace in range(1, 11):
                path = raw / label / subset / str(trace)
                path.mkdir(parents=True)
                directions = [1 if rng.random() < outgoing_probability else -1 for _ in range(200)]
                rows = (f"{i / 1000:.3f},{direction}\n" for i, direction in enumerate(directions))
                (path / "packets.csv").write_text("Time,Direction\n" + "".join(rows), encoding="ascii")

    env = {**os.environ, "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"}
    subprocess.run(
        [sys.executable, ROOT / "construct-class-directories.py",
         "--from-dataset-full", raw, "--output", classes],
        input="\n", text=True, cwd=work, env=env, check=True,
    )
    if len(list(classes.rglob("*.txt"))) != 40:
        raise RuntimeError("Expected 40 preprocessed traces.")

    tests = work / "tests.json"
    tests.write_text(json.dumps(experiments), encoding="utf-8")
    output = work / "results" / "plots"
    subprocess.run(
        [sys.executable, ROOT / "cnn.py", "--dataset-preprocessed", classes,
         "--output", output, "--tests-json", tests, "--epochs", "1", "--vector-length", "256"],
        cwd=work, env=env, check=True,
    )
    plots = list(output.glob("*.png"))
    if len(plots) != 10 or any(path.stat().st_size == 0 for path in plots):
        raise RuntimeError("Expected 10 nonempty plots from the two subsets.")
    print("PASS: 40 synthetic traces, 1 training epoch, 2 evaluated subsets, 10 plots.", flush=True)


def check_weights():
    from cnn import define_cnn_model, layers, tf

    examples = tf.constant([["1 2 2 1"], ["2 1 1 1"]])
    checkpoints = [
        ("2024-01-01", 15000, 60, 15),
        ("2026-08-04-archive", 25000, 30, 8),
        ("2026-08-04-direct-download", 25000, 30, 8),
    ]
    for subset, length, epochs, classes in checkpoints:
        name = f"{subset}-vector-len-{length}-epochs-{epochs}.weights.h5"
        vectorizer = layers.TextVectorization(output_sequence_length=length, vocabulary=["1", "2"])
        model = define_cnn_model(vectorizer, length, classes)
        model.load_weights(ROOT / "model-weights" / name)
        probabilities = model(examples, training=False)
        tf.debugging.assert_equal(tf.shape(probabilities), [2, classes])
        tf.debugging.assert_all_finite(probabilities, "Nonfinite checkpoint output")
        tf.debugging.assert_near(tf.reduce_sum(probabilities, axis=1), tf.ones(2))
        print(f"PASS: {name} returned two finite {classes}-class probability vectors.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tor-smoke-") as temp:
        run_pipeline(Path(temp))
    check_weights()


if __name__ == "__main__":
    main()
