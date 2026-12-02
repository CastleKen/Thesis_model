# model_engine.py
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

OBJECTIVE_COLS = [
    "q19_otp_scam_action",
    "q20_before_confirming_transfer",
    "q21_why_check_dfs_fees",
    "q22_safest_online_access",
    "q23_phishing_link_action",
    "q24_before_online_loan_bnpl",
    "q25_why_review_tx_history",
]

PERCEIVED_COLS = [
    "q11_understand_how_dfs_work",
    "q12_know_check_tx_and_balance",
    "q13_understand_dfs_fees",
    "q14_know_protect_info",
    "q15_recognize_suspicious_scams",
    "q16_understand_online_loan_risks",
    "q17_can_compare_dfs",
    "q18_understand_check_tx_details",
]

HABIT_COLS = [
    "q26_prepare_budget",
    "q27_monitor_expenses",
    "q28_save_before_spending",
    "q29_compare_prices",
    "q30_consider_affordability",
    "q31_avoid_unnecessary_purchases",
    "q32_review_tx_history",
    "q33_check_tx_details",
    "q34_check_available_balance",
    "q35_keep_credentials_private",
    "q36_verify_suspicious_requests",
    "q37_check_loan_repayment_terms",
    "q38_pay_loans_on_time",
    "q39_adjust_spending",
    "q40_save_for_emergencies",
    "q41_track_dfs_money_flow",
    "q42_decisions_based_on_needs",
]

DEFAULT_PERSONAS = {
    0: {
        "name": "Disciplined Digital Savers",
        "summary": "High-confidence, frequent DFS users with active digital saving habits, impulse control, and strong financial literacy.",
    },
    1: {
        "name": "Credit-Open Active Spenders",
        "summary": "Frequent DFS users open to BNPL or digital credit services who maintain moderate-to-good literacy scores.",
    },
    2: {
        "name": "At-Risk Novices",
        "summary": "Lower DFS engagement and confidence with unplanned spending or financial struggles; primary target for literacy support.",
    },
}


def load_artifacts() -> dict[str, Any]:
    """Load both exported .joblib artifacts and cohort medians."""
    clf_artifact = joblib.load(MODELS_DIR / "dfl_classifier_pipeline.joblib")
    km_artifact = joblib.load(MODELS_DIR / "persona_kmeans_pipeline.joblib")

    medians = {}
    encoded_csv = PROCESSED_DIR / "psu_financial_literacy_encoded.csv"
    if encoded_csv.exists():
        df_ref = pd.read_csv(encoded_csv)
        medians = df_ref.drop(columns=["dfl_score", "dfl_class"], errors="ignore").median().to_dict()

    threshold = clf_artifact.get("decision_threshold")
    if threshold is None:
        threshold = clf_artifact.get("threshold", 0.30)

    return {
        "clf_pipe": clf_artifact.get("pipeline") or clf_artifact.get("model"),
        "clf_features": list(clf_artifact["feature_columns"]),
        "clf_threshold": float(threshold),
        "clf_name": clf_artifact.get("model_name", "LR - In-Fold SMOTE"),
        "km_pipe": km_artifact.get("pipeline") or km_artifact.get("model"),
        "km_features": list(km_artifact["feature_columns"]),
        "persona_mapping": km_artifact.get("persona_mapping", DEFAULT_PERSONAS),
        "medians": medians,
    }


def add_anti_inflation_features(row: dict[str, Any]) -> dict[str, Any]:
    """Mirror Cell 5B of Notebook 02 so live kiosk inputs generate identical bounded & composite features."""
    enriched = dict(row)

    # 1. q07 DFS Platforms: capped legitimate breadth + asset/credit flags
    legit_platforms = [
        "q07_ewallets",
        "q07_mobile_banking",
        "q07_online_banking_web",
        "q07_online_payment",
        "q07_digital_savings_inv",
    ]
    enriched["q07_platform_breadth"] = round(
        min(sum(float(enriched.get(c, 0)) for c in legit_platforms), 3.0) / 3.0, 4
    )
    enriched["q07_has_savings_inv"] = int(enriched.get("q07_digital_savings_inv", 0) == 1)
    enriched["q07_has_credit_app"] = int(
        (enriched.get("q07_bnpl", 0) == 1) or (enriched.get("q07_online_lending", 0) == 1)
    )

    # 2. q09 DFS Purposes: capped functional breadth + asset-building & borrowing flags
    functional_uses = [
        "q09_send_receive",
        "q09_pay_bills",
        "q09_buy_goods",
        "q09_receive_allowance",
        "q09_transfer_accounts",
    ]
    enriched["q09_utility_breadth"] = round(
        min(sum(float(enriched.get(c, 0)) for c in functional_uses), 3.0) / 3.0, 4
    )
    enriched["q09_asset_building"] = int(
        (enriched.get("q09_save_money", 0) == 1) or (enriched.get("q09_check_balance", 0) == 1)
    )
    enriched["q09_borrowing_use"] = int(enriched.get("q09_borrow_installment", 0) == 1)

    # 3. q45 Money Approach: independent binary presence flags
    enriched["q45_has_saving_plan"] = int(
        (enriched.get("q45_save", 0) == 1) or (enriched.get("q45_divide_planned", 0) == 1)
    )
    enriched["q45_impulsive_approach"] = int(
        (enriched.get("q45_wants", 0) == 1) or (enriched.get("q45_no_approach", 0) == 1)
    )

    # 4. q46 Spending Influences: protective focus (0/1) & capped impulse exposure [0, 1]
    enriched["q46_needs_budget_focus"] = int(
        (enriched.get("q46_personal_needs", 0) == 1)
        or (enriched.get("q46_available_budget", 0) == 1)
        or (enriched.get("q46_family_needs", 0) == 1)
    )
    impulse_cols = [
        "q46_friends_social",
        "q46_online_ads",
        "q46_discounts_promos",
        "q46_digital_convenience",
    ]
    enriched["q46_impulse_exposure"] = round(
        min(sum(float(enriched.get(c, 0)) for c in impulse_cols), 2.0) / 2.0, 4
    )

    # 5. q47 Financial Challenges: behavioral & knowledge struggle flags
    enriched["q47_habit_struggle"] = int(
        (enriched.get("q47_diff_saving", 0) == 1)
        or (enriched.get("q47_diff_budgeting", 0) == 1)
        or (enriched.get("q47_impulse_buying", 0) == 1)
    )
    enriched["q47_knowledge_struggle"] = int(
        (enriched.get("q47_limited_dfs_knowledge", 0) == 1)
        or (enriched.get("q47_diff_fees_terms", 0) == 1)
    )

    # 6. Continuous Domain Composite Indices (matches Notebook 02 Cell 5B)
    freq_norm = (float(enriched.get("q08_dfs_usage_frequency", 3)) - 1.0) / 4.0
    dur_norm = float(enriched.get("q10_dfs_usage_duration", 2)) / 4.0
    enriched["dfs_engagement_score"] = round(
        (freq_norm + dur_norm + enriched["q07_platform_breadth"]) / 3.0, 4
    )

    credit_openness = max(
        float(enriched.get("q43_likelihood_use_bnpl", 0)),
        float(enriched.get("q44_likelihood_use_loan", 0)),
    ) / 5.0
    enriched["fin_vulnerability_score"] = round(
        (
            enriched["q45_impulsive_approach"]
            + enriched["q46_impulse_exposure"]
            + enriched["q47_habit_struggle"]
            + enriched["q07_has_credit_app"]
            + credit_openness
        ) / 5.0,
        4,
    )

    enriched["saving_planning_score"] = round(
        (
            enriched["q07_has_savings_inv"]
            + enriched["q09_asset_building"]
            + enriched["q45_has_saving_plan"]
        ) / 3.0,
        4,
    )

    conf_norm = (float(enriched.get("q48_confidence_managing_dfs", 3)) - 1.0) / 4.0
    enriched["confidence_struggle_gap"] = round(conf_norm - enriched["q47_knowledge_struggle"], 4)

    return enriched


def compute_oecd_score(row: dict[str, Any]) -> dict[str, float] | None:
    """Compute the equal-weighted OECD/INFE 0-100 composite score if q11-q42 are present."""
    required = OBJECTIVE_COLS + PERCEIVED_COLS + HABIT_COLS
    if not all(col in row for col in required):
        return None

    obj_score = (sum(float(row[c]) for c in OBJECTIVE_COLS) / len(OBJECTIVE_COLS)) * 100.0
    perc_mean = np.mean([float(row[c]) for c in PERCEIVED_COLS])
    perc_score = ((perc_mean - 1.0) / 4.0) * 100.0
    habit_mean = np.mean([float(row[c]) for c in HABIT_COLS])
    habit_score = ((habit_mean - 1.0) / 4.0) * 100.0

    composite = round((obj_score + perc_score + habit_score) / 3.0, 2)
    return {
        "dfl_score": composite,
        "objective_score": round(obj_score, 1),
        "perceived_score": round(perc_score, 1),
        "habit_score": round(habit_score, 1),
    }


def match_apriori_patterns(row: dict[str, Any], cluster_id: int, persona_name: str = "") -> list[str]:
    """Return human-readable Apriori behavioral patterns triggered by the student's responses."""
    matched: list[str] = []

    if row.get("q07_ewallets") == 1 and row.get("q07_mobile_banking") == 1:
        matched.append("Multi-Platform DFS User (E-Wallets + Mobile Banking bundle)")
    if row.get("q09_send_receive") == 1 and row.get("q09_buy_goods") == 1:
        matched.append("Active Digital Spender (Sending/receiving money + online purchases)")
    if row.get("q45_divide_planned") == 1 and row.get("q09_save_money") == 1:
        matched.append("Structured Planner (Divides funds by plan + digital saving)")
    if row.get("q46_online_ads") == 1 or row.get("q47_impulse_buying") == 1:
        matched.append("Ad/Impulse Spending Trigger (Elevated below-70 risk indicator)")
    if row.get("q43_likelihood_use_bnpl", 0) >= 4 or row.get("q44_likelihood_use_loan", 0) >= 4:
        matched.append("High Credit/BNPL Openness (Requires interest & fee awareness)")
    if row.get("q47_diff_saving") == 1 and row.get("q47_limited_allowance") == 1:
        matched.append("Budget-Constrained Saver (Limited allowance + difficulty saving)")

    if not matched:
        label = persona_name or DEFAULT_PERSONAS.get(cluster_id, {}).get("name", "Campus Cohort")
        matched.append(f"Consistent with {label} behavioral profile")

    return matched


def predict_student_profile(raw_inputs: dict[str, Any], artifacts: dict[str, Any]) -> dict[str, Any]:
    """Run both exported pipelines on a single student's encoded survey dictionary."""
    km_features = artifacts["km_features"]
    clf_features = artifacts["clf_features"]
    medians = artifacts["medians"]

    enriched_inputs = add_anti_inflation_features(raw_inputs)

    all_keys = set(km_features) | set(clf_features) | set(enriched_inputs.keys())
    full_row = {col: enriched_inputs.get(col, medians.get(col, 0)) for col in all_keys}
    df_full = pd.DataFrame([full_row])

    # 1. Supervised Risk Classifier
    X_clf = df_full[clf_features]
    risk_prob = float(artifacts["clf_pipe"].predict_proba(X_clf)[0, 0])
    threshold = artifacts["clf_threshold"]
    is_at_risk = risk_prob >= threshold

    # 2. Unsupervised Behavioral Persona (K-Means: Scaler -> PCA -> KMeans)
    X_km = df_full[km_features]
    cluster_id = int(artifacts["km_pipe"].predict(X_km)[0])
    persona_info = artifacts["persona_mapping"].get(cluster_id, DEFAULT_PERSONAS[cluster_id])

    # 3. Exact OECD/INFE Score (if q11-q42 were provided)
    oecd_scores = compute_oecd_score(enriched_inputs)

    # 4. Apriori Pattern Matches
    patterns = match_apriori_patterns(full_row, cluster_id, persona_info["name"])

    return {
        "model_name": artifacts["clf_name"],
        "risk_probability": round(risk_prob * 100, 1),
        "threshold_pct": round(threshold * 100, 1),
        "is_at_risk": is_at_risk,
        "literacy_status": "Below Target (< 70)" if is_at_risk else "Meets Target (>= 70)",
        "cluster_id": cluster_id,
        "persona_name": persona_info["name"],
        "persona_summary": persona_info["summary"],
        "oecd_scores": oecd_scores,
        "patterns": patterns,
    }