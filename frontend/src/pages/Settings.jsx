import { useEffect, useState } from "react";
import { Cpu, Database, RefreshCw, Server, Sparkles } from "lucide-react";
import { api } from "../services/api";
import Status from "../components/Status";

export default function Settings() {
  const [health, setHealth] = useState(null);
  const [providers, setProviders] = useState([]);
  const [err, setErr] = useState("");
  const [testingLlm, setTestingLlm] = useState(false);
  const [testingDb, setTestingDb] = useState(false);

  const load = () =>
    Promise.all([api.health(false), api.aiProviders()])
      .then(([h, p]) => {
        setHealth(h);
        setProviders(p.providers || []);
      })
      .catch((e) => setErr(e.message));

  useEffect(() => {
    load();
  }, []);

  async function testGemini() {
    setTestingLlm(true);
    setErr("");
    try {
      const llm = await api.aiStatus(true);
      setHealth((prev) => (prev ? { ...prev, llm } : prev));
    } catch (e) {
      setErr(e.message);
    } finally {
      setTestingLlm(false);
    }
  }

  async function testConnections() {
    setTestingDb(true);
    setErr("");
    try {
      const h = await api.health(true);
      setHealth(h);
    } catch (e) {
      setErr(e.message);
    } finally {
      setTestingDb(false);
    }
  }

  const llm = health?.llm;
  const ml = health?.ml;
  const db = health?.persistence;

  return (
    <>
      <div className="heading">
        <div>
          <small>AI SYSTEM STATUS &amp; CONFIGURATION</small>
          <h1>Settings</h1>
          <p>Inspect live connectivity for FastAPI, Google Gemini, TensorFlow ML, and Supabase PostgreSQL.</p>
        </div>
        <button className="secondary" type="button" onClick={testConnections} disabled={testingDb}>
          <RefreshCw size={14} />
          {testingDb ? "Testing connections..." : "Test Live Connections"}
        </button>
      </div>

      {err && <p className="error">{err}</p>}

      <div className="settings">
        <article>
          <h2>
            <Sparkles size={16} /> Google Gemini LLM
          </h2>
          <p style={{ marginBottom: 8 }}>
            Status:{" "}
            <Status
              tone={
                llm?.connection_verified
                  ? "good"
                  : llm?.connection_status === "error"
                  ? "bad"
                  : llm?.configured
                  ? "warn"
                  : "neutral"
              }
            >
              {llm?.connection_verified
                ? "Connected (Live Tested)"
                : llm?.connection_status === "error"
                ? "Connection Failed"
                : llm?.configured
                ? "Configured (Untested)"
                : "Not Configured · Rule-Based Fallback"}
            </Status>
          </p>
          <p>
            Selected model: <code>{llm?.model || "—"}</code> · Timeout: {llm?.timeout_seconds || 20}s ·
            Retries: {llm?.max_retries ?? 2}
          </p>
          {llm?.last_test?.error && (
            <p className="error" style={{ marginTop: 10 }}>
              {llm.last_test.error}
            </p>
          )}
          <div className="actions-row" style={{ marginTop: 12 }}>
            <button className="secondary" type="button" onClick={testGemini} disabled={testingLlm}>
              {testingLlm ? "Testing Gemini..." : "Test Gemini Connection"}
            </button>
          </div>
        </article>

        <article>
          <h2>
            <Cpu size={16} /> TensorFlow / Keras ML Engine
          </h2>
          <p style={{ marginBottom: 8 }}>
            Model Status:{" "}
            <Status tone={ml?.model_trained ? "good" : "warn"}>
              {ml?.model_status || "ML model not trained"}
            </Status>
          </p>
          <p>
            TensorFlow:{" "}
            <strong>
              {ml?.tensorflow_available ? `Available (${ml.tensorflow_version})` : "Unavailable"}
            </strong>
            <br />
            scikit-learn:{" "}
            <strong>
              {ml?.sklearn_available ? `Available (${ml.sklearn_version})` : "Unavailable"}
            </strong>
            <br />
            Features: {ml?.feature_count ?? 28} ·{" "}
            {ml?.model_trained
              ? `Dataset: ${ml.dataset_source} (synthetic: ${String(ml.is_synthetic_data)})`
              : "Fallback: deterministic rule-based compatibility engine"}
          </p>
        </article>

        <article>
          <h2>
            <Server size={16} /> Backend API
          </h2>
          <p style={{ marginBottom: 8 }}>
            Health:{" "}
            <Status ok={health?.status === "ok"}>
              {health ? `Connected (${health.version})` : "Unavailable"}
            </Status>
          </p>
          <p>
            Service: {health?.service || "AIPG API"} · Base URL:{" "}
            <code>{import.meta.env.VITE_API_URL || "http://localhost:8000"}</code>
          </p>
        </article>

        <article>
          <h2>
            <Database size={16} /> Supabase PostgreSQL
          </h2>
          <p style={{ marginBottom: 8 }}>
            Status:{" "}
            <Status tone={db?.connection_verified ? "good" : db?.configured ? "warn" : "neutral"}>
              {db?.connection_verified
                ? "Connected (Live Verified)"
                : db?.configured
                ? "Configured (Untested / Check Schema)"
                : "Local Demo Mode (Credentials Not Set)"}
            </Status>
          </p>
          <p>
            Persistence operates in local in-memory demo mode when <code>SUPABASE_URL</code> and{" "}
            <code>SUPABASE_SERVICE_ROLE_KEY</code> are not configured.
          </p>
          {db?.last_test?.error && (
            <p className="error" style={{ marginTop: 10 }}>
              {db.last_test.error}
            </p>
          )}
        </article>
      </div>

      <h2>Configured AI Providers</h2>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Selected Model</th>
              <th>Configured</th>
              <th>Active</th>
              <th>JSON Mode</th>
            </tr>
          </thead>
          <tbody>
            {providers.map((p) => (
              <tr key={p.id}>
                <td><strong>{p.name}</strong></td>
                <td><code>{p.selected_model}</code></td>
                <td><Status ok={p.configured}>{p.configured ? "Yes" : "No"}</Status></td>
                <td><Status ok={p.active}>{p.active ? "Active" : "Standby"}</Status></td>
                <td>{p.supports_json_mode ? "Supported" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
