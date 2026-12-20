import asyncio
from datetime import datetime, timezone
from typing import Any

from app.adapters.gemini_adapter import GeminiAdapterError, generate_structured_json
from app.core.config import get_llm_api_key, get_llm_max_retries, get_llm_model, get_llm_timeout

# Fictional demo records only. Replace with an authorized bank data source.
CUSTOMERS = [
    ("Arjun Nair", "Karthik Raj", "UPI"), ("Meena Krishnan", "Rahul Menon", "NEFT"),
    ("Suresh Kumar", "Anjali Nair", "Net Banking"), ("Ananya Pillai", "Vijay Kumar", "Account to Account"),
]
TRANSACTIONS: list[dict[str, Any]] = []
for band in range(19):
    lower = 100000 + band * 100000
    for offset, (sender, receiver, mode) in enumerate(CUSTOMERS):
        amount = lower + 10000 + offset * 20000
        if mode == "UPI" and band == 0:
            amount = 100000
        TRANSACTIONS.append({
            "transaction_id": f"AIPG-{band+1:02d}-{offset+1:02d}",
            "sender": sender, "receiver": receiver, "amount": amount,
            "payment_mode": mode, "transfer_type": "P2P" if mode == "UPI" else None,
            "bank_name": None, "daily_total": None, "range_id": f"range-{band+1:02d}",
        })

RANGES = [{"id": f"range-{i+1:02d}", "label": f"₹{i+1}–{i+2} lakh",
           "min_amount": 100000+i*100000, "max_amount": 200000+i*100000,
           "transaction_count": len(CUSTOMERS)} for i in range(19)]

def list_ranges():
    return RANGES

def list_transactions(range_id: str):
    if range_id not in {r["id"] for r in RANGES}:
        raise KeyError("Amount range not found.")
    return [{k: v for k, v in t.items() if k not in ("range_id", "daily_total")} for t in TRANSACTIONS if t["range_id"] == range_id]

def _limit_check(tx: dict[str, Any]) -> dict[str, Any]:
    mode, amount = tx["payment_mode"], float(tx["amount"])
    if mode == "UPI":
        if tx.get("transfer_type") != "P2P":
            return {"status":"cannot_verify","status_label":"Cannot verify","explanation":"UPI transfer category is missing; P2P and eligible merchant payments may have different limits.","rule_source":"Transfer category and bank configuration required"}
        limit = 100000
        if amount > limit:
            return {"status":"exceeds_limit","status_label":"Exceeds illustrative limit","limit":limit,"explanation":"This demo UPI P2P amount exceeds the configured ₹1,00,000 per-transaction example. Confirm the current NPCI rule and the customer's bank terms.","rule_source":"Illustrative configurable demo rule; verify current NPCI and bank terms"}
        return {"status":"within_limit","status_label":"Within illustrative limit","limit":limit,"explanation":"The amount is at or below the configured ₹1,00,000 UPI P2P demo threshold. This is not proof that the transaction is safe.","rule_source":"Illustrative configurable demo rule; verify current NPCI and bank terms"}
    if mode == "NEFT":
        return {"status":"cannot_verify","status_label":"Bank limit not supplied","explanation":"RBI does not prescribe a general maximum NEFT amount, but banks may set channel, account or daily limits. Bank and daily-total data are missing.","rule_source":"RBI NEFT framework; bank-specific limits unavailable"}
    if mode == "Net Banking":
        return {"status":"cannot_verify","status_label":"Underlying rail unknown","explanation":"Net banking is a channel, not one transfer rail. Identify IMPS, NEFT, RTGS or internal transfer and load the bank's configured limits.","rule_source":"Bank/channel configuration required"}
    return {"status":"cannot_verify","status_label":"Transfer rail unknown","explanation":"Account-to-account describes a destination, not the payment rail. Identify internal transfer, IMPS, NEFT or RTGS before applying a limit.","rule_source":"Transfer-rail and bank configuration required"}

def _fallback_agents(tx: dict[str, Any], compliance: dict[str, Any]):
    amount = float(tx["amount"])
    findings = []
    if compliance["status"] == "exceeds_limit":
        findings.append({"title":"Payment limit exception","explanation":"The amount exceeds the configured illustrative UPI P2P threshold. A limit exception is not proof of fraud.","severity":"medium"})
    return [
        {"name":"Transaction Analysis Agent","summary":f"Reviewed sender, receiver, amount ₹{amount:,.0f} and {tx['payment_mode']} context. No customer history or transaction velocity was supplied.","findings":[]},
        {"name":"Fraud Detection Agent","summary":"No behavioural history, device signals or velocity data was supplied; fraud risk cannot be established from this single demo record.","findings":[]},
        {"name":"Banking Rules & Compliance Agent","summary":compliance["explanation"],"findings":findings},
        {"name":"Independent Verification Agent","summary":"Cross-checked the available findings. Missing bank, daily-limit and transfer-rail information remains unknown; unsupported fraud conclusions were not added.","findings":[]},
    ]

async def _ai_agent(name: str, responsibility: str, facts: dict[str, Any]) -> dict[str, Any] | None:
    api_key = get_llm_api_key()
    if not api_key:
        return None
    system = (
        "You are a specialist banking transaction review agent in a prototype. Use only supplied facts. "
        "Never invent account history, bank rules, laws, limits or evidence. Unknown means unknown. "
        "A payment limit exception is not proof of fraud. Return JSON with summary (string), "
        "findings (array of {title, explanation, severity: low|medium|high}), assessment (string). "
        "Do not give an approval or blocking decision."
    )
    try:
        result = await generate_structured_json(
            prompt=f"Agent: {name}\nResponsibility: {responsibility}\nFacts: {facts}",
            system_instruction=system, api_key=api_key, model=get_llm_model(),
            timeout=get_llm_timeout(), max_retries=get_llm_max_retries()
        )
        findings = result.get("findings") if isinstance(result.get("findings"), list) else []
        return {"name":name,"summary":str(result.get("summary") or "Review completed; details unavailable."),
                "findings":[f for f in findings if isinstance(f,dict)],"assessment":str(result.get("assessment") or "Not established."),"engine":"gemini"}
    except (GeminiAdapterError, Exception):
        return None

async def validate_transaction(transaction_id: str):
    tx = next((item for item in TRANSACTIONS if item["transaction_id"] == transaction_id), None)
    if tx is None:
        raise KeyError("Transaction not found.")
    compliance = _limit_check(tx)
    facts = {k:v for k,v in tx.items() if k not in ("range_id",)}
    facts["payment_limit_check"] = compliance
    responsibilities = [
        ("Transaction Analysis Agent","Assess sender/receiver context, amount and transaction facts; state which behavioural information is missing."),
        ("Fraud Detection Agent","Identify evidence-supported fraud indicators. Do not infer fraud from amount alone or missing data."),
        ("Banking Rules & Compliance Agent","Evaluate only the supplied payment rail and rule assessment; distinguish an exception from an unverified bank-specific limit."),
    ]
    ai_reviews = await asyncio.gather(*[_ai_agent(name, role, facts) for name, role in responsibilities])
    fallback = _fallback_agents(tx, compliance)
    first_three = [ai_reviews[i] or fallback[i] for i in range(3)]
    verify_facts = {"transaction":facts,"prior_reviews":first_three}
    verification = await _ai_agent(
        "Independent Verification Agent",
        "Independently cross-check the three reviews against the transaction facts. Remove unsupported claims and identify disagreements or missing evidence.",
        verify_facts
    )
    if verification is None:
        verification = fallback[3]
    agents = first_three + [verification]
    findings = [f for agent in agents for f in agent.get("findings",[]) if isinstance(f,dict)]
    supported_severity = any(str(f.get("severity","")).lower() in ("medium","high") for f in findings)
    if compliance["status"] == "exceeds_limit":
        outcome, summary = "needs_review", "A payment-limit exception requires human review."
        action = "Verify the transfer category, bank-specific limits and transaction details before taking any action."
    elif compliance["status"] == "cannot_verify":
        outcome, summary = "needs_review", "The payment limit cannot be fully verified with the supplied information."
        action = "Obtain the bank, underlying transfer rail and relevant daily totals before concluding compliance."
    elif supported_severity:
        outcome, summary = "potentially_suspicious", "The agents identified evidence-based indicators that warrant review."
        action = "Review the listed evidence and verify the customer context; this output is not proof of fraud."
    else:
        outcome, summary = "clear", "No configured payment-limit exception or supported high-risk indicator was identified."
        action = "Continue ordinary monitoring; being within a limit is not proof that a transaction is safe."
    return {
        "transaction":{"transaction_id":tx["transaction_id"],"sender":tx["sender"],"receiver":tx["receiver"],"amount":tx["amount"],"payment_mode":tx["payment_mode"]},
        "outcome":outcome,"summary":summary,"recommended_action":action,"compliance":compliance,
        "findings":findings,"agents":[{"name":a["name"],"summary":a["summary"]} for a in agents],
        "engine_mode":"gemini" if all(a.get("engine")=="gemini" for a in agents) else "mixed_or_rules_fallback",
        "completed_at":datetime.now(timezone.utc).isoformat(),
        "disclaimer":"Fictional demonstration records and configurable example rules only. This is not a bank determination, legal compliance opinion or proof of fraud. Do not use it to approve or block real payments."
    }
