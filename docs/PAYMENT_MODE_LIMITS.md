# Payment-mode limit rules in the AIPG demo

AIPG applies rules by transfer rail, not by a single universal amount threshold.

| Mode | Demo treatment | What is needed for a real determination |
|---|---|---|
| UPI P2P | Standard per-transaction cap of ₹1,00,000. A transaction above this is marked as exceeding the standard cap. | Confirm current NPCI/bank conditions and distinguish P2P from merchant payments. |
| UPI P2M | Standard cap generally ₹1,00,000; eligible verified merchant categories may have higher caps, up to ₹5,00,000 under applicable conditions. | Merchant category, verification and bank-specific controls. |
| NEFT | RBI does not prescribe a maximum amount; remitter banks can set customer/channel limits. | Bank's current NEFT cap and customer profile. |
| Net Banking | Not a separate transfer rail with one universal limit. | Identify the underlying rail and bank/account/customer-set limits. |
| Account to Account | Describes a transfer destination, not a payment rail. | Identify internal transfer, IMPS, NEFT, RTGS or other method. |

## Result semantics

- `within_limit`: the supplied rule and transaction data support a within-cap result.
- `exceeds_limit`: the known applicable cap is exceeded.
- `cannot_verify`: bank, transfer rail, merchant eligibility or account settings are missing.

A limit exception is not proof of fraud. A transaction within a limit is not proof of safety. Unknown values must remain unknown and go to human review.

## Demo data

The backend creates two fictional transactions in each of the 19 amount bands from ₹1–2 lakh through ₹19–20 lakh. Customer and receiver names use fictional Tamil Nadu/Kerala-style naming patterns. The records are synthetic and are not linked to bank accounts or payment rails.

## Production configuration still required

Before real institutional use, replace illustrative rules with a versioned, bank-approved rules configuration that includes bank, account type, customer-specific channel limits, daily cumulative limits, beneficiary cooling periods, merchant eligibility, effective dates and source references. Do not treat this demo rule table as a universal statement of every bank's policy.
