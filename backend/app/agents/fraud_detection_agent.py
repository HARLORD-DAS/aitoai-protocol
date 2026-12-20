"""Agent 2 — Fraud Detection Agent."""
from __future__ import annotations

from typing import Any

from app.agents.common import format_inr, invoke_gemini_specialist


async def run_fraud_detection_agent(
    tx: dict[str, Any],
    sender_history: list[dict[str, Any]],
) -> dict[str, Any]:
    """Identify evidence-supported suspicious patterns, splitting, and unusual velocity."""
    amount = float(tx["amount"])
    recent_24h = tx.get("recent_24h_tx_count")
    avg_monthly = tx.get("avg_monthly_tx_count")
    typical = tx.get("typical_amount_inr")
    daily_cum = tx.get("daily_cumulative_amount")
    daily_cap = tx.get("bank_daily_limit")
    split_group = tx.get("splitting_group_id")

    findings: list[dict[str, str]] = []
    missing_info: list[str] = []

    if recent_24h is None:
        missing_info.append("24-hour transaction velocity history is unavailable for fraud pattern verification.")

    # 1. Detect possible transaction splitting from concrete related records
    same_group = [
        h for h in sender_history
        if (split_group and h.get("splitting_group_id") == split_group)
        or (h.get("receiver_name") == tx.get("receiver_name"))
    ]
    if same_group:
        cluster_total = amount + sum(float(h["amount"]) for h in same_group)
        codes = ", ".join(h["transaction_code"] for h in same_group)
        findings.append({
            "title": "Possible transaction splitting indicator",
            "explanation": (
                f"Sender {tx['sender_name']} initiated multiple related transfers to {tx['receiver_name']} "
                f"(including {codes}) totaling {format_inr(cluster_total)} in the same window."
            ),
            "severity": "high",
        })

    # 2. Detect unusual transaction frequency
    if recent_24h is not None and recent_24h >= 6:
        baseline_note = (
            f" compared to {avg_monthly} transactions/month average"
            if avg_monthly is not None
            else ""
        )
        findings.append({
            "title": "Unusual transaction frequency spike",
            "explanation": (
                f"{recent_24h} transactions occurred within 24 hours{baseline_note}, indicating "
                "elevated velocity requiring human verification."
            ),
            "severity": "high" if (tx.get("is_new_beneficiary") or (avg_monthly and recent_24h >= avg_monthly * 2)) else "medium",
        })

    # 3. Detect evidence-backed behavioural anomalies (never from high amount alone!)
    if tx.get("is_new_beneficiary") and typical is not None and amount >= typical * 4.0 and (recent_24h or 0) >= 4:
        findings.append({
            "title": "New beneficiary combined with behavioural spike",
            "explanation": (
                f"Transfer of {format_inr(amount)} to newly added beneficiary {tx['receiver_name']} "
                f"is {amount / typical:.1f}x typical activity alongside {recent_24h} transfers in 24h."
            ),
            "severity": "high",
        })

    if daily_cum is not None and daily_cap is not None and daily_cum > daily_cap and (recent_24h or 0) >= 4:
        findings.append({
            "title": "Cumulative daily outflow breach with high velocity",
            "explanation": (
                f"Cumulative daily outflow ({format_inr(daily_cum)}) exceeds configured daily cap "
                f"({format_inr(daily_cap)}) across {recent_24h} recent transactions."
            ),
            "severity": "high",
        })

    if findings:
        det_assessment = "Evidence-supported risk indicators detected"
        det_summary = (
            f"Identified {len(findings)} evidence-supported suspicious indicator(s) for {tx['transaction_code']} "
            "based on transaction velocity, splitting cluster, or behavioural deviation."
        )
    else:
        det_assessment = "No fraud indicators supported by evidence"
        det_summary = (
            f"Evaluated {tx['transaction_code']} ({format_inr(amount)}) for splitting, frequency spikes, and "
            "behavioural anomalies. No fraud indicator is supported; amount magnitude alone is not treated as fraud."
        )

    facts = {
        "transaction_code": tx["transaction_code"],
        "sender_name": tx["sender_name"],
        "receiver_name": tx["receiver_name"],
        "amount_inr": amount,
        "payment_mode": tx["payment_mode"],
        "is_new_beneficiary": tx.get("is_new_beneficiary"),
        "recent_24h_tx_count": recent_24h,
        "avg_monthly_tx_count": avg_monthly,
        "typical_amount_inr": typical,
        "daily_cumulative_amount": daily_cum,
        "bank_daily_limit": daily_cap,
        "related_same_receiver_or_split_records": [
            {
                "transaction_code": h["transaction_code"],
                "amount": h["amount"],
                "payment_mode": h["payment_mode"],
                "splitting_group_id": h.get("splitting_group_id"),
            }
            for h in same_group
        ],
        "deterministic_fraud_indicators": findings,
        "missing_information": missing_info,
    }

    ai = await invoke_gemini_specialist(
        agent_name="Fraud Detection Agent",
        responsibility=(
            "Identify suspicious transaction patterns, unusual frequency, possible transaction splitting, "
            "and evidence-supported malpractice indicators. Never declare fraud based only on a high amount."
        ),
        facts=facts,
        extra_instructions=(
            "If deterministic_fraud_indicators is empty and no splitting/velocity evidence exists in Supplied Facts, "
            "you MUST NOT fabricate fraud alerts based on high transaction amount."
        ),
    )

    if ai:
        merged_findings = list(findings)
        for item in ai["findings"]:
            # Guard against AI inventing fraud solely due to high amount when no behavioural evidence exists
            low_exp = item["explanation"].lower()
            if not findings and ("high amount" in low_exp or "large amount" in low_exp) and "splitting" not in low_exp:
                continue
            if not any(f["title"].lower() == item["title"].lower() for f in merged_findings):
                merged_findings.append(item)
        merged_missing = list(dict.fromkeys([*missing_info, *ai["missing_information"]]))
        return {
            "agent_key": "fraud_detection",
            "name": "Fraud Detection Agent",
            "engine": "gemini",
            "assessment": ai["assessment"],
            "summary": ai["summary"],
            "findings": merged_findings,
            "missing_information": merged_missing,
            "challenged_claims": [],
        }

    return {
        "agent_key": "fraud_detection",
        "name": "Fraud Detection Agent",
        "engine": "deterministic_fallback",
        "assessment": det_assessment,
        "summary": det_summary,
        "findings": findings,
        "missing_information": missing_info,
        "challenged_claims": [],
    }
