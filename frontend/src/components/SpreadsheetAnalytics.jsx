import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FileText,
  History,
  Loader2,
  Play,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { api } from "../services/api";
import { Icon3D } from "./Icons3D";
import { formatDateTime } from "./ValidationReportView";

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function engineLabel(engine) {
  if (engine === "gemini") return "Gemini AI";
  if (engine === "deterministic_fallback") return "Deterministic Rules";
  if (engine === "mixed") return "Gemini + Rules";
  return engine;
}

const SPREADSHEET_AGENTS = [
  { key: "data_structure", icon: "dashboard", label: "Data Structure Analysis Agent" },
  { key: "data_quality", icon: "compliance", label: "Data Quality & Validation Agent" },
  { key: "statistical_anomaly", icon: "analysis", label: "Statistical Analysis & Anomaly Detection Agent" },
  { key: "independent_verification", icon: "verification", label: "Independent Verification & Reporting Agent" },
];

export function SpreadsheetAnalytics({ token, onApiError }) {
  const [subTab, setSubTab] = useState("workspace"); // "workspace" | "history"
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [savingCorrections, setSavingCorrections] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [downloading, setDownloading] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [dataset, setDataset] = useState(null);
  const [activeSheetIdx, setActiveSheetIdx] = useState(0);
  const [report, setReport] = useState(null);
  const [draftDecisions, setDraftDecisions] = useState({});
  const [manualInputs, setManualInputs] = useState({});
  const [historyList, setHistoryList] = useState([]);

  const fileInputRef = useRef(null);

  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    try {
      const rows = await api.listSpreadsheets(token);
      setHistoryList(rows);
    } catch (err) {
      onApiError(err, "Unable to load spreadsheet history.");
    } finally {
      setLoadingHistory(false);
    }
  }, [token, onApiError]);

  useEffect(() => {
    if (subTab === "history") {
      loadHistory();
    }
  }, [subTab, loadHistory]);

  function hydrateReportDecisions(rep) {
    const nextDraft = {};
    const nextManual = {};
    for (const issue of rep?.issues || []) {
      nextDraft[issue.id] = {
        status: issue.status || "pending",
        corrected_value: issue.corrected_value ?? null,
      };
      if (issue.manual_verification_required) {
        nextManual[issue.id] =
          issue.status === "manual_resolved" && issue.corrected_value !== null && issue.corrected_value !== undefined
            ? String(issue.corrected_value)
            : "";
      }
    }
    setDraftDecisions(nextDraft);
    setManualInputs(nextManual);
  }

  async function handleFileSelected(file) {
    if (!file) return;
    setError("");
    setNotice("");
    setUploading(true);
    try {
      const uploaded = await api.uploadSpreadsheet(file, token);
      setDataset(uploaded);
      setActiveSheetIdx(0);
      setReport(null);
      setDraftDecisions({});
      setManualInputs({});
      setSubTab("workspace");
    } catch (err) {
      onApiError(err, err?.message || "Failed to upload spreadsheet.");
      setError(err?.message || "Failed to upload spreadsheet.");
    } finally {
      setUploading(false);
    }
  }

  function handleDrop(e) {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFileSelected(file);
  }

  async function handleStartAnalysis() {
    if (!dataset || analyzing) return;
    setError("");
    setNotice("");
    setAnalyzing(true);
    try {
      const rep = await api.analyzeSpreadsheet(dataset.id, token);
      setReport(rep);
      setDataset((prev) => (prev ? { ...prev, analysis_status: "completed" } : prev));
      hydrateReportDecisions(rep);
    } catch (err) {
      onApiError(err, "Spreadsheet analysis failed.");
      setError(err?.message || "Spreadsheet analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  }

  function setIssueDecision(issueId, status, correctedValue = undefined) {
    setDraftDecisions((prev) => ({
      ...prev,
      [issueId]: {
        status,
        corrected_value:
          correctedValue !== undefined ? correctedValue : prev[issueId]?.corrected_value ?? null,
      },
    }));
  }

  function approveAllUnambiguous() {
    if (!report) return;
    setDraftDecisions((prev) => {
      const next = { ...prev };
      for (const issue of report.issues || []) {
        if (issue.auto_fixable && !issue.manual_verification_required && issue.corrected_value !== null) {
          next[issue.id] = { status: "approved", corrected_value: issue.corrected_value };
        }
      }
      return next;
    });
  }

  async function handleSaveCorrections() {
    if (!report || savingCorrections) return;
    setError("");
    setNotice("");
    setSavingCorrections(true);
    try {
      const decisions = (report.issues || []).map((issue) => {
        const d = draftDecisions[issue.id] || {
          status: issue.status || "pending",
          corrected_value: issue.corrected_value ?? null,
        };
        return {
          issue_id: issue.id,
          status: d.status,
          corrected_value: d.corrected_value,
        };
      });
      const updated = await api.saveSpreadsheetCorrections(report.id, decisions, token);
      setReport(updated);
      hydrateReportDecisions(updated);
      setNotice("Approved corrections saved.");
    } catch (err) {
      onApiError(err, "Failed to save corrections.");
      setError(err?.message || "Failed to save corrections.");
    } finally {
      setSavingCorrections(false);
    }
  }

  async function handleDownload(type) {
    if (!dataset && !report) return;
    setError("");
    setDownloading(type);
    try {
      if (type === "original" && dataset) {
        await api.downloadOriginalSpreadsheet(dataset.id, dataset.file_name, token);
      } else if (type === "corrected" && report) {
        await api.downloadCorrectedSpreadsheet(report.id, `corrected_${report.file_name}`, token);
      } else if (type === "report" && report) {
        await api.downloadSpreadsheetReport(report.id, `report_${report.file_name}.html`, token);
      }
    } catch (err) {
      onApiError(err, "Download failed.");
      setError(err?.message || "Download failed.");
    } finally {
      setDownloading("");
    }
  }

  async function handleOpenHistoryDataset(item) {
    setError("");
    setNotice("");
    try {
      const full = await api.getSpreadsheetDataset(item.id, token);
      setDataset(full);
      setActiveSheetIdx(0);
      if (full.latest_report) {
        const rep = await api.getSpreadsheetReport(full.latest_report.id, token);
        setReport(rep);
        hydrateReportDecisions(rep);
      } else {
        setReport(null);
      }
      setSubTab("workspace");
    } catch (err) {
      onApiError(err, "Unable to open dataset.");
      setError(err?.message || "Unable to open dataset.");
    }
  }

  async function handleDeleteDataset(datasetId) {
    setError("");
    try {
      await api.deleteSpreadsheetDataset(datasetId, token);
      setHistoryList((prev) => prev.filter((x) => x.id !== datasetId));
      if (dataset?.id === datasetId) {
        setDataset(null);
        setReport(null);
      }
    } catch (err) {
      onApiError(err, "Unable to delete dataset.");
      setError(err?.message || "Unable to delete dataset.");
    }
  }

  const previewSheets = dataset?.preview_data?.sheets || [];
  const activeSheet = previewSheets[activeSheetIdx] || previewSheets[0] || null;
  const counts = report?.summary_counts || {};
  const overview = report?.dataset_overview || {};
  const issues = report?.issues || [];

  return (
    <section className="fade-in-up spreadsheet-stack">
      <div className="glass-panel subtab-bar">
        <div className="card-head-with-icon">
          <Icon3D name="spreadsheet" size={32} />
          <h2>SPREADSHEET ANALYTICS</h2>
        </div>

        <div className="subtab-actions">
          <button
            type="button"
            className={`nav-tab-btn ${subTab === "workspace" ? "active" : ""}`}
            onClick={() => setSubTab("workspace")}
          >
            <Upload size={15} />
            Upload & Analyze
          </button>
          <button
            type="button"
            className={`nav-tab-btn ${subTab === "history" ? "active" : ""}`}
            onClick={() => setSubTab("history")}
          >
            <History size={15} />
            Analysis History
          </button>
        </div>
      </div>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <div className="success-banner" role="status">
          <CheckCircle2 size={16} />
          <span>{notice}</span>
        </div>
      )}

      {subTab === "workspace" && (
        <>
          {/* Upload Zone */}
          <div className="glass-panel section-panel">
            <div
              className={`upload-dropzone ${dragActive ? "dropzone-active" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
            >
              <Icon3D name="spreadsheet" size={44} />
              <div>
                <strong>Drop .xlsx, .xls, or .csv file here</strong>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept=".xlsx,.xls,.csv"
                hidden
                onChange={(e) => handleFileSelected(e.target.files?.[0])}
              />
              <button
                type="button"
                className="primary"
                disabled={uploading}
                onClick={() => fileInputRef.current?.click()}
              >
                {uploading ? (
                  <>
                    <Loader2 size={16} className="spin" />
                    Uploading…
                  </>
                ) : (
                  <>
                    <Upload size={16} />
                    Browse Files
                  </>
                )}
              </button>
            </div>

            {dataset && (
              <div className="dataset-meta-bar">
                <div className="meta-chip">
                  <span>File Name</span>
                  <strong>{dataset.file_name}</strong>
                </div>
                <div className="meta-chip">
                  <span>File Size</span>
                  <strong>{formatBytes(dataset.file_size_bytes)}</strong>
                </div>
                <div className="meta-chip">
                  <span>Format</span>
                  <strong className="uppercase">{dataset.file_format}</strong>
                </div>
                <div className="meta-chip">
                  <span>Upload Date</span>
                  <strong>{formatDateTime(dataset.uploaded_at)}</strong>
                </div>
                <div className="meta-chip">
                  <span>Total Rows</span>
                  <strong>{dataset.total_rows}</strong>
                </div>
                <div className="meta-chip">
                  <span>Total Columns</span>
                  <strong>{dataset.total_columns}</strong>
                </div>
              </div>
            )}
          </div>

          {/* Spreadsheet Preview + Manual Start Analysis */}
          {dataset && (
            <div className="glass-panel section-panel">
              <div className="list-heading">
                <div className="card-head-with-icon">
                  <Icon3D name="reports" size={28} />
                  <div>
                    <h3>Spreadsheet Preview</h3>
                  </div>
                </div>

                <div className="preview-actions">
                  {previewSheets.length > 1 && (
                    <div className="sheet-tabs">
                      {previewSheets.map((sh, idx) => (
                        <button
                          key={sh.sheet_name}
                          type="button"
                          className={`sheet-tab-btn ${idx === activeSheetIdx ? "active" : ""}`}
                          onClick={() => setActiveSheetIdx(idx)}
                        >
                          {sh.sheet_name}
                        </button>
                      ))}
                    </div>
                  )}

                  <button
                    type="button"
                    className="primary"
                    disabled={analyzing}
                    onClick={handleStartAnalysis}
                  >
                    {analyzing ? (
                      <>
                        <Loader2 size={16} className="spin" />
                        Analyzing…
                      </>
                    ) : (
                      <>
                        <Play size={16} />
                        Start Analysis
                      </>
                    )}
                  </button>
                </div>
              </div>

              {analyzing && (
                <div className="validation-progress-card" role="status" aria-live="polite">
                  <div className="progress-head">
                    <Loader2 size={18} className="spin" />
                    <strong>Running Four-Agent Spreadsheet Analytics…</strong>
                  </div>
                  <div className="progress-agents">
                    {SPREADSHEET_AGENTS.map((ag) => (
                      <div key={ag.key} className="progress-agent-pill">
                        <Icon3D name={ag.icon} size={22} />
                        <span>{ag.label}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeSheet && (
                <div className="table-wrap">
                  <table className="tx-table preview-table">
                    <thead>
                      <tr>
                        <th>Row</th>
                        {activeSheet.headers.map((h) => (
                          <th key={h}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {activeSheet.rows.map((row) => (
                        <tr key={row.row_number}>
                          <td className="mono row-num-cell">{row.row_number}</td>
                          {activeSheet.headers.map((h, colIdx) => {
                            const val = row.values[colIdx];
                            return (
                              <td key={`${row.row_number}-${h}`}>
                                {val === null || val === undefined || val === "" ? (
                                  <span className="cell-blank">—</span>
                                ) : (
                                  String(val)
                                )}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Analysis Report & Correction Interface */}
          {report && (
            <>
              <div className="glass-panel section-panel">
                <div className="list-heading">
                  <div className="card-head-with-icon">
                    <Icon3D name="verification" size={32} />
                    <div>
                      <h3>Analysis Report</h3>
                      <span className="quality-label">{report.quality_assessment}</span>
                    </div>
                  </div>

                  <div className="download-bar">
                    <button
                      type="button"
                      className="secondary-btn"
                      disabled={Boolean(downloading)}
                      onClick={() => handleDownload("original")}
                    >
                      <Download size={14} />
                      Download Original
                    </button>
                    <button
                      type="button"
                      className="secondary-btn"
                      disabled={Boolean(downloading)}
                      onClick={() => handleDownload("report")}
                    >
                      <FileText size={14} />
                      Download Report
                    </button>
                    <button
                      type="button"
                      className="primary"
                      disabled={Boolean(downloading)}
                      onClick={() => handleDownload("corrected")}
                    >
                      <FileSpreadsheet size={15} />
                      Download Corrected Spreadsheet
                    </button>
                  </div>
                </div>

                {/* Summary Counts */}
                <div className="summary-kpi-grid">
                  <div className="summary-kpi-card">
                    <div>
                      <span>Total Issues</span>
                      <strong>{counts.total_issues || 0}</strong>
                    </div>
                  </div>
                  <div className="summary-kpi-card kpi-review">
                    <div>
                      <span>Missing Values</span>
                      <strong>{counts.missing_values || 0}</strong>
                    </div>
                  </div>
                  <div className="summary-kpi-card kpi-review">
                    <div>
                      <span>Duplicate Records</span>
                      <strong>{counts.duplicate_records || 0}</strong>
                    </div>
                  </div>
                  <div className="summary-kpi-card kpi-suspicious">
                    <div>
                      <span>Invalid Entries</span>
                      <strong>{counts.invalid_entries || 0}</strong>
                    </div>
                  </div>
                  <div className="summary-kpi-card">
                    <div>
                      <span>Structural Issues</span>
                      <strong>{counts.structural_inconsistencies || 0}</strong>
                    </div>
                  </div>
                  <div className="summary-kpi-card kpi-review">
                    <div>
                      <span>Statistical Outliers</span>
                      <strong>{counts.statistical_outliers || 0}</strong>
                    </div>
                  </div>
                  <div className="summary-kpi-card kpi-clear">
                    <div>
                      <span>Suggested Fixes</span>
                      <strong>{counts.verified_corrections || 0}</strong>
                    </div>
                  </div>
                  <div className="summary-kpi-card kpi-suspicious">
                    <div>
                      <span>Manual Attention</span>
                      <strong>{counts.manual_attention_items || 0}</strong>
                    </div>
                  </div>
                </div>

                {/* Dataset Overview & Column Data Types */}
                <div className="overview-grid">
                  <div className="info-card">
                    <h4>Dataset Overview</h4>
                    <dl className="detail-list">
                      <div>
                        <dt>File Name</dt>
                        <dd>{overview.file_name}</dd>
                      </div>
                      <div>
                        <dt>Sheets</dt>
                        <dd>{(overview.sheet_names || []).join(", ")}</dd>
                      </div>
                      <div>
                        <dt>Rows / Columns</dt>
                        <dd>
                          {overview.total_rows} / {overview.total_columns}
                        </dd>
                      </div>
                      <div>
                        <dt>Analysis Status</dt>
                        <dd className="capitalize">{overview.analysis_status}</dd>
                      </div>
                    </dl>
                  </div>

                  <div className="info-card">
                    <h4>Column Data Types</h4>
                    <div className="types-chips">
                      {Object.entries(overview.column_types || {}).map(([sheetName, cols]) => (
                        <div key={sheetName} className="sheet-types-block">
                          <strong>{sheetName}</strong>
                          <div className="col-type-pills">
                            {Object.entries(cols).map(([colName, colType]) => (
                              <span key={colName} className="mode-pill">
                                {colName}: {colType}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>

              {/* Four-Agent Findings */}
              <div className="glass-panel section-panel">
                <h3 className="subhead-title">Four-Agent Findings</h3>
                <div className="agents-grid">
                  {(report.agent_findings || []).map((ag, idx) => {
                    const meta = SPREADSHEET_AGENTS.find((a) => a.key === ag.agent_key) || SPREADSHEET_AGENTS[idx];
                    return (
                      <article className="agent-card" key={ag.agent_key}>
                        <div className="agent-card-top">
                          <div className="agent-title-row">
                            <Icon3D name={meta?.icon || "analysis"} size={30} />
                            <div>
                              <span className="agent-step">Agent {idx + 1}</span>
                              <h4>{ag.name}</h4>
                            </div>
                          </div>
                          <span className={`engine-pill ${ag.engine === "gemini" ? "engine-ai" : "engine-rules"}`}>
                            {engineLabel(ag.engine)}
                          </span>
                        </div>
                        <p className="agent-assessment">{ag.assessment}</p>
                        <p className="agent-summary">{ag.summary}</p>
                      </article>
                    );
                  })}
                </div>
              </div>

              {/* Identified Issues & User-Approved Correction Interface */}
              <div className="glass-panel section-panel">
                <div className="list-heading">
                  <div className="card-head-with-icon">
                    <Icon3D name="compliance" size={30} />
                    <div>
                      <h3>Identified Problems & Suggested Corrections</h3>
                    </div>
                  </div>

                  {issues.length > 0 && (
                    <div className="correction-toolbar">
                      <button
                        type="button"
                        className="secondary-btn"
                        onClick={approveAllUnambiguous}
                      >
                        <Check size={14} />
                        Approve Verified Fixes
                      </button>
                      <button
                        type="button"
                        className="primary"
                        disabled={savingCorrections}
                        onClick={handleSaveCorrections}
                      >
                        {savingCorrections ? "Saving…" : "Apply Approved Corrections"}
                      </button>
                    </div>
                  )}
                </div>

                {issues.length === 0 ? (
                  <div className="empty-card">No data problems detected in this spreadsheet.</div>
                ) : (
                  <div className="table-wrap">
                    <table className="tx-table issues-table">
                      <thead>
                        <tr>
                          <th>Issue</th>
                          <th>Location</th>
                          <th>Original Value</th>
                          <th>Explanation & Attention</th>
                          <th>Suggested Correction</th>
                          <th>Decision</th>
                        </tr>
                      </thead>
                      <tbody>
                        {issues.map((issue) => {
                          const draft = draftDecisions[issue.id] || {
                            status: issue.status || "pending",
                            corrected_value: issue.corrected_value ?? null,
                          };
                          const isManual = issue.manual_verification_required;
                          return (
                            <tr key={issue.id}>
                              <td>
                                <strong>{issue.issue_type}</strong>
                                <small className="capitalize">{issue.category.replaceAll("_", " ")}</small>
                              </td>
                              <td className="mono">
                                <strong>{issue.sheet_name}</strong>
                                <small>
                                  Row {issue.row_number ?? "—"} · {issue.column_name || "All columns"}
                                </small>
                              </td>
                              <td className="mono">
                                {issue.original_value === null || issue.original_value === ""
                                  ? "BLANK"
                                  : String(issue.original_value)}
                              </td>
                              <td>
                                <div>{issue.explanation}</div>
                                <small>{issue.why_attention}</small>
                              </td>
                              <td>
                                <div>{issue.recommended_correction}</div>
                                {issue.corrected_value !== null && issue.corrected_value !== undefined && (
                                  <small className="suggested-val">
                                    Suggested: <strong className="mono">{String(issue.corrected_value)}</strong>
                                  </small>
                                )}
                                <small>{issue.correction_reason}</small>
                              </td>
                              <td>
                                {isManual ? (
                                  <div className="manual-decision-box">
                                    <span className="manual-badge">
                                      <AlertTriangle size={12} /> Manual Verification
                                    </span>
                                    {issue.row_number && issue.row_number > 1 && issue.column_name && (
                                      <div className="manual-input-row">
                                        <input
                                          type="text"
                                          value={manualInputs[issue.id] ?? ""}
                                          onChange={(e) =>
                                            setManualInputs((prev) => ({
                                              ...prev,
                                              [issue.id]: e.target.value,
                                            }))
                                          }
                                          placeholder="Verified value"
                                          aria-label={`Manual correction for row ${issue.row_number}`}
                                        />
                                        <button
                                          type="button"
                                          className={`decision-btn ${draft.status === "manual_resolved" ? "decision-active-ok" : ""}`}
                                          disabled={!String(manualInputs[issue.id] ?? "").trim()}
                                          onClick={() =>
                                            setIssueDecision(
                                              issue.id,
                                              "manual_resolved",
                                              String(manualInputs[issue.id]).trim()
                                            )
                                          }
                                        >
                                          Set
                                        </button>
                                      </div>
                                    )}
                                    <button
                                      type="button"
                                      className={`decision-btn ${draft.status === "rejected" ? "decision-active-no" : ""}`}
                                      onClick={() => setIssueDecision(issue.id, "rejected", null)}
                                    >
                                      Keep Original
                                    </button>
                                  </div>
                                ) : (
                                  <div className="decision-btn-group">
                                    <button
                                      type="button"
                                      className={`decision-btn ${draft.status === "approved" ? "decision-active-ok" : ""}`}
                                      onClick={() =>
                                        setIssueDecision(issue.id, "approved", issue.corrected_value)
                                      }
                                    >
                                      <Check size={13} /> Approve
                                    </button>
                                    <button
                                      type="button"
                                      className={`decision-btn ${draft.status === "rejected" ? "decision-active-no" : ""}`}
                                      onClick={() => setIssueDecision(issue.id, "rejected", null)}
                                    >
                                      <X size={13} /> Reject
                                    </button>
                                  </div>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}

                {report.correction_history?.length > 0 && (
                  <div className="reports-subblock">
                    <h4>Approved Correction History</h4>
                    <div className="table-wrap">
                      <table className="tx-table">
                        <thead>
                          <tr>
                            <th>Applied At</th>
                            <th>Approved</th>
                            <th>Manual Resolved</th>
                            <th>Rejected</th>
                          </tr>
                        </thead>
                        <tbody>
                          {report.correction_history.map((ch) => (
                            <tr key={ch.id}>
                              <td>{formatDateTime(ch.applied_at)}</td>
                              <td>{ch.approved_count}</td>
                              <td>{ch.manual_count}</td>
                              <td>{ch.rejected_count}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </>
      )}

      {subTab === "history" && (
        <div className="glass-panel section-panel">
          <div className="list-heading">
            <div className="card-head-with-icon">
              <Icon3D name="history" size={30} />
              <div>
                <h3>Spreadsheet Analysis History</h3>
              </div>
            </div>
            <span className="pill pill-neutral">{historyList.length} datasets</span>
          </div>

          {loadingHistory ? (
            <div className="empty-card">Loading spreadsheet history…</div>
          ) : historyList.length === 0 ? (
            <div className="empty-card">No uploaded spreadsheets yet.</div>
          ) : (
            <div className="table-wrap">
              <table className="tx-table">
                <thead>
                  <tr>
                    <th>File Name</th>
                    <th>Format</th>
                    <th>Rows / Cols</th>
                    <th>Upload Date</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {historyList.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <strong>{item.file_name}</strong>
                        {item.quality_assessment && <small>{item.quality_assessment}</small>}
                      </td>
                      <td className="uppercase">{item.file_format}</td>
                      <td>
                        {item.total_rows} / {item.total_columns}
                      </td>
                      <td>{formatDateTime(item.uploaded_at)}</td>
                      <td>
                        <span className="mode-pill capitalize">{item.analysis_status}</span>
                      </td>
                      <td>
                        <div className="action-cell">
                          <button
                            type="button"
                            className="secondary-btn"
                            onClick={() => handleOpenHistoryDataset(item)}
                          >
                            {item.latest_report_id ? "View Report" : "Open"}
                          </button>
                          <button
                            type="button"
                            className="secondary-btn danger-btn"
                            onClick={() => handleDeleteDataset(item.id)}
                            aria-label={`Delete ${item.file_name}`}
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
