import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { api } from "../services/api";
import Status from "../components/Status";

const SAMPLE_VALID = JSON.stringify(
  {
    protocol_id: "aipg-demo-001",
    name: "Research -> Report",
    version: "1.0.0",
    sender_agent: { id: "agent-a", name: "Research Agent", language: "Python" },
    receiver_agent: { id: "agent-b", name: "Report Agent", language: "JavaScript" },
    communication_method: "http_json",
    message_format: "application/json",
    input_schema: { type: "object", properties: { summary: { type: "object" } } },
    output_schema: { type: "object", properties: { report: { type: "string" } } },
    authentication: { required: false, scheme: "none" },
    timeout_seconds: 30,
    retry: { max_attempts: 2, backoff_seconds: 1 },
    error_handling: { format: "application/problem+json" },
    created_at: "2026-01-01T00:00:00Z",
  },
  null,
  2
);

export default function Validator() {
  const [raw, setRaw] = useState('{"protocol_id":"demo","version":"1.0.0"}');
  const [result, setResult] = useState(null);
  const [err, setErr] = useState("");

  async function run() {
    setErr("");
    try {
      const parsed = JSON.parse(raw);
      setResult(await api.validate({ protocol: parsed }));
    } catch (error) {
      setErr(error.message);
    }
  }

  return (
    <>
      <div className="heading">
        <div>
          <small>QUALITY &amp; SAFETY</small>
          <h1>Protocol Validator</h1>
          <p>Validate required AIPG fields, JSON Schema Draft 2020-12 contracts, semantic version, timeout, and security settings.</p>
        </div>
        <button className="secondary" type="button" onClick={() => setRaw(SAMPLE_VALID)}>
          Load valid sample
        </button>
      </div>

      <div className="panel">
        <label>
          Protocol JSON
          <textarea
            className="code"
            rows="16"
            value={raw}
            onChange={(e) => setRaw(e.target.value)}
          />
        </label>
        <div className="actions-row" style={{ marginTop: 12 }}>
          <button className="primary" type="button" onClick={run}>
            <ShieldCheck size={15} />
            Validate protocol
          </button>
        </div>
      </div>

      {err && <p className="error">{err}</p>}

      {result && (
        <div className="panel">
          <div className="panel-header">
            <h2>{result.valid ? "Valid protocol" : "Validation failed"}</h2>
            <Status ok={result.valid}>{result.valid ? "Passed" : "Failed"}</Status>
          </div>
          {result.checks.map((x, i) => (
            <p key={i} style={{ marginBottom: 6 }}>
              {x.passed ? "✓" : "✕"} <strong>{x.name}</strong> — {x.message}
            </p>
          ))}
          {result.warnings.map((w, i) => (
            <p key={i} className="warn-box">
              {w}
            </p>
          ))}
        </div>
      )}
    </>
  );
}
