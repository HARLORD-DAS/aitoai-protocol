import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Clock3,
  FileSearch,
  History,
  Info,
  Landmark,
  LogOut,
  ShieldAlert,
  ShieldCheck,
  WalletCards,
} from "lucide-react";
import { supabase, supabaseConfigured } from "./lib/supabase";
import { api, SessionExpiredError } from "./services/api";

function formatINR(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "Not specified";
  }
  return `₹${Number(value).toLocaleString("en-IN")}`;
}

function formatDateTime(iso) {
  if (!iso) return "Not specified";
  try {
    return new Date(iso).toLocaleString("en-IN", {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return iso;
  }
}

function outcomeClass(outcome) {
  if (outcome === "CLEAR") return "status-clear";
  if (outcome === "POTENTIALLY SUSPICIOUS") return "status-suspicious";
  return "status-review";
}

function engineLabel(engine) {
  if (engine === "gemini") return "Gemini AI";
  if (engine === "deterministic_fallback") return "Deterministic Fallback";
  if (engine === "mixed") return "Gemini + Fallback";
  return engine;
}

function LoginScreen({ sessionNotice }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSignIn(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const { error: authError } = await supabase.auth.signInWithPassword({
      email: email.trim(),
      password,
    });
    if (authError) {
      setError(authError.message);
    }
    setBusy(false);
  }

  return (
    <main className="login-wrap">
      <section className="login-card">
        <div className="brand-mark">
          <ShieldCheck size={24} />
        </div>
        <p className="eyebrow">AIPG · BANKING TRANSACTION INTELLIGENCE</p>
        <h1>Sign in to AIPG</h1>
        <p className="muted">
          Authorized access for four-agent banking transaction compliance and anomaly review.
        </p>

        {sessionNotice && (
          <div className="notice-banner" role="status">
            <Info size={16} />
            <span>{sessionNotice}</span>
          </div>
        )}

        <form onSubmit={handleSignIn} className="login-form">
          <label>
            Email address
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="analyst@bank-demo.in"
              required
              autoComplete="email"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              required
              autoComplete="current-password"
            />
          </label>
          {error && <p className="error" role="alert">{error}</p>}
          <button className="primary full" type="submit" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
            <ArrowRight size={16} />
          </button>
        </form>

        <p className="login-foot">
          Protected by Supabase Authentication. Demonstration prototype only — no live bank connections.
        </p>
      </section>
    </main>
  );
}

function ValidationReportScreen({ report, backLabel, onBack }) {
  if (!report) return null;

  const tx = report.transaction || {};
  const limit = report.payment_limit || {};
  const outcome = report.outcome || "NEEDS REVIEW";
  const statusCss = outcomeClass(outcome);

  return (
    <section className="report-screen">
      <button className="back-link" type="button" onClick={onBack}>
        <ArrowLeft size={16} />
        {backLabel}
      </button>

      <div className="report-header">
        <div>
          <p className="eyebrow">INDIVIDUAL TRANSACTION VALIDATION REPORT</p>
          <h1>{tx.transaction_code || tx.id}</h1>
          <p className="muted">
            Validated {formatDateTime(report.validated_at)} · Rule version {report.rule_version} ·{" "}
            Mode: {engineLabel(report.engine_mode)}
          </p>
        </div>
        <span className={`outcome-badge ${statusCss}`}>{outcome}</span>
      </div>

      <div className={`outcome-banner ${statusCss}`}>
        <div className="outcome-banner-icon">
          {outcome === "CLEAR" ? (
            <CheckCircle2 size={22} />
          ) : outcome === "POTENTIALLY SUSPICIOUS" ? (
            <ShieldAlert size={22} />
          ) : (
            <AlertTriangle size={22} />
          )}
        </div>
        <div>
          <span className="banner-kicker">FINAL VALIDATION STATUS</span>
          <h2>{report.title}</h2>
          <p>
            <strong>Recommended human-review action:</strong> {report.recommended_action}
          </p>
        </div>
      </div>

      <div className="report-grid">
        <article className="info-card">
          <h3>Transaction details</h3>
          <dl className="detail-list">
            <div>
              <dt>Transaction ID</dt>
              <dd>{tx.transaction_code || tx.id}</dd>
            </div>
            <div>
              <dt>Customer / Sender</dt>
              <dd>{tx.sender_name || tx.sender}</dd>
            </div>
            <div>
              <dt>Receiver</dt>
              <dd>{tx.receiver_name || tx.receiver}</dd>
            </div>
            <div>
              <dt>Transaction amount</dt>
              <dd className="amount">{formatINR(tx.amount)}</dd>
            </div>
            <div>
              <dt>Payment mode</dt>
              <dd>{tx.payment_mode}</dd>
            </div>
            <div>
              <dt>Underlying rail</dt>
              <dd>{limit.underlying_rail || tx.underlying_rail || "Not specified"}</dd>
            </div>
            <div>
              <dt>Remitter bank</dt>
              <dd>{tx.bank_name || "Not specified (missing bank info)"}</dd>
            </div>
            <div>
              <dt>Transaction timestamp</dt>
              <dd>{formatDateTime(tx.tx_timestamp)}</dd>
            </div>
            <div>
              <dt>Record classification</dt>
              <dd>{tx.is_demo === false ? "Production record" : "Fictional demonstration record"}</dd>
            </div>
          </dl>
        </article>

        <article className="info-card">
          <h3>Payment limit assessment</h3>
          <dl className="detail-list">
            <div>
              <dt>Assessment status</dt>
              <dd className="capitalize">{(limit.status || "cannot_verify").replaceAll("_", " ")}</dd>
            </div>
            <div>
              <dt>Minimum threshold</dt>
              <dd>{limit.applicable_min ? formatINR(limit.applicable_min) : "None prescribed"}</dd>
            </div>
            <div>
              <dt>Single-transaction cap</dt>
              <dd>{limit.applicable_max ? formatINR(limit.applicable_max) : "Not established / unconfigured"}</dd>
            </div>
            <div>
              <dt>Daily limit</dt>
              <dd>{limit.daily_limit ? formatINR(limit.daily_limit) : "Not configured"}</dd>
            </div>
            <div>
              <dt>Daily cumulative outflow</dt>
              <dd>{limit.daily_cumulative_amount ? formatINR(limit.daily_cumulative_amount) : "Unavailable"}</dd>
            </div>
            <div>
              <dt>Rule source</dt>
              <dd>{limit.rule_source || "Not specified"}</dd>
            </div>
            <div>
              <dt>Effective date</dt>
              <dd>{limit.effective_date || "Not applicable"}</dd>
            </div>
          </dl>
          <p className="card-note">{limit.basis}</p>
          <p className="card-note">{limit.note}</p>
        </article>
      </div>

      <div className="report-grid">
        <article className="info-card">
          <h3>Supporting evidence</h3>
          {report.supporting_evidence?.length ? (
            <ul className="bullet-list">
              {report.supporting_evidence.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">No additional supporting evidence items recorded.</p>
          )}
        </article>

        <article className="info-card">
          <h3>Missing information</h3>
          {report.missing_information?.length ? (
            <ul className="bullet-list warning-bullets">
              {report.missing_information.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">No missing information detected for this demonstration record.</p>
          )}

          {report.disagreements?.length > 0 && (
            <div className="disagreements-box">
              <h4>Verification cross-check notes</h4>
              <ul className="bullet-list">
                {report.disagreements.map((d, idx) => (
                  <li key={idx}>{d}</li>
                ))}
              </ul>
            </div>
          )}
        </article>
      </div>

      <section className="agents-section">
        <div className="agents-section-head">
          <div>
            <p className="eyebrow">FOUR-AGENT SPECIALIST REVIEW</p>
            <h3>Specialist Agent Findings</h3>
          </div>
        </div>

        <div className="agents-grid">
          {(report.agents || []).map((agent, idx) => (
            <article className="agent-card" key={agent.agent_key || agent.name}>
              <div className="agent-card-top">
                <span className="agent-step">Agent {idx + 1}</span>
                <span className={`engine-pill ${agent.engine === "gemini" ? "engine-ai" : "engine-rules"}`}>
                  {engineLabel(agent.engine)}
                </span>
              </div>
              <h4>{agent.name}</h4>
              <p className="agent-assessment">{agent.assessment}</p>
              <p className="agent-summary">{agent.summary}</p>

              {agent.findings?.length > 0 && (
                <div className="agent-subblock">
                  <strong>Findings</strong>
                  <ul>
                    {agent.findings.map((f, fIdx) => (
                      <li key={fIdx}>
                        <span className={`sev sev-${f.severity || "medium"}`}>
                          {(f.severity || "medium").toUpperCase()}
                        </span>
                        <div>
                          <b>{f.title}</b>
                          <p>{f.explanation}</p>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {agent.challenged_claims?.length > 0 && (
                <div className="agent-subblock">
                  <strong>Challenged Claims</strong>
                  <ul className="simple-sublist">
                    {agent.challenged_claims.map((c, cIdx) => (
                      <li key={cIdx}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}
            </article>
          ))}
        </div>
      </section>

      <p className="disclaimer">{report.disclaimer}</p>
    </section>
  );
}

function HistoryScreen({ history, loading, onOpenReport }) {
  return (
    <section>
      <div className="list-heading">
        <div>
          <p className="eyebrow">PERSISTED AUDIT TRAIL</p>
          <h2>Validation History</h2>
          <p className="muted">
            Previous four-agent transaction validation reports associated with your authenticated account.
          </p>
        </div>
        <span className="pill pill-neutral">{history.length} saved reports</span>
      </div>

      {loading ? (
        <div className="empty-card">Loading validation history…</div>
      ) : history.length === 0 ? (
        <div className="empty-card">
          No validations recorded yet. Select an amount range from the dashboard and validate a transaction.
        </div>
      ) : (
        <div className="table-wrap">
          <table className="tx-table">
            <thead>
              <tr>
                <th>Validated At</th>
                <th>Transaction ID</th>
                <th>Customer / Sender</th>
                <th>Amount</th>
                <th>Payment Mode</th>
                <th>Outcome</th>
                <th>Rule Ver.</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {history.map((item) => (
                <tr key={item.id || item.report_id}>
                  <td>{formatDateTime(item.validated_at)}</td>
                  <td>
                    <strong className="mono">{item.transaction_code}</strong>
                  </td>
                  <td>{item.sender_name}</td>
                  <td className="amount">{formatINR(item.amount)}</td>
                  <td>
                    <span className="mode-pill">{item.payment_mode}</span>
                  </td>
                  <td>
                    <span className={`outcome-pill ${outcomeClass(item.outcome)}`}>{item.outcome}</span>
                  </td>
                  <td>{item.rule_version}</td>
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
    </section>
  );
}

function Workspace({ session, onSessionExpired }) {
  const [view, setView] = useState("ranges"); // "ranges" | "transactions" | "report" | "history"
  const [ranges, setRanges] = useState([]);
  const [selectedRange, setSelectedRange] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [sessionReports, setSessionReports] = useState({});
  const [activeReport, setActiveReport] = useState(null);
  const [reportReturnView, setReportReturnView] = useState("transactions");
  const [history, setHistory] = useState([]);
  const [loadingRanges, setLoadingRanges] = useState(true);
  const [loadingTx, setLoadingTx] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [validatingId, setValidatingId] = useState("");
  const [error, setError] = useState("");

  const handleApiError = useCallback(
    (err, fallbackMsg) => {
      if (err instanceof SessionExpiredError) {
        onSessionExpired(err.message);
        return;
      }
      setError(err?.message || fallbackMsg);
    },
    [onSessionExpired]
  );

  useEffect(() => {
    let active = true;
    setLoadingRanges(true);
    api
      .getRanges(session.access_token)
      .then((data) => {
        if (active) setRanges(data);
      })
      .catch((err) => {
        if (active) handleApiError(err, "Unable to load amount ranges.");
      })
      .finally(() => {
        if (active) setLoadingRanges(false);
      });
    return () => {
      active = false;
    };
  }, [session.access_token, handleApiError]);

  async function openRange(range) {
    setError("");
    setSelectedRange(range);
    setView("transactions");
    setLoadingTx(true);
    try {
      const list = await api.getTransactions(range.id, session.access_token);
      setTransactions(list);
    } catch (err) {
      handleApiError(err, "Unable to load transactions for this range.");
    } finally {
      setLoadingTx(false);
    }
  }

  async function validateOne(txId) {
    if (validatingId) return;
    setError("");
    setValidatingId(txId);
    try {
      const report = await api.validateTransaction(txId, session.access_token);
      setSessionReports((prev) => ({ ...prev, [txId]: report }));
      setActiveReport(report);
      setReportReturnView("transactions");
      setView("report");
    } catch (err) {
      handleApiError(err, "Transaction validation failed.");
    } finally {
      setValidatingId("");
    }
  }

  async function openHistoryTab() {
    setError("");
    setView("history");
    setLoadingHistory(true);
    try {
      const rows = await api.getHistory(session.access_token);
      setHistory(rows);
    } catch (err) {
      handleApiError(err, "Unable to load validation history.");
    } finally {
      setLoadingHistory(false);
    }
  }

  async function openSavedReport(reportId) {
    setError("");
    try {
      const report = await api.getReport(reportId, session.access_token);
      setActiveReport(report);
      setReportReturnView("history");
      setView("report");
    } catch (err) {
      handleApiError(err, "Unable to load saved validation report.");
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark small-mark">
            <Landmark size={19} />
          </div>
          <div>
            <strong>AIPG</strong>
            <span>Banking Transaction Intelligence</span>
          </div>
        </div>

        <nav className="topnav" aria-label="Primary">
          <button
            type="button"
            className={`nav-tab ${view === "ranges" || view === "transactions" ? "active" : ""}`}
            onClick={() => {
              setError("");
              setView(selectedRange && view === "report" && reportReturnView === "transactions" ? "transactions" : "ranges");
            }}
          >
            <WalletCards size={15} />
            Amount Ranges
          </button>
          <button
            type="button"
            className={`nav-tab ${view === "history" ? "active" : ""}`}
            onClick={openHistoryTab}
          >
            <History size={15} />
            Validation History
          </button>
        </nav>

        <div className="account">
          <span className="user-email">{session.user.email}</span>
          <button className="logout" type="button" onClick={() => supabase.auth.signOut()}>
            <LogOut size={15} />
            Sign out
          </button>
        </div>
      </header>

      <main className="workspace">
        {view !== "report" && (
          <div className="welcome">
            <div>
              <p className="eyebrow">SECURE DECISION-SUPPORT WORKSPACE</p>
              <h1>Transaction Intelligence & Compliance Review</h1>
              <p className="muted">
                Select an amount range (₹1–2 lakh through ₹19–20 lakh), review all payment modes in one
                unified list, and validate individual transactions through four specialist agents.
              </p>
            </div>
            <div className="secure-note">
              <ShieldCheck size={17} />
              Authenticated Session
            </div>
          </div>
        )}

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        {view === "ranges" && (
          <section>
            <div className="list-heading">
              <div>
                <h2 className="section-title">19 Transaction Amount Ranges</h2>
                <p className="muted">Click any range to inspect its combined transaction table.</p>
              </div>
              <span className="pill pill-neutral">19 sequential bands</span>
            </div>

            {loadingRanges ? (
              <div className="empty-card">Loading transaction ranges…</div>
            ) : (
              <div className="range-grid">
                {ranges.map((r) => (
                  <button
                    type="button"
                    className="range-card"
                    key={r.id}
                    onClick={() => openRange(r)}
                  >
                    <span>
                      <WalletCards size={18} />
                    </span>
                    <strong>{r.label}</strong>
                    <small>
                      {r.transaction_count}{" "}
                      {r.transaction_count === 1 ? "demo transaction" : "demo transactions"}
                    </small>
                    <ArrowRight size={17} />
                  </button>
                ))}
              </div>
            )}
          </section>
        )}

        {view === "transactions" && selectedRange && (
          <section>
            <button
              type="button"
              className="back-link"
              onClick={() => {
                setView("ranges");
                setSelectedRange(null);
                setTransactions([]);
              }}
            >
              <ArrowLeft size={16} />
              All 19 amount ranges
            </button>

            <div className="list-heading">
              <div>
                <p className="eyebrow">COMBINED TRANSACTION LIST</p>
                <h2>{selectedRange.label}</h2>
                <p className="muted">
                  All payment modes appear together in one table. Validate only the transaction you select.
                </p>
              </div>
              <span className="pill pill-neutral">{transactions.length} transactions</span>
            </div>

            {loadingTx ? (
              <div className="empty-card">Loading transactions…</div>
            ) : (
              <div className="table-wrap">
                <table className="tx-table">
                  <thead>
                    <tr>
                      <th>Transaction ID</th>
                      <th>Customer / Sender</th>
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
                        <tr key={txId}>
                          <td>
                            <strong className="mono">{txId}</strong>
                          </td>
                          <td>
                            <strong>{t.sender_name || t.sender}</strong>
                            <small>{t.bank_name || "Bank info missing"}</small>
                          </td>
                          <td className="amount">{formatINR(t.amount)}</td>
                          <td>
                            <span className="mode-pill">{t.payment_mode}</span>
                          </td>
                          <td>{t.receiver_name || t.receiver}</td>
                          <td>
                            <div className="action-cell">
                              <button
                                type="button"
                                className="validate-btn"
                                disabled={Boolean(validatingId)}
                                onClick={() => validateOne(txId)}
                              >
                                {isBusy ? "Validating…" : "Validate"}
                              </button>
                              {existingReport && (
                                <button
                                  type="button"
                                  className="secondary-btn"
                                  onClick={() => {
                                    setActiveReport(existingReport);
                                    setReportReturnView("transactions");
                                    setView("report");
                                  }}
                                >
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
          </section>
        )}

        {view === "report" && (
          <ValidationReportScreen
            report={activeReport}
            backLabel={
              reportReturnView === "history"
                ? "Back to validation history"
                : `Back to ${selectedRange?.label || "transaction list"}`
            }
            onBack={() =>
              setView(
                reportReturnView === "history"
                  ? "history"
                  : selectedRange
                    ? "transactions"
                    : "ranges"
              )
            }
          />
        )}

        {view === "history" && (
          <HistoryScreen
            history={history}
            loading={loadingHistory}
            onOpenReport={openSavedReport}
          />
        )}

        <footer className="page-foot">
          <Clock3 size={14} />
          <span>
            Fictional demonstration transactions only. AIPG never approves, rejects, blocks, or executes real banking payments.
          </span>
        </footer>
      </main>
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState("");

  useEffect(() => {
    if (!supabaseConfigured || !supabase) {
      setLoading(false);
      return;
    }

    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setLoading(false);
    });

    const { data: listener } = supabase.auth.onAuthStateChange((event, nextSession) => {
      setSession(nextSession);
      if (event === "SIGNED_IN") {
        setSessionNotice("");
      }
      if (event === "SIGNED_OUT") {
        // Preserve session expiration notice if set; otherwise clean sign-out
      }
    });

    return () => listener.subscription.unsubscribe();
  }, []);

  const handleSessionExpired = useCallback(async (message) => {
    setSessionNotice(message || "Your session has expired. Please sign in again.");
    if (supabase) {
      await supabase.auth.signOut();
    }
    setSession(null);
  }, []);

  if (!supabaseConfigured) {
    return (
      <main className="login-wrap">
        <section className="login-card">
          <h1>Supabase setup required</h1>
          <p className="muted">
            Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to frontend/.env to enable authentication.
          </p>
        </section>
      </main>
    );
  }

  if (loading) {
    return <main className="login-wrap">Loading secure session…</main>;
  }

  return session ? (
    <Workspace session={session} onSessionExpired={handleSessionExpired} />
  ) : (
    <LoginScreen sessionNotice={sessionNotice} />
  );
}
