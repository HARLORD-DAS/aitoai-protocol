"""Supabase PostgREST persistence and demo fixture fallback for National Indian Bank Transaction Intelligence."""
from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any
from uuid import uuid4

import httpx

from app.core.config import get_supabase_config

logger = logging.getLogger(__name__)

# In-memory fallback store used ONLY when Supabase is not configured (e.g. offline unit tests).
_FALLBACK_REPORTS: dict[str, dict[str, Any]] = {}
_FALLBACK_HISTORY: dict[str, list[dict[str, Any]]] = {}

DEFAULT_RULE_VERSIONS: list[dict[str, Any]] = [
    {
        "version_code": "2026.1",
        "title": "National Indian Bank — RBI / NPCI & Demo Bank Ruleset v2026.1",
        "summary": "Baseline RBI/NPCI guidelines for UPI P2P/P2M, NEFT, IMPS, and RTGS alongside configurable illustrative bank-specific limits.",
        "effective_from": "2026-01-01",
        "effective_to": None,
        "is_current": True,
    }
]

DEFAULT_BANKING_RULES: list[dict[str, Any]] = [
    {
        "rule_code": "UPI_P2P_BASELINE",
        "rule_version": "2026.1",
        "payment_mode": "UPI",
        "underlying_rail": "UPI_P2P",
        "transfer_type": "P2P",
        "rule_scope": "rbi_npci",
        "bank_code": None,
        "min_amount": 1.0,
        "max_amount": 100000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": 100000.0,
        "rule_source": "NPCI UPI Procedural Guidelines (Standard P2P Limit)",
        "effective_date": "2025-01-01",
        "description": "Standard UPI person-to-person per-transaction cap of ₹1,00,000. Merchant exceptions must never apply to P2P.",
        "is_active": True,
    },
    {
        "rule_code": "UPI_P2M_BASELINE",
        "rule_version": "2026.1",
        "payment_mode": "UPI",
        "underlying_rail": "UPI_P2M",
        "transfer_type": "P2M",
        "rule_scope": "rbi_npci",
        "bank_code": None,
        "min_amount": 1.0,
        "max_amount": 100000.0,
        "eligible_merchant_max_amount": 500000.0,
        "daily_limit": None,
        "rule_source": "NPCI UPI Merchant Category Circular (Verified Eligible P2M Categories)",
        "effective_date": "2025-01-01",
        "description": "Standard UPI merchant cap is ₹1,00,000; up to ₹5,00,000 applies only when merchant category is eligible and verified.",
        "is_active": True,
    },
    {
        "rule_code": "NEFT_RBI_BASELINE",
        "rule_version": "2026.1",
        "payment_mode": "NEFT",
        "underlying_rail": "NEFT",
        "transfer_type": "NEFT",
        "rule_scope": "rbi_npci",
        "bank_code": None,
        "min_amount": 1.0,
        "max_amount": None,
        "eligible_merchant_max_amount": None,
        "daily_limit": None,
        "rule_source": "RBI NEFT Procedural Guidelines",
        "effective_date": "2025-01-01",
        "description": "RBI does not prescribe a universal maximum NEFT amount; remitter banks configure channel/customer limits.",
        "is_active": True,
    },
    {
        "rule_code": "IMPS_NPCI_BASELINE",
        "rule_version": "2026.1",
        "payment_mode": "IMPS",
        "underlying_rail": "IMPS",
        "transfer_type": "IMPS",
        "rule_scope": "rbi_npci",
        "bank_code": None,
        "min_amount": 1.0,
        "max_amount": 500000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": None,
        "rule_source": "NPCI IMPS Operating Guidelines & RBI IMPS Enhancement Circular",
        "effective_date": "2025-01-01",
        "description": "NPCI/RBI IMPS per-transaction cap of ₹5,00,000; bank-specific restrictions may be lower.",
        "is_active": True,
    },
    {
        "rule_code": "RTGS_RBI_BASELINE",
        "rule_version": "2026.1",
        "payment_mode": "RTGS",
        "underlying_rail": "RTGS",
        "transfer_type": "RTGS",
        "rule_scope": "rbi_npci",
        "bank_code": None,
        "min_amount": 200000.0,
        "max_amount": None,
        "eligible_merchant_max_amount": None,
        "daily_limit": None,
        "rule_source": "RBI RTGS System Regulations",
        "effective_date": "2025-01-01",
        "description": "RBI prescribes a minimum RTGS transaction amount of ₹2,00,000 with no universal RBI upper ceiling.",
        "is_active": True,
    },
    {
        "rule_code": "BANK_KFB_NEFT",
        "rule_version": "2026.1",
        "payment_mode": "NEFT",
        "underlying_rail": "NEFT",
        "transfer_type": "NEFT",
        "rule_scope": "bank_specific",
        "bank_code": "KFB-DEMO",
        "min_amount": 1.0,
        "max_amount": 1000000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": 1500000.0,
        "rule_source": "Kerala Federal Demo Bank Digital Channel Schedule",
        "effective_date": "2026-01-01",
        "description": "Illustrative bank-configured NEFT single-transaction limit of ₹10,00,000 and daily cap of ₹15,00,000.",
        "is_active": True,
    },
    {
        "rule_code": "BANK_KFB_IMPS",
        "rule_version": "2026.1",
        "payment_mode": "IMPS",
        "underlying_rail": "IMPS",
        "transfer_type": "IMPS",
        "rule_scope": "bank_specific",
        "bank_code": "KFB-DEMO",
        "min_amount": 1.0,
        "max_amount": 500000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": 1000000.0,
        "rule_source": "Kerala Federal Demo Bank IMPS Channel Policy",
        "effective_date": "2026-01-01",
        "description": "Illustrative bank-configured IMPS single-transaction limit of ₹5,00,000 and daily cap of ₹10,00,000.",
        "is_active": True,
    },
    {
        "rule_code": "BANK_TMB_NEFT",
        "rule_version": "2026.1",
        "payment_mode": "NEFT",
        "underlying_rail": "NEFT",
        "transfer_type": "NEFT",
        "rule_scope": "bank_specific",
        "bank_code": "TMB-DEMO",
        "min_amount": 1.0,
        "max_amount": 1500000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": 2500000.0,
        "rule_source": "Tamil Mercantile Demo Bank Retail NEFT Policy",
        "effective_date": "2026-01-01",
        "description": "Illustrative bank-configured NEFT single-transaction limit of ₹15,00,000 and daily cap of ₹25,00,000.",
        "is_active": True,
    },
    {
        "rule_code": "BANK_TMB_RTGS",
        "rule_version": "2026.1",
        "payment_mode": "RTGS",
        "underlying_rail": "RTGS",
        "transfer_type": "RTGS",
        "rule_scope": "bank_specific",
        "bank_code": "TMB-DEMO",
        "min_amount": 200000.0,
        "max_amount": 2500000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": 3000000.0,
        "rule_source": "Tamil Mercantile Demo Bank RTGS Limits Schedule",
        "effective_date": "2026-01-01",
        "description": "Illustrative bank-configured RTGS minimum ₹2,00,000, single-tx cap ₹25,00,000, daily cap ₹30,00,000.",
        "is_active": True,
    },
    {
        "rule_code": "BANK_CB_RTGS",
        "rule_version": "2026.1",
        "payment_mode": "RTGS",
        "underlying_rail": "RTGS",
        "transfer_type": "RTGS",
        "rule_scope": "bank_specific",
        "bank_code": "CB-DEMO",
        "min_amount": 200000.0,
        "max_amount": 2000000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": 2500000.0,
        "rule_source": "Cauvery Demo Bank RTGS Channel Policy",
        "effective_date": "2026-01-01",
        "description": "Illustrative bank-configured RTGS minimum ₹2,00,000, single-tx cap ₹20,00,000, daily cap ₹25,00,000.",
        "is_active": True,
    },
    {
        "rule_code": "BANK_CB_INTERNAL",
        "rule_version": "2026.1",
        "payment_mode": "Account to Account",
        "underlying_rail": "INTERNAL",
        "transfer_type": "INTERNAL",
        "rule_scope": "bank_specific",
        "bank_code": "CB-DEMO",
        "min_amount": 1.0,
        "max_amount": 1500000.0,
        "eligible_merchant_max_amount": None,
        "daily_limit": 2000000.0,
        "rule_source": "Cauvery Demo Bank Intra-Bank Transfer Policy",
        "effective_date": "2026-01-01",
        "description": "Illustrative intra-bank internal account-to-account cap of ₹15,00,000 per transaction and ₹20,00,000 daily.",
        "is_active": True,
    },
]


def _default_demo_transactions() -> list[dict[str, Any]]:
    """Fallback fixture records used only when Supabase REST is not configured."""
    customers = {
        "Arjun Nair": {"customer_code": "CUST-DEMO-01", "account_age_days": 1120, "kyc_status": "verified", "typical_amount_inr": 145000.0, "avg_monthly_tx_count": 6},
        "Meena Krishnan": {"customer_code": "CUST-DEMO-02", "account_age_days": 1480, "kyc_status": "verified", "typical_amount_inr": 220000.0, "avg_monthly_tx_count": 5},
        "Suresh Kumar": {"customer_code": "CUST-DEMO-03", "account_age_days": 890, "kyc_status": "verified", "typical_amount_inr": 310000.0, "avg_monthly_tx_count": 4},
        "Ananya Pillai": {"customer_code": "CUST-DEMO-04", "account_age_days": 1320, "kyc_status": "verified", "typical_amount_inr": 420000.0, "avg_monthly_tx_count": 7},
        "Karthik Raj": {"customer_code": "CUST-DEMO-05", "account_age_days": 640, "kyc_status": "verified", "typical_amount_inr": 95000.0, "avg_monthly_tx_count": 4},
        "Rahul Menon": {"customer_code": "CUST-DEMO-06", "account_age_days": 1750, "kyc_status": "verified", "typical_amount_inr": 680000.0, "avg_monthly_tx_count": 6},
        "Anjali Nair": {"customer_code": "CUST-DEMO-07", "account_age_days": 1020, "kyc_status": "verified", "typical_amount_inr": 790000.0, "avg_monthly_tx_count": 5},
        "Vijay Kumar": {"customer_code": "CUST-DEMO-08", "account_age_days": 540, "kyc_status": "verified", "typical_amount_inr": 450000.0, "avg_monthly_tx_count": 4},
        "Divya Krishnan": {"customer_code": "CUST-DEMO-09", "account_age_days": 1640, "kyc_status": "verified", "typical_amount_inr": 980000.0, "avg_monthly_tx_count": 5},
        "Vignesh Iyer": {"customer_code": "CUST-DEMO-10", "account_age_days": 910, "kyc_status": "verified", "typical_amount_inr": 1150000.0, "avg_monthly_tx_count": 4},
        "Lakshmi Warrier": {"customer_code": "CUST-DEMO-11", "account_age_days": 1890, "kyc_status": "verified", "typical_amount_inr": 1320000.0, "avg_monthly_tx_count": 6},
        "Pranav Narayanan": {"customer_code": "CUST-DEMO-12", "account_age_days": 410, "kyc_status": "verified", "typical_amount_inr": 140000.0, "avg_monthly_tx_count": 3},
        "Keerthana Rajan": {"customer_code": "CUST-DEMO-13", "account_age_days": 1250, "kyc_status": "verified", "typical_amount_inr": 1520000.0, "avg_monthly_tx_count": 4},
        "Gokul Menon": {"customer_code": "CUST-DEMO-14", "account_age_days": 720, "kyc_status": "pending", "typical_amount_inr": None, "avg_monthly_tx_count": None},
        "Revathi Subramanian": {"customer_code": "CUST-DEMO-15", "account_age_days": 2100, "kyc_status": "verified", "typical_amount_inr": 1820000.0, "avg_monthly_tx_count": 5},
    }

    raw = [
        ("DEMO-TXN-01-1", "Arjun Nair", "Karthik Raj", "individual", False, 125000.0, "UPI", "UPI_P2P", "P2P", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 100000.0, 100000.0, 125000.0, 1, 2, None, "Personal family remittance", "2026-12-20T09:15:00+05:30"),
        ("DEMO-TXN-01-2", "Meena Krishnan", "Chennai Specialty Hospital", "merchant", False, 165000.0, "UPI", "UPI_P2M", "P2M", "Hospital & Healthcare", True, True, "Tamil Mercantile Demo Bank", "TMB-DEMO", 500000.0, 500000.0, 165000.0, 1, 2, None, "In-patient medical settlement", "2026-12-20T09:40:00+05:30"),
        ("DEMO-TXN-01-3", "Suresh Kumar", "Ananya Pillai", "individual", False, 145000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Cauvery Demo Bank", "CB-DEMO", 2000000.0, 2500000.0, 145000.0, 1, 1, None, "Vendor advance", "2026-12-20T10:00:00+05:30"),
        ("DEMO-TXN-01-4", "Karthik Raj", "Surya Traders", "corporate", True, 115000.0, "IMPS", "IMPS", "IMPS", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 500000.0, 1000000.0, 360000.0, 4, 5, "SPLIT-KR-01", "Invoice batch A", "2026-12-20T10:12:00+05:30"),
        ("DEMO-TXN-01-5", "Karthik Raj", "Surya Traders", "corporate", True, 145000.0, "IMPS", "IMPS", "IMPS", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 500000.0, 1000000.0, 360000.0, 4, 5, "SPLIT-KR-01", "Invoice batch B", "2026-12-20T10:25:00+05:30"),
        ("DEMO-TXN-02-1", "Ananya Pillai", "Coimbatore Medical Trust", "merchant", False, 240000.0, "UPI", "UPI_P2M", "P2M", "General Electronics", False, False, "Kerala Federal Demo Bank", "KFB-DEMO", None, None, 240000.0, 1, 2, None, "Equipment purchase", "2026-12-20T08:30:00+05:30"),
        ("DEMO-TXN-02-2", "Meena Krishnan", "Madurai Textile Mills", "corporate", False, 265000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 1500000.0, 2500000.0, 265000.0, 1, 2, None, "Fabric wholesale settlement", "2026-12-20T10:40:00+05:30"),
        ("DEMO-TXN-02-3", "Pranav Narayanan", "Madhavi Logistics", "corporate", True, 245000.0, "IMPS", "IMPS", "IMPS", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 500000.0, 1000000.0, 625000.0, 7, 9, "SPLIT-PN-01", "Freight split transfer 1", "2026-12-20T11:05:00+05:30"),
        ("DEMO-TXN-03-1", "Suresh Kumar", "Rahul Menon", "individual", False, 325000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Cauvery Demo Bank", "CB-DEMO", None, None, 325000.0, 1, 2, None, "Property maintenance payment", "2026-12-20T09:50:00+05:30"),
        ("DEMO-TXN-03-2", "Pranav Narayanan", "Madhavi Logistics", "corporate", True, 380000.0, "IMPS", "IMPS", "IMPS", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 500000.0, 1000000.0, 625000.0, 7, 9, "SPLIT-PN-01", "Freight split transfer 2", "2026-12-20T11:18:00+05:30"),
        ("DEMO-TXN-04-1", "Ananya Pillai", "LIC South Zone Premium", "merchant", False, 440000.0, "UPI", "UPI_P2M", "P2M", "Insurance", True, True, "Kerala Federal Demo Bank", "KFB-DEMO", 500000.0, 500000.0, 440000.0, 1, 2, None, "Annual insurance renewal", "2026-12-20T10:15:00+05:30"),
        ("DEMO-TXN-04-2", "Vijay Kumar", "Divya Krishnan", "individual", False, 475000.0, "Net Banking", None, "UNKNOWN", None, False, False, None, None, None, None, None, 1, 2, None, None, "2026-12-20T11:40:00+05:30"),
        ("DEMO-TXN-05-1", "Arjun Nair", "Anjali Nair", "individual", False, 540000.0, "IMPS", "IMPS", "IMPS", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 500000.0, 1000000.0, 540000.0, 1, 2, None, "Family medical support", "2026-12-20T12:05:00+05:30"),
        ("DEMO-TXN-05-2", "Rahul Menon", "Kochi Marine Exports", "corporate", False, 565000.0, "Net Banking", "NEFT", "NEFT", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 1500000.0, 2500000.0, 565000.0, 1, 3, None, "Supplier invoice settlement", "2026-12-20T12:20:00+05:30"),
        ("DEMO-TXN-06-1", "Rahul Menon", "Vignesh Iyer", "individual", False, 640000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 1500000.0, 2500000.0, 640000.0, 1, 2, None, "Interior renovation milestone", "2026-12-20T10:30:00+05:30"),
        ("DEMO-TXN-06-2", "Anjali Nair", "Madurai Agro Supplies", "corporate", False, 685000.0, "Account to Account", "INTERNAL", "INTERNAL", None, False, False, "Cauvery Demo Bank", "CB-DEMO", 1500000.0, 2000000.0, 685000.0, 1, 2, None, "Working capital transfer", "2026-12-20T11:10:00+05:30"),
        ("DEMO-TXN-07-1", "Anjali Nair", "Meena Krishnan", "individual", False, 735000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Cauvery Demo Bank", "CB-DEMO", 2000000.0, 2500000.0, 735000.0, 1, 2, None, "Commercial lease deposit", "2026-12-20T09:20:00+05:30"),
        ("DEMO-TXN-07-2", "Vijay Kumar", "Gokul Menon", "individual", True, 780000.0, "Account to Account", None, "UNKNOWN", None, False, False, None, None, None, None, None, 2, 3, None, None, "2026-12-20T13:05:00+05:30"),
        ("DEMO-TXN-08-1", "Divya Krishnan", "Trivandrum Tech Hub", "corporate", False, 845000.0, "Net Banking", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 845000.0, 1, 2, None, "Server hardware procurement", "2026-12-20T11:50:00+05:30"),
        ("DEMO-TXN-08-2", "Arjun Nair", "Kaveri Builders", "corporate", False, 890000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 1000000.0, 1500000.0, 890000.0, 2, 3, None, "Home construction installment", "2026-12-20T14:10:00+05:30"),
        ("DEMO-TXN-09-1", "Divya Krishnan", "Lakshmi Warrier", "individual", False, 950000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 950000.0, 1, 1, None, "Property down payment", "2026-12-20T10:45:00+05:30"),
        ("DEMO-TXN-09-2", "Gokul Menon", "Revathi Subramanian", "individual", True, 920000.0, "NEFT", "NEFT", "NEFT", None, False, False, None, None, None, None, None, None, None, None, None, "2026-12-20T15:00:00+05:30"),
        ("DEMO-TXN-10-1", "Vignesh Iyer", "Salem Steel Works", "corporate", False, 1040000.0, "Account to Account", "RTGS", "RTGS", None, False, False, "Cauvery Demo Bank", "CB-DEMO", 2000000.0, 2500000.0, 1040000.0, 1, 2, None, "Industrial supply payment", "2026-12-20T11:30:00+05:30"),
        ("DEMO-TXN-10-2", "Karthik Raj", "Surya Traders", "corporate", True, 1085000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 1000000.0, 1500000.0, 1445000.0, 8, 12, "SPLIT-KR-02", "Urgent stock settlement", "2026-12-20T16:05:00+05:30"),
        ("DEMO-TXN-11-1", "Vignesh Iyer", "Keerthana Rajan", "individual", False, 1140000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Cauvery Demo Bank", "CB-DEMO", None, None, 1140000.0, 1, 2, None, "Consultancy retainer", "2026-12-20T12:15:00+05:30"),
        ("DEMO-TXN-11-2", "Lakshmi Warrier", "Ernakulam Builders", "corporate", False, 1185000.0, "Account to Account", "INTERNAL", "INTERNAL", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", None, None, 1185000.0, 1, 2, None, "Escrow tranche", "2026-12-20T12:50:00+05:30"),
        ("DEMO-TXN-12-1", "Lakshmi Warrier", "Cochin Port Logistics", "corporate", False, 1250000.0, "Net Banking", "NEFT", "NEFT", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", 1000000.0, 1500000.0, 1250000.0, 1, 2, None, "Customs clearing settlement", "2026-12-20T13:20:00+05:30"),
        ("DEMO-TXN-12-2", "Keerthana Rajan", "Chennai Silk Emporium", "corporate", False, 1290000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1290000.0, 1, 2, None, "Wholesale inventory purchase", "2026-12-20T14:00:00+05:30"),
        ("DEMO-TXN-13-1", "Lakshmi Warrier", "Ananya Pillai", "individual", False, 1340000.0, "Account to Account", "INTERNAL", "INTERNAL", None, False, False, "Cauvery Demo Bank", "CB-DEMO", 1500000.0, 2000000.0, 1340000.0, 1, 1, None, "Joint family settlement", "2026-12-20T11:00:00+05:30"),
        ("DEMO-TXN-13-2", "Pranav Narayanan", "Madhavi Logistics", "corporate", True, 1375000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Kerala Federal Demo Bank", "KFB-DEMO", None, None, 2000000.0, 9, 11, "SPLIT-PN-01", "Bulk logistics payout", "2026-12-20T16:40:00+05:30"),
        ("DEMO-TXN-14-1", "Keerthana Rajan", "Coimbatore Precision Tools", "corporate", False, 1450000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1450000.0, 1, 2, None, "CNC machinery invoice", "2026-12-20T10:20:00+05:30"),
        ("DEMO-TXN-14-2", "Vijay Kumar", "Rahul Menon", "individual", False, 1480000.0, "Net Banking", None, "UNKNOWN", None, False, False, None, None, None, None, None, 1, 2, None, "Real estate booking", "2026-12-20T14:45:00+05:30"),
        ("DEMO-TXN-15-1", "Keerthana Rajan", "Madras Agro Exports", "corporate", False, 1525000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 1500000.0, 2500000.0, 1525000.0, 1, 2, None, "Export container payment", "2026-12-20T15:10:00+05:30"),
        ("DEMO-TXN-15-2", "Revathi Subramanian", "Trichy Solar Systems", "corporate", False, 1575000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1575000.0, 1, 1, None, "Commercial solar array", "2026-12-20T11:55:00+05:30"),
        ("DEMO-TXN-16-1", "Revathi Subramanian", "Kanyakumari Fisheries", "corporate", False, 1640000.0, "Net Banking", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1640000.0, 1, 2, None, "Cold storage expansion", "2026-12-20T13:10:00+05:30"),
        ("DEMO-TXN-16-2", "Gokul Menon", "Alleppey Coir Mills", "corporate", True, 1685000.0, "Account to Account", None, "UNKNOWN", None, False, False, None, None, None, None, None, None, None, None, None, "2026-12-20T15:35:00+05:30"),
        ("DEMO-TXN-17-1", "Revathi Subramanian", "Cauvery Infra Projects", "corporate", False, 1745000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1745000.0, 1, 2, None, "Warehouse lease buyout", "2026-12-20T12:35:00+05:30"),
        ("DEMO-TXN-17-2", "Vignesh Iyer", "Vellore Medical College", "corporate", False, 1790000.0, "NEFT", "NEFT", "NEFT", None, False, False, "Cauvery Demo Bank", "CB-DEMO", None, None, 1790000.0, 1, 1, None, "Research grant disbursement", "2026-12-20T14:20:00+05:30"),
        ("DEMO-TXN-18-1", "Revathi Subramanian", "Palakkad Spice Exports", "corporate", False, 1835000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1835000.0, 1, 2, None, "Annual commodity contract", "2026-12-20T10:55:00+05:30"),
        ("DEMO-TXN-18-2", "Karthik Raj", "Surya Traders", "corporate", True, 1875000.0, "Account to Account", "RTGS", "RTGS", None, False, False, "Cauvery Demo Bank", "CB-DEMO", 2000000.0, 2500000.0, 3320000.0, 9, 13, "SPLIT-KR-02", "Final split settlement", "2026-12-20T16:50:00+05:30"),
        ("DEMO-TXN-19-1", "Revathi Subramanian", "Chennai Metro Infra", "corporate", False, 1940000.0, "RTGS", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1940000.0, 1, 2, None, "Capital equipment tranche", "2026-12-20T11:40:00+05:30"),
        ("DEMO-TXN-19-2", "Keerthana Rajan", "Kochi Shipyard Contractors", "corporate", False, 1980000.0, "Net Banking", "RTGS", "RTGS", None, False, False, "Tamil Mercantile Demo Bank", "TMB-DEMO", 2500000.0, 3000000.0, 1980000.0, 1, 2, None, "Dry-dock engineering milestone", "2026-12-20T15:25:00+05:30"),
    ]

    records = []
    for row in raw:
        cust = customers.get(row[1], {})
        records.append({
            "id": row[0],
            "transaction_code": row[0],
            "sender_name": row[1],
            "receiver_name": row[2],
            "receiver_type": row[3],
            "is_new_beneficiary": row[4],
            "amount": row[5],
            "currency": "INR",
            "payment_mode": row[6],
            "underlying_rail": row[7],
            "transfer_type": row[8],
            "merchant_category": row[9],
            "merchant_category_verified": row[10],
            "eligible_merchant_category": row[11],
            "bank_name": row[12],
            "bank_code": row[13],
            "bank_single_tx_limit": row[14],
            "bank_daily_limit": row[15],
            "daily_cumulative_amount": row[16],
            "recent_24h_tx_count": row[17],
            "recent_7d_tx_count": row[18],
            "splitting_group_id": row[19],
            "purpose_description": row[20],
            "tx_timestamp": row[21],
            "is_demo": True,
            "record_scope": "demo",
            "sender_customer": cust,
        })
    return records


def _supabase_rest_headers(user_jwt: str | None = None) -> dict[str, str] | None:
    cfg = get_supabase_config()
    if not cfg["url"] or not cfg["anon_key"]:
        return None
    bearer = user_jwt or cfg["service_role_key"] or cfg["anon_key"]
    return {
        "apikey": cfg["anon_key"],
        "Authorization": f"Bearer {bearer}",
        "Content-Type": "application/json",
    }


def _rest_url(path: str) -> str:
    cfg = get_supabase_config()
    return f"{cfg['url'].rstrip('/')}/rest/v1/{path.lstrip('/')}"


def _normalize_tx_row(row: dict[str, Any]) -> dict[str, Any]:
    cust = row.get("sender_customer") or {}
    return {
        "db_id": row.get("id"),
        "id": row.get("transaction_code") or row.get("id"),
        "transaction_code": row.get("transaction_code") or row.get("id"),
        "sender": row.get("sender_name"),
        "sender_name": row.get("sender_name"),
        "receiver": row.get("receiver_name"),
        "receiver_name": row.get("receiver_name"),
        "receiver_type": row.get("receiver_type", "individual"),
        "is_new_beneficiary": bool(row.get("is_new_beneficiary", False)),
        "amount": float(row["amount"]),
        "currency": row.get("currency", "INR"),
        "payment_mode": row["payment_mode"],
        "underlying_rail": row.get("underlying_rail"),
        "transfer_type": row.get("transfer_type", "UNKNOWN"),
        "merchant_category": row.get("merchant_category"),
        "merchant_category_verified": bool(row.get("merchant_category_verified", False)),
        "eligible_merchant_category": bool(row.get("eligible_merchant_category", False)),
        "bank_name": row.get("bank_name"),
        "bank_code": row.get("bank_code"),
        "bank_single_tx_limit": float(row["bank_single_tx_limit"]) if row.get("bank_single_tx_limit") is not None else None,
        "bank_daily_limit": float(row["bank_daily_limit"]) if row.get("bank_daily_limit") is not None else None,
        "daily_cumulative_amount": float(row["daily_cumulative_amount"]) if row.get("daily_cumulative_amount") is not None else None,
        "recent_24h_tx_count": row.get("recent_24h_tx_count"),
        "recent_7d_tx_count": row.get("recent_7d_tx_count"),
        "splitting_group_id": row.get("splitting_group_id"),
        "purpose_description": row.get("purpose_description"),
        "tx_timestamp": row.get("tx_timestamp"),
        "is_demo": bool(row.get("is_demo", True)),
        "record_scope": row.get("record_scope", "demo"),
        "notes": row.get("notes"),
        "account_age_days": cust.get("account_age_days"),
        "kyc_status": cust.get("kyc_status"),
        "typical_amount_inr": float(cust["typical_amount_inr"]) if cust.get("typical_amount_inr") is not None else None,
        "avg_monthly_tx_count": cust.get("avg_monthly_tx_count"),
    }


async def fetch_active_rules(user_jwt: str | None = None) -> tuple[list[dict[str, Any]], str]:
    headers = _supabase_rest_headers(user_jwt)
    if headers and user_jwt:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    _rest_url("banking_rule_configs"),
                    headers=headers,
                    params={"is_active": "eq.true", "order": "rule_code.asc"},
                )
            if resp.status_code == 200:
                rows = resp.json()
                if rows:
                    return rows, "supabase"
        except Exception as exc:
            logger.warning("Falling back to default banking rules due to Supabase error: %s", exc)
    return [dict(r) for r in DEFAULT_BANKING_RULES], "local_fixture"


async def fetch_rule_versions(user_jwt: str | None = None) -> tuple[list[dict[str, Any]], str]:
    headers = _supabase_rest_headers(user_jwt)
    if headers and user_jwt:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    _rest_url("banking_rule_versions"),
                    headers=headers,
                    params={"order": "effective_from.desc"},
                )
            if resp.status_code == 200:
                rows = resp.json()
                if rows:
                    return rows, "supabase"
        except Exception as exc:
            logger.warning("Falling back to default rule versions: %s", exc)
    return [dict(v) for v in DEFAULT_RULE_VERSIONS], "local_fixture"


async def fetch_user_profile(
    *,
    user_id: str,
    email: str,
    user_metadata: dict[str, Any] | None = None,
    user_jwt: str | None = None,
) -> dict[str, Any]:
    meta = user_metadata or {}
    fallback_name = str(meta.get("full_name") or "").strip()
    profile: dict[str, Any] = {
        "id": user_id,
        "email": email,
        "full_name": fallback_name or (email.split("@")[0] if email else "Analyst"),
        "role_name": "operator",
        "department": "Banking Operations",
        "source": "auth_metadata",
    }
    headers = _supabase_rest_headers(user_jwt)
    if headers and user_jwt and user_id:
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.get(
                    _rest_url("aipg_profiles"),
                    headers=headers,
                    params={"id": f"eq.{user_id}", "select": "id,email,full_name,role_name,department,is_active"},
                )
            if resp.status_code == 200:
                rows = resp.json()
                if rows:
                    row = rows[0]
                    profile["full_name"] = row.get("full_name") or profile["full_name"]
                    profile["role_name"] = row.get("role_name") or profile["role_name"]
                    profile["department"] = row.get("department") or profile["department"]
                    profile["source"] = "supabase"
        except Exception as exc:
            logger.warning("Unable to load profile from Supabase: %s", exc)
    return profile


async def fetch_demo_transactions(user_jwt: str | None = None) -> tuple[list[dict[str, Any]], str]:
    headers = _supabase_rest_headers(user_jwt)
    if headers and user_jwt:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    _rest_url("tx_records"),
                    headers=headers,
                    params={
                        "select": "*,sender_customer:tx_customers(*)",
                        "is_demo": "eq.true",
                        "order": "amount.asc,transaction_code.asc",
                    },
                )
            if resp.status_code == 200:
                rows = resp.json()
                if rows:
                    return [_normalize_tx_row(r) for r in rows], "supabase"
            else:
                logger.warning("Supabase tx_records query returned HTTP %s: %s", resp.status_code, resp.text[:200])
        except Exception as exc:
            logger.warning("Falling back to local demo transaction fixtures: %s", exc)
    return [_normalize_tx_row(r) for r in _default_demo_transactions()], "local_fixture"


async def fetch_transaction_context(
    transaction_code: str,
    user_jwt: str | None = None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], str]:
    transactions, source = await fetch_demo_transactions(user_jwt)
    target = next((t for t in transactions if t["transaction_code"] == transaction_code), None)
    if not target:
        return None, [], source
    sender_history = [
        t for t in transactions
        if t["sender_name"] == target["sender_name"] and t["transaction_code"] != target["transaction_code"]
    ]
    return target, sender_history, source


async def persist_validation_report(
    *,
    user_id: str,
    user_jwt: str | None,
    report: dict[str, Any],
) -> tuple[str, str]:
    """Persist report, 4 agent findings, and validation history row to Supabase (or fallback store)."""
    headers = _supabase_rest_headers(user_jwt)
    report_id = report["validation_id"]

    if headers and user_jwt and user_id:
        prefer_headers = {**headers, "Prefer": "return=representation"}
        tx = report["transaction"]
        report_row = {
            "id": report_id,
            "user_id": user_id,
            "transaction_record_id": tx.get("db_id"),
            "transaction_code": tx["transaction_code"],
            "outcome": report["outcome"],
            "title": report["title"],
            "engine_mode": report["engine_mode"],
            "rule_version": report["rule_version"],
            "transaction_snapshot": tx,
            "payment_limit_assessment": report["payment_limit"],
            "supporting_evidence": report["supporting_evidence"],
            "missing_information": report["missing_information"],
            "disagreements": report.get("disagreements", []),
            "recommended_action": report["recommended_action"],
            "disclaimer": report["disclaimer"],
            "validated_at": report["validated_at"],
        }
        agent_rows = [
            {
                "id": str(uuid4()),
                "report_id": report_id,
                "user_id": user_id,
                "agent_order": idx + 1,
                "agent_key": agent["agent_key"],
                "agent_name": agent["name"],
                "engine": agent["engine"],
                "status": "completed",
                "assessment": agent["assessment"],
                "summary": agent["summary"],
                "findings": agent.get("findings", []),
                "missing_information": agent.get("missing_information", []),
                "challenged_claims": agent.get("challenged_claims", []),
            }
            for idx, agent in enumerate(report["agents"])
        ]
        history_row = {
            "id": str(uuid4()),
            "user_id": user_id,
            "report_id": report_id,
            "transaction_code": tx["transaction_code"],
            "sender_name": tx["sender_name"],
            "receiver_name": tx["receiver_name"],
            "amount": tx["amount"],
            "payment_mode": tx["payment_mode"],
            "outcome": report["outcome"],
            "rule_version": report["rule_version"],
            "engine_mode": report["engine_mode"],
            "validated_at": report["validated_at"],
        }
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                r1 = await client.post(_rest_url("tx_validation_reports"), headers=prefer_headers, json=report_row)
                if r1.status_code not in (200, 201):
                    raise RuntimeError(f"tx_validation_reports HTTP {r1.status_code}: {r1.text[:240]}")
                r2 = await client.post(_rest_url("tx_agent_findings"), headers=prefer_headers, json=agent_rows)
                if r2.status_code not in (200, 201):
                    raise RuntimeError(f"tx_agent_findings HTTP {r2.status_code}: {r2.text[:240]}")
                r3 = await client.post(_rest_url("tx_validation_history"), headers=prefer_headers, json=history_row)
                if r3.status_code not in (200, 201):
                    raise RuntimeError(f"tx_validation_history HTTP {r3.status_code}: {r3.text[:240]}")
            return report_id, "supabase"
        except Exception as exc:
            logger.error("Failed to persist validation report to Supabase: %s", exc)
            raise RuntimeError(f"Validation persistence failed: {exc}") from exc

    # Fallback store (used when Supabase env vars are not configured in unit tests)
    _FALLBACK_REPORTS[report_id] = {**report, "user_id": user_id}
    tx = report["transaction"]
    _FALLBACK_HISTORY.setdefault(user_id, []).insert(
        0,
        {
            "id": str(uuid4()),
            "report_id": report_id,
            "user_id": user_id,
            "transaction_code": tx["transaction_code"],
            "sender_name": tx["sender_name"],
            "receiver_name": tx["receiver_name"],
            "amount": tx["amount"],
            "payment_mode": tx["payment_mode"],
            "outcome": report["outcome"],
            "rule_version": report["rule_version"],
            "engine_mode": report["engine_mode"],
            "validated_at": report["validated_at"],
        },
    )
    return report_id, "local_fallback"


async def fetch_validation_history(user_id: str, user_jwt: str | None, limit: int = 50) -> list[dict[str, Any]]:
    headers = _supabase_rest_headers(user_jwt)
    if headers and user_jwt and user_id:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    _rest_url("tx_validation_history"),
                    headers=headers,
                    params={
                        "user_id": f"eq.{user_id}",
                        "order": "validated_at.desc",
                        "limit": str(limit),
                    },
                )
            if resp.status_code == 200:
                return resp.json()
            logger.error("Failed to fetch validation history HTTP %s: %s", resp.status_code, resp.text[:200])
            raise RuntimeError("Could not load validation history.")
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Could not connect to Supabase history: {exc}") from exc
    return list(_FALLBACK_HISTORY.get(user_id, []))[:limit]


async def fetch_validation_report_by_id(
    report_id: str,
    user_id: str,
    user_jwt: str | None,
) -> dict[str, Any] | None:
    headers = _supabase_rest_headers(user_jwt)
    if headers and user_jwt and user_id:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                rep_resp = await client.get(
                    _rest_url("tx_validation_reports"),
                    headers=headers,
                    params={"id": f"eq.{report_id}", "user_id": f"eq.{user_id}"},
                )
                if rep_resp.status_code != 200:
                    return None
                reports = rep_resp.json()
                if not reports:
                    return None
                rep = reports[0]
                ag_resp = await client.get(
                    _rest_url("tx_agent_findings"),
                    headers=headers,
                    params={"report_id": f"eq.{report_id}", "user_id": f"eq.{user_id}", "order": "agent_order.asc"},
                )
                agent_rows = ag_resp.json() if ag_resp.status_code == 200 else []
            return {
                "validation_id": rep["id"],
                "transaction": rep["transaction_snapshot"],
                "outcome": rep["outcome"],
                "title": rep["title"],
                "engine_mode": rep["engine_mode"],
                "rule_version": rep["rule_version"],
                "payment_limit": rep["payment_limit_assessment"],
                "supporting_evidence": rep.get("supporting_evidence") or [],
                "missing_information": rep.get("missing_information") or [],
                "disagreements": rep.get("disagreements") or [],
                "recommended_action": rep["recommended_action"],
                "disclaimer": rep["disclaimer"],
                "validated_at": rep["validated_at"],
                "persistence_mode": "supabase",
                "agents": [
                    {
                        "agent_key": a["agent_key"],
                        "name": a["agent_name"],
                        "engine": a["engine"],
                        "assessment": a["assessment"],
                        "summary": a["summary"],
                        "findings": a.get("findings") or [],
                        "missing_information": a.get("missing_information") or [],
                        "challenged_claims": a.get("challenged_claims") or [],
                    }
                    for a in agent_rows
                ],
            }
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Could not load validation report: {exc}") from exc

    stored = _FALLBACK_REPORTS.get(report_id)
    if not stored or stored.get("user_id") != user_id:
        return None
    return stored
