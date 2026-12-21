# Payment-mode limit rules in National Indian Bank

National Indian Bank evaluates compliance by **underlying payment rail** rather than treating access channels or destinations as uniform limits. Rules are stored in the configurable `banking_rule_configs` and `banking_rule_versions` tables with `rule_scope` (`rbi_npci` vs `bank_specific`), `rule_source`, `effective_date`, and `rule_version`.

| Mode | Rule handling | Missing-data behaviour |
|---|---|---|
| UPI (P2P) | Standard ₹1,00,000 per-transaction cap (overridable via `AIPG_DEMO_UPI_P2P_LIMIT` for demos). Merchant exemptions are never applied to P2P. | Reports missing bank/history context without inventing limits. |
| UPI (P2M) | Standard ₹1,00,000 cap; ₹5,00,000 cap applies only when `eligible_merchant_category` and `merchant_category_verified` are both verified true. | Unverified merchant category falls back to ₹1,00,000 cap and flags missing verification. |
| NEFT | RBI prescribes no universal maximum amount; bank-specific channel and daily caps apply when configured. | Returns `Cannot Verify` when bank or bank NEFT limit is missing. |
| Net Banking | Access channel, not a standalone rail. Evaluates the underlying transfer rail (`NEFT`, `RTGS`, `IMPS`, `INTERNAL`) plus bank limits. | Returns `Cannot Verify` when underlying rail or bank limits are missing. |
| Account to Account | Transfer destination, not a standalone rail. Evaluates `INTERNAL`, `IMPS`, `NEFT`, or `RTGS` plus bank limits. | Returns `Cannot Verify` when underlying rail or bank limits are missing. |
| IMPS | Checked against ₹5,00,000 NPCI cap and configured bank-specific single/daily limits. | Returns `Cannot Verify` if bank-specific limits are missing. |
| RTGS | Checked against ₹2,00,000 RBI minimum threshold (`below_minimum` if lower) and configured bank-specific single/daily limits. | Returns `Cannot Verify` for upper cap if bank-specific RTGS limits are unconfigured. |

## Validation outcome rules
- **CLEAR**: Payment limits verified `within_limit`, no suspicious indicators, no unresolved missing critical information, and no inter-agent conflicts.
- **POTENTIALLY SUSPICIOUS**: Evidence-supported suspicious indicators (e.g., transaction splitting, velocity spike, new-beneficiary behavioural spike). Requires human investigation.
- **NEEDS REVIEW**: Missing information, unverified banking limits (`cannot_verify`), payment rule exception without fraud evidence, or conflicting agent findings.
