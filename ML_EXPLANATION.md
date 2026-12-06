# Machine Learning Explanation — Bayesian Knowledge Tracing (Phase 4)

This document explains the adaptive learning and knowledge tracing components in simple technical English for undergraduate viva preparation.

## 1. What Is Bayesian Knowledge Tracing (BKT)?
Bayesian Knowledge Tracing is a Hidden Markov Model used in intelligent tutoring systems to estimate the probability that a student has mastered a specific topic (`mastery_probability` in `[0.0, 1.0]`) based on their sequence of right and wrong answers.

## 2. The Four Standard BKT Parameters
In `backend/app/ml/bkt.py`, we use configurable initial prototype parameters:
- **$P(L_0) = 0.20$ (Initial Mastery):** Probability the student already knows the topic before any attempts.
- **$P(T) = 0.10$ (Transition / Learning):** Probability that an unmastered student learns the topic after an opportunity to practice.
- **$P(G) = 0.20$ (Guess):** Probability that an unmastered student guesses the correct answer.
- **$P(S) = 0.10$ (Slip):** Probability that a mastered student makes a careless mistake.

## 3. The Mathematical Formulas
Given prior mastery $p$:
- **After a Correct Answer:**
  $$\text{posterior} = \frac{p(1 - S)}{p(1 - S) + (1 - p)G}$$
- **After an Incorrect Answer:**
  $$\text{posterior} = \frac{pS}{pS + (1 - p)(1 - G)}$$
- **Learning Transition (applied after posterior):**
  $$p_{\text{new}} = \text{posterior} + (1 - \text{posterior}) \cdot T$$
- **Predicted Correctness (before observing an answer):**
  $$P(\text{correct}) = p(1 - S) + (1 - p)G$$

## 4. How Mastery Changes After an Answer
For example, starting at $p = 0.20$:
- A **correct** answer raises mastery from `20%` to `57.65%` (`0.5765`).
- An **incorrect** answer lowers mastery from `20%` to `12.73%` (`0.1273`).

## 5. How Adaptive Difficulty Works
After each answer updates mastery in SQLite, `recommend_difficulty(mastery)` selects the next question's target difficulty:
- **Mastery < 40% (`0.40`):** `easy`
- **40% ≤ Mastery < 75% (`0.75`):** `medium`
- **Mastery ≥ 75% (`0.75`):** `hard`

If no question exists at the target difficulty, the engine falls back to the nearest available difficulty and explains the fallback.

## 6. How Personalised Recommendations Work
`backend/app/services/recommendations.py` prioritises topics in this order:
1. Attempted topics with low estimated mastery (`< 40%`).
2. Unattempted topics needing an initial assessment.
3. Moderate-mastery topics (`40%` to `< 75%`).
4. Strong topics (`>= 75%`).

## 7. Difference Between Mastery and Quiz Accuracy
- **Quiz Accuracy** is simply `correct_attempts / total_attempts` (e.g., 3/5 = 60%).
- **Estimated Mastery** is a Bayesian probability that accounts for guessing, slipping, and learning over time — recent answers and consistent streaks influence mastery differently from raw accuracy.

## 8. Limitations of Initial Parameters
- $P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$ and the `0.40` / `0.75` thresholds are heuristic prototype choices, not empirically fitted on a large dataset.
- Because parameters are fixed rather than fitted per skill (e.g., via Expectation-Maximization), the offline ASSISTments ROC-AUC (`0.6783`) is **below the original `0.75` synopsis target**. Fitting per-topic parameters is documented as future work.

## 9. Mathematical Testing vs. Offline Dataset Evaluation
- **Mathematical Testing** (`test_bkt_and_adaptive.py`, `evaluate_bkt.py`) verifies our equations against exact hand-calculated values and boundary checks.
- **Offline Dataset Evaluation** (`ml/scripts/evaluate_bkt.py`) evaluated our fixed prototype parameters ($P(L_0)=0.20, P(T)=0.10, P(G)=0.20, P(S)=0.10$) without fitting on evaluation data across **251,405** chronological attempts (`4,151` students, `101` skills) in `assistments_2009_2010.csv`, achieving **ROC-AUC = 0.6783** and **Brier Score = 0.2226** (`ml/results/bkt_assistments_evaluation.json`).

