"""Agent 3 — Banking Rules & Compliance Agent."""
from __future__ import annotations

import os
from typing import Any

from app.agents.common import format_inr, invoke_gemini_specialist


def _find_rule(
    rules: list[dict[str, Any]],
    *,
    rail: str,
    scope: str,
    bank_code: str | None = None,
) -> dict[str, Any] | None:
    for r in rules:
        if not r.get("is_active", True):
            continue
        if r.get("rule_scope") != scope:
            continue
        if r.get("underlying_rail") != rail:
            continue
        if scope == "bank_specific" and r.get("bank_code") != bank_code:
            continue
        return r
    return None


def evaluate_payment_rules(tx: dict[str, Any], rules: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministically evaluate RBI/NPCI and bank-specific rules without inventing missing caps."""
    mode = tx["payment_mode"]
    amount = float(tx["amount"])
    bank_code = tx.get("bank_code")
    bank_name = tx.get("bank_name")
    raw_rail = tx.get("underlying_rail")
    transfer_type = tx.get("transfer_type") or "UNKNOWN"
    daily_cum = tx.get("daily_cumulative_amount")
    tx_bank_single = tx.get("bank_single_tx_limit")
    tx_bank_daily = tx.get("bank_daily_limit")

    missing_banking_info: list[str] = []
    rule_version = rules[0].get("rule_version", "2026.1") if rules else "2026.1"

    # Resolve underlying rail without treating Net Banking or A2A as standalone rails
    if mode == "UPI":
        resolved_rail = "UPI_P2M" if transfer_type == "P2M" else ("UPI_P2P" if transfer_type == "P2P" else "UNKNOWN")
    elif mode in {"NEFT", "IMPS", "RTGS"}:
        resolved_rail = mode
    else:
        # Net Banking or Account to Account
        resolved_rail = raw_rail if raw_rail in {"NEFT", "IMPS", "RTGS", "INTERNAL"} else (
            transfer_type if transfer_type in {"NEFT", "IMPS", "RTGS", "INTERNAL"} else "UNKNOWN"
        )

    if resolved_rail == "UNKNOWN":
        missing_banking_info.append(
            f"Underlying transfer rail for '{mode}' is not specified (must distinguish Internal, IMPS, NEFT, or RTGS)."
        )
        if not bank_name or not bank_code:
            missing_banking_info.append("Remitter bank name/code and bank-configured limits are missing.")
        return {
            "status": "cannot_verify",
            "payment_mode": mode,
            "underlying_rail": "Unknown (rail not identified)",
            "transfer_type": transfer_type,
            "applicable_min": None,
            "applicable_max": None,
            "daily_limit": None,
            "daily_cumulative_amount": daily_cum,
            "rule_scope": "unverified",
            "rule_source": "No universal limit applies without an identified payment rail.",
            "effective_date": None,
            "rule_version": rule_version,
            "basis": (
                f"'{mode}' is an access channel or destination label, not a standalone payment rail with a universal cap."
            ),
            "note": "Identify the underlying transfer rail and remitter bank limits before verifying compliance.",
            "missing_banking_info": missing_banking_info,
        }

    # Evaluate UPI (P2P vs P2M)
    if resolved_rail in {"UPI_P2P", "UPI_P2M"}:
        if resolved_rail == "UPI_P2P":
            rule = _find_rule(rules, rail="UPI_P2P", scope="rbi_npci") or {}
            env_override = os.getenv("NIB_DEMO_UPI_P2P_LIMIT") or os.getenv("AIPG_DEMO_UPI_P2P_LIMIT")
            max_cap = float(env_override) if env_override else float(rule.get("max_amount") or 100000.0)
            daily_cap = tx_bank_daily if tx_bank_daily is not None else (float(rule["daily_limit"]) if rule.get("daily_limit") else max_cap)
            exceeds_single = amount > max_cap
            exceeds_daily = daily_cum is not None and daily_cap is not None and daily_cum > daily_cap
            status = "exceeds_limit" if (exceeds_single or exceeds_daily) else "within_limit"
            return {
                "status": status,
                "payment_mode": mode,
                "underlying_rail": "UPI (P2P)",
                "transfer_type": "P2P",
                "applicable_min": float(rule.get("min_amount") or 1.0),
                "applicable_max": max_cap,
                "daily_limit": daily_cap,
                "daily_cumulative_amount": daily_cum,
                "rule_scope": "rbi_npci",
                "rule_source": rule.get("rule_source") or "NPCI UPI Procedural Guidelines",
                "effective_date": str(rule.get("effective_date") or "2025-01-01"),
                "rule_version": rule.get("rule_version") or rule_version,
                "basis": f"Standard UPI P2P per-transaction cap of {format_inr(max_cap)}. Merchant exceptions do not apply to P2P.",
                "note": (
                    f"{format_inr(amount)} exceeds the {format_inr(max_cap)} UPI P2P cap."
                    if exceeds_single
                    else "Within the configured UPI P2P cap."
                ),
                "missing_banking_info": missing_banking_info,
            }

        # UPI P2M
        rule = _find_rule(rules, rail="UPI_P2M", scope="rbi_npci") or {}
        std_cap = float(rule.get("max_amount") or 100000.0)
        elig_cap = float(rule.get("eligible_merchant_max_amount") or 500000.0)
        eligible_cat = bool(tx.get("eligible_merchant_category"))
        verified_cat = bool(tx.get("merchant_category_verified"))
        if eligible_cat and verified_cat:
            applicable_cap = elig_cap
            basis = (
                f"Eligible verified merchant category ({tx.get('merchant_category') or 'Verified P2M'}) "
                f"qualifies for the {format_inr(elig_cap)} UPI P2M cap."
            )
            status = "exceeds_limit" if amount > applicable_cap else "within_limit"
            note = "Merchant category eligibility and verification confirmed in record."
        else:
            applicable_cap = std_cap
            if not verified_cat:
                missing_banking_info.append("Merchant category eligibility verification is missing or unconfirmed.")
            if amount > std_cap:
                status = "exceeds_limit"
                note = (
                    f"Merchant category '{tx.get('merchant_category') or 'Unspecified'}' is not verified as eligible; "
                    f"higher P2M cap cannot be applied, so {format_inr(amount)} exceeds standard {format_inr(std_cap)} cap."
                )
            else:
                status = "within_limit"
                note = "Within standard ₹1,00,000 UPI P2M cap."
            basis = f"Standard UPI P2M cap of {format_inr(std_cap)} applies unless eligible category is verified."
        return {
            "status": status,
            "payment_mode": mode,
            "underlying_rail": "UPI (P2M)",
            "transfer_type": "P2M",
            "applicable_min": float(rule.get("min_amount") or 1.0),
            "applicable_max": applicable_cap,
            "daily_limit": tx_bank_daily,
            "daily_cumulative_amount": daily_cum,
            "rule_scope": "rbi_npci",
            "rule_source": rule.get("rule_source") or "NPCI UPI Merchant Category Circular",
            "effective_date": str(rule.get("effective_date") or "2025-01-01"),
            "rule_version": rule.get("rule_version") or rule_version,
            "basis": basis,
            "note": note,
            "missing_banking_info": missing_banking_info,
        }

    # Evaluate RTGS, NEFT, IMPS, INTERNAL
    rbi_rule = _find_rule(rules, rail=resolved_rail, scope="rbi_npci")
    bank_rule = _find_rule(rules, rail=resolved_rail, scope="bank_specific", bank_code=bank_code) if bank_code else None

    min_req = (
        float(bank_rule["min_amount"])
        if bank_rule and bank_rule.get("min_amount") is not None
        else (float(rbi_rule["min_amount"]) if rbi_rule and rbi_rule.get("min_amount") is not None else None)
    )
    bank_single_cap = (
        tx_bank_single
        if tx_bank_single is not None
        else (float(bank_rule["max_amount"]) if bank_rule and bank_rule.get("max_amount") is not None else None)
    )
    rbi_single_cap = float(rbi_rule["max_amount"]) if rbi_rule and rbi_rule.get("max_amount") is not None else None
    effective_daily_cap = (
        tx_bank_daily
        if tx_bank_daily is not None
        else (float(bank_rule["daily_limit"]) if bank_rule and bank_rule.get("daily_limit") is not None else None)
    )

    sources = []
    if rbi_rule:
        sources.append(f"{rbi_rule['rule_source']} (eff. {rbi_rule['effective_date']})")
    if bank_rule:
        sources.append(f"{bank_rule['rule_source']} (eff. {bank_rule['effective_date']})")
    rule_source = "; ".join(sources) if sources else "Bank-specific policy not configured"
    effective_date = str((bank_rule or rbi_rule or {}).get("effective_date") or "2026-01-01")

    # RTGS minimum check first (₹2,00,000 RBI rule)
    if resolved_rail == "RTGS" and min_req is not None and amount < min_req:
        return {
            "status": "below_minimum",
            "payment_mode": mode,
            "underlying_rail": "RTGS",
            "transfer_type": transfer_type,
            "applicable_min": min_req,
            "applicable_max": bank_single_cap,
            "daily_limit": effective_daily_cap,
            "daily_cumulative_amount": daily_cum,
            "rule_scope": "rbi_npci" if not bank_rule else "rbi_npci_and_bank_specific",
            "rule_source": rule_source,
            "effective_date": effective_date,
            "rule_version": (bank_rule or rbi_rule or {}).get("rule_version") or rule_version,
            "basis": f"RBI mandates a minimum RTGS transfer amount of {format_inr(min_req)}.",
            "note": f"{format_inr(amount)} is below the ₹2,00,000 RTGS minimum threshold.",
            "missing_banking_info": missing_banking_info,
        }

    # Check single-tx cap & daily cap
    applicable_max = min([x for x in [rbi_single_cap, bank_single_cap] if x is not None], default=None)

    if not bank_name or not bank_code:
        missing_banking_info.append("Remitter bank name and bank code are missing.")
    if bank_single_cap is None and resolved_rail in {"NEFT", "RTGS", "INTERNAL"}:
        missing_banking_info.append(
            f"Bank-specific {resolved_rail} single-transaction limit is not configured for {bank_name or 'this bank'}."
        )
    if effective_daily_cap is None:
        missing_banking_info.append(f"Bank-specific daily {resolved_rail} limit is unavailable.")
    elif daily_cum is None:
        missing_banking_info.append("Cumulative daily outflow figure is unavailable for daily limit check.")

    if applicable_max is not None and amount > applicable_max:
        return {
            "status": "exceeds_limit",
            "payment_mode": mode,
            "underlying_rail": resolved_rail,
            "transfer_type": transfer_type,
            "applicable_min": min_req,
            "applicable_max": applicable_max,
            "daily_limit": effective_daily_cap,
            "daily_cumulative_amount": daily_cum,
            "rule_scope": "rbi_npci_and_bank_specific" if bank_rule else "rbi_npci",
            "rule_source": rule_source,
            "effective_date": effective_date,
            "rule_version": (bank_rule or rbi_rule or {}).get("rule_version") or rule_version,
            "basis": (
                f"Configured {resolved_rail} single-transaction cap is {format_inr(applicable_max)}."
            ),
            "note": f"{format_inr(amount)} exceeds the applicable {format_inr(applicable_max)} cap.",
            "missing_banking_info": missing_banking_info,
        }

    if effective_daily_cap is not None and daily_cum is not None and daily_cum > effective_daily_cap:
        return {
            "status": "exceeds_limit",
            "payment_mode": mode,
            "underlying_rail": resolved_rail,
            "transfer_type": transfer_type,
            "applicable_min": min_req,
            "applicable_max": applicable_max,
            "daily_limit": effective_daily_cap,
            "daily_cumulative_amount": daily_cum,
            "rule_scope": "rbi_npci_and_bank_specific" if bank_rule else "bank_specific",
            "rule_source": rule_source,
            "effective_date": effective_date,
            "rule_version": (bank_rule or rbi_rule or {}).get("rule_version") or rule_version,
            "basis": f"Configured {resolved_rail} daily limit is {format_inr(effective_daily_cap)}.",
            "note": f"Daily cumulative outflow ({format_inr(daily_cum)}) exceeds {format_inr(effective_daily_cap)}.",
            "missing_banking_info": missing_banking_info,
        }

    # For NEFT, RTGS, INTERNAL: if bank-specific cap is missing, we CANNOT invent a cap -> Cannot Verify!
    if bank_single_cap is None and resolved_rail in {"NEFT", "RTGS", "INTERNAL"}:
        rbi_basis = (
            "RBI does not prescribe a universal upper NEFT limit; bank-specific channel/customer restrictions govern."
            if resolved_rail == "NEFT"
            else (
                "RBI sets a ₹2,00,000 minimum for RTGS with no universal upper limit; bank-specific restrictions govern."
                if resolved_rail == "RTGS"
                else "Intra-bank internal transfers depend on bank-specific policy limits."
            )
        )
        return {
            "status": "cannot_verify",
            "payment_mode": mode,
            "underlying_rail": resolved_rail,
            "transfer_type": transfer_type,
            "applicable_min": min_req,
            "applicable_max": None,
            "daily_limit": effective_daily_cap,
            "daily_cumulative_amount": daily_cum,
            "rule_scope": "rbi_npci" if rbi_rule else "unverified",
            "rule_source": rule_source,
            "effective_date": effective_date if rbi_rule else None,
            "rule_version": (rbi_rule or {}).get("rule_version") or rule_version,
            "basis": rbi_basis,
            "note": "Cannot verify bank-specific limits because remitter bank cap is missing or unconfigured.",
            "missing_banking_info": missing_banking_info,
        }

    # IMPS within NPCI ₹5L cap, check if bank limits were missing
    if resolved_rail == "IMPS" and bank_single_cap is None:
        return {
            "status": "cannot_verify",
            "payment_mode": mode,
            "underlying_rail": "IMPS",
            "transfer_type": transfer_type,
            "applicable_min": min_req,
            "applicable_max": rbi_single_cap,
            "daily_limit": effective_daily_cap,
            "daily_cumulative_amount": daily_cum,
            "rule_scope": "rbi_npci",
            "rule_source": rule_source,
            "effective_date": effective_date,
            "rule_version": (rbi_rule or {}).get("rule_version") or rule_version,
            "basis": f"Amount is within NPCI IMPS cap ({format_inr(rbi_single_cap)}), but bank-specific restrictions are missing.",
            "note": "Confirm remitter bank IMPS channel and daily caps before relying on this check.",
            "missing_banking_info": missing_banking_info,
        }

    return {
        "status": "within_limit",
        "payment_mode": mode,
        "underlying_rail": resolved_rail,
        "transfer_type": transfer_type,
        "applicable_min": min_req,
        "applicable_max": applicable_max,
        "daily_limit": effective_daily_cap,
        "daily_cumulative_amount": daily_cum,
        "rule_scope": "rbi_npci_and_bank_specific" if (rbi_rule and bank_rule) else ("bank_specific" if bank_rule else "rbi_npci"),
        "rule_source": rule_source,
        "effective_date": effective_date,
        "rule_version": (bank_rule or rbi_rule or {}).get("rule_version") or rule_version,
        "basis": (
            f"Evaluated {resolved_rail} transfer against RBI/NPCI baseline and configured {bank_name or 'bank'} limits."
        ),
        "note": (
            f"{format_inr(amount)} satisfies minimum ({format_inr(min_req)}) and single-transaction cap ({format_inr(applicable_max)})."
        ),
        "missing_banking_info": missing_banking_info,
    }


async def run_banking_rules_agent(
    tx: dict[str, Any],
    rules: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run Banking Rules & Compliance Agent over configurable ruleset + optional Gemini summary."""
    limit_check = evaluate_payment_rules(tx, rules)
    findings: list[dict[str, str]] = []
    missing_info = list(limit_check["missing_banking_info"])

    status = limit_check["status"]
    if status == "exceeds_limit":
        findings.append({
            "title": "Configured payment limit exceeded",
            "explanation": f"{limit_check['note']} ({limit_check['rule_source']}).",
            "severity": "medium",
        })
    elif status == "below_minimum":
        findings.append({
            "title": "Payment rail minimum requirement not met",
            "explanation": f"{limit_check['note']} ({limit_check['rule_source']}).",
            "severity": "medium",
        })
    elif status == "cannot_verify":
        findings.append({
            "title": "Cannot verify bank-specific or rail limits",
            "explanation": limit_check["note"],
            "severity": "medium",
        })

    det_summary = (
        f"Payment mode '{tx['payment_mode']}' mapped to rail '{limit_check['underlying_rail']}'. "
        f"Result: {status.replace('_', ' ').title()}. {limit_check['basis']}"
    )
    det_assessment = {
        "within_limit": "Within configured rules and limits",
        "exceeds_limit": "Limit exception identified (requires compliance review)",
        "below_minimum": "Below minimum rail threshold",
        "cannot_verify": "Cannot Verify — missing rail or bank-specific limits",
    }[status]

    ai = await invoke_gemini_specialist(
        agent_name="Banking Rules & Compliance Agent",
        responsibility=(
            "Identify payment mode, underlying rail, RBI/NPCI vs bank-specific limits, minimum/maximum rules, "
            "daily limits, and missing banking information. Never invent bank limits."
        ),
        facts={"transaction": tx, "deterministic_rule_evaluation": limit_check},
        extra_instructions=(
            "You MUST respect deterministic_rule_evaluation.status exactly. "
            "If status is cannot_verify, state clearly that bank or transfer-rail limits cannot be verified."
        ),
    )

    if ai:
        return {
            "agent_key": "banking_rules",
            "name": "Banking Rules & Compliance Agent",
            "engine": "gemini",
            "assessment": det_assessment,
            "summary": ai["summary"],
            "findings": findings,
            "missing_information": list(dict.fromkeys([*missing_info, *ai["missing_information"]])),
            "challenged_claims": [],
            "limit_check": limit_check,
        }

    return {
        "agent_key": "banking_rules",
        "name": "Banking Rules & Compliance Agent",
        "engine": "deterministic_fallback",
        "assessment": det_assessment,
        "summary": det_summary,
        "findings": findings,
        "missing_information": missing_info,
        "challenged_claims": [],
        "limit_check": limit_check,
    }
