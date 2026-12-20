"""Agent 1 — Transaction Analysis Agent."""
from __future__ import annotations

from typing import Any

from app.agents.common import format_inr, invoke_gemini_specialist


async def run_transaction_analysis_agent(
    tx: dict[str, Any],
    sender_history: list[dict[str, Any]],
) -> dict[str, Any]:
    """Examine amount, sender/receiver context, available history, patterns, and missing fields."""
    amount = float(tx["amount"])
    typical = tx.get("typical_amount_inr")
    avg_monthly = tx.get("avg_monthly_tx_count")
    recent_24h = tx.get("recent_24h_tx_count")
    recent_7d = tx.get("recent_7d_tx_count")
    account_age = tx.get("account_age_days")
    kyc_status = tx.get("kyc_status")

    findings: list[dict[str, str]] = []
    missing_info: list[str] = []

    if typical is None:
        missing_info.append("Historical average transaction amount baseline is missing for this customer.")
    elif amount >= typical * 3.0:
        findings.append({
            "title": "Transaction exceeds historical customer baseline",
            "explanation": (
                f"Current transfer of {format_inr(amount)} is {amount / typical:.1f}x the customer's "
                f"historical baseline of {format_inr(typical)}."
            ),
            "severity": "medium",
        })

    if recent_24h is None or avg_monthly is None:
        missing_info.append("Recent 24-hour or monthly transaction frequency baseline is incomplete.")
    elif avg_monthly > 0 and recent_24h >= max(5, avg_monthly):
        findings.append({
            "title": "Unusual short-term transaction frequency",
            "explanation": (
                f"{recent_24h} transactions recorded in the last 24 hours against a typical monthly average of {avg_monthly}."
            ),
            "severity": "medium",
        })

    same_receiver_history = [h for h in sender_history if h.get("receiver_name") == tx.get("receiver_name")]
    if same_receiver_history:
        combined_total = amount + sum(float(h["amount"]) for h in same_receiver_history)
        findings.append({
            "title": "Repeated recent transfers to the same beneficiary",
            "explanation": (
                f"Found {len(same_receiver_history)} other demonstration transaction(s) from {tx['sender_name']} "
                f"to {tx['receiver_name']} (combined total {format_inr(combined_total)})."
            ),
            "severity": "medium",
        })

    if tx.get("is_new_beneficiary"):
        findings.append({
            "title": "New or unestablished beneficiary",
            "explanation": f"{tx['receiver_name']} is marked as a newly added beneficiary for {tx['sender_name']}.",
            "severity": "low",
        })

    if not tx.get("purpose_description"):
        missing_info.append("Transaction purpose or remittance description is not provided.")
    if not tx.get("bank_name") or not tx.get("bank_code"):
        missing_info.append("Remitter bank identification is missing.")
    if kyc_status and kyc_status != "verified":
        findings.append({
            "title": "Customer KYC verification incomplete",
            "explanation": f"Customer KYC status is currently '{kyc_status}', requiring verification before reliance.",
            "severity": "medium",
        })
    elif not kyc_status:
        missing_info.append("Customer KYC verification status is unavailable.")

    if account_age is None:
        missing_info.append("Sender account age is unavailable.")

    # Deterministic baseline summary
    baseline_part = (
        f"Compared against customer baseline ({format_inr(typical)}, avg {avg_monthly}/month)"
        if typical is not None and avg_monthly is not None
        else "Historical baseline is incomplete"
    )
    det_summary = (
        f"Analyzed {format_inr(amount)} {tx['payment_mode']} transfer from {tx['sender_name']} "
        f"to {tx['receiver_name']}. {baseline_part}; {len(sender_history)} related sender history "
        f"record(s) inspected and {len(missing_info)} missing data item(s) identified."
    )
    det_assessment = (
        "Anomalies or incomplete history noted"
        if findings or missing_info
        else "Consistent with available customer history"
    )

    facts = {
        "transaction_code": tx["transaction_code"],
        "sender_name": tx["sender_name"],
        "receiver_name": tx["receiver_name"],
        "receiver_type": tx.get("receiver_type"),
        "is_new_beneficiary": tx.get("is_new_beneficiary"),
        "amount_inr": amount,
        "payment_mode": tx["payment_mode"],
        "purpose_description": tx.get("purpose_description"),
        "customer_baseline": {
            "account_age_days": account_age,
            "kyc_status": kyc_status,
            "typical_amount_inr": typical,
            "avg_monthly_tx_count": avg_monthly,
            "recent_24h_tx_count": recent_24h,
            "recent_7d_tx_count": recent_7d,
        },
        "related_sender_transactions": [
            {
                "transaction_code": h["transaction_code"],
                "receiver_name": h["receiver_name"],
                "amount": h["amount"],
                "payment_mode": h["payment_mode"],
                "tx_timestamp": h.get("tx_timestamp"),
            }
            for h in sender_history
        ],
        "deterministic_findings": findings,
        "missing_information": missing_info,
    }

    ai = await invoke_gemini_specialist(
        agent_name="Transaction Analysis Agent",
        responsibility=(
            "Examine transaction amount, sender and receiver details, available history, "
            "unusual frequency, unusual patterns, historical comparison, and missing information."
        ),
        facts=facts,
    )

    if ai:
        merged_findings = list(findings)
        for item in ai["findings"]:
            if not any(f["title"].lower() == item["title"].lower() for f in merged_findings):
                merged_findings.append(item)
        merged_missing = list(dict.fromkeys([*missing_info, *ai["missing_information"]]))
        return {
            "agent_key": "transaction_analysis",
            "name": "Transaction Analysis Agent",
            "engine": "gemini",
            "assessment": ai["assessment"],
            "summary": ai["summary"],
            "findings": merged_findings,
            "missing_information": merged_missing,
            "challenged_claims": [],
        }

    return {
        "agent_key": "transaction_analysis",
        "name": "Transaction Analysis Agent",
        "engine": "deterministic_fallback",
        "assessment": det_assessment,
        "summary": det_summary,
        "findings": findings,
        "missing_information": missing_info,
        "challenged_claims": [],
    }
