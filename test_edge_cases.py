# test_edge_cases.py
from model_engine import load_artifacts, predict_student_profile
from app import DEMO_PERSONAS, AGE_GROUP_MAP, ALLOWANCE_MAP, DFS_FREQ_MAP, DFS_DURATION_MAP, LIKELIHOOD_MAP, CONFIDENCE_MAP, SCAM_MAP, DFS_PLATFORM_MAP, DFS_ACTIVITY_MAP, MONEY_APPROACH_MAP, SPENDING_INFLUENCE_MAP, CHALLENGE_MAP, encode_multi, encode_single

artifacts = load_artifacts()

def build_from_demo(p: dict) -> dict:
    row = {
        "q01_age_group": list(AGE_GROUP_MAP.values())[p["age_idx"]],
        "q05_monthly_allowance": list(ALLOWANCE_MAP.values())[p["allowance_idx"]],
        "q06_currently_uses_dfs": 1 if p["uses_dfs_idx"] == 0 else 0,
        "q08_dfs_usage_frequency": list(DFS_FREQ_MAP.values())[p["dfs_freq_idx"]],
        "q10_dfs_usage_duration": list(DFS_DURATION_MAP.values())[p["dfs_duration_idx"]],
        "q43_likelihood_use_bnpl": list(LIKELIHOOD_MAP.values())[p["bnpl_idx"]],
        "q44_likelihood_use_loan": list(LIKELIHOOD_MAP.values())[p["loan_idx"]],
        "q48_confidence_managing_dfs": list(CONFIDENCE_MAP.values())[p["dfs_confidence_idx"]],
    }
    row.update(encode_multi(p["dfs_platforms"], DFS_PLATFORM_MAP))
    row.update(encode_multi(p["dfs_activities"], DFS_ACTIVITY_MAP))
    row.update(encode_multi(p["money_approach"], MONEY_APPROACH_MAP))
    row.update(encode_multi(p["spending_influences"], SPENDING_INFLUENCE_MAP))
    row.update(encode_multi(p["challenges"], CHALLENGE_MAP))
    row.update(encode_single(list(SCAM_MAP.keys())[p["scam_idx"]], SCAM_MAP))
    return row

cases = {
    "1. Non-DFS User (uses_dfs = No)": {
        "q01_age_group": 1, "q05_monthly_allowance": 2, "q06_currently_uses_dfs": 0,
        "q08_dfs_usage_frequency": 1, "q10_dfs_usage_duration": 0, "q07_none": 1,
        "q43_likelihood_use_bnpl": 1, "q44_likelihood_use_loan": 1,
        "q48_confidence_managing_dfs": 2, "q49_scam_no": 1,
        "q45_essentials": 1, "q46_personal_needs": 1, "q47_limited_dfs_knowledge": 1,
    },
    "2. Minimal-Box Disciplined Saver": {
        "q01_age_group": 2, "q05_monthly_allowance": 3, "q06_currently_uses_dfs": 1,
        "q08_dfs_usage_frequency": 4, "q10_dfs_usage_duration": 3, "q07_ewallets": 1,
        "q09_save_money": 1, "q43_likelihood_use_bnpl": 1, "q44_likelihood_use_loan": 1,
        "q48_confidence_managing_dfs": 5, "q49_scam_no": 1,
        "q45_save": 1, "q46_available_budget": 1, "q47_none": 1,
    },
    "3. Max-Box Disciplined Saver (Anti-Inflation Check)": {
        "q01_age_group": 2, "q05_monthly_allowance": 3, "q06_currently_uses_dfs": 1,
        "q08_dfs_usage_frequency": 4, "q10_dfs_usage_duration": 3,
        "q07_ewallets": 1, "q07_mobile_banking": 1, "q07_online_banking_web": 1,
        "q07_online_payment": 1, "q07_digital_savings_inv": 1,
        "q09_save_money": 1, "q09_check_balance": 1, "q09_send_receive": 1,
        "q09_pay_bills": 1, "q09_buy_goods": 1, "q09_transfer_accounts": 1,
        "q43_likelihood_use_bnpl": 1, "q44_likelihood_use_loan": 1,
        "q48_confidence_managing_dfs": 5, "q49_scam_no": 1,
        "q45_save": 1, "q45_divide_planned": 1, "q45_essentials": 1,
        "q46_personal_needs": 1, "q46_available_budget": 1, "q46_family_needs": 1,
        "q47_none": 1,
    },
    "4. Demo: Impulse BNPL Shopper": build_from_demo(DEMO_PERSONAS["impulse_shopper"]),
    "5. Demo: Cautious DFS Beginner": build_from_demo(DEMO_PERSONAS["cautious_beginner"]),
    "6. Demo: Planned Digital Saver": build_from_demo(DEMO_PERSONAS["planned_saver"]),
}

for label, profile in cases.items():
    res = predict_student_profile(profile, artifacts)
    print(f"{label:48s} -> Risk: {res['risk_probability']:5.1f}% | {res['literacy_status']:20s} | {res['persona_name']}")