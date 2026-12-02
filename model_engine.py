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
        "summary": (
            "High-confidence, frequent DFS users with active digital saving habits and "
            "strong financial literacy."
        ),
    },
    1: {
        "name": "At-Risk Novices",
        "summary": (
            "Early-stage digital finance users with lower DFS confidence, limited tool "
            "familiarity, or unestablished saving plans; primary target for foundational "
            "digital literacy support."
        ),
    },
    2: {
        "name": "Cautious Budgeters",
        "summary": (
            "Debt-averse, moderate DFS users who avoid credit and BNPL apps while "
            "focusing on everyday needs."
        ),
    },
}

PERSONA_DISPLAY_SUMMARIES = {
    "Disciplined Digital Savers": (
        "High-confidence, frequent DFS users with active digital saving habits and "
        "strong financial literacy."
    ),
    "At-Risk Novices": (
        "Early-stage digital finance users with lower DFS confidence, limited tool "
        "familiarity, or unestablished saving plans; primary target for foundational "
        "digital literacy support."
    ),
    "Cautious Budgeters": (
        "Debt-averse, moderate DFS users who avoid credit and BNPL apps while "
        "focusing on everyday needs."
    ),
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
        threshold = clf_artifact.get("threshold", 0.28)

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
    """Mirror Cell 5B of Notebook 02 so live kiosk inputs generate identical bounded features."""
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


def match_apriori_patterns(
    row: dict[str, Any],
    cluster_id: int,
    persona_name: str = "",
) -> list[str]:
    """Return specific, non-contradictory behavioral and digital-readiness diagnostics."""
    matched: list[str] = []

    uses_dfs = int(row.get("q06_currently_uses_dfs", 0))
    dfs_duration = int(row.get("q10_dfs_usage_duration", 0))
    dfs_confidence = int(row.get("q48_confidence_managing_dfs", 0))

    bnpl_intent = int(row.get("q43_likelihood_use_bnpl", 1))
    loan_intent = int(row.get("q44_likelihood_use_loan", 1))
    has_credit_app = int(row.get("q07_has_credit_app", 0))
    borrowing_use = int(row.get("q09_borrowing_use", 0))

    has_saving_plan = int(row.get("q45_has_saving_plan", 0))
    impulsive_approach = int(row.get("q45_impulsive_approach", 0))
    needs_budget_focus = int(row.get("q46_needs_budget_focus", 0))
    impulse_exposure = int(row.get("q46_impulse_exposure", 0))

    has_savings_inv = int(row.get("q07_has_savings_inv", 0))
    asset_building = int(row.get("q09_asset_building", 0))
    habit_struggle = int(row.get("q47_habit_struggle", 0))
    knowledge_struggle = int(row.get("q47_knowledge_struggle", 0))
    scam_not_sure = int(row.get("q49_scam_not_sure", 0))

    # 1. Digital Financial Service (DFS) Adoption & Confidence Gaps
    if uses_dfs == 0:
        matched.append(
            "Non-user of digital financial services — building familiarity with basic "
            "e-wallet and mobile banking tools can strengthen digital readiness"
        )
    elif dfs_duration <= 1 or dfs_confidence <= 2:
        matched.append(
            "Early-stage DFS usage or lower management confidence — practicing core "
            "e-wallet and mobile banking features can build digital proficiency"
        )

    # 2. Digital Tool & Scam Awareness Gaps
    if knowledge_struggle == 1 or scam_not_sure == 1:
        matched.append(
            "Reported limited familiarity with digital financial tools or scam detection "
            "— reviewing transaction fees, interest terms, and account security is recommended"
        )

    # 3. Multi-Platform & Active Digital Usage Bundles (Apriori Cohort Rules)
    if row.get("q07_ewallets") == 1 and row.get("q07_mobile_banking") == 1:
        matched.append("Multi-Platform DFS User (E-Wallets + Mobile Banking bundle)")
    if row.get("q09_send_receive") == 1 and row.get("q09_buy_goods") == 1:
        matched.append("Active Digital Spender (Peer transfers + online purchases)")

    # 4. Credit & BNPL Openness
    if bnpl_intent >= 4 or loan_intent >= 4 or has_credit_app == 1 or borrowing_use == 1:
        if has_saving_plan == 1 and (has_savings_inv == 1 or asset_building == 1):
            matched.append(
                "Active credit or BNPL openness paired with structured saving — continue "
                "monitoring installment fees and repayment schedules"
            )
        else:
            matched.append(
                "High openness to Buy Now, Pay Later or digital lending without an "
                "established digital saving buffer"
            )

    # 5. Spending Triggers & Habit Struggles
    if (
        impulsive_approach == 1
        or impulse_exposure == 1
        or row.get("q46_online_ads") == 1
        or row.get("q47_impulse_buying") == 1
    ):
        matched.append("Ad/Impulse Spending Trigger (Elevated below-70 risk indicator)")

    if row.get("q47_diff_saving") == 1 and row.get("q47_limited_allowance") == 1:
        matched.append("Budget-Constrained Saver (Limited allowance + difficulty saving)")
    elif habit_struggle == 1:
        matched.append(
            "Self-reported difficulty with budgeting, saving consistency, or unexpected expenses"
        )

    # 6. Saving Allocation & Protective Habits
    if has_saving_plan == 0 and has_savings_inv == 0 and asset_building == 0:
        matched.append(
            "Essentials-focused money allocation without a dedicated saving plan — "
            "setting aside a fixed savings share first builds financial resilience"
        )
    elif row.get("q45_divide_planned") == 1 and row.get("q09_save_money") == 1:
        matched.append("Structured Planner (Divides funds by plan + digital saving)")
    elif has_saving_plan == 1 and (has_savings_inv == 1 or asset_building == 1):
        matched.append(
            "Structured saving plan paired with active digital saving or asset-building habits"
        )
    elif has_saving_plan == 1 and needs_budget_focus == 1:
        matched.append("Needs-driven spending paired with proactive saving allocation")

    # 7. Safe Fallback
    if not matched:
        resolved_label = persona_name or DEFAULT_PERSONAS.get(cluster_id, {}).get(
            "name", "campus financial"
        )
        matched.append(f"Consistent with {resolved_label} behavioral profile")

    return matched


def predict_student_profile(raw_inputs: dict[str, Any], artifacts: dict[str, Any]) -> dict[str, Any]:
    """Run both exported pipelines on a single student's encoded survey dictionary."""
    km_features = artifacts["km_features"]
    clf_features = artifacts["clf_features"]
    medians = artifacts["medians"]

    enriched_inputs = add_anti_inflation_features(raw_inputs)

    # Preserve both raw 0/1 flags (for Apriori) and engineered features (for K-Means & Classifier)
    all_keys = set(km_features) | set(clf_features) | set(enriched_inputs.keys())
    full_row = {col: enriched_inputs.get(col, medians.get(col, 0)) for col in all_keys}
    df_full = pd.DataFrame([full_row])

    # 1. Supervised Risk Classifier
    X_clf = df_full[clf_features]
    risk_prob = float(artifacts["clf_pipe"].predict_proba(X_clf)[0, 0])
    threshold = artifacts["clf_threshold"]
    is_at_risk = risk_prob >= threshold

    # 2. Unsupervised Behavioral Persona (K-Means)
    X_km = df_full[km_features]
    cluster_id = int(artifacts["km_pipe"].predict(X_km)[0])
    persona_info = artifacts["persona_mapping"].get(cluster_id, DEFAULT_PERSONAS[cluster_id])
    persona_name = persona_info["name"]
    persona_summary = PERSONA_DISPLAY_SUMMARIES.get(
        persona_name,
        persona_info.get("summary", ""),
    )

    # 3. Exact OECD/INFE Score (if q11-q42 were provided)
    oecd_scores = compute_oecd_score(enriched_inputs)

    # 4. Behavioral & Apriori Pattern Matches
    patterns = match_apriori_patterns(full_row, cluster_id, persona_name)

    return {
        "model_name": artifacts["clf_name"],
        "risk_probability": round(risk_prob * 100, 1),
        "threshold_pct": round(threshold * 100, 1),
        "is_at_risk": is_at_risk,
        "literacy_status": "Below Target (< 70)" if is_at_risk else "Meets Target (>= 70)",
        "cluster_id": cluster_id,
        "persona_name": persona_name,
        "persona_summary": persona_summary,
        "oecd_scores": oecd_scores,
        "patterns": patterns,
    }