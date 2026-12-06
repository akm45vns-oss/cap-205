"""
Bayesian Knowledge Tracing (BKT) Module.

Implements the standard four-parameter Hidden Markov BKT model:
- P(L0): Initial mastery probability (default 0.20)
- P(T):  Learning transition probability (default 0.10)
- P(G):  Guess probability (default 0.20)
- P(S):  Slip probability (default 0.10)

Note: These are initial prototype parameters, not empirically fitted values.
They are kept configurable via BKTParameters.
"""

from dataclasses import dataclass

# Initial prototype BKT parameters (configurable)
DEFAULT_P_L0: float = 0.20
DEFAULT_P_T: float = 0.10
DEFAULT_P_G: float = 0.20
DEFAULT_P_S: float = 0.10

# Heuristic prototype thresholds for adaptive difficulty selection
DIFFICULTY_THRESHOLD_MEDIUM: float = 0.40
DIFFICULTY_THRESHOLD_HARD: float = 0.75


def clamp_probability(value: float) -> float:
    """Keep a probability safely within [0.0, 1.0]."""
    return max(0.0, min(1.0, float(value)))


@dataclass(frozen=True)
class BKTParameters:
    """Configurable container for the four standard BKT probabilities."""

    p_l0: float = DEFAULT_P_L0
    p_t: float = DEFAULT_P_T
    p_g: float = DEFAULT_P_G
    p_s: float = DEFAULT_P_S

    def __post_init__(self) -> None:
        validate_bkt_parameters(self)


def validate_bkt_parameters(params: BKTParameters) -> None:
    """Validate that all four BKT parameters lie within [0.0, 1.0]."""
    for name, val in (
        ("p_l0", params.p_l0),
        ("p_t", params.p_t),
        ("p_g", params.p_g),
        ("p_s", params.p_s),
    ):
        if not (0.0 <= val <= 1.0):
            raise ValueError(f"BKT parameter '{name}' must be between 0.0 and 1.0, got {val}")


def predict_correct_probability(
    prior_mastery: float,
    params: BKTParameters | None = None,
) -> float:
    """
    Calculate the predicted probability of a correct answer before observing it:
        P(correct) = P(L) * (1 - P(S)) + (1 - P(L)) * P(G)
    """
    cfg = params or BKTParameters()
    p = clamp_probability(prior_mastery)
    p_correct = (p * (1.0 - cfg.p_s)) + ((1.0 - p) * cfg.p_g)
    return clamp_probability(p_correct)


def update_mastery(
    prior_mastery: float,
    is_correct: bool,
    params: BKTParameters | None = None,
) -> float:
    """
    Update a student's topic mastery probability after observing one answer:

    1. Posterior mastery given observation:
       - If correct:
         posterior = (p * (1 - slip)) / ((p * (1 - slip)) + ((1 - p) * guess))
       - If incorrect:
         posterior = (p * slip) / ((p * slip) + ((1 - p) * (1 - guess)))

    2. Learning transition:
       new_mastery = posterior + ((1 - posterior) * transition)
    """
    cfg = params or BKTParameters()
    p = clamp_probability(prior_mastery)
    slip = cfg.p_s
    guess = cfg.p_g
    transition = cfg.p_t

    if is_correct:
        numerator = p * (1.0 - slip)
        denominator = numerator + ((1.0 - p) * guess)
    else:
        numerator = p * slip
        denominator = numerator + ((1.0 - p) * (1.0 - guess))

    # Guard against 0/0 in extreme parameter edge cases
    posterior = p if denominator <= 0.0 else clamp_probability(numerator / denominator)

    # Apply probability of transitioning from unmastered to mastered
    new_mastery = posterior + ((1.0 - posterior) * transition)
    return clamp_probability(new_mastery)


def recommend_difficulty(
    mastery_probability: float,
    medium_threshold: float = DIFFICULTY_THRESHOLD_MEDIUM,
    hard_threshold: float = DIFFICULTY_THRESHOLD_HARD,
) -> str:
    """
    Map estimated topic mastery to target question difficulty:
    - mastery < 0.40  -> 'easy'
    - 0.40 <= mastery < 0.75 -> 'medium'
    - mastery >= 0.75 -> 'hard'
    """
    p = clamp_probability(mastery_probability)
    if p < medium_threshold:
        return "easy"
    if p < hard_threshold:
        return "medium"
    return "hard"

