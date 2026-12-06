# Risk Prediction Explanation — OULAD Machine Learning Pipeline (Phase 5)

This document explains the Phase 5 academic at-risk prediction pipeline in simple technical English for undergraduate BCA viva preparation.

## 1. What Is Machine Learning Classification?
Classification predicts a discrete category (label) from numerical or categorical input features. Here, we perform **binary classification** to predict whether a student is likely to face an unsuccessful course outcome (`1 = At-Risk`) or succeed (`0 = Not At-Risk`).

## 2. Why OULAD Is Used
The **Open University Learning Analytics Dataset (OULAD)** is a widely used, publicly available educational dataset containing anonymised course registrations, Virtual Learning Environment (VLE) clickstreams, assessment deadlines, and student assessment scores across multiple modules.

## 3. Target Variable
From `studentInfo.csv` (`final_result`):
- **Positive Class (`1`, At Risk):** `Fail` or `Withdrawn`
- **Negative Class (`0`, Not At Risk):** `Pass` or `Distinction`

*Important:* This model estimates historical academic outcome patterns; it is not a judgment of a student's intelligence or potential.

## 4. Input Features (Day-60 Cutoff)
All features are computed strictly from activity recorded on or before **Day 60** of the course:
1. `total_vle_clicks_60d` — Total VLE clicks up to Day 60.
2. `active_vle_days_60d` — Distinct active VLE days up to Day 60.
3. `avg_daily_clicks_60d` — Average clicks per active day (`0` if 0 active days).
4. `days_since_last_activity_60d` — `60 - last_active_day` (`NaN` if no activity recorded by Day 60).
5. `assessments_submitted_60d` — Number of assessments submitted on or before Day 60.
6. `avg_assessment_score_60d` — Mean score (`0–100`) on assessments submitted by Day 60 (`NaN` if none submitted, avoiding falsely treating missing scores as zero).
7. `assessments_missed_due_60d` — Count of module assessments due on or before Day 60 that were not submitted by Day 60.

## 5. Data Preprocessing & Data Leakage Prevention
- **Early Withdrawal Exclusion:** Students whose `date_unregistration <= 60` are excluded from the prediction population because their outcome is already known at the Day-60 cutoff.
- **No Future Data:** Future VLE clicks (`date > 60`), late submissions (`date_submitted > 60`), `final_result`, and identifiers (`id_student`, `code_module`) are excluded from model inputs.
- **Grouped Train/Test Split (80/20):** `GroupShuffleSplit` groups by `id_student` so the same student never appears in both training and test splits.
- **Pipeline Isolation:** `SimpleImputer(strategy="median")` and `StandardScaler()` are fit strictly inside training folds and the training split—never on test data.

## 6. Models Compared
- **Logistic Regression:** An interpretable linear classifier scaled with `StandardScaler`, serving as our baseline.
- **Random Forest Classifier:** An ensemble of 100 decision trees (`max_depth=10`, `min_samples_leaf=5`, `random_state=42`) capable of capturing non-linear interactions.
- **Model Selection:** Selected using 5-fold student-grouped cross-validation (`GroupKFold`) on the training set only, then evaluated once on the untouched 20% held-out test set.

## 7. Actual Evaluation Metrics & Confusion Matrix (Held-Out Test Set: 5,289 Rows)
From `ml/results/oulad_evaluation.json` (trained on 21,064 rows, evaluated on 5,289 untouched rows; 23,983 unique students across 26,353 usable records):
- **Random Forest (Selected via 5-fold grouped CV ROC-AUC = `0.8128`):**
  - **Accuracy:** `73.87%` (`0.7387`)
  - **Precision:** `73.54%` (`0.7354`)
  - **Recall:** `58.57%` (`0.5857`)
  - **F1-Score:** `65.21%` (`0.6521`)
  - **ROC-AUC:** `0.7956`
  - **Confusion Matrix:** `TN = 2,612`, `FP = 466`, `FN = 916`, `TP = 1,295`
- **Logistic Regression (Baseline, CV ROC-AUC = `0.7966`):**
  - **Accuracy:** `71.58%` (`0.7158`), **Precision:** `73.05%`, **Recall:** `50.75%`, **F1-Score:** `59.89%`, **ROC-AUC:** `0.7763`
  - **Confusion Matrix:** `TN = 2,664`, `FP = 414`, `FN = 1,089`, `TP = 1,122`

Metric definitions:
- **Accuracy:** Overall fraction of correct predictions `(TP + TN) / Total`.
- **Precision:** Out of students flagged as At-Risk, how many actually failed/withdrew `TP / (TP + FP)`.
- **Recall:** Out of students who actually failed/withdrew, how many the model caught `TP / (TP + FN)`.
- **F1-Score:** Harmonic mean of Precision and Recall.
- **ROC-AUC:** Measures how well predicted probabilities separate At-Risk from Not At-Risk students across all thresholds (`0.5` = random, `1.0` = perfect).

## 8. Prediction Service & Thresholds
`backend/app/ml/risk_predictor.py` loads `ml/artifacts/oulad_risk_model.joblib`, validates the 7 Day-60 features, calls `predict_proba()`, and assigns illustrative categories:
- `< 0.40`: **Low Risk**
- `0.40` to `< 0.70`: **Moderate Risk**
- `>= 0.70`: **High Risk**

## 9. OULAD Model vs. Live Student Learning Support
OULAD records VLE clickstreams and module assignment scores; our platform currently records quiz attempts and BKT mastery. Because those features are incompatible, **we do not feed quiz attempts into the OULAD model**. Instead, `teacher/risk-alerts.html` separates:
- **Section A (OULAD ML Demo):** Runs the saved model on genuine anonymised held-out OULAD examples.
- **Section B (Live Platform Support):** Uses transparent rule-based indicators (low `<40%` mastery, low accuracy, repeated errors, or `"Insufficient data"` when `<3` attempts).

## 10. Model Limitations
- Probabilities are uncalibrated classifier outputs and illustrative thresholds are not clinically/institutionally validated.
- Model generalizes only to OULAD-style VLE/assessment features until sufficient longitudinal platform data is collected in future work.

