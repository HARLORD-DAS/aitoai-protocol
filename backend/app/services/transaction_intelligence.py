"""Transaction intelligence facade delegating to the 4-agent orchestrator and Supabase store."""
from app.agents.orchestrator import (
    get_all_transactions,
    get_amount_ranges,
    get_reports_summary,
    get_transactions_by_range,
    run_four_agent_validation,
)
from app.services.banking_store import (
    fetch_active_rules,
    fetch_rule_versions,
    fetch_user_profile,
    fetch_validation_history,
    fetch_validation_report_by_id,
)

__all__ = [
    "get_all_transactions",
    "get_amount_ranges",
    "get_reports_summary",
    "get_transactions_by_range",
    "run_four_agent_validation",
    "fetch_active_rules",
    "fetch_rule_versions",
    "fetch_user_profile",
    "fetch_validation_history",
    "fetch_validation_report_by_id",
]
