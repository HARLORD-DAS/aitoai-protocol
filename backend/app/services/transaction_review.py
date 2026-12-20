from datetime import datetime, timezone
from typing import Any

# Demonstration fixtures only. Replace with a bank-authorized, access-controlled data source.
CUSTOMERS = [
 ("Arjun Nair","Karthik Raj","UPI"),
 ("Meena Krishnan","Rahul Menon","NEFT"),
 ("Suresh Kumar","Anjali Nair","Net Banking"),
 ("Ananya Pillai","Vijay Kumar","Account to Account"),
 ("Nithya Menon","Pranav Iyer","NEFT"),
 ("Vignesh Raj","Lakshmi Nair","UPI"),
 ("Akhil Varma","Divya Krishnan","Net Banking"),
 ("Priya Raman","Hari Menon","Account to Account"),
]
TRANSACTIONS: list[dict[str, Any]] = []
for band in range(19):
    lower = 100000 + band * 100000
    for offset, (sender, receiver, mode) in enumerate(CUSTOMERS[:4]):
        amount = lower + 10000 + offset * 20000
        # Use a single ₹1 lakh UPI example at the threshold; higher UPI P2P values expose limit checks.
        if mode == "UPI" and band == 0:
            amount = 100000
        TRANSACTIONS.append({
            "transaction_id": f"AIPG-{band+1:02d}-{offset+1:02d}",
            "sender": sender, "receiver": receiver, "amount": amount,
            "payment_mode": mode, "transfer_type": "P2P" if mode == "UPI" else None,
            "bank_name": None, "daily_total": None,
            "range_id": f"range-{band+1:02d}",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

RANGES = [{"id": f"range-{i+1:02d}", "label": f"₹{i+1}–{i+2} lakh",
           "min_amount": 100000+i*100000, "max_amount": 200000+i*100000,
           "transaction_count": 4} for i in range(19)]

def list_ranges():
    return RANGES

def list_transactions(range_id: str):
    if range_id not in {r["id"] for r in RANGES}:
        raise KeyError("Amount range not found.")
    return [{k:v for k,v in t.items() if k not in ("range_id","daily_total")} for t in TRANSACTIONS if t["range_id"] == range_id]

def _limit_check(tx: dict[str, Any]) -> dict[str, Any]:
    mode = tx["payment_mode"]
    amount = float(tx["amount"])
    if mode == "UPI":
        if tx.get("transfer_type") != "P2P":
            return {"status":"cannot_verify","status_label":"Cannot verify","explanation":"UPI transfer category is missing. P2P and eligible merchant payments can have different limits.","rule_source":"Illustrative UPI P2P rule"}
        limit = 100000
        if amount > limit:
            return {"status":"exceeds_limit","status_label":"Exceeds illustrative limit","limit":limit,"explanation":"The demo UPI P2P amount is above the configured ₹1,00,000 per-transaction example. Confirm the customer's bank and current applicable rules.","rule_source":"Configurable demo rule; verify current NPCI and bank terms"}
        return {"status":"within_limit","status_label":"Within illustrative limit","limit":limit,"explanation":"The amount is at or below the configured ₹1,00,000 UPI P2P demo threshold. This does not establish that the transaction is safe.","rule_source":"Configurable demo rule; verify current NPCI and bank terms"}
    if mode == "NEFT":
        return {"status":"cannot_verify","status_label":"Bank limit not supplied","explanation":"RBI does not prescribe a general maximum NEFT amount, but the bank may set channel, account or daily limits. No bank profile or daily total was supplied.","rule_source":"RBI NEFT framework; bank-specific limits unavailable"}
    if mode == "Net Banking":
        return {"status":"cannot_verify","status_label":"Underlying rail unknown","explanation":"Net banking is a channel, not a single transfer rail. Identify whether the transfer uses IMPS, NEFT, RTGS or an internal transfer and load the bank's configured limits.","rule_source":"Bank/channel configuration required"}
    return {"status":"cannot_verify","status_label":"Transfer rail unknown","explanation":"Account-to-account describes a destination, not the payment rail. Identify internal transfer, IMPS, NEFT or RTGS before applying a limit.","rule_source":"Transfer-rail and bank configuration required"}

def _agents(tx: dict[str, Any], compliance: dict[str, Any]):
    amount = float(tx["amount"])
    limit_issue = compliance["status"] == "exceeds_limit"
    unknown = compliance["status"] == "cannot_verify"
    analysis = {"name":"Transaction Analysis Agent","summary":f"Reviewed sender, receiver, amount ₹{amount:,.0f} and {tx['payment_mode']} transaction context."}
    fraud_findings = []
    if limit_issue:
        fraud_findings.append({"title":"Payment limit exception","explanation":"The amount exceeds the configured illustrative UPI P2P transaction threshold. A limit exception is not proof of fraud.","severity":"medium"})
    fraud = {"name":"Fraud Detection Agent","summary":"No behavioural history or velocity data was supplied; fraud risk cannot be established from this single demo record.","findings":fraud_findings}
    comp = {"name":"Banking Rules & Compliance Agent","summary":compliance["explanation"],"findings":[{"title":compliance["status_label"],"explanation":compliance["explanation"],"severity":"medium" if limit_issue else "low"}] if limit_issue else []}
    verification = {"name":"Independent Verification Agent","summary":"Cross-checked the findings against the supplied transaction fields. Missing bank, daily-limit and transfer-rail data remain unknown." if unknown else "Cross-checked the amount and payment-mode rule; the compliance exception is not treated as proof of fraud."}
    return [analysis,fraud,comp,verification]

def validate_transaction(transaction_id: str):
    tx = next((item for item in TRANSACTIONS if item["transaction_id"] == transaction_id), None)
    if tx is None:
        raise KeyError("Transaction not found.")
    compliance = _limit_check(tx)
    agents = _agents(tx, compliance)
    findings = [f for agent in agents for f in agent.get("findings",[])]
    if compliance["status"] == "exceeds_limit":
        outcome, summary = "needs_review", "A payment-limit exception requires human review."
        action = "Verify the transfer category, bank-specific limits and transaction details before taking any action."
    elif compliance["status"] == "cannot_verify":
        outcome, summary = "needs_review", "The payment limit cannot be fully verified with the supplied information."
        action = "Obtain the bank, underlying transfer rail and relevant daily totals before concluding compliance."
    else:
        outcome, summary = "clear", "No configured payment-limit exception was identified in this demo check."
        action = "Continue ordinary monitoring; being within a limit is not proof that a transaction is safe."
    return {
        "transaction":{"transaction_id":tx["transaction_id"],"sender":tx["sender"],"receiver":tx["receiver"],"amount":tx["amount"],"payment_mode":tx["payment_mode"]},
        "outcome":outcome,"summary":summary,"recommended_action":action,
        "compliance":compliance,"findings":findings,"agents":agents,
        "completed_at":datetime.now(timezone.utc).isoformat(),
        "disclaimer":"Illustrative decision-support output using fictional records and configurable demo rules. It is not a bank determination, legal compliance opinion or proof of fraud. Do not use it to approve or block real payments."
    }
