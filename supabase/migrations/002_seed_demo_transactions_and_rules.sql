-- Seed configurable banking rules, fictional Tamil Nadu / Kerala demo customers,
-- and fictional demonstration transactions across all 19 amount ranges (₹1–2 lakh to ₹19–20 lakh).
-- All records are explicitly tagged with is_demo = true and record_scope = 'demo'.

insert into public.banking_rule_configs (
  rule_code, rule_version, payment_mode, underlying_rail, transfer_type, rule_scope, bank_code,
  min_amount, max_amount, eligible_merchant_max_amount, daily_limit, rule_source, effective_date, description, is_active
) values
  ('UPI_P2P_BASELINE', '2026.1', 'UPI', 'UPI_P2P', 'P2P', 'rbi_npci', null,
   1.00, 100000.00, null, 100000.00,
   'NPCI UPI Procedural Guidelines (Standard P2P Limit)', '2025-01-01',
   'Standard UPI person-to-person per-transaction cap of ₹1,00,000. Merchant exceptions must never apply to P2P.', true),

  ('UPI_P2M_BASELINE', '2026.1', 'UPI', 'UPI_P2M', 'P2M', 'rbi_npci', null,
   1.00, 100000.00, 500000.00, null,
   'NPCI UPI Merchant Category Circular (Verified Eligible P2M Categories)', '2025-01-01',
   'Standard UPI merchant cap is ₹1,00,000; up to ₹5,00,000 applies only when merchant category is eligible and verified (e.g., Capital Markets, Insurance, Hospitals, Tax).', true),

  ('NEFT_RBI_BASELINE', '2026.1', 'NEFT', 'NEFT', 'NEFT', 'rbi_npci', null,
   1.00, null, null, null,
   'RBI NEFT Procedural Guidelines', '2025-01-01',
   'RBI does not prescribe a universal maximum NEFT transaction amount; individual remitter banks configure channel and customer limits.', true),

  ('IMPS_NPCI_BASELINE', '2026.1', 'IMPS', 'IMPS', 'IMPS', 'rbi_npci', null,
   1.00, 500000.00, null, null,
   'NPCI IMPS Operating Guidelines & RBI IMPS Enhancement Circular', '2025-01-01',
   'NPCI/RBI IMPS per-transaction cap of ₹5,00,000; bank-specific channel and daily restrictions may be lower.', true),

  ('RTGS_RBI_BASELINE', '2026.1', 'RTGS', 'RTGS', 'RTGS', 'rbi_npci', null,
   200000.00, null, null, null,
   'RBI RTGS System Regulations', '2025-01-01',
   'RBI prescribes a minimum RTGS transaction amount of ₹2,00,000 with no universal RBI upper ceiling; bank-specific limits may apply.', true),

  ('BANK_KFB_NEFT', '2026.1', 'NEFT', 'NEFT', 'NEFT', 'bank_specific', 'KFB-DEMO',
   1.00, 1000000.00, null, 1500000.00,
   'Kerala Federal Demo Bank Digital Channel Schedule', '2026-01-01',
   'Illustrative bank-configured NEFT single-transaction limit of ₹10,00,000 and daily cap of ₹15,00,000.', true),

  ('BANK_KFB_IMPS', '2026.1', 'IMPS', 'IMPS', 'IMPS', 'bank_specific', 'KFB-DEMO',
   1.00, 500000.00, null, 1000000.00,
   'Kerala Federal Demo Bank IMPS Channel Policy', '2026-01-01',
   'Illustrative bank-configured IMPS single-transaction limit of ₹5,00,000 and daily cap of ₹10,00,000.', true),

  ('BANK_TMB_NEFT', '2026.1', 'NEFT', 'NEFT', 'NEFT', 'bank_specific', 'TMB-DEMO',
   1.00, 1500000.00, null, 2500000.00,
   'Tamil Mercantile Demo Bank Retail NEFT Policy', '2026-01-01',
   'Illustrative bank-configured NEFT single-transaction limit of ₹15,00,000 and daily cap of ₹25,00,000.', true),

  ('BANK_TMB_RTGS', '2026.1', 'RTGS', 'RTGS', 'RTGS', 'bank_specific', 'TMB-DEMO',
   200000.00, 2500000.00, null, 3000000.00,
   'Tamil Mercantile Demo Bank RTGS Limits Schedule', '2026-01-01',
   'Illustrative bank-configured RTGS minimum ₹2,00,000, single-transaction cap ₹25,00,000, daily cap ₹30,00,000.', true),

  ('BANK_CB_RTGS', '2026.1', 'RTGS', 'RTGS', 'RTGS', 'bank_specific', 'CB-DEMO',
   200000.00, 2000000.00, null, 2500000.00,
   'Cauvery Demo Bank RTGS Channel Policy', '2026-01-01',
   'Illustrative bank-configured RTGS minimum ₹2,00,000, single-transaction cap ₹20,00,000, daily cap ₹25,00,000.', true),

  ('BANK_CB_INTERNAL', '2026.1', 'Account to Account', 'INTERNAL', 'INTERNAL', 'bank_specific', 'CB-DEMO',
   1.00, 1500000.00, null, 2000000.00,
   'Cauvery Demo Bank Intra-Bank Transfer Policy', '2026-01-01',
   'Illustrative intra-bank internal account-to-account cap of ₹15,00,000 per transaction and ₹20,00,000 daily.', true)
on conflict (rule_code) do update set
  rule_version = excluded.rule_version,
  min_amount = excluded.min_amount,
  max_amount = excluded.max_amount,
  eligible_merchant_max_amount = excluded.eligible_merchant_max_amount,
  daily_limit = excluded.daily_limit,
  rule_source = excluded.rule_source,
  effective_date = excluded.effective_date,
  description = excluded.description,
  is_active = excluded.is_active;

insert into public.tx_customers (
  customer_code, full_name, account_ref, bank_name, bank_code, account_age_days, kyc_status, typical_amount_inr, avg_monthly_tx_count, is_demo, record_scope
) values
  ('CUST-DEMO-01', 'Arjun Nair', 'DEMO-ACCT-1001', 'Kerala Federal Demo Bank', 'KFB-DEMO', 1120, 'verified', 145000.00, 6, true, 'demo'),
  ('CUST-DEMO-02', 'Meena Krishnan', 'DEMO-ACCT-1002', 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1480, 'verified', 220000.00, 5, true, 'demo'),
  ('CUST-DEMO-03', 'Suresh Kumar', 'DEMO-ACCT-1003', 'Cauvery Demo Bank', 'CB-DEMO', 890, 'verified', 310000.00, 4, true, 'demo'),
  ('CUST-DEMO-04', 'Ananya Pillai', 'DEMO-ACCT-1004', 'Kerala Federal Demo Bank', 'KFB-DEMO', 1320, 'verified', 420000.00, 7, true, 'demo'),
  ('CUST-DEMO-05', 'Karthik Raj', 'DEMO-ACCT-1005', 'Kerala Federal Demo Bank', 'KFB-DEMO', 640, 'verified', 95000.00, 4, true, 'demo'),
  ('CUST-DEMO-06', 'Rahul Menon', 'DEMO-ACCT-1006', 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1750, 'verified', 680000.00, 6, true, 'demo'),
  ('CUST-DEMO-07', 'Anjali Nair', 'DEMO-ACCT-1007', 'Cauvery Demo Bank', 'CB-DEMO', 1020, 'verified', 790000.00, 5, true, 'demo'),
  ('CUST-DEMO-08', 'Vijay Kumar', 'DEMO-ACCT-1008', null, null, 540, 'verified', 450000.00, 4, true, 'demo'),
  ('CUST-DEMO-09', 'Divya Krishnan', 'DEMO-ACCT-1009', 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1640, 'verified', 980000.00, 5, true, 'demo'),
  ('CUST-DEMO-10', 'Vignesh Iyer', 'DEMO-ACCT-1010', 'Cauvery Demo Bank', 'CB-DEMO', 910, 'verified', 1150000.00, 4, true, 'demo'),
  ('CUST-DEMO-11', 'Lakshmi Warrier', 'DEMO-ACCT-1011', 'Kerala Federal Demo Bank', 'KFB-DEMO', 1890, 'verified', 1320000.00, 6, true, 'demo'),
  ('CUST-DEMO-12', 'Pranav Narayanan', 'DEMO-ACCT-1012', 'Kerala Federal Demo Bank', 'KFB-DEMO', 410, 'verified', 140000.00, 3, true, 'demo'),
  ('CUST-DEMO-13', 'Keerthana Rajan', 'DEMO-ACCT-1013', 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1250, 'verified', 1520000.00, 4, true, 'demo'),
  ('CUST-DEMO-14', 'Gokul Menon', 'DEMO-ACCT-1014', null, null, 720, 'pending', null, null, true, 'demo'),
  ('CUST-DEMO-15', 'Revathi Subramanian', 'DEMO-ACCT-1015', 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2100, 'verified', 1820000.00, 5, true, 'demo')
on conflict (customer_code) do update set
  full_name = excluded.full_name,
  bank_name = excluded.bank_name,
  bank_code = excluded.bank_code,
  typical_amount_inr = excluded.typical_amount_inr,
  avg_monthly_tx_count = excluded.avg_monthly_tx_count;

-- Seed 44 fictional transactions spanning all 19 ranges (₹1–2L through ₹19–20L)
insert into public.tx_records (
  transaction_code, sender_customer_id, sender_name, receiver_name, receiver_account_ref, receiver_type,
  is_new_beneficiary, amount, currency, payment_mode, underlying_rail, transfer_type,
  merchant_category, merchant_category_verified, eligible_merchant_category,
  bank_name, bank_code, bank_single_tx_limit, bank_daily_limit, daily_cumulative_amount,
  recent_24h_tx_count, recent_7d_tx_count, splitting_group_id, purpose_description, tx_timestamp, is_demo, record_scope, notes
)
select
  v.transaction_code,
  c.id,
  v.sender_name,
  v.receiver_name,
  v.receiver_account_ref,
  v.receiver_type,
  v.is_new_beneficiary,
  v.amount,
  'INR',
  v.payment_mode,
  v.underlying_rail,
  v.transfer_type,
  v.merchant_category,
  v.merchant_category_verified,
  v.eligible_merchant_category,
  v.bank_name,
  v.bank_code,
  v.bank_single_tx_limit,
  v.bank_daily_limit,
  v.daily_cumulative_amount,
  v.recent_24h_tx_count,
  v.recent_7d_tx_count,
  v.splitting_group_id,
  v.purpose_description,
  v.tx_timestamp::timestamptz,
  true,
  'demo',
  v.notes
from (values
  -- Band 1: ₹1–2 lakh
  ('DEMO-TXN-01-1', 'CUST-DEMO-01', 'Arjun Nair', 'Karthik Raj', 'DEMO-RECV-201', 'individual', false, 125000.00, 'UPI', 'UPI_P2P', 'P2P', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 100000.00, 100000.00, 125000.00, 1, 2, null, 'Personal family remittance', '2026-12-20T09:15:00+05:30', 'UPI P2P exceeds ₹1,00,000 standard cap.'),
  ('DEMO-TXN-01-2', 'CUST-DEMO-02', 'Meena Krishnan', 'Chennai Specialty Hospital', 'DEMO-MERCH-301', 'merchant', false, 165000.00, 'UPI', 'UPI_P2M', 'P2M', 'Hospital & Healthcare', true, true, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 500000.00, 500000.00, 165000.00, 1, 2, null, 'In-patient medical settlement', '2026-12-20T09:40:00+05:30', 'Verified eligible UPI P2M hospital category.'),
  ('DEMO-TXN-01-3', 'CUST-DEMO-03', 'Suresh Kumar', 'Ananya Pillai', 'DEMO-RECV-202', 'individual', false, 145000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', 2000000.00, 2500000.00, 145000.00, 1, 1, null, 'Vendor advance', '2026-12-20T10:00:00+05:30', 'RTGS below ₹2,00,000 RBI minimum threshold.'),
  ('DEMO-TXN-01-4', 'CUST-DEMO-05', 'Karthik Raj', 'Surya Traders', 'DEMO-RECV-203', 'corporate', true, 115000.00, 'IMPS', 'IMPS', 'IMPS', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 500000.00, 1000000.00, 360000.00, 4, 5, 'SPLIT-KR-01', 'Invoice batch A', '2026-12-20T10:12:00+05:30', 'Same-day rapid sequence with SPLIT-KR-01.'),
  ('DEMO-TXN-01-5', 'CUST-DEMO-05', 'Karthik Raj', 'Surya Traders', 'DEMO-RECV-203', 'corporate', true, 145000.00, 'IMPS', 'IMPS', 'IMPS', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 500000.00, 1000000.00, 360000.00, 4, 5, 'SPLIT-KR-01', 'Invoice batch B', '2026-12-20T10:25:00+05:30', 'Second rapid transfer in SPLIT-KR-01 to Surya Traders.'),

  -- Band 2: ₹2–3 lakh
  ('DEMO-TXN-02-1', 'CUST-DEMO-04', 'Ananya Pillai', 'Coimbatore Medical Trust', 'DEMO-MERCH-302', 'merchant', false, 240000.00, 'UPI', 'UPI_P2M', 'P2M', 'General Electronics', false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', null, null, 240000.00, 1, 2, null, 'Equipment purchase', '2026-12-20T08:30:00+05:30', 'Unverified merchant category above ₹1,00,000.'),
  ('DEMO-TXN-02-2', 'CUST-DEMO-02', 'Meena Krishnan', 'Madurai Textile Mills', 'DEMO-RECV-234', 'corporate', false, 265000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1500000.00, 2500000.00, 265000.00, 1, 2, null, 'Fabric wholesale settlement', '2026-12-20T10:40:00+05:30', 'Clean NEFT within configured TMB Demo Bank limit.'),
  ('DEMO-TXN-02-3', 'CUST-DEMO-12', 'Pranav Narayanan', 'Madhavi Logistics', 'DEMO-RECV-204', 'corporate', true, 245000.00, 'IMPS', 'IMPS', 'IMPS', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 500000.00, 1000000.00, 625000.00, 7, 9, 'SPLIT-PN-01', 'Freight split transfer 1', '2026-12-20T11:05:00+05:30', 'Part of rapid splitting cluster SPLIT-PN-01.'),

  -- Band 3: ₹3–4 lakh
  ('DEMO-TXN-03-1', 'CUST-DEMO-03', 'Suresh Kumar', 'Rahul Menon', 'DEMO-RECV-205', 'individual', false, 325000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', null, null, 325000.00, 1, 2, null, 'Property maintenance payment', '2026-12-20T09:50:00+05:30', 'NEFT with unconfigured Cauvery Demo Bank NEFT cap.'),
  ('DEMO-TXN-03-2', 'CUST-DEMO-12', 'Pranav Narayanan', 'Madhavi Logistics', 'DEMO-RECV-204', 'corporate', true, 380000.00, 'IMPS', 'IMPS', 'IMPS', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 500000.00, 1000000.00, 625000.00, 7, 9, 'SPLIT-PN-01', 'Freight split transfer 2', '2026-12-20T11:18:00+05:30', 'Second same-day transfer to Madhavi Logistics.'),

  -- Band 4: ₹4–5 lakh
  ('DEMO-TXN-04-1', 'CUST-DEMO-04', 'Ananya Pillai', 'LIC South Zone Premium', 'DEMO-MERCH-303', 'merchant', false, 440000.00, 'UPI', 'UPI_P2M', 'P2M', 'Insurance', true, true, 'Kerala Federal Demo Bank', 'KFB-DEMO', 500000.00, 500000.00, 440000.00, 1, 2, null, 'Annual insurance renewal', '2026-12-20T10:15:00+05:30', 'Verified eligible Insurance UPI P2M within ₹5,00,000.'),
  ('DEMO-TXN-04-2', 'CUST-DEMO-08', 'Vijay Kumar', 'Divya Krishnan', 'DEMO-RECV-206', 'individual', false, 475000.00, 'Net Banking', null, 'UNKNOWN', null, false, false, null, null, null, null, null, 1, 2, null, null, '2026-12-20T11:40:00+05:30', 'Net Banking with missing underlying rail and bank limit.'),

  -- Band 5: ₹5–6 lakh
  ('DEMO-TXN-05-1', 'CUST-DEMO-01', 'Arjun Nair', 'Anjali Nair', 'DEMO-RECV-207', 'individual', false, 540000.00, 'IMPS', 'IMPS', 'IMPS', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 500000.00, 1000000.00, 540000.00, 1, 2, null, 'Family medical support', '2026-12-20T12:05:00+05:30', 'IMPS exceeds ₹5,00,000 NPCI/bank single-tx cap.'),
  ('DEMO-TXN-05-2', 'CUST-DEMO-06', 'Rahul Menon', 'Kochi Marine Exports', 'DEMO-RECV-208', 'corporate', false, 565000.00, 'Net Banking', 'NEFT', 'NEFT', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1500000.00, 2500000.00, 565000.00, 1, 3, null, 'Supplier invoice settlement', '2026-12-20T12:20:00+05:30', 'Net Banking resolved to NEFT rail with bank limit.'),

  -- Band 6: ₹6–7 lakh
  ('DEMO-TXN-06-1', 'CUST-DEMO-06', 'Rahul Menon', 'Vignesh Iyer', 'DEMO-RECV-209', 'individual', false, 640000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1500000.00, 2500000.00, 640000.00, 1, 2, null, 'Interior renovation milestone', '2026-12-20T10:30:00+05:30', 'NEFT within configured TMB Demo Bank limit.'),
  ('DEMO-TXN-06-2', 'CUST-DEMO-07', 'Anjali Nair', 'Madurai Agro Supplies', 'DEMO-RECV-210', 'corporate', false, 685000.00, 'Account to Account', 'INTERNAL', 'INTERNAL', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', 1500000.00, 2000000.00, 685000.00, 1, 2, null, 'Working capital transfer', '2026-12-20T11:10:00+05:30', 'Intra-bank internal A2A transfer within configured limit.'),

  -- Band 7: ₹7–8 lakh
  ('DEMO-TXN-07-1', 'CUST-DEMO-07', 'Anjali Nair', 'Meena Krishnan', 'DEMO-RECV-211', 'individual', false, 735000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', 2000000.00, 2500000.00, 735000.00, 1, 2, null, 'Commercial lease deposit', '2026-12-20T09:20:00+05:30', 'RTGS within configured CB Demo Bank limit.'),
  ('DEMO-TXN-07-2', 'CUST-DEMO-08', 'Vijay Kumar', 'Gokul Menon', 'DEMO-RECV-212', 'individual', true, 780000.00, 'Account to Account', null, 'UNKNOWN', null, false, false, null, null, null, null, null, 2, 3, null, null, '2026-12-20T13:05:00+05:30', 'Account-to-Account with missing underlying rail and bank info.'),

  -- Band 8: ₹8–9 lakh
  ('DEMO-TXN-08-1', 'CUST-DEMO-09', 'Divya Krishnan', 'Trivandrum Tech Hub', 'DEMO-RECV-213', 'corporate', false, 845000.00, 'Net Banking', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 845000.00, 1, 2, null, 'Server hardware procurement', '2026-12-20T11:50:00+05:30', 'Net Banking over RTGS rail within TMB limits.'),
  ('DEMO-TXN-08-2', 'CUST-DEMO-01', 'Arjun Nair', 'Kaveri Builders', 'DEMO-RECV-214', 'corporate', false, 890000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 1000000.00, 1500000.00, 890000.00, 2, 3, null, 'Home construction installment', '2026-12-20T14:10:00+05:30', 'NEFT within KFB limits.'),

  -- Band 9: ₹9–10 lakh
  ('DEMO-TXN-09-1', 'CUST-DEMO-09', 'Divya Krishnan', 'Lakshmi Warrier', 'DEMO-RECV-215', 'individual', false, 950000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 950000.00, 1, 1, null, 'Property down payment', '2026-12-20T10:45:00+05:30', 'Normal RTGS transfer consistent with profile.'),
  ('DEMO-TXN-09-2', 'CUST-DEMO-14', 'Gokul Menon', 'Revathi Subramanian', 'DEMO-RECV-216', 'individual', true, 920000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, null, null, null, null, null, null, null, null, null, '2026-12-20T15:00:00+05:30', 'Missing bank limits and missing historical baseline.'),

  -- Band 10: ₹10–11 lakh
  ('DEMO-TXN-10-1', 'CUST-DEMO-10', 'Vignesh Iyer', 'Salem Steel Works', 'DEMO-RECV-217', 'corporate', false, 1040000.00, 'Account to Account', 'RTGS', 'RTGS', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', 2000000.00, 2500000.00, 1040000.00, 1, 2, null, 'Industrial supply payment', '2026-12-20T11:30:00+05:30', 'A2A resolved to RTGS rail within CB limit.'),
  ('DEMO-TXN-10-2', 'CUST-DEMO-05', 'Karthik Raj', 'Surya Traders', 'DEMO-RECV-203', 'corporate', true, 1085000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 1000000.00, 1500000.00, 1445000.00, 8, 12, 'SPLIT-KR-02', 'Urgent stock settlement', '2026-12-20T16:05:00+05:30', 'Exceeds KFB NEFT ₹10L limit + high 24h velocity + new beneficiary.'),

  -- Band 11: ₹11–12 lakh
  ('DEMO-TXN-11-1', 'CUST-DEMO-10', 'Vignesh Iyer', 'Keerthana Rajan', 'DEMO-RECV-218', 'individual', false, 1140000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', null, null, 1140000.00, 1, 2, null, 'Consultancy retainer', '2026-12-20T12:15:00+05:30', 'Cauvery Demo Bank NEFT cap not configured.'),
  ('DEMO-TXN-11-2', 'CUST-DEMO-11', 'Lakshmi Warrier', 'Ernakulam Builders', 'DEMO-RECV-219', 'corporate', false, 1185000.00, 'Account to Account', 'INTERNAL', 'INTERNAL', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', null, null, 1185000.00, 1, 2, null, 'Escrow tranche', '2026-12-20T12:50:00+05:30', 'Internal A2A with unconfigured KFB internal cap.'),

  -- Band 12: ₹12–13 lakh
  ('DEMO-TXN-12-1', 'CUST-DEMO-11', 'Lakshmi Warrier', 'Cochin Port Logistics', 'DEMO-RECV-220', 'corporate', false, 1250000.00, 'Net Banking', 'NEFT', 'NEFT', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', 1000000.00, 1500000.00, 1250000.00, 1, 2, null, 'Customs clearing settlement', '2026-12-20T13:20:00+05:30', 'Net Banking over NEFT exceeds KFB ₹10L single-tx NEFT limit.'),
  ('DEMO-TXN-12-2', 'CUST-DEMO-13', 'Keerthana Rajan', 'Chennai Silk Emporium', 'DEMO-RECV-221', 'corporate', false, 1290000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1290000.00, 1, 2, null, 'Wholesale inventory purchase', '2026-12-20T14:00:00+05:30', 'Clean RTGS within configured TMB limit.'),

  -- Band 13: ₹13–14 lakh
  ('DEMO-TXN-13-1', 'CUST-DEMO-11', 'Lakshmi Warrier', 'Ananya Pillai', 'DEMO-RECV-222', 'individual', false, 1340000.00, 'Account to Account', 'INTERNAL', 'INTERNAL', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', 1500000.00, 2000000.00, 1340000.00, 1, 1, null, 'Joint family settlement', '2026-12-20T11:00:00+05:30', 'Clean intra-bank A2A transfer.'),
  ('DEMO-TXN-13-2', 'CUST-DEMO-12', 'Pranav Narayanan', 'Madhavi Logistics', 'DEMO-RECV-204', 'corporate', true, 1375000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Kerala Federal Demo Bank', 'KFB-DEMO', null, null, 2000000.00, 9, 11, 'SPLIT-PN-01', 'Bulk logistics payout', '2026-12-20T16:40:00+05:30', 'High 24h velocity spike (9 txs vs 3/mo baseline) + missing KFB RTGS cap.'),

  -- Band 14: ₹14–15 lakh
  ('DEMO-TXN-14-1', 'CUST-DEMO-13', 'Keerthana Rajan', 'Coimbatore Precision Tools', 'DEMO-RECV-223', 'corporate', false, 1450000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1450000.00, 1, 2, null, 'CNC machinery invoice', '2026-12-20T10:20:00+05:30', 'High-value clean RTGS matching customer typical profile.'),
  ('DEMO-TXN-14-2', 'CUST-DEMO-08', 'Vijay Kumar', 'Rahul Menon', 'DEMO-RECV-224', 'individual', false, 1480000.00, 'Net Banking', null, 'UNKNOWN', null, false, false, null, null, null, null, null, 1, 2, null, 'Real estate booking', '2026-12-20T14:45:00+05:30', 'Net Banking missing underlying rail & bank limits.'),

  -- Band 15: ₹15–16 lakh
  ('DEMO-TXN-15-1', 'CUST-DEMO-13', 'Keerthana Rajan', 'Madras Agro Exports', 'DEMO-RECV-225', 'corporate', false, 1525000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 1500000.00, 2500000.00, 1525000.00, 1, 2, null, 'Export container payment', '2026-12-20T15:10:00+05:30', 'Exceeds TMB bank-specific ₹15,00,000 NEFT single-tx cap.'),
  ('DEMO-TXN-15-2', 'CUST-DEMO-15', 'Revathi Subramanian', 'Trichy Solar Systems', 'DEMO-RECV-226', 'corporate', false, 1575000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1575000.00, 1, 1, null, 'Commercial solar array', '2026-12-20T11:55:00+05:30', 'Clean RTGS within configured TMB limit.'),

  -- Band 16: ₹16–17 lakh
  ('DEMO-TXN-16-1', 'CUST-DEMO-15', 'Revathi Subramanian', 'Kanyakumari Fisheries', 'DEMO-RECV-227', 'corporate', false, 1640000.00, 'Net Banking', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1640000.00, 1, 2, null, 'Cold storage expansion', '2026-12-20T13:10:00+05:30', 'Net Banking resolved to RTGS within configured limits.'),
  ('DEMO-TXN-16-2', 'CUST-DEMO-14', 'Gokul Menon', 'Alleppey Coir Mills', 'DEMO-RECV-228', 'corporate', true, 1685000.00, 'Account to Account', null, 'UNKNOWN', null, false, false, null, null, null, null, null, null, null, null, null, '2026-12-20T15:35:00+05:30', 'Missing rail, bank info, and customer historical baseline.'),

  -- Band 17: ₹17–18 lakh
  ('DEMO-TXN-17-1', 'CUST-DEMO-15', 'Revathi Subramanian', 'Cauvery Infra Projects', 'DEMO-RECV-229', 'corporate', false, 1745000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1745000.00, 1, 2, null, 'Warehouse lease buyout', '2026-12-20T12:35:00+05:30', 'Clean high-value RTGS matching profile.'),
  ('DEMO-TXN-17-2', 'CUST-DEMO-10', 'Vignesh Iyer', 'Vellore Medical College', 'DEMO-RECV-230', 'corporate', false, 1790000.00, 'NEFT', 'NEFT', 'NEFT', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', null, null, 1790000.00, 1, 1, null, 'Research grant disbursement', '2026-12-20T14:20:00+05:30', 'NEFT with unconfigured Cauvery Demo Bank limit.'),

  -- Band 18: ₹18–19 lakh
  ('DEMO-TXN-18-1', 'CUST-DEMO-15', 'Revathi Subramanian', 'Palakkad Spice Exports', 'DEMO-RECV-231', 'corporate', false, 1835000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1835000.00, 1, 2, null, 'Annual commodity contract', '2026-12-20T10:55:00+05:30', 'Clean RTGS within configured TMB limit.'),
  ('DEMO-TXN-18-2', 'CUST-DEMO-05', 'Karthik Raj', 'Surya Traders', 'DEMO-RECV-203', 'corporate', true, 1875000.00, 'Account to Account', 'RTGS', 'RTGS', null, false, false, 'Cauvery Demo Bank', 'CB-DEMO', 2000000.00, 2500000.00, 3320000.00, 9, 13, 'SPLIT-KR-02', 'Final split settlement', '2026-12-20T16:50:00+05:30', 'Daily cumulative ₹33.2L exceeds ₹25L bank daily cap + 9 txs/24h velocity spike.'),

  -- Band 19: ₹19–20 lakh
  ('DEMO-TXN-19-1', 'CUST-DEMO-15', 'Revathi Subramanian', 'Chennai Metro Infra', 'DEMO-RECV-232', 'corporate', false, 1940000.00, 'RTGS', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1940000.00, 1, 2, null, 'Capital equipment tranche', '2026-12-20T11:40:00+05:30', 'Clean ₹19.4L RTGS proving high amount alone is never flagged as fraud.'),
  ('DEMO-TXN-19-2', 'CUST-DEMO-13', 'Keerthana Rajan', 'Kochi Shipyard Contractors', 'DEMO-RECV-233', 'corporate', false, 1980000.00, 'Net Banking', 'RTGS', 'RTGS', null, false, false, 'Tamil Mercantile Demo Bank', 'TMB-DEMO', 2500000.00, 3000000.00, 1980000.00, 1, 2, null, 'Dry-dock engineering milestone', '2026-12-20T15:25:00+05:30', 'Net Banking over RTGS within TMB configured limit.')
) as v(
  transaction_code, customer_code, sender_name, receiver_name, receiver_account_ref, receiver_type,
  is_new_beneficiary, amount, payment_mode, underlying_rail, transfer_type,
  merchant_category, merchant_category_verified, eligible_merchant_category,
  bank_name, bank_code, bank_single_tx_limit, bank_daily_limit, daily_cumulative_amount,
  recent_24h_tx_count, recent_7d_tx_count, splitting_group_id, purpose_description, tx_timestamp, notes
)
left join public.tx_customers c on c.customer_code = v.customer_code
on conflict (transaction_code) do update set
  amount = excluded.amount,
  payment_mode = excluded.payment_mode,
  underlying_rail = excluded.underlying_rail,
  transfer_type = excluded.transfer_type,
  bank_name = excluded.bank_name,
  bank_code = excluded.bank_code,
  bank_single_tx_limit = excluded.bank_single_tx_limit,
  bank_daily_limit = excluded.bank_daily_limit,
  daily_cumulative_amount = excluded.daily_cumulative_amount,
  recent_24h_tx_count = excluded.recent_24h_tx_count,
  recent_7d_tx_count = excluded.recent_7d_tx_count,
  splitting_group_id = excluded.splitting_group_id,
  notes = excluded.notes;
