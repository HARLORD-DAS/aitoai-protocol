import { useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, FileSearch, Filter, Loader2 } from "lucide-react";
import { supabase } from "../lib/supabase";
import { Icon3D, PaymentModeIcon3D } from "./Icons3D";
import { formatDateTime, formatINR, outcomeClass } from "./ValidationReportView";

export function DashboardRangesView({ ranges, loading, onOpenRange }) {
  return (
    <section className="fade-in-up">
      <div className="glass-panel section-panel">
        <div className="list-heading">
          <div className="card-head-with-icon">
            <Icon3D name="dashboard" size={30} />
            <div>
              <h2 className="section-title">Transaction Amount Ranges</h2>
            </div>
          </div>
          <span className="pill pill-neutral">19 bands</span>
        </div>

        {loading ? (
          <div className="empty-card">Loading transaction amount ranges…</div>
        ) : (
          <div className="range-grid">
            {ranges.map((r) => (
              <button
                type="button"
                className="range-card"
                key={r.id}
                onClick={() => onOpenRange(r)}
              >
                <span className="range-icon-box">
                  <Icon3D name="amountRanges" size={26} />
                </span>
                <div className="range-card-meta">
                  <strong>{r.label}</strong>
                  <small>
                    {r.transaction_count}{" "}
                    {r.transaction_count === 1 ? "transaction" : "transactions"}
                  </small>
                </div>
                <ArrowRight size={17} className="range-arrow" />
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

const PROGRESS_STEPS = [
  { key: "analysis", label: "Transaction Analysis Agent" },
  { key: "fraud", label: "Fraud Detection Agent" },
  { key: "compliance", label: "Banking Rules & Compliance Agent" },
  { key: "verification", label: "Independent Verification Agent" },
];

export function TransactionsView({
  ranges,
  selectedRange,
  transactions,
  loading,
  validatingId,
  sessionReports,
  onSelectRange,
  onBackToDashboard,
  onValidate,
  onViewReport,
}) {
  return (
    <section className="fade-in-up">
      <div className="report-topbar-actions">
        <button type="button" className="back-link" onClick={onBackToDashboard}>
          <ArrowLeft size={16} />
          Amount Ranges
        </button>
      </div>

      <div className="glass-panel section-panel">
        <div className="list-heading">
          <div className="card-head-with-icon">
            <Icon3D name="transactions" size={32} />
            <div>
              <h2>{selectedRange ? selectedRange.label : "Combined Transactions"}</h2>
            </div>
          </div>

          <div className="table-controls">
            <label className="range-select-wrap">
              <Filter size={14} />
              <select
                value={selectedRange?.id || "all"}
                onChange={(e) => {
                  const val = e.target.value;
                  if (val === "all") {
                    onSelectRange(null);
                  } else {
                    const match = ranges.find((r) => r.id === val);
                    if (match) onSelectRange(match);
                  }
                }}
                aria-label="Select amount range"
              >
                <option value="all">All 19 Amount Ranges</option>
                {ranges.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label} ({r.transaction_count})
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {validatingId && (
          <div className="validation-progress-card" role="status" aria-live="polite">
            <div className="progress-head">
              <Loader2 size={18} className="spin" />
              <strong>
                Validating <span className="mono">{validatingId}</span>…
              </strong>
            </div>
            <div className="progress-agents">
              {PROGRESS_STEPS.map((st) => (
                <div key={st.key} className="progress-agent-pill">
                  <Icon3D name={st.key} size={22} />
                  <span>{st.label}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {loading ? (
          <div className="empty-card">Loading transactions…</div>
        ) : transactions.length === 0 ? (
          <div className="empty-card">No transactions in this range.</div>
        ) : (
          <div className="table-wrap">
            <table className="tx-table">
              <thead>
                <tr>
                  <th>Transaction ID</th>
                  <th>Sender / Customer</th>
                  <th>Transaction Amount</th>
                  <th>Payment Mode</th>
                  <th>Receiver</th>
                  <th>Validate</th>
                </tr>
              </thead>
              <tbody>
                {transactions.map((t) => {
                  const txId = t.transaction_code || t.id;
                  const existingReport = sessionReports[txId];
                  const isBusy = validatingId === txId;
                  return (
                    <tr key={txId} className={isBusy ? "row-validating" : ""}>
                      <td>
                        <strong className="mono">{txId}</strong>
                      </td>
                      <td>
                        <strong>{t.sender_name || t.sender}</strong>
                        <small>{t.bank_name || "Remitter bank unspecified"}</small>
                      </td>
                      <td className="amount">{formatINR(t.amount)}</td>
                      <td>
                        <span className="mode-pill">
                          <PaymentModeIcon3D mode={t.payment_mode} size={18} />
                          {t.payment_mode}
                        </span>
                      </td>
                      <td>{t.receiver_name || t.receiver}</td>
                      <td>
                        <div className="action-cell">
                          <button
                            type="button"
                            className="validate-btn"
                            disabled={Boolean(validatingId)}
                            onClick={() => onValidate(txId)}
                          >
                            {isBusy ? (
                              <>
                                <Loader2 size={14} className="spin" />
                                Validating…
                              </>
                            ) : (
                              "Validate"
                            )}
                          </button>
                          {existingReport && (
                            <button
                              type="button"
                              className="secondary-btn"
                              onClick={() => onViewReport(existingReport)}
                            >
                              <FileSearch size={14} />
                              View Report
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}

export function HistoryView({ history, loading, onOpenReport }) {
  const [outcomeFilter, setOutcomeFilter] = useState("ALL");

  const filtered =
    outcomeFilter === "ALL"
      ? history
      : history.filter((item) => item.outcome === outcomeFilter);

  return (
    <section className="fade-in-up">
      <div className="glass-panel section-panel">
        <div className="list-heading">
          <div className="card-head-with-icon">
            <Icon3D name="history" size={32} />
            <div>
              <h2>Validation History</h2>
            </div>
          </div>

          <div className="table-controls">
            <label className="range-select-wrap">
              <Filter size={14} />
              <select
                value={outcomeFilter}
                onChange={(e) => setOutcomeFilter(e.target.value)}
                aria-label="Filter history by outcome"
              >
                <option value="ALL">All Outcomes ({history.length})</option>
                <option value="CLEAR">CLEAR</option>
                <option value="POTENTIALLY SUSPICIOUS">POTENTIALLY SUSPICIOUS</option>
                <option value="NEEDS REVIEW">NEEDS REVIEW</option>
              </select>
            </label>
          </div>
        </div>

        {loading ? (
          <div className="empty-card">Loading validation history…</div>
        ) : filtered.length === 0 ? (
          <div className="empty-card">No validation records found.</div>
        ) : (
          <div className="table-wrap">
            <table className="tx-table">
              <thead>
                <tr>
                  <th>Transaction ID</th>
                  <th>Amount</th>
                  <th>Payment Mode</th>
                  <th>Validation Date</th>
                  <th>Final Outcome</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((item) => (
                  <tr key={item.id || item.report_id}>
                    <td>
                      <strong className="mono">{item.transaction_code}</strong>
                      <small>{item.sender_name}</small>
                    </td>
                    <td className="amount">{formatINR(item.amount)}</td>
                    <td>
                      <span className="mode-pill">
                        <PaymentModeIcon3D mode={item.payment_mode} size={18} />
                        {item.payment_mode}
                      </span>
                    </td>
                    <td>{formatDateTime(item.validated_at)}</td>
                    <td>
                      <span className={`outcome-pill ${outcomeClass(item.outcome)}`}>{item.outcome}</span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="secondary-btn"
                        onClick={() => onOpenReport(item.report_id)}
                      >
                        <FileSearch size={14} />
                        View Report
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}

export function ReportsView({ summary, loading, onOpenReport }) {
  const outcomes = summary?.outcomes || { CLEAR: 0, "POTENTIALLY SUSPICIOUS": 0, "NEEDS REVIEW": 0 };
  const byMode = summary?.by_payment_mode || [];
  const recent = summary?.recent_reports || [];

  return (
    <section className="fade-in-up">
      <div className="glass-panel section-panel">
        <div className="list-heading">
          <div className="card-head-with-icon">
            <Icon3D name="reports" size={32} />
            <div>
              <h2>Validation Reports</h2>
            </div>
          </div>
          <span className="pill pill-neutral">{summary?.total_validations || 0} reports</span>
        </div>

        {loading ? (
          <div className="empty-card">Loading validation reports…</div>
        ) : (
          <>
            <div className="summary-kpi-grid">
              <div className="summary-kpi-card">
                <Icon3D name="reports" size={28} />
                <div>
                  <span>Total Validations</span>
                  <strong>{summary?.total_validations || 0}</strong>
                </div>
              </div>
              <div className="summary-kpi-card kpi-clear">
                <Icon3D name="verification" size={28} />
                <div>
                  <span>Clear</span>
                  <strong>{outcomes.CLEAR || 0}</strong>
                </div>
              </div>
              <div className="summary-kpi-card kpi-suspicious">
                <Icon3D name="fraud" size={28} />
                <div>
                  <span>Potentially Suspicious</span>
                  <strong>{outcomes["POTENTIALLY SUSPICIOUS"] || 0}</strong>
                </div>
              </div>
              <div className="summary-kpi-card kpi-review">
                <Icon3D name="compliance" size={28} />
                <div>
                  <span>Needs Review</span>
                  <strong>{outcomes["NEEDS REVIEW"] || 0}</strong>
                </div>
              </div>
            </div>

            <div className="reports-subblock">
              <h3>Breakdown by Payment Mode</h3>
              {byMode.length === 0 ? (
                <div className="empty-card">No completed validations yet.</div>
              ) : (
                <div className="table-wrap">
                  <table className="tx-table">
                    <thead>
                      <tr>
                        <th>Payment Mode</th>
                        <th>Completed Validations</th>
                        <th>Clear</th>
                        <th>Needs Review</th>
                        <th>Potentially Suspicious</th>
                        <th>Combined Volume</th>
                      </tr>
                    </thead>
                    <tbody>
                      {byMode.map((row) => (
                        <tr key={row.payment_mode}>
                          <td>
                            <span className="mode-pill">
                              <PaymentModeIcon3D mode={row.payment_mode} size={18} />
                              {row.payment_mode}
                            </span>
                          </td>
                          <td className="amount">{row.total}</td>
                          <td>{row.clear}</td>
                          <td>{row.needs_review}</td>
                          <td>{row.potentially_suspicious}</td>
                          <td className="amount">{formatINR(row.total_amount)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {recent.length > 0 && (
              <div className="reports-subblock">
                <h3>Recent Reports</h3>
                <div className="table-wrap">
                  <table className="tx-table">
                    <thead>
                      <tr>
                        <th>Transaction ID</th>
                        <th>Sender</th>
                        <th>Amount</th>
                        <th>Payment Mode</th>
                        <th>Final Outcome</th>
                        <th>Validated At</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recent.map((item) => (
                        <tr key={item.id || item.report_id}>
                          <td className="mono">
                            <strong>{item.transaction_code}</strong>
                          </td>
                          <td>{item.sender_name}</td>
                          <td className="amount">{formatINR(item.amount)}</td>
                          <td>
                            <span className="mode-pill">{item.payment_mode}</span>
                          </td>
                          <td>
                            <span className={`outcome-pill ${outcomeClass(item.outcome)}`}>{item.outcome}</span>
                          </td>
                          <td>{formatDateTime(item.validated_at)}</td>
                          <td>
                            <button
                              type="button"
                              className="secondary-btn"
                              onClick={() => onOpenReport(item.report_id)}
                            >
                              <FileSearch size={14} />
                              View Report
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}

export function SettingsView({ session, profile, rulesData, loadingRules, onProfileUpdated }) {
  const [fullName, setFullName] = useState(profile?.full_name || "");
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileMsg, setProfileMsg] = useState("");
  const [profileErr, setProfileErr] = useState("");

  async function handleSaveName(e) {
    e.preventDefault();
    const cleaned = fullName.trim();
    if (cleaned.length < 2) {
      setProfileErr("Full name must be at least 2 characters.");
      return;
    }
    setSavingProfile(true);
    setProfileErr("");
    setProfileMsg("");
    const { error } = await supabase.auth.updateUser({
      data: { full_name: cleaned },
    });
    if (error) {
      setProfileErr(error.message);
    } else {
      setProfileMsg("Profile updated.");
      if (onProfileUpdated) onProfileUpdated(cleaned);
    }
    setSavingProfile(false);
  }

  const rules = rulesData?.rules || [];
  const versions = rulesData?.versions || [];

  return (
    <section className="fade-in-up settings-stack">
      <div className="glass-panel section-panel">
        <div className="list-heading">
          <div className="card-head-with-icon">
            <Icon3D name="profile" size={32} />
            <div>
              <h2>User Profile</h2>
            </div>
          </div>
          <span className="pill pill-neutral">{profile?.role_name || "operator"}</span>
        </div>

        <div className="report-grid">
          <div className="info-card">
            <h3>Account Details</h3>
            <dl className="detail-list">
              <div>
                <dt>Bank</dt>
                <dd>NATIONAL INDIAN BANK</dd>
              </div>
              <div>
                <dt>Full Name</dt>
                <dd>{profile?.full_name || session.user.email}</dd>
              </div>
              <div>
                <dt>Email Address</dt>
                <dd>{session.user.email}</dd>
              </div>
              <div>
                <dt>Department</dt>
                <dd>{profile?.department || "Banking Operations"}</dd>
              </div>
              <div>
                <dt>Role</dt>
                <dd className="capitalize">{profile?.role_name || "operator"}</dd>
              </div>
            </dl>
          </div>

          <form className="info-card profile-form" onSubmit={handleSaveName}>
            <h3>Update Display Name</h3>
            <label>
              Full Name
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Enter full name"
                required
              />
            </label>
            {profileMsg && (
              <p className="success-inline">
                <CheckCircle2 size={14} /> {profileMsg}
              </p>
            )}
            {profileErr && <p className="error">{profileErr}</p>}
            <button type="submit" className="primary" disabled={savingProfile}>
              {savingProfile ? "Saving…" : "Save Profile"}
            </button>
          </form>
        </div>
      </div>

      <div className="glass-panel section-panel">
        <div className="list-heading">
          <div className="card-head-with-icon">
            <Icon3D name="compliance" size={32} />
            <div>
              <h2>Banking Rules & Versions</h2>
            </div>
          </div>
          <span className="pill pill-neutral">
            {rulesData?.source === "supabase" ? "Supabase DB" : "Baseline Rules"}
          </span>
        </div>

        {loadingRules ? (
          <div className="empty-card">Loading banking rules…</div>
        ) : (
          <>
            {versions.length > 0 && (
              <div className="versions-row">
                {versions.map((v) => (
                  <div key={v.version_code} className="version-badge-card">
                    <strong>Version {v.version_code}</strong>
                    <span>{v.title}</span>
                    <small>Effective {v.effective_from}</small>
                  </div>
                ))}
              </div>
            )}

            <div className="table-wrap">
              <table className="tx-table">
                <thead>
                  <tr>
                    <th>Rule Code</th>
                    <th>Scope</th>
                    <th>Payment Mode / Rail</th>
                    <th>Min / Max Cap</th>
                    <th>Daily Cap</th>
                    <th>Source & Effective Date</th>
                  </tr>
                </thead>
                <tbody>
                  {rules.map((r) => (
                    <tr key={r.rule_code}>
                      <td className="mono">
                        <strong>{r.rule_code}</strong>
                        {r.bank_code && <small>Bank: {r.bank_code}</small>}
                      </td>
                      <td>
                        <span className={`mode-pill ${r.rule_scope === "rbi_npci" ? "" : "scope-bank"}`}>
                          {r.rule_scope === "rbi_npci" ? "RBI / NPCI" : "Bank-Specific"}
                        </span>
                      </td>
                      <td>
                        <strong>{r.payment_mode}</strong>
                        <small>Rail: {r.underlying_rail}</small>
                      </td>
                      <td>
                        {r.min_amount ? formatINR(r.min_amount) : "—"} /{" "}
                        {r.max_amount ? formatINR(r.max_amount) : "No universal cap"}
                        {r.eligible_merchant_max_amount && (
                          <small>Eligible P2M: {formatINR(r.eligible_merchant_max_amount)}</small>
                        )}
                      </td>
                      <td>{r.daily_limit ? formatINR(r.daily_limit) : "Unconfigured"}</td>
                      <td>
                        <strong>{r.rule_source}</strong>
                        <small>Effective {r.effective_date}</small>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </section>
  );
}
