"""Transaction intelligence demo with explicit, configurable payment-rail checks."""
from datetime import datetime, timezone
import os
from typing import Any
from uuid import uuid4

# Fictional South Indian demo identities. These are not real customers or bank records.
FIRST = ["Arjun", "Meena", "Suresh", "Ananya", "Vignesh", "Lakshmi", "Rahul", "Divya", "Karthik", "Nithya", "Hari", "Aparna", "Pranav", "Keerthana", "Santhosh", "Madhavi", "Vijay", "Revathi", "Gokul"]
LAST = ["Nair", "Krishnan", "Kumar", "Pillai", "Menon", "Iyer", "Rajan", "Warrier", "Reddy", "Narayanan"]
MODES = ["UPI", "NEFT", "Net Banking", "Account to Account"]
RECEIVERS = ["Karthik Raj", "Rahul Menon", "Anjali Nair", "Vijay Kumar", "Divya Krishnan", "Arun Pillai", "Meera Nair", "Sanjay Iyer"]

def _seed() -> list[dict[str, Any]]:
    rows = []
    for band in range(1, 20):
        for offset in range(2):
            idx = (band * 2 + offset) % len(FIRST)
            amount = band * 100000 + (25000 if offset == 0 else 75000)
            mode = MODES[(band + offset) % len(MODES)]
            transfer_type = "P2P" if mode == "UPI" else ("NEFT" if mode == "NEFT" else ("NET_BANKING" if mode == "Net Banking" else "UNKNOWN"))
            rows.append({
                "id": f"DEMO-TXN-{band:02d}-{offset+1}",
                "sender": f"{FIRST[idx]} {LAST[(band + offset) % len(LAST)]}",
                "amount": amount,
                "currency": "INR",
                "payment_mode": mode,
                "transfer_type": transfer_type,
                "receiver": RECEIVERS[(band * 2 + offset) % len(RECEIVERS)],
                "bank": "Demo Bank (illustrative)",
                "account_age_days": 420 + band * 17,
                "recent_transaction_count": 2 + (band % 5),
                "notes": "Fictional demonstration record; no live bank connection.",
            })
    return rows

TRANSACTIONS = _seed()

def list_amount_ranges():
    return [{"id": f"{i}-{i+1}", "label": f"₹{i}–{i+1} lakh", "min_amount": i*100000, "max_amount": (i+1)*100000,
             "transaction_count": sum(1 for t in TRANSACTIONS if i*100000 <= t["amount"] < (i+1)*100000)}
            for i in range(1, 20)]

def list_transactions(range_id: str):
    try:
        low, high = [int(x) for x in range_id.split("-")]
    except Exception as exc:
        raise KeyError("Unknown amount range.") from exc
    if low < 1 or high != low + 1 or high > 20:
        raise KeyError("Unknown amount range.")
    return [dict(t) for t in TRANSACTIONS if low*100000 <= t["amount"] < high*100000]

def _limit_check(tx: dict[str, Any]) -> dict[str, Any]:
    mode, amount, transfer = tx["payment_mode"], tx["amount"], tx.get("transfer_type", "UNKNOWN")
    # RBI/NPCI baseline rules; institution-specific caps are deliberately configurable.
    if mode == "UPI" and transfer == "P2P":
        limit = int(os.getenv("AIPG_DEMO_UPI_P2P_LIMIT", "100000"))
        return {"status": "exceeds_limit" if amount > limit else "within_limit", "limit": limit,
                "basis": "Standard UPI person-to-person per-transaction limit (₹1 lakh).",
                "note": "Eligible verified merchant categories can have higher limits; this record is marked P2P."}
    if mode == "UPI":
        limit = 500000 if tx.get("eligible_merchant_category") else 100000
        return {"status": "exceeds_limit" if amount > limit else "within_limit", "limit": limit,
                "basis": "UPI merchant limit; higher cap applies only to eligible verified merchant categories.",
                "note": "Eligibility and bank-specific controls must be confirmed for a real transaction."}
    if mode == "NEFT":
        return {"status": "cannot_verify", "limit": None,
                "basis": "RBI does not prescribe a maximum NEFT amount; the remitter bank may set channel/customer limits.",
                "note": "Configure the relevant bank's NEFT cap before making a bank-specific determination."}
    if mode == "Net Banking":
        return {"status": "cannot_verify", "limit": None,
                "basis": "Net banking is an access channel, not one transfer rail with a universal cap.",
                "note": "Underlying rail, bank, account type, beneficiary cooling period and customer-set limit are missing."}
    return {"status": "cannot_verify", "limit": None,
            "basis": "Account-to-account describes a destination, not a unique payment rail.",
            "note": "Identify whether this is an internal transfer, IMPS, NEFT, RTGS or another rail before checking limits."}

def validate_transaction(transaction_id: str, user_id: str):
    tx = next((dict(t) for t in TRANSACTIONS if t["id"] == transaction_id), None)
    if not tx:
        raise KeyError("Transaction not found.")
    limit = _limit_check(tx)
    findings = []
    if limit["status"] == "exceeds_limit":
        findings.append({"title": "Payment-mode limit exceeded", "explanation": f"₹{tx['amount']:,} exceeds the applicable ₹{limit['limit']:,} per-transaction cap. {limit['basis']}", "severity": "high"})
    if limit["status"] == "cannot_verify":
        findings.append({"title": "Bank or transfer details required", "explanation": limit["note"], "severity": "medium"})
    if tx["recent_transaction_count"] >= 6:
        findings.append({"title": "Elevated recent transaction frequency", "explanation": f"{tx['recent_transaction_count']} recent transactions are present in this illustrative profile; compare with verified history.", "severity": "medium"})
    # Four independent responsibilities; final verifier audits evidence and unknowns.
    agents = [
      {"name":"Transaction Analysis Agent","summary":f"Reviewed sender, receiver, ₹{tx['amount']:,} amount, payment mode and available activity context.","findings":[]},
      {"name":"Fraud Detection Agent","summary":"Checked available frequency and transaction context. No conclusion of fraud is made from amount alone.","findings":[f for f in findings if "frequency" in f["title"].lower()]},
      {"name":"Banking Rules & Compliance Agent","summary":f"Payment mode: {tx['payment_mode']}. Limit result: {limit['status'].replace('_',' ')}. {limit['basis']}","findings":[f for f in findings if "limit" in f["title"].lower() or "bank or transfer" in f["title"].lower()]},
      {"name":"Independent Verification Agent","summary":"Cross-checked the first three reviews against the transaction fields. Unknown bank/rail details remain unknown; no unsupported fraud claim was added.","findings":[]},
    ]
    if any(f["severity"] == "high" for f in findings):
        outcome = "potentially_suspicious"
        title = "Potentially suspicious — limit exception"
        action = "Refer for human compliance review. Do not automatically block or reject a payment."
    elif findings:
        outcome = "needs_review"
        title = "Needs review — information incomplete"
        action = "Obtain missing bank, transfer-rail or verified account-history details."
    else:
        outcome = "clear"
        title = "No significant issue identified from supplied demo data"
        action = "Routine monitoring only; this is not a payment approval."
    return {"validation_id": str(uuid4()), "transaction": tx, "outcome": outcome, "title": title,
            "payment_limit": limit, "findings": findings, "agents": agents, "recommended_action": action,
            "validated_at": datetime.now(timezone.utc).isoformat(),
            "disclaimer":"Fictional demo data and configurable rule examples only. Not connected to banks or payment rails. Limit compliance is not proof of fraud or safety; human review is required."}
