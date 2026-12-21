"""Orchestrator for National Indian Bank 4-Agent Transaction Validation Workflow."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.agents.banking_rules_agent import run_banking_rules_agent
from app.agents.fraud_detection_agent import run_fraud_detection_agent
from app.agents.independent_verification_agent import run_independent_verification_agent
from app.agents.transaction_analysis_agent import run_transaction_analysis_agent
from app.services.banking_store import (
    fetch_active_rules,
    fetch_demo_transactions,
    fetch_transaction_context,
    fetch_validation_history,
    persist_validation_report,
)

_IN_FLIGHT_LOCKS: dict[str, asyncio.Lock] = {}


def _get_lock(user_id: str, transaction_code: str) -> asyncio.Lock:
    key = f"{user_id}:{transaction_code}"
    if key not in _IN_FLIGHT_LOCKS:
        _IN_FLIGHT_LOCKS[key] = asyncio.Lock()
    return _IN_FLIGHT_LOCKS[key]


async def get_amount_ranges(user_jwt: str | None = None) -> list[dict[str, Any]]:
    transactions, _ = await fetch_demo_transactions(user_jwt)
    ranges = []
    for i in range(1, 20):
        low = i * 100000
        high = (i + 1) * 100000
        count = sum(1 for t in transactions if low <= float(t["amount"]) < high)
        ranges.append({
            "id": f"{i}-{i + 1}",
            "label": f"₹{i}–{i + 1} lakh",
            "min_amount": low,
            "max_amount": high,
            "transaction_count": count,
        })
    return ranges


async def get_transactions_by_range(range_id: str, user_jwt: str | None = None) -> list[dict[str, Any]]:
    try:
        low_band, high_band = [int(x) for x in range_id.split("-")]
    except Exception as exc:
        raise KeyError("Unknown amount range.") from exc
    if low_band < 1 or high_band != low_band + 1 or high_band > 20:
        raise KeyError("Unknown amount range.")

    low = low_band * 100000
    high = high_band * 100000
    transactions, _ = await fetch_demo_transactions(user_jwt)
    return [t for t in transactions if low <= float(t["amount"]) < high]


async def get_all_transactions(user_jwt: str | None = None) -> list[dict[str, Any]]:
    transactions, _ = await fetch_demo_transactions(user_jwt)
    return transactions


async def get_reports_summary(user_id: str, user_jwt: str | None = None) -> dict[str, Any]:
    history = await fetch_validation_history(user_id=user_id, user_jwt=user_jwt, limit=200)
    total = len(history)
    outcomes = {"CLEAR": 0, "POTENTIALLY SUSPICIOUS": 0, "NEEDS REVIEW": 0}
    by_mode: dict[str, dict[str, Any]] = {}
    for item in history:
        out = item.get("outcome", "NEEDS REVIEW")
        if out in outcomes:
            outcomes[out] += 1
        mode = item.get("payment_mode") or "Unknown"
        bucket = by_mode.setdefault(
            mode,
            {
                "payment_mode": mode,
                "total": 0,
                "clear": 0,
                "potentially_suspicious": 0,
                "needs_review": 0,
                "total_amount": 0.0,
            },
        )
        bucket["total"] += 1
        bucket["total_amount"] += float(item.get("amount") or 0.0)
        if out == "CLEAR":
            bucket["clear"] += 1
        elif out == "POTENTIALLY SUSPICIOUS":
            bucket["potentially_suspicious"] += 1
        else:
            bucket["needs_review"] += 1

    return {
        "total_validations": total,
        "outcomes": outcomes,
        "by_payment_mode": sorted(by_mode.values(), key=lambda x: x["total"], reverse=True),
        "recent_reports": history[:15],
    }


async def run_four_agent_validation(
    *,
    transaction_id: str,
    user_id: str,
    user_jwt: str | None = None,
) -> dict[str, Any]:
    """Execute the 4-agent workflow sequentially for one selected transaction and persist to Supabase."""
    lock = _get_lock(user_id, transaction_id)
    if lock.locked():
        raise ValueError("Validation for this transaction is already in progress.")

    async with lock:
        tx, sender_history, data_source = await fetch_transaction_context(transaction_id, user_jwt)
        if not tx:
            raise KeyError("Transaction not found.")

        rules, rule_source_backend = await fetch_active_rules(user_jwt)
        rule_version = rules[0].get("rule_version", "2026.1") if rules else "2026.1"

        # Step 2–4: Specialist agents 1, 2, 3
        agent_1 = await run_transaction_analysis_agent(tx, sender_history)
        agent_2 = await run_fraud_detection_agent(tx, sender_history)
        agent_3_full = await run_banking_rules_agent(tx, rules)
        limit_check = agent_3_full.pop("limit_check")

        prior_agents = [agent_1, agent_2, agent_3_full]

        # Step 5: Independent Verification Agent cross-checks Agents 1–3
        verification = await run_independent_verification_agent(
            tx=tx,
            prior_agents=prior_agents,
            limit_check=limit_check,
        )

        all_agents = prior_agents + [verification["verifier_agent"]]
        engines = {a["engine"] for a in all_agents}
        if engines == {"gemini"}:
            engine_mode = "gemini"
        elif engines == {"deterministic_fallback"}:
            engine_mode = "deterministic_fallback"
        else:
            engine_mode = "mixed"

        validation_id = str(uuid4())
        validated_at = datetime.now(timezone.utc).isoformat()

        report = {
            "validation_id": validation_id,
            "transaction": tx,
            "outcome": verification["outcome"],
            "title": verification["title"],
            "engine_mode": engine_mode,
            "rule_version": rule_version,
            "data_source": data_source,
            "rules_source": rule_source_backend,
            "payment_limit": limit_check,
            "supporting_evidence": verification["supporting_evidence"],
            "missing_information": verification["missing_information"],
            "disagreements": verification["disagreements"],
            "recommended_action": verification["recommended_action"],
            "agents": all_agents,
            "validated_at": validated_at,
            "disclaimer": (
                "Fictional demonstration records and configurable rules only. National Indian Bank Transaction Intelligence "
                "is a decision-support prototype and never approves, rejects, blocks, or executes real banking transactions."
            ),
        }

        _, persistence_mode = await persist_validation_report(
            user_id=user_id,
            user_jwt=user_jwt,
            report=report,
        )
        report["persistence_mode"] = persistence_mode
        return report
