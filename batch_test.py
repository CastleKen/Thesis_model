import itertools
import random
from pathlib import Path

import pandas as pd

from model_engine import load_artifacts, predict_student_profile

# --- Exact Option-to-Column Maps (Mirrored from app.py) ---
AGE_GROUP_MAP = {
    "18–20 years old": 0,
    "21–22 years old": 1,
    "23–24 years old": 2,
    "25 years old and above": 3,
}

SEX_MAP = {
    "Male": "q02_male",
    "Female": "q02_female",
    "Prefer not to say": "q02_prefer_not",
}

PROGRAM_MAP = {
    "BS Computer Science (BSCS)": "q03_bscs",
    "BS Information Technology (BSIT)": "q03_bsit",
    "BS Marine Biology (BSMB)": "q03_bsmb",
    "BS Biology – Medical Biology (BSBio-Med)": "q03_bsbio_med",
    "BS Environmental Science (BSES)": "q03_bses",
}

FUND_SOURCE_MAP = {
    "Family / Parental Allowance": "q04_allowance",
    "Scholarship / Grant": "q04_scholarship",
    "Part-time / Full-time Employment": "q04_employment",
    "Personal Savings": "q04_personal_savings",
    "Small Business / Freelancing": "q04_business",
    "Other": "q04_other",
}

ALLOWANCE_MAP = {
    "Below ₱2,000": 0,
    "₱2,000 – ₱3,999": 1,
    "₱4,000 – ₱5,999": 2,
    "₱6,000 – ₱9,999": 3,
    "₱10,000 – ₱14,999": 4,
    "₱15,000 and above": 5,
}

DFS_PLATFORM_MAP = {
    "E-Wallets (GCash, Maya, etc.)": "q07_ewallets",
    "Mobile Banking Apps": "q07_mobile_banking",
    "Online Banking (Web Browser)": "q07_online_banking_web",
    "Online Payment Gateways / Checkout": "q07_online_payment",
    "Digital Savings / Investment Apps": "q07_digital_savings_inv",
    "Buy Now, Pay Later (SPayLater, BillEase, etc.)": "q07_bnpl",
    "Online Lending Apps": "q07_online_lending",
    "None": "q07_none",
    "Other": "q07_other",
}

DFS_FREQ_MAP = {
    "1 – Never / Rarely": 1,
    "2 – A few times a month": 2,
    "3 – Once a week": 3,
    "4 – Several times a week": 4,
    "5 – Daily": 5,
}

DFS_ACTIVITY_MAP = {
    "Send or receive money": "q09_send_receive",
    "Pay bills / utilities / load": "q09_pay_bills",
    "Buy goods or services online": "q09_buy_goods",
    "Receive allowance or scholarship": "q09_receive_allowance",
    "Save money digitally": "q09_save_money",
    "Transfer between accounts": "q09_transfer_accounts",
    "Borrow money / pay installments": "q09_borrow_installment",
    "Check account balance / history": "q09_check_balance",
    "Other": "q09_other",
}

DFS_DURATION_MAP = {
    "Not using / Less than 6 months": 0,
    "6 months to 1 year": 1,
    "1 to 2 years": 2,
    "2 to 3 years": 3,
    "More than 3 years": 4,
}

LIKELIHOOD_MAP = {
    "0 – Not Applicable / Unsure": 0,
    "1 – Very Unlikely": 1,
    "2 – Unlikely": 2,
    "3 – Neutral": 3,
    "4 – Likely": 4,
    "5 – Very Likely": 5,
}

CONFIDENCE_MAP = {
    "1 – Not confident": 1,
    "2 – Slightly confident": 2,
    "3 – Moderately confident": 3,
    "4 – Confident": 4,
    "5 – Very confident": 5,
}

MONEY_APPROACH_MAP = {
    "Save a portion first": "q45_save",
    "Spend on essentials first": "q45_essentials",
    "Spend on wants first": "q45_wants",
    "Divide into planned categories / budget": "q45_divide_planned",
    "No specific approach": "q45_no_approach",
    "Other": "q45_other",
}

SPENDING_INFLUENCE_MAP = {
    "Personal needs": "q46_personal_needs",
    "Available budget": "q46_available_budget",
    "Family needs": "q46_family_needs",
    "Friends / social circle": "q46_friends_social",
    "Online ads / social media": "q46_online_ads",
    "Discounts / promos / flash sales": "q46_discounts_promos",
    "Convenience of digital payments": "q46_digital_convenience",
    "Other": "q46_other",
}

CHALLENGE_MAP = {
    "Limited allowance / income": "q47_limited_allowance",
    "Difficulty saving consistently": "q47_diff_saving",
    "Difficulty budgeting": "q47_diff_budgeting",
    "Unexpected expenses": "q47_unexpected_expenses",
    "Impulse buying": "q47_impulse_buying",
    "Limited knowledge of digital financial tools": "q47_limited_dfs_knowledge",
    "Concern about online scams": "q47_scam_concern",
    "Difficulty understanding fees / interest / terms": "q47_diff_fees_terms",
    "None": "q47_none",
    "Other": "q47_other",
}

SCAM_MAP = {
    "Yes": "q49_scam_yes",
    "No": "q49_scam_no",
    "Not sure": "q49_scam_not_sure",
    "Prefer not to say": "q49_scam_prefer_not",
}

TOPIC_INTEREST_MAP = {
    "Budgeting": "q50_budgeting",
    "Saving strategies": "q50_saving",
    "Digital payments & e-wallets": "q50_digital_payments",
    "Account & data protection": "q50_account_protection",
    "Recognizing online scams": "q50_recognizing_scams",
    "Loans, interest rates & fees": "q50_loans_interest_fees",
    "Future financial planning": "q50_future_planning",
    "Other": "q50_other",
}


def encode_multi(selected_labels: list[str], mapping: dict[str, str]) -> dict[str, int]:
    selected_cols = {mapping[label] for label in selected_labels if label in mapping}
    return {col: (1 if col in selected_cols else 0) for col in mapping.values()}


def encode_single(selected_label: str, mapping: dict[str, str]) -> dict[str, int]:
    chosen_col = mapping.get(selected_label)
    return {col: (1 if col == chosen_col else 0) for col in mapping.values()}


def evaluate_case(case_id: str, category: str, ans: dict, artifacts: dict) -> dict:
    """Encode human-readable answers identically to app.py and run predict_student_profile."""
    if ans["uses_dfs"] == "No":
        resolved_platforms = ["None"]
        resolved_freq_label = "1 – Never / Rarely"
        resolved_duration_label = "Not using / Less than 6 months"
        resolved_activities = []
    else:
        resolved_platforms = ans["dfs_platforms"]
        resolved_freq_label = ans["dfs_freq"]
        resolved_duration_label = ans["dfs_duration"]
        resolved_activities = ans["dfs_activities"]

    encoded = {
        "q01_age_group": AGE_GROUP_MAP[ans["age"]],
        "q05_monthly_allowance": ALLOWANCE_MAP[ans["allowance"]],
        "q06_currently_uses_dfs": 1 if ans["uses_dfs"] == "Yes" else 0,
        "q08_dfs_usage_frequency": DFS_FREQ_MAP[resolved_freq_label],
        "q10_dfs_usage_duration": DFS_DURATION_MAP[resolved_duration_label],
        "q43_likelihood_use_bnpl": LIKELIHOOD_MAP[ans["bnpl"]],
        "q44_likelihood_use_loan": LIKELIHOOD_MAP[ans["loan"]],
        "q48_confidence_managing_dfs": CONFIDENCE_MAP[ans["dfs_confidence"]],
    }
    encoded.update(encode_single(ans["sex"], SEX_MAP))
    encoded.update(encode_single(ans["program"], PROGRAM_MAP))
    encoded.update(encode_multi(ans["fund_sources"], FUND_SOURCE_MAP))
    encoded.update(encode_multi(resolved_platforms, DFS_PLATFORM_MAP))
    encoded.update(encode_multi(resolved_activities, DFS_ACTIVITY_MAP))
    encoded.update(encode_multi(ans["money_approach"], MONEY_APPROACH_MAP))
    encoded.update(encode_multi(ans["spending_influences"], SPENDING_INFLUENCE_MAP))
    encoded.update(encode_multi(ans["challenges"], CHALLENGE_MAP))
    encoded.update(encode_single(ans["scam"], SCAM_MAP))
    encoded.update(encode_multi(ans["topics_interest"], TOPIC_INTEREST_MAP))

    pred = predict_student_profile(encoded, artifacts)

    return {
        "case_id": case_id,
        "test_category": category,
        # Selected Inputs
        "age_group": ans["age"],
        "sex": ans["sex"],
        "program": ans["program"],
        "monthly_allowance": ans["allowance"],
        "fund_sources": " | ".join(ans["fund_sources"]),
        "uses_dfs": ans["uses_dfs"],
        "dfs_platforms": " | ".join(resolved_platforms),
        "dfs_frequency": resolved_freq_label if ans["uses_dfs"] == "Yes" else "N/A (Uses DFS = No)",
        "dfs_duration": resolved_duration_label if ans["uses_dfs"] == "Yes" else "N/A (Uses DFS = No)",
        "dfs_activities": " | ".join(resolved_activities) if resolved_activities else "None",
        "bnpl_likelihood": ans["bnpl"],
        "loan_likelihood": ans["loan"],
        "money_approach": " | ".join(ans["money_approach"]),
        "spending_influences": " | ".join(ans["spending_influences"]),
        "challenges": " | ".join(ans["challenges"]),
        "dfs_confidence": ans["dfs_confidence"],
        "scam_experienced": ans["scam"],
        "topics_interest": " | ".join(ans["topics_interest"]),
        # Model Outputs
        "screening_outcome": pred["literacy_status"],
        "is_at_risk": pred["is_at_risk"],
        "risk_probability_pct": pred["risk_probability"],
        "threshold_pct": pred["threshold_pct"],
        "persona_name": pred["persona_name"],
        "cluster_id": pred["cluster_id"],
        "pattern_count": len(pred["patterns"]),
        "detected_patterns": " | ".join(pred["patterns"]),
    }


def build_test_cases(n_random: int = 500, seed: int = 42) -> list[tuple[str, str, dict]]:
    rng = random.Random(seed)
    cases: list[tuple[str, str, dict]] = []

    baseline = {
        "age": "21–22 years old",
        "sex": "Female",
        "program": "BS Computer Science (BSCS)",
        "allowance": "₱4,000 – ₱5,999",
        "fund_sources": ["Family / Parental Allowance"],
        "uses_dfs": "Yes",
        "dfs_platforms": ["E-Wallets (GCash, Maya, etc.)"],
        "dfs_freq": "4 – Several times a week",
        "dfs_duration": "1 to 2 years",
        "dfs_activities": ["Send or receive money", "Pay bills / utilities / load"],
        "bnpl": "2 – Unlikely",
        "loan": "1 – Very Unlikely",
        "money_approach": ["Save a portion first", "Spend on essentials first"],
        "spending_influences": ["Personal needs", "Available budget"],
        "challenges": ["Unexpected expenses"],
        "dfs_confidence": "3 – Moderately confident",
        "scam": "No",
        "topics_interest": ["Budgeting", "Saving strategies"],
    }

    # 1. Explicit Boundary & Edge Cases
    edge_definitions = [
        ("EDGE_01_NON_DFS_USER", {
            **baseline,
            "uses_dfs": "No",
            "dfs_platforms": [],
            "dfs_freq": None,
            "dfs_duration": None,
            "dfs_activities": [],
            "dfs_confidence": "1 – Not confident",
        }),
        ("EDGE_02_ALL_EXCLUSIVE_NONE", {
            **baseline,
            "uses_dfs": "No",
            "money_approach": ["No specific approach"],
            "challenges": ["None"],
        }),
        ("EDGE_03_EXTREME_HIGH_RISK", {
            "age": "18–20 years old",
            "sex": "Prefer not to say",
            "program": "BS Marine Biology (BSMB)",
            "allowance": "Below ₱2,000",
            "fund_sources": ["Family / Parental Allowance"],
            "uses_dfs": "Yes",
            "dfs_platforms": [
                "E-Wallets (GCash, Maya, etc.)",
                "Buy Now, Pay Later (SPayLater, BillEase, etc.)",
                "Online Lending Apps",
            ],
            "dfs_freq": "5 – Daily",
            "dfs_duration": "Not using / Less than 6 months",
            "dfs_activities": ["Buy goods or services online", "Borrow money / pay installments"],
            "bnpl": "5 – Very Likely",
            "loan": "5 – Very Likely",
            "money_approach": ["No specific approach"],
            "spending_influences": [
                "Online ads / social media",
                "Discounts / promos / flash sales",
                "Friends / social circle",
                "Convenience of digital payments",
            ],
            "challenges": [
                "Limited allowance / income",
                "Difficulty saving consistently",
                "Difficulty budgeting",
                "Impulse buying",
                "Limited knowledge of digital financial tools",
                "Difficulty understanding fees / interest / terms",
            ],
            "dfs_confidence": "1 – Not confident",
            "scam": "Yes",
            "topics_interest": ["Loans, interest rates & fees", "Recognizing online scams"],
        }),
        ("EDGE_04_EXTREME_LOW_RISK", {
            "age": "23–24 years old",
            "sex": "Female",
            "program": "BS Computer Science (BSCS)",
            "allowance": "₱15,000 and above",
            "fund_sources": ["Personal Savings", "Small Business / Freelancing", "Scholarship / Grant"],
            "uses_dfs": "Yes",
            "dfs_platforms": [
                "E-Wallets (GCash, Maya, etc.)",
                "Mobile Banking Apps",
                "Online Banking (Web Browser)",
                "Digital Savings / Investment Apps",
            ],
            "dfs_freq": "5 – Daily",
            "dfs_duration": "More than 3 years",
            "dfs_activities": [
                "Save money digitally",
                "Transfer between accounts",
                "Check account balance / history",
                "Pay bills / utilities / load",
            ],
            "bnpl": "0 – Not Applicable / Unsure",
            "loan": "0 – Not Applicable / Unsure",
            "money_approach": [
                "Save a portion first",
                "Divide into planned categories / budget",
                "Spend on essentials first",
            ],
            "spending_influences": ["Available budget", "Personal needs"],
            "challenges": ["None"],
            "dfs_confidence": "5 – Very confident",
            "scam": "No",
            "topics_interest": ["Future financial planning"],
        }),
        ("EDGE_05_MAX_MULTISELECT_LOAD", {
            **baseline,
            "fund_sources": list(FUND_SOURCE_MAP.keys()),
            "dfs_platforms": [k for k in DFS_PLATFORM_MAP if k != "None"],
            "dfs_activities": list(DFS_ACTIVITY_MAP.keys()),
            "money_approach": [k for k in MONEY_APPROACH_MAP if k != "No specific approach"],
            "spending_influences": list(SPENDING_INFLUENCE_MAP.keys()),
            "challenges": [k for k in CHALLENGE_MAP if k != "None"],
            "topics_interest": list(TOPIC_INTEREST_MAP.keys()),
        }),
    ]
    for name, cfg in edge_definitions:
        cases.append((name, "Boundary / Edge Case", cfg))

    # 2. One-Option-at-a-Time Sweep (guarantees every single UI option is tested)
    sweep_specs = [
        ("age", list(AGE_GROUP_MAP.keys()), False),
        ("sex", list(SEX_MAP.keys()), False),
        ("program", list(PROGRAM_MAP.keys()), False),
        ("allowance", list(ALLOWANCE_MAP.keys()), False),
        ("fund_sources", list(FUND_SOURCE_MAP.keys()), True),
        ("dfs_platforms", [k for k in DFS_PLATFORM_MAP if k != "None"], True),
        ("dfs_freq", list(DFS_FREQ_MAP.keys()), False),
        ("dfs_duration", list(DFS_DURATION_MAP.keys()), False),
        ("dfs_activities", list(DFS_ACTIVITY_MAP.keys()), True),
        ("bnpl", list(LIKELIHOOD_MAP.keys()), False),
        ("loan", list(LIKELIHOOD_MAP.keys()), False),
        ("money_approach", list(MONEY_APPROACH_MAP.keys()), True),
        ("spending_influences", list(SPENDING_INFLUENCE_MAP.keys()), True),
        ("challenges", list(CHALLENGE_MAP.keys()), True),
        ("dfs_confidence", list(CONFIDENCE_MAP.keys()), False),
        ("scam", list(SCAM_MAP.keys()), False),
        ("topics_interest", list(TOPIC_INTEREST_MAP.keys()), True),
    ]
    sweep_idx = 1
    for field, options, is_multi in sweep_specs:
        for opt in options:
            cfg = dict(baseline)
            cfg[field] = [opt] if is_multi else opt
            cases.append((f"SWEEP_{sweep_idx:03d}_{field}", "Single-Option Sweep", cfg))
            sweep_idx += 1

    # 3. Stratified Valid Random Combinations
    active_platforms = [k for k in DFS_PLATFORM_MAP if k != "None"]
    active_approaches = [k for k in MONEY_APPROACH_MAP if k != "No specific approach"]
    active_challenges = [k for k in CHALLENGE_MAP if k != "None"]

    for i in range(1, n_random + 1):
        uses_dfs = rng.choice(["Yes", "Yes", "Yes", "No"])  # 75% Yes, 25% No
        if uses_dfs == "No":
            platforms, freq, duration, activities = [], None, None, []
        else:
            platforms = rng.sample(active_platforms, k=rng.randint(1, 4))
            freq = rng.choice(list(DFS_FREQ_MAP.keys()))
            duration = rng.choice(list(DFS_DURATION_MAP.keys()))
            activities = rng.sample(list(DFS_ACTIVITY_MAP.keys()), k=rng.randint(1, 5))

        if rng.random() < 0.12:
            approach = ["No specific approach"]
        else:
            approach = rng.sample(active_approaches, k=rng.randint(1, 3))

        if rng.random() < 0.12:
            challenges = ["None"]
        else:
            challenges = rng.sample(active_challenges, k=rng.randint(1, 4))

        cfg = {
            "age": rng.choice(list(AGE_GROUP_MAP.keys())),
            "sex": rng.choice(list(SEX_MAP.keys())),
            "program": rng.choice(list(PROGRAM_MAP.keys())),
            "allowance": rng.choice(list(ALLOWANCE_MAP.keys())),
            "fund_sources": rng.sample(list(FUND_SOURCE_MAP.keys()), k=rng.randint(1, 3)),
            "uses_dfs": uses_dfs,
            "dfs_platforms": platforms,
            "dfs_freq": freq,
            "dfs_duration": duration,
            "dfs_activities": activities,
            "bnpl": rng.choice(list(LIKELIHOOD_MAP.keys())),
            "loan": rng.choice(list(LIKELIHOOD_MAP.keys())),
            "money_approach": approach,
            "spending_influences": rng.sample(list(SPENDING_INFLUENCE_MAP.keys()), k=rng.randint(1, 4)),
            "challenges": challenges,
            "dfs_confidence": rng.choice(list(CONFIDENCE_MAP.keys())),
            "scam": rng.choice(list(SCAM_MAP.keys())),
            "topics_interest": rng.sample(list(TOPIC_INTEREST_MAP.keys()), k=rng.randint(1, 3)),
        }
        cases.append((f"RAND_{i:04d}", "Random Valid Combination", cfg))

    return cases


def main() -> None:
    artifacts = load_artifacts()
    cases = build_test_cases(n_random=500, seed=42)

    rows = [evaluate_case(cid, cat, cfg, artifacts) for cid, cat, cfg in cases]
    df_out = pd.DataFrame(rows)

    out_path = Path(__file__).resolve().parent / "batch_test_results.csv"
    df_out.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"Executed {len(df_out)} test cases -> saved full table to: {out_path}\n")
    print("=== Summary Distribution Across Batch ===")
    print("Screening Outcomes:\n", df_out["screening_outcome"].value_counts().to_string(), "\n")
    print("Personas (K-Means):\n", df_out["persona_name"].value_counts().to_string(), "\n")
    print(
        f"Risk Probability Range: {df_out['risk_probability_pct'].min():.1f}% "
        f"to {df_out['risk_probability_pct'].max():.1f}% "
        f"(Threshold: {df_out['threshold_pct'].iloc[0]}%)\n"
    )

    preview_cols = [
        "case_id",
        "uses_dfs",
        "dfs_confidence",
        "money_approach",
        "risk_probability_pct",
        "screening_outcome",
        "persona_name",
        "pattern_count",
    ]
    print("=== Boundary & Edge-Case Preview ===")
    print(df_out.head(5)[preview_cols].to_string(index=False))


if __name__ == "__main__":
    main()