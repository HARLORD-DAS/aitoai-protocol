import asyncio
from datetime import datetime, timezone
from typing import Any

from app.adapters.gemini_adapter import GeminiAdapterError, generate_structured_json
from app.core.config import get_llm_api_key, get_llm_max_retries, get_llm_model, get_llm_timeout

SCENARIOS: dict[str, dict[str, Any]] = {
    "run-1": {
        "run_title": "Run 1", "scenario": "Normal transaction",
        "transaction": {
            "transaction_reference": "DEMO-TXN-1001", "amount": 1850.00, "currency": "INR",
            "merchant": "Regular Grocery Store", "merchant_category": "Groceries",
            "location": "Coimbatore, India",
            "account_history": "Merchant category and location are consistent with the account's demonstration profile.",
            "velocity": "One transaction in the recent activity window.",
            "authentication": "Successful standard customer authentication.",
            "account_profile": "Established account; transaction amount is within the illustrative usual spending range."
        },
    },
    "run-2": {
        "run_title": "Run 2", "scenario": "Suspicious transaction",
        "transaction": {
            "transaction_reference": "DEMO-TXN-2002", "amount": 98500.00, "currency": "INR",
            "merchant": "Unfamiliar Online Electronics Merchant", "merchant_category": "Electronics",
            "location": "Unfamiliar overseas location",
            "account_history": "Merchant and location differ from the illustrative account profile.",
            "velocity": "Several payment attempts in a short period.",
            "authentication": "Authentication succeeded, but the activity pattern is unusual.",
            "account_profile": "The amount is substantially above the illustrative usual spending range."
        },
    },
}

AGENTS = [
    ("Transaction Analysis Agent", "Assess transaction context, amount, merchant, location and account profile."),
    ("Fraud & Risk Detection Agent", "Identify unusual transaction patterns, velocity, merchant changes and possible fraud indicators."),
    ("Banking Compliance Agent", "Review the supplied facts for potential policy concerns. Do not invent laws or claim a legal breach without evidence."),
]

def _fallback(agent_name: str, scenario_id: str) -> dict[str, Any]:
    suspicious = scenario_id == "run-2"
    if agent_name == "Transaction Analysis Agent":
        return {
            "summary": "Transaction details are consistent with the prepared normal demonstration scenario." if not suspicious else "The transaction differs from the illustrative account profile in amount, merchant and location.",
            "findings": [] if not suspicious else [{"title": "Unusual transaction context", "explanation": "The amount and merchant/location context differ from the illustrative account profile.", "severity": "high"}],
            "assessment": "No major inconsistency identified in this demonstration." if not suspicious else "Further review is recommended.",
            "recommended_action": "Proceed with routine monitoring in this demonstration." if not suspicious else "Refer for manual review in this demonstration; this is not a real payment decision.",
        }
    if agent_name == "Fraud & Risk Detection Agent":
        return {
            "summary": "No unusual velocity or profile mismatch is present in the prepared normal scenario." if not suspicious else "Multiple risk indicators are present: unusually high amount, unfamiliar merchant/location and repeated attempts.",
            "findings": [] if not suspicious else [{"title": "Unusual amount and activity pattern", "explanation": "The amount is above the illustrative usual range and several attempts occurred in a short period.", "severity": "high"}],
            "assessment": "Low apparent risk in this prepared scenario." if not suspicious else "Elevated risk indicators warrant investigation.",
            "recommended_action": "Continue routine monitoring." if not suspicious else "Verify the customer and investigate the attempts before any real-world action.",
        }
    return {
        "summary": "The supplied facts do not identify a specific concern in the normal demonstration." if not suspicious else "The facts warrant a policy review, but do not by themselves establish a legal or regulatory violation.",
        "findings": [] if not suspicious else [{"title": "Policy review recommended", "explanation": "Review the unusual cross-border and high-value activity against the institution's own rules.", "severity": "medium"}],
        "assessment": "No specific compliance issue established from the supplied facts." if not suspicious else "Potential policy concern; no legal breach is concluded.",
        "recommended_action": "Apply ordinary account controls." if not suspicious else "Refer to the institution's compliance process for review.",
    }

async def _run_agent(agent_name: str, responsibility: str, facts: dict[str, Any], scenario_id: str) -> dict[str, Any]:
    api_key = get_llm_api_key()
    if not api_key:
        result = _fallback(agent_name, scenario_id)
        return {"name": agent_name, "summary": result["summary"], "findings": result["findings"], "assessment": result["assessment"], "recommended_action": result["recommended_action"], "engine": "rules_fallback"}
    system = (
        "You are one specialist in a banking transaction review demonstration. Analyse only supplied facts. "
        "Do not claim certainty of fraud, invent missing facts, or cite laws unless supplied. "
        "Return one JSON object with summary (short string), findings (array of objects with title, explanation, severity: low/medium/high), "
        "assessment (short string), recommended_action (short string). Use an empty findings array when no issue is supported."
    )
    prompt = f"Role: {agent_name}. Responsibility: {responsibility}\nFacts to review:\n{facts}"
    try:
        result = await generate_structured_json(
            prompt=prompt, system_instruction=system, api_key=api_key, model=get_llm_model(),
            timeout=get_llm_timeout(), max_retries=get_llm_max_retries()
        )
        findings = result.get("findings") if isinstance(result.get("findings"), list) else []
        return {
            "name": agent_name, "summary": str(result.get("summary") or "Review completed."),
            "findings": findings, "assessment": str(result.get("assessment") or "Assessment unavailable."),
            "recommended_action": str(result.get("recommended_action") or "Refer for human review."),
            "engine": "gemini",
        }
    except GeminiAdapterError:
        fallback = _fallback(agent_name, scenario_id)
        return {"name": agent_name, "summary": fallback["summary"], "findings": fallback["findings"], "assessment": fallback["assessment"], "recommended_action": fallback["recommended_action"], "engine": "rules_fallback"}

async def run_transaction_review(scenario_id: str) -> dict[str, Any]:
    if scenario_id not in SCENARIOS:
        raise KeyError("Only Run 1 and Run 2 are available.")
    scenario = SCENARIOS[scenario_id]
    transaction = scenario["transaction"]
    first_three = await asyncio.gather(*[
        _run_agent(name, role, transaction, scenario_id) for name, role in AGENTS
    ])
    verification_facts = {
        "transaction": transaction,
        "prior_agent_reviews": [
            {"agent": item["name"], "summary": item["summary"], "findings": item["findings"], "assessment": item["assessment"]}
            for item in first_three
        ],
    }
    verification = await _run_agent(
        "Independent Verification Agent",
        "Cross-check the three specialist reviews. Identify unsupported claims and verify that findings are grounded in transaction facts.",
        verification_facts, scenario_id
    )
    agents = first_three + [verification]
    issues = []
    for agent in agents:
        for finding in agent["findings"]:
            if isinstance(finding, dict):
                issues.append({
                    "title": str(finding.get("title") or "Observation"),
                    "explanation": str(finding.get("explanation") or ""),
                    "severity": str(finding.get("severity") or "medium").lower(),
                })
    requires_review = any(item["severity"] in ("high", "medium") for item in issues)
    if requires_review:
        outcome = "review_required"
        clear = {
            "title": "Potential issues require review",
            "explanation": "The agents identified patterns that warrant human review. These indicators are not proof of fraud.",
            "details": "Review the unusual transaction context and the individual findings before deciding on any real-world action.",
            "recommended_action": "Refer the transaction for human verification and follow the institution's established review process.",
        }
    else:
        outcome = "clear"
        clear = {
            "title": "No major issues identified",
            "explanation": "The four-agent review did not identify a material concern in this prepared demonstration transaction.",
            "details": "The supplied facts appear consistent within the limits of this demonstration scenario.",
            "recommended_action": "Continue routine monitoring. This is a demonstration result, not a payment authorization.",
        }
    return {
        "run_id": scenario_id, "run_title": scenario["run_title"], "scenario": scenario["scenario"],
        "outcome": outcome, "clear_outcome": clear, "issues": issues,
        "agents": [{"name": item["name"], "summary": item["summary"]} for item in agents],
        "engine_mode": "gemini" if all(item["engine"] == "gemini" for item in agents) else "mixed_or_rules_fallback",
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "AIPG is a demonstration and decision-support prototype. The scenarios and outputs are not connected to a bank, do not move money, and must not be used as the sole basis for a real financial decision.",
    }
