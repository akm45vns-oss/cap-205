r"""
Reproducible Bayesian Knowledge Tracing (BKT) Evaluation Script.

Demonstrates:
1. Mathematical verification on illustrative correct & incorrect sequences.
2. Pre-observation correctness predictions P(correct).
3. Probability range checks [0.0, 1.0].
4. Offline evaluation on ASSISTments 2009-2010 question-level sequences
   (if ml/data/assistments_2009_2010.csv is present), reporting ROC-AUC & Brier score
   using fixed prototype BKT parameters (no fitting on evaluation data).

Run from repository root:
    $env:PYTHONPATH="backend"; .\.venv\Scripts\python.exe ml\scripts\evaluate_bkt.py
"""

import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from app.ml.bkt import (
    BKTParameters,
    predict_correct_probability,
    recommend_difficulty,
    update_mastery,
)


def run_illustrative_sequence(name: str, responses: list[bool], params: BKTParameters) -> None:
    """Run BKT step-by-step on an illustrative response sequence."""
    print(f"\n--- {name} ---")
    mastery = params.p_l0
    print(f"Initial Mastery P(L0): {mastery:.4f} | Next Difficulty: {recommend_difficulty(mastery)}")

    for step, is_correct in enumerate(responses, start=1):
        p_corr = predict_correct_probability(mastery, params)
        new_mastery = update_mastery(mastery, is_correct=is_correct, params=params)
        assert 0.0 <= p_corr <= 1.0, "Predicted correctness out of range"
        assert 0.0 <= new_mastery <= 1.0, "Updated mastery out of range"

        outcome = "Correct  " if is_correct else "Incorrect"
        print(
            f"Step {step}: {outcome} | P(correct before)={p_corr:.4f} | "
            f"Mastery: {mastery:.4f} -> {new_mastery:.4f} | "
            f"Next Difficulty: {recommend_difficulty(new_mastery)}"
        )
        mastery = new_mastery


def evaluate_offline_assistments(params: BKTParameters) -> None:
    """Evaluate fixed prototype BKT parameters on ASSISTments chronological sequences."""
    root_dir = Path(__file__).resolve().parents[2]
    data_dir = root_dir / "ml" / "data"
    results_dir = root_dir / "ml" / "results"
    candidates = sorted(data_dir.glob("*assistment*.csv")) if data_dir.exists() else []

    print("\n--- Offline ASSISTments Dataset Evaluation ---")
    if not candidates:
        print(
            "STATUS: PENDING — No local ASSISTments question-level CSV found in ml/data/.\n"
            "No ROC-AUC or Brier score is fabricated."
        )
        return

    csv_path = candidates[0]
    print(f"Loading {csv_path.name} ...")
    df = pd.read_csv(
        csv_path,
        usecols=["order_id", "user_id", "skill_name", "correct", "original"],
        low_memory=False,
    )
    # Keep original main problems with valid skill_name and binary correctness (0/1)
    df = df[df["skill_name"].notna() & df["correct"].isin([0, 1])].copy()
    if "original" in df.columns:
        df = df[df["original"] == 1].copy()

    df = df.sort_values(["user_id", "skill_name", "order_id"])

    y_true = []
    y_prob = []
    current_key = None
    mastery = params.p_l0

    for uid, skill, corr in zip(df["user_id"], df["skill_name"], df["correct"]):
        key = (uid, skill)
        if key != current_key:
            current_key = key
            mastery = params.p_l0

        p_pred = predict_correct_probability(mastery, params)
        y_true.append(int(corr))
        y_prob.append(float(p_pred))
        mastery = update_mastery(mastery, is_correct=bool(corr), params=params)

    auc = round(float(roc_auc_score(y_true, y_prob)), 4)
    brier = round(float(brier_score_loss(y_true, y_prob)), 4)
    unique_students = int(df["user_id"].nunique())
    unique_skills = int(df["skill_name"].nunique())

    report = {
        "dataset": csv_path.name,
        "parameters": {
            "p_l0": params.p_l0,
            "p_t": params.p_t,
            "p_g": params.p_g,
            "p_s": params.p_s,
            "note": "Fixed prototype parameters (not fitted on evaluation data).",
        },
        "total_interactions_evaluated": len(y_true),
        "unique_students": unique_students,
        "unique_skills": unique_skills,
        "roc_auc": auc,
        "brier_score": brier,
    }
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path = results_dir / "bkt_assistments_evaluation.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(
        f"Evaluated {len(y_true)} chronological attempts across {unique_students} students "
        f"and {unique_skills} skills.\n"
        f"ROC-AUC: {auc} | Brier Score: {brier}\n"
        f"Saved report to {out_path}"
    )


if __name__ == "__main__":
    params = BKTParameters()
    run_illustrative_sequence(
        "Sequence A: Consistent Correct Answers",
        [True, True, True, True, True],
        params,
    )
    run_illustrative_sequence(
        "Sequence B: Struggle Then Recovery",
        [False, False, True, True, True],
        params,
    )
    evaluate_offline_assistments(params)
