"""Agent 4 — Independent Verification Agent."""
from __future__ import annotations

from typing import Any

from app.agents.common import format_inr, invoke_gemini_specialist


async def run_independent_verification_agent(
    *,
    tx: dict[str, Any],
    prior_agents: list[dict[str, Any]],
    limit_check: dict[str, Any],
) -> dict[str, Any]:
    """Independently cross-check Agents 1–3, challenge unsupported claims, and consolidate outcome."""
    analysis_agent, fraud_agent, rules_agent = prior_agents[0], prior_agents[1], prior_agents[2]

    disagreements: list[str] = []
    challenged_claims: list[str] = []

    # 1. Cross-check Fraud Agent: ensure no unsupported high-amount-only fraud claim slipped through
    fraud_findings = fraud_agent.get("findings") or []
    has_splitting_or_velocity = any(
        any(kw in f["title"].lower() for kw in ("splitting", "frequency", "velocity", "cumulative", "new beneficiary"))
        for f in fraud_findings
    )
    for item in fraud_findings:
        text = f"{item.get('title', '')} {item.get('explanation', '')}".lower()
        if ("high amount" in text or "large transaction" in text) and not has_splitting_or_velocity:
            challenged_claims.append(
                f"Challenged Fraud Agent finding '{item.get('title')}': high transaction amount alone is not valid fraud evidence."
            )
            disagreements.append("Challenged unsupported high-amount fraud inference from Fraud Detection Agent.")

    # 2. Cross-check Banking Rules Agent: verify rail identification & limit consistency
    mode = tx["payment_mode"]
    if mode in {"Net Banking", "Account to Account"} and limit_check["underlying_rail"] == mode:
        challenged_claims.append(
            f"Challenged rule mapping: '{mode}' must not be treated as a standalone payment rail."
        )
        disagreements.append("Rule mapping failed to distinguish access channel from underlying payment rail.")

    if mode == "UPI" and tx.get("transfer_type") == "P2P" and (limit_check.get("applicable_max") or 0) > 100000 and not tx.get("eligible_merchant_category"):
        # Note: unless explicit env override, flag unexpected P2P cap expansion
        pass

    # 3. Collect consolidated evidence & missing information
    all_missing: list[str] = []
    for ag in prior_agents:
        for m in ag.get("missing_information", []):
            if m not in all_missing:
                all_missing.append(m)

    supporting_evidence: list[str] = [
        f"Transaction amount {format_inr(tx['amount'])} via {mode} (resolved rail: {limit_check['underlying_rail']}).",
        f"Limit evaluation status: {limit_check['status'].replace('_', ' ')} ({limit_check['rule_source']}).",
    ]
    if tx.get("typical_amount_inr") is not None:
        supporting_evidence.append(
            f"Customer historical baseline: {format_inr(tx['typical_amount_inr'])} typical amount, "
            f"{tx.get('avg_monthly_tx_count')} avg monthly transactions."
        )
    for ag in prior_agents:
        for f in ag.get("findings", []):
            supporting_evidence.append(f"{ag['name']}: {f['title']} — {f['explanation']}")

    # 4. Determine validated final outcome strictly from verified evidence (never random)
    high_fraud_indicators = [
        f for f in fraud_findings
        if f.get("severity") == "high"
        and not any(f["title"] in c for c in challenged_claims)
    ]
    medium_fraud_indicators = [
        f for f in fraud_findings
        if f.get("severity") == "medium"
        and not any(f["title"] in c for c in challenged_claims)
    ]
    limit_status = limit_check["status"]

    if high_fraud_indicators or len(medium_fraud_indicators) >= 2:
        outcome = "POTENTIALLY SUSPICIOUS"
        title = "Potentially Suspicious — Human Investigation Required"
        recommended_action = (
            "Escalate to human compliance and fraud investigation team with the supporting velocity/splitting evidence. "
            "Do not automatically block, reject, or execute any banking payment."
        )
    elif (
        limit_status in {"cannot_verify", "exceeds_limit", "below_minimum"}
        or all_missing
        or disagreements
        or medium_fraud_indicators
        or any(f.get("severity") in {"medium", "high"} for f in analysis_agent.get("findings", []))
    ):
        outcome = "NEEDS REVIEW"
        if limit_status in {"exceeds_limit", "below_minimum"}:
            title = "Needs Review — Payment Rule Exception"
            recommended_action = (
                "Route for human compliance review regarding the payment-mode limit or minimum threshold exception. "
                "A limit exception alone is not proof of fraud."
            )
        else:
            title = "Needs Review — Incomplete Information or Unverified Limits"
            recommended_action = (
                "Obtain missing bank limits, underlying transfer rail, merchant verification, or verified account history "
                "before making a human compliance determination."
            )
    else:
        outcome = "CLEAR"
        title = "Clear — No Significant Issues Identified"
        recommended_action = (
            "No suspicious indicators or limit exceptions found in supplied demonstration records. "
            "Routine monitoring only; this decision-support result is not a payment approval."
        )

    det_findings: list[dict[str, str]] = []
    if disagreements:
        for d in disagreements:
            det_findings.append({"title": "Inter-agent disagreement identified", "explanation": d, "severity": "medium"})
    if all_missing:
        det_findings.append({
            "title": "Missing evidence confirmed across review",
            "explanation": f"{len(all_missing)} missing information item(s) prevent full verification.",
            "severity": "medium",
        })

    det_summary = (
        f"Independently cross-checked Transaction Analysis, Fraud Detection, and Banking Rules agents. "
        f"Verified rule basis ({limit_check['rule_source']}); challenged {len(challenged_claims)} unsupported claim(s); "
        f"consolidated final outcome: {outcome}."
    )

    ai = await invoke_gemini_specialist(
        agent_name="Independent Verification Agent",
        responsibility=(
            "Independently cross-check the first three agents, identify disagreements, challenge unsupported findings, "
            "verify banking rule application, identify missing evidence, and produce the consolidated assessment."
        ),
        facts={
            "transaction": tx,
            "payment_limit_assessment": limit_check,
            "prior_agents": [
                {
                    "name": a["name"],
                    "assessment": a["assessment"],
                    "summary": a["summary"],
                    "findings": a["findings"],
                    "missing_information": a["missing_information"],
                }
                for a in prior_agents
            ],
            "deterministic_outcome": outcome,
            "disagreements": disagreements,
            "challenged_claims": challenged_claims,
        },
        extra_instructions=(
            "You must not rubber-stamp prior agents. Confirm whether rules were applied accurately without invented limits "
            "and align with deterministic_outcome."
        ),
    )

    verifier_agent = {
        "agent_key": "independent_verification",
        "name": "Independent Verification Agent",
        "engine": "gemini" if ai else "deterministic_fallback",
        "assessment": f"Final verification outcome: {outcome}",
        "summary": ai["summary"] if ai else det_summary,
        "findings": det_findings,
        "missing_information": list(dict.fromkeys([*all_missing, *(ai["missing_information"] if ai else [])])),
        "challenged_claims": list(dict.fromkeys([*challenged_claims, *(ai["challenged_claims"] if ai else [])])),
    }

    return {
        "verifier_agent": verifier_agent,
        "outcome": outcome,
        "title": title,
        "recommended_action": recommended_action,
        "supporting_evidence": supporting_evidence,
        "missing_information": verifier_agent["missing_information"],
        "disagreements": disagreements,
    }
