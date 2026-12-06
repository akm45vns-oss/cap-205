r"""
OULAD At-Risk Student Prediction Pipeline (Phase 5).

Trains and compares Logistic Regression and Random Forest classifiers using
only early-course data up to Day 60 (to prevent data leakage), with a student-grouped
80/20 train/test split and 5-fold grouped cross-validation for model selection.

Outputs:
- ml/artifacts/oulad_risk_model.joblib
- ml/results/oulad_evaluation.json
- ml/results/oulad_demo_examples.json
- ml/results/confusion_matrix.png
- ml/results/roc_curve.png
- ml/results/feature_importance.png

Run from repository root:
    $env:PYTHONPATH="backend"; .\.venv\Scripts\python.exe ml\scripts\train_oulad.py
"""

import json
import time
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CUTOFF_DAY = 60
RANDOM_SEED = 42

FEATURE_COLUMNS = [
    "total_vle_clicks_60d",
    "active_vle_days_60d",
    "avg_daily_clicks_60d",
    "days_since_last_activity_60d",
    "assessments_submitted_60d",
    "avg_assessment_score_60d",
    "assessments_missed_due_60d",
]

FEATURE_DESCRIPTIONS = {
    "total_vle_clicks_60d": "Total VLE interaction clicks recorded on or before Day 60.",
    "active_vle_days_60d": "Number of distinct days with VLE activity up to Day 60.",
    "avg_daily_clicks_60d": "Mean VLE clicks per active learning day up to Day 60 (0 if no active days).",
    "days_since_last_activity_60d": "Days elapsed between most recent VLE activity (<= Day 60) and Day 60 (NaN if none).",
    "assessments_submitted_60d": "Number of assessments submitted on or before Day 60.",
    "avg_assessment_score_60d": "Mean score (0-100) across assessments submitted by Day 60 (NaN if none submitted).",
    "assessments_missed_due_60d": "Number of module assessments due on or before Day 60 not submitted by Day 60.",
}

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "ml" / "data" / "oulad"
ARTIFACTS_DIR = ROOT_DIR / "ml" / "artifacts"
RESULTS_DIR = ROOT_DIR / "ml" / "results"


def load_and_engineer_features(data_dir: Path) -> tuple[pd.DataFrame, dict]:
    """
    Load OULAD CSVs, exclude early withdrawals (<= Day 60),
    and engineer leakage-safe Day-60 features.
    """
    required = [
        "studentInfo.csv",
        "studentRegistration.csv",
        "assessments.csv",
        "studentAssessment.csv",
        "studentVle.csv",
    ]
    for fname in required:
        if not (data_dir / fname).exists():
            raise FileNotFoundError(f"Missing required OULAD file: {data_dir / fname}")

    student_info = pd.read_csv(
        data_dir / "studentInfo.csv",
        usecols=["code_module", "code_presentation", "id_student", "final_result"],
        na_values=["?", ""],
    )
    student_reg = pd.read_csv(
        data_dir / "studentRegistration.csv",
        usecols=["code_module", "code_presentation", "id_student", "date_registration", "date_unregistration"],
        na_values=["?", ""],
    )
    student_reg["date_registration"] = pd.to_numeric(student_reg["date_registration"], errors="coerce")
    student_reg["date_unregistration"] = pd.to_numeric(student_reg["date_unregistration"], errors="coerce")

    assessments = pd.read_csv(
        data_dir / "assessments.csv",
        usecols=["id_assessment", "code_module", "code_presentation", "assessment_type", "date"],
        na_values=["?", ""],
    )
    assessments["date"] = pd.to_numeric(assessments["date"], errors="coerce")

    student_ass = pd.read_csv(
        data_dir / "studentAssessment.csv",
        usecols=["id_assessment", "id_student", "date_submitted", "score"],
        na_values=["?", ""],
    )
    student_ass["date_submitted"] = pd.to_numeric(student_ass["date_submitted"], errors="coerce")
    student_ass["score"] = pd.to_numeric(student_ass["score"], errors="coerce")

    raw_rows = len(student_info)

    # Merge enrollment & registration dates
    base = student_info.merge(
        student_reg,
        on=["code_module", "code_presentation", "id_student"],
        how="left",
    )

    # Keep only valid final_result values
    base = base[base["final_result"].isin(["Pass", "Distinction", "Fail", "Withdrawn"])].copy()

    # Leakage-safe cohort filtering: exclude students who already withdrew on or before Day 60
    withdrew_early = base["date_unregistration"].notna() & (base["date_unregistration"] <= CUTOFF_DAY)
    excluded_early_count = int(withdrew_early.sum())
    base = base[~withdrew_early].copy()

    # Exclude students who registered after Day 60 (if any)
    late_reg = base["date_registration"].notna() & (base["date_registration"] > CUTOFF_DAY)
    base = base[~late_reg].copy()

    # Binary target: Fail or Withdrawn = 1 (at risk), Pass or Distinction = 0 (not at risk)
    base["at_risk"] = base["final_result"].isin(["Fail", "Withdrawn"]).astype(int)

    # 1. VLE interactions strictly <= Day 60 (chunked read to keep memory usage modest)
    vle_chunks = []
    for chunk in pd.read_csv(
        data_dir / "studentVle.csv",
        usecols=["code_module", "code_presentation", "id_student", "date", "sum_click"],
        na_values=["?", ""],
        chunksize=500_000,
    ):
        chunk["date"] = pd.to_numeric(chunk["date"], errors="coerce")
        chunk["sum_click"] = pd.to_numeric(chunk["sum_click"], errors="coerce")
        early = chunk[chunk["date"].notna() & (chunk["date"] <= CUTOFF_DAY)]
        if not early.empty:
            vle_chunks.append(early)

    if vle_chunks:
        vle_early = pd.concat(vle_chunks, ignore_index=True)
        # Aggregate per student-module-presentation and day first to count distinct active days cleanly
        vle_daily = (
            vle_early.groupby(["code_module", "code_presentation", "id_student", "date"], as_index=False)[
                "sum_click"
            ]
            .sum()
        )
        vle_agg = (
            vle_daily.groupby(["code_module", "code_presentation", "id_student"], as_index=False)
            .agg(
                total_vle_clicks_60d=("sum_click", "sum"),
                active_vle_days_60d=("date", "nunique"),
                last_vle_day=("date", "max"),
            )
        )
    else:
        vle_agg = pd.DataFrame(
            columns=[
                "code_module",
                "code_presentation",
                "id_student",
                "total_vle_clicks_60d",
                "active_vle_days_60d",
                "last_vle_day",
            ]
        )

    base = base.merge(
        vle_agg, on=["code_module", "code_presentation", "id_student"], how="left"
    )
    base["total_vle_clicks_60d"] = base["total_vle_clicks_60d"].fillna(0.0)
    base["active_vle_days_60d"] = base["active_vle_days_60d"].fillna(0).astype(int)
    base["avg_daily_clicks_60d"] = np.where(
        base["active_vle_days_60d"] > 0,
        base["total_vle_clicks_60d"] / base["active_vle_days_60d"],
        0.0,
    )
    # Keep NaN when no VLE activity occurred by Day 60 (handled by SimpleImputer in pipeline)
    base["days_since_last_activity_60d"] = np.where(
        base["last_vle_day"].notna(),
        CUTOFF_DAY - base["last_vle_day"],
        np.nan,
    )

    # 2. Assessments submitted strictly <= Day 60
    ass_merged = student_ass.merge(assessments, on="id_assessment", how="inner")
    ass_merged["score"] = pd.to_numeric(ass_merged["score"], errors="coerce")
    ass_early = ass_merged[ass_merged["date_submitted"] <= CUTOFF_DAY].copy()

    ass_agg = (
        ass_early.groupby(["code_module", "code_presentation", "id_student"], as_index=False)
        .agg(
            assessments_submitted_60d=("id_assessment", "nunique"),
            avg_assessment_score_60d=("score", "mean"),
        )
    )
    base = base.merge(
        ass_agg, on=["code_module", "code_presentation", "id_student"], how="left"
    )
    base["assessments_submitted_60d"] = base["assessments_submitted_60d"].fillna(0).astype(int)
    # Note: avg_assessment_score_60d intentionally remains NaN when assessments_submitted_60d == 0

    # 3. Assessments due on or before Day 60 that were missed by Day 60
    due_60 = assessments[assessments["date"].notna() & (assessments["date"] <= CUTOFF_DAY)]
    due_counts = (
        due_60.groupby(["code_module", "code_presentation"], as_index=False)
        .agg(total_due_60d=("id_assessment", "nunique"))
    )
    due_submitted = (
        ass_early[ass_early["id_assessment"].isin(due_60["id_assessment"])]
        .groupby(["code_module", "code_presentation", "id_student"], as_index=False)
        .agg(submitted_due_60d=("id_assessment", "nunique"))
    )

    base = base.merge(due_counts, on=["code_module", "code_presentation"], how="left")
    base = base.merge(
        due_submitted, on=["code_module", "code_presentation", "id_student"], how="left"
    )
    base["total_due_60d"] = base["total_due_60d"].fillna(0).astype(int)
    base["submitted_due_60d"] = base["submitted_due_60d"].fillna(0).astype(int)
    base["assessments_missed_due_60d"] = (
        base["total_due_60d"] - base["submitted_due_60d"]
    ).clip(lower=0)

    metadata = {
        "raw_student_info_rows": int(raw_rows),
        "excluded_withdrew_by_cutoff": excluded_early_count,
        "final_usable_rows": int(len(base)),
        "unique_students": int(base["id_student"].nunique()),
        "missing_values_in_features": {
            col: int(base[col].isna().sum()) for col in FEATURE_COLUMNS
        },
        "class_distribution": {
            "not_at_risk_0": int((base["at_risk"] == 0).sum()),
            "at_risk_1": int((base["at_risk"] == 1).sum()),
        },
    }
    return base, metadata


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray) -> dict:
    """Compute binary classification metrics with at-risk (1) as the positive class."""
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "confusion_matrix": cm.tolist(),
    }


def save_plots(
    results_dir: Path,
    selected_name: str,
    selected_metrics: dict,
    y_test: np.ndarray,
    probs_dict: dict[str, np.ndarray],
    rf_pipeline: Pipeline,
) -> None:
    """Save confusion matrix, ROC curves, and feature importance charts."""
    results_dir.mkdir(parents=True, exist_ok=True)

    # 1. Confusion Matrix
    cm = np.array(selected_metrics["confusion_matrix"])
    fig, ax = plt.subplots(figsize=(5, 4))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1])
    ax.set_yticks([0, 1])
    ax.set_xticklabels(["Not At-Risk (0)", "At-Risk (1)"])
    ax.set_yticklabels(["Not At-Risk (0)", "At-Risk (1)"])
    ax.set_xlabel("Predicted Label")
    ax.set_ylabel("Actual Label")
    ax.set_title(f"Confusion Matrix ({selected_name})")
    for i in range(2):
        for j in range(2):
            ax.text(
                j,
                i,
                str(cm[i, j]),
                ha="center",
                va="center",
                color="white" if cm[i, j] > cm.max() / 2 else "#0b1f3a",
                fontweight="bold",
            )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(results_dir / "confusion_matrix.png", dpi=150)
    plt.close(fig)

    # 2. ROC Curve Comparison
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for name, prob in probs_dict.items():
        fpr, tpr, _ = roc_curve(y_test, prob)
        auc_val = roc_auc_score(y_test, prob)
        ax.plot(fpr, tpr, label=f"{name} (AUC = {auc_val:.4f})", linewidth=2)
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray", label="Random Baseline (0.50)")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate (Recall)")
    ax.set_title("ROC Curve — OULAD Day-60 Risk Prediction")
    ax.legend(loc="lower right")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(results_dir / "roc_curve.png", dpi=150)
    plt.close(fig)

    # 3. Random Forest Feature Importance
    rf_clf = rf_pipeline.named_steps["classifier"]
    importances = rf_clf.feature_importances_
    order = np.argsort(importances)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.barh([FEATURE_COLUMNS[i] for i in order], importances[order], color="#1b3f72")
    ax.set_xlabel("Relative Importance (Gini)")
    ax.set_title("Feature Importance — Random Forest (OULAD Day 60)")
    fig.tight_layout()
    fig.savefig(results_dir / "feature_importance.png", dpi=150)
    plt.close(fig)


def build_demo_examples(
    test_df: pd.DataFrame,
    probs: np.ndarray,
    selected_model_name: str,
) -> list[dict]:
    """Select genuine anonymised held-out examples across Low, Moderate, and High risk."""
    work = test_df.copy()
    work["pred_prob"] = probs

    def bucket(p: float) -> str:
        if p < 0.40:
            return "Low Risk"
        if p < 0.70:
            return "Moderate Risk"
        return "High Risk"

    work["risk_category"] = work["pred_prob"].apply(bucket)

    examples = []
    idx = 1
    for cat in ("High Risk", "Moderate Risk", "Low Risk"):
        subset = work[work["risk_category"] == cat].head(4)
        for _, row in subset.iterrows():
            features = {}
            for col in FEATURE_COLUMNS:
                val = row[col]
                features[col] = None if pd.isna(val) else round(float(val), 2)

            examples.append(
                {
                    "example_id": f"OULAD-TEST-{idx:02d}",
                    "label": f"Held-out Research Example #{idx} ({cat})",
                    "module_presentation": f"{row['code_module']} / {row['code_presentation']}",
                    "features": features,
                    "predicted_risk_probability": round(float(row["pred_prob"]), 4),
                    "predicted_risk_category": cat,
                    "actual_final_result": row["final_result"],
                    "actual_at_risk_label": int(row["at_risk"]),
                    "model_name": selected_model_name,
                }
            )
            idx += 1
    return examples


def train_and_evaluate() -> None:
    start_time = time.time()
    print(f"Loading and engineering OULAD features (cutoff = Day {CUTOFF_DAY})...")
    df, dataset_meta = load_and_engineer_features(DATA_DIR)
    print(f"Dataset summary: {dataset_meta}")

    X = df[FEATURE_COLUMNS]
    y = df["at_risk"].values
    groups = df["id_student"].values

    # Grouped 80/20 split by student identifier so no student appears in both splits
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_SEED)
    train_idx, test_idx = next(splitter.split(X, y, groups=groups))

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]
    groups_train = groups[train_idx]

    # Pipelines fit imputer/scaler strictly inside training folds & training split
    lr_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000, random_state=RANDOM_SEED)),
        ]
    )
    rf_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=100,
                    max_depth=10,
                    min_samples_leaf=5,
                    random_state=RANDOM_SEED,
                    n_jobs=-1,
                ),
            ),
        ]
    )

    # 5-fold grouped cross-validation on training set only for model selection
    gkf = GroupKFold(n_splits=5)
    lr_cv_auc = float(
        np.mean(cross_val_score(lr_pipeline, X_train, y_train, groups=groups_train, cv=gkf, scoring="roc_auc"))
    )
    rf_cv_auc = float(
        np.mean(cross_val_score(rf_pipeline, X_train, y_train, groups=groups_train, cv=gkf, scoring="roc_auc"))
    )
    print(f"5-fold Grouped CV ROC-AUC -> Logistic Regression: {lr_cv_auc:.4f} | Random Forest: {rf_cv_auc:.4f}")

    # Fit both pipelines on full training split
    lr_pipeline.fit(X_train, y_train)
    rf_pipeline.fit(X_train, y_train)

    # Evaluate once on untouched held-out test set
    lr_prob = lr_pipeline.predict_proba(X_test)[:, 1]
    lr_pred = lr_pipeline.predict(X_test)
    lr_test_metrics = compute_metrics(y_test, lr_pred, lr_prob)

    rf_prob = rf_pipeline.predict_proba(X_test)[:, 1]
    rf_pred = rf_pipeline.predict(X_test)
    rf_test_metrics = compute_metrics(y_test, rf_pred, rf_prob)

    # Select preferred model strictly via training CV ROC-AUC
    if rf_cv_auc >= lr_cv_auc:
        selected_name = "Random Forest"
        selected_pipeline = rf_pipeline
        selected_metrics = rf_test_metrics
        selected_probs = rf_prob
    else:
        selected_name = "Logistic Regression"
        selected_pipeline = lr_pipeline
        selected_metrics = lr_test_metrics
        selected_probs = lr_prob

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    artifact_payload = {
        "model_name": selected_name,
        "pipeline": selected_pipeline,
        "feature_columns": FEATURE_COLUMNS,
        "cutoff_day": CUTOFF_DAY,
        "risk_thresholds": {"low_max": 0.40, "moderate_max": 0.70},
    }
    model_path = ARTIFACTS_DIR / "oulad_risk_model.joblib"
    joblib.dump(artifact_payload, model_path)

    duration_sec = round(time.time() - start_time, 2)

    save_plots(
        RESULTS_DIR,
        selected_name,
        selected_metrics,
        y_test,
        {"Logistic Regression": lr_prob, "Random Forest": rf_prob},
        rf_pipeline,
    )

    demo_examples = build_demo_examples(df.iloc[test_idx], selected_probs, selected_name)
    with open(RESULTS_DIR / "oulad_demo_examples.json", "w", encoding="utf-8") as f:
        json.dump(demo_examples, f, indent=2)

    evaluation_report = {
        "dataset": "Open University Learning Analytics Dataset (OULAD)",
        "prediction_cutoff_days": CUTOFF_DAY,
        "random_seed": RANDOM_SEED,
        "target_definition": "1 = Fail or Withdrawn (at risk); 0 = Pass or Distinction (not at risk)",
        "dataset_summary": dataset_meta,
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "train_class_distribution": {
            "not_at_risk_0": int((y_train == 0).sum()),
            "at_risk_1": int((y_train == 1).sum()),
        },
        "test_class_distribution": {
            "not_at_risk_0": int((y_test == 0).sum()),
            "at_risk_1": int((y_test == 1).sum()),
        },
        "selected_features": FEATURE_COLUMNS,
        "feature_descriptions": FEATURE_DESCRIPTIONS,
        "cv_roc_auc": {
            "logistic_regression": round(lr_cv_auc, 4),
            "random_forest": round(rf_cv_auc, 4),
        },
        "test_metrics": {
            "logistic_regression": lr_test_metrics,
            "random_forest": rf_test_metrics,
        },
        "selected_model": selected_name,
        "selection_criterion": "Highest 5-fold student-grouped CV ROC-AUC on training set",
        "training_duration_seconds": duration_sec,
        "artifact_path": str(model_path.relative_to(ROOT_DIR).as_posix()),
    }

    with open(RESULTS_DIR / "oulad_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(evaluation_report, f, indent=2)

    print("\n--- Evaluation Complete ---")
    print(f"Selected Model: {selected_name} (CV AUC: LR={lr_cv_auc:.4f}, RF={rf_cv_auc:.4f})")
    print(f"Held-out Test Logistic Regression: {lr_test_metrics}")
    print(f"Held-out Test Random Forest:       {rf_test_metrics}")
    print(f"Saved model to {model_path}")
    print(f"Saved metrics & charts to {RESULTS_DIR}")


if __name__ == "__main__":
    train_and_evaluate()
