import { AlertTriangle, ArrowLeft, CheckCircle2, ShieldAlert } from "lucide-react";
import { Icon3D, PaymentModeIcon3D } from "./Icons3D";

export function formatINR(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "Not specified";
  }
  return `₹${Number(value).toLocaleString("en-IN")}`;
}

export function formatDateTime(iso) {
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

export function outcomeClass(outcome) {
  if (outcome === "CLEAR") return "status-clear";
  if (outcome === "POTENTIALLY SUSPICIOUS") return "status-suspicious";
  return "status-review";
}

function engineLabel(engine) {
  if (engine === "gemini") return "Gemini AI";
  if (engine === "deterministic_fallback") return "Deterministic Rules";
  if (engine === "mixed") return "Gemini + Rules";
  return engine;
}

const AGENT_ICON_MAP = {
  transaction_analysis: "analysis",
  fraud_detection: "fraud",
  banking_rules: "compliance",
  independent_verification: "verification",
};

export function ValidationReportView({ report, backLabel, onBack }) {
  if (!report) return null;

  const tx = report.transaction || {};
  const limit = report.payment_limit || {};
  const outcome = report.outcome || "NEEDS REVIEW";
  const statusCss = outcomeClass(outcome);

  return (
    <section className="report-screen fade-in-up">
      <div className="report-topbar-actions">
        <button className="back-link" type="button" onClick={onBack}>
          <ArrowLeft size={16} />
          {backLabel}
        </button>
        <span className="demo-tag">Fictional Demonstration Report</span>
      </div>

      <div className="glass-panel report-header-card">
        <div className="report-header">
          <div className="report-title-group">
            <Icon3D name="reports" size={40} />
            <div>
              <p className="eyebrow">NATIONAL INDIAN BANK · CONSOLIDATED VALIDATION REPORT</p>
              <h1>{tx.transaction_code || tx.id}</h1>
              <p className="muted">
                Validated {formatDateTime(report.validated_at)} · Rule version {report.rule_version} ·{" "}
                Engine: {engineLabel(report.engine_mode)}
              </p>
            </div>
          </div>
          <span className={`outcome-badge ${statusCss}`}>{outcome}</span>
        </div>

        <div className={`outcome-banner ${statusCss}`}>
          <div className="outcome-banner-icon">
            {outcome === "CLEAR" ? (
              <CheckCircle2 size={24} />
            ) : outcome === "POTENTIALLY SUSPICIOUS" ? (
              <ShieldAlert size={24} />
            ) : (
              <AlertTriangle size={24} />
            )}
          </div>
          <div>
            <span className="banner-kicker">FINAL VALIDATION OUTCOME</span>
            <h2>{report.title}</h2>
            <p>
              <strong>Recommended human-review action:</strong> {report.recommended_action}
            </p>
          </div>
        </div>
      </div>

      <div className="report-grid">
        <article className="glass-panel info-card">
          <div className="card-head-with-icon">
            <Icon3D name="transactions" size={28} />
            <h3>Transaction Details</h3>
          </div>
          <dl className="detail-list">
            <div>
              <dt>Transaction ID</dt>
              <dd className="mono">{tx.transaction_code || tx.id}</dd>
            </div>
            <div>
              <dt>Sender</dt>
              <dd>{tx.sender_name || tx.sender}</dd>
            </div>
            <div>
              <dt>Receiver</dt>
              <dd>{tx.receiver_name || tx.receiver}</dd>
            </div>
            <div>
              <dt>Transaction Amount</dt>
              <dd className="amount">{formatINR(tx.amount)}</dd>
            </div>
            <div>
              <dt>Payment Mode</dt>
              <dd className="inline-mode-val">
                <PaymentModeIcon3D mode={tx.payment_mode} size={20} />
                {tx.payment_mode}
              </dd>
            </div>
            <div>
              <dt>Underlying Payment Rail</dt>
              <dd>{limit.underlying_rail || tx.underlying_rail || "Not specified"}</dd>
            </div>
            <div>
              <dt>Remitter Bank</dt>
              <dd>{tx.bank_name || "Not specified (missing bank info)"}</dd>
            </div>
            <div>
              <dt>Record Scope</dt>
              <dd>{tx.is_demo === false ? "Production record" : "Fictional demonstration record"}</dd>
            </div>
          </dl>
        </article>

        <article className="glass-panel info-card">
          <div className="card-head-with-icon">
            <Icon3D name="compliance" size={28} />
            <h3>Payment-Limit Assessment</h3>
          </div>
          <dl className="detail-list">
            <div>
              <dt>Assessment Status</dt>
              <dd className="capitalize">{(limit.status || "cannot_verify").replaceAll("_", " ")}</dd>
            </div>
            <div>
              <dt>Minimum Requirement</dt>
              <dd>{limit.applicable_min ? formatINR(limit.applicable_min) : "None prescribed"}</dd>
            </div>
            <div>
              <dt>Single-Transaction Cap</dt>
              <dd>{limit.applicable_max ? formatINR(limit.applicable_max) : "Not established / unconfigured"}</dd>
            </div>
            <div>
              <dt>Daily Limit</dt>
              <dd>{limit.daily_limit ? formatINR(limit.daily_limit) : "Not configured"}</dd>
            </div>
            <div>
              <dt>Daily Cumulative Outflow</dt>
              <dd>{limit.daily_cumulative_amount ? formatINR(limit.daily_cumulative_amount) : "Unavailable"}</dd>
            </div>
            <div>
              <dt>Rule Source</dt>
              <dd>{limit.rule_source || "Not specified"}</dd>
            </div>
            <div>
              <dt>Effective Date</dt>
              <dd>{limit.effective_date || "Not applicable"}</dd>
            </div>
          </dl>
          <p className="card-note">{limit.basis}</p>
          <p className="card-note">{limit.note}</p>
        </article>
      </div>

      <div className="report-grid">
        <article className="glass-panel info-card">
          <div className="card-head-with-icon">
            <Icon3D name="analysis" size={28} />
            <h3>Supporting Evidence</h3>
          </div>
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

        <article className="glass-panel info-card">
          <div className="card-head-with-icon">
            <Icon3D name="verification" size={28} />
            <h3>Missing Information & Verification Notes</h3>
          </div>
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
              <h4>Independent Cross-Check Disagreements</h4>
              <ul className="bullet-list">
                {report.disagreements.map((d, idx) => (
                  <li key={idx}>{d}</li>
                ))}
              </ul>
            </div>
          )}
        </article>
      </div>

      <section className="glass-panel agents-section">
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
                <div className="agent-title-row">
                  <Icon3D name={AGENT_ICON_MAP[agent.agent_key] || "analysis"} size={30} />
                  <div>
                    <span className="agent-step">Agent {idx + 1}</span>
                    <h4>{agent.name}</h4>
                  </div>
                </div>
                <span className={`engine-pill ${agent.engine === "gemini" ? "engine-ai" : "engine-rules"}`}>
                  {engineLabel(agent.engine)}
                </span>
              </div>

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

      <p className="glass-panel disclaimer">{report.disclaimer}</p>
    </section>
  );
}
