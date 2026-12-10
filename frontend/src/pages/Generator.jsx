import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Sparkles } from "lucide-react";
import { api } from "../services/api";
import JsonViewer from "../components/JsonViewer";
import Status from "../components/Status";

export default function Generator() {
  const [agents, setAgents] = useState([]);
  const [senderId, setSenderId] = useState("");
  const [receiverId, setReceiverId] = useState("");
  const [method, setMethod] = useState("");
  const [taskDesc, setTaskDesc] = useState(
    "Send structured statistical research summary and metrics from the Python data agent to the JavaScript report agent over HTTP JSON with acknowledgement."
  );
  const [useLlm, setUseLlm] = useState(true);
  const [aiStatus, setAiStatus] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([api.agents(), api.aiStatus()])
      .then(([agentList, status]) => {
        setAgents(agentList);
        setAiStatus(status);
        setSenderId(agentList[0]?.id || "");
        setReceiverId(agentList[1]?.id || "");
      })
      .catch((e) => setErr(e.message));
  }, []);

  async function onGenerate(e) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const payload = {
        task_description: taskDesc,
        sender_agent_id: senderId || null,
        receiver_agent_id: receiverId || null,
        communication_method: method || null,
        use_llm: useLlm,
      };
      const response = await api.aiGenerate(payload);
      setResult(response);
      const updatedStatus = await api.aiStatus();
      setAiStatus(updatedStatus);
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  }

  const sameAgentSelected = Boolean(senderId && receiverId && senderId === receiverId);

  return (
    <>
      <div className="heading">
        <div>
          <small>AI PROTOCOL DESIGN</small>
          <h1>AI Protocol Generator</h1>
          <p>
            Describe an agent communication task in natural language to generate, validate, and assess an AIPG JSON protocol.
          </p>
        </div>
        {aiStatus && (
          <div>
            <Status
              tone={
                aiStatus.connection_verified
                  ? "good"
                  : aiStatus.configured
                  ? "warn"
                  : "neutral"
              }
            >
              {aiStatus.connection_verified
                ? `Gemini Connected · ${aiStatus.model}`
                : aiStatus.configured
                ? `Gemini Configured (Untested) · ${aiStatus.model}`
                : "Gemini Not Configured · Rule-Based Fallback"}
            </Status>
          </div>
        )}
      </div>

      <form className="panel" onSubmit={onGenerate}>
        <div className="grid">
          <label>
            Sender Agent
            <select value={senderId} onChange={(e) => setSenderId(e.target.value)}>
              <option value="">Auto-select suitable sender</option>
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} ({a.language})
                </option>
              ))}
            </select>
          </label>
          <label>
            Receiver Agent
            <select value={receiverId} onChange={(e) => setReceiverId(e.target.value)}>
              <option value="">Auto-select suitable receiver</option>
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} ({a.language})
                </option>
              ))}
            </select>
          </label>
          <label>
            Communication Method
            <select value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="">Auto-detect from task</option>
              <option value="http_json">http_json</option>
              <option value="webhook_json">webhook_json</option>
              <option value="in_process_json">in_process_json</option>
            </select>
          </label>
          <label className="checkbox-row" style={{ alignSelf: "end", paddingBottom: 8 }}>
            <input
              type="checkbox"
              checked={useLlm}
              onChange={(e) => setUseLlm(e.target.checked)}
            />
            Use Google Gemini API when configured (falls back cleanly if unavailable)
          </label>
          <label className="wide">
            Natural-Language Task Description
            <textarea
              rows="4"
              value={taskDesc}
              onChange={(e) => setTaskDesc(e.target.value)}
              required
              minLength={5}
              placeholder="Describe what data needs to move between agents, expected formats, authentication, or acknowledgements..."
            />
          </label>
        </div>

        <div className="actions-row" style={{ marginTop: 14 }}>
          <button
            className="primary"
            type="submit"
            disabled={busy || sameAgentSelected || agents.length < 2}
          >
            <Sparkles size={15} />
            {busy ? "Generating protocol..." : "Generate protocol"}
          </button>
          {sameAgentSelected && (
            <span className="status bad">Sender and receiver agents must differ.</span>
          )}
        </div>
      </form>

      {err && <p className="error">{err}</p>}

      {result && (
        <>
          {result.llm_metadata?.used_fallback && (
            <div className="warn-box">
              <strong>Rule-Based Fallback Active:</strong>{" "}
              {result.llm_metadata.fallback_reason || "Gemini was not used for this request."}
            </div>
          )}

          <div className="two-col">
            <div className="panel">
              <div className="panel-header">
                <h2>Protocol Explanation &amp; Extracted Context</h2>
                <Status tone={result.llm_metadata?.used_fallback ? "warn" : "good"}>
                  {result.llm_metadata?.provider === "gemini"
                    ? `Gemini (${result.llm_metadata.model})`
                    : "Rule-Based Fallback"}
                </Status>
              </div>
              <p>{result.explanation}</p>
              <h3 style={{ marginTop: 14 }}>Selected Agents</h3>
              <p>
                <strong>Sender:</strong> {result.selected_sender?.name} ({result.selected_sender?.language})
                <br />
                <strong>Receiver:</strong> {result.selected_receiver?.name} ({result.selected_receiver?.language})
                <br />
                <strong>Method:</strong> {result.communication_method} ·{" "}
                <strong>Formats:</strong> {result.identified_formats?.input_format} →{" "}
                {result.identified_formats?.output_format}
              </p>
              <h3 style={{ marginTop: 14 }}>Identified Capabilities</h3>
              <div className="tag-list">
                {(result.identified_capabilities || []).map((cap) => (
                  <span key={cap} className="tag">
                    {cap}
                  </span>
                ))}
                {!result.identified_capabilities?.length && (
                  <span className="status">None extracted</span>
                )}
              </div>

              {!!result.missing_information?.length && (
                <>
                  <h3 style={{ marginTop: 14 }}>Missing Information / Clarifications</h3>
                  <ul className="clean-list">
                    {result.missing_information.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </>
              )}
            </div>

            <div className="panel">
              <div className="panel-header">
                <h2>Validation &amp; Hybrid Readiness</h2>
                <Status ok={result.validation?.valid}>
                  {result.validation?.valid ? "Schema Valid" : "Validation Failed"}
                </Status>
              </div>
              {(result.validation?.checks || []).map((check, idx) => (
                <p key={idx} style={{ marginBottom: 6 }}>
                  {check.passed ? (
                    <CheckCircle2 size={13} className="icon-blue" />
                  ) : (
                    <AlertTriangle size={13} color="#b91c1c" />
                  )}{" "}
                  <strong>{check.name}:</strong> {check.message}
                </p>
              ))}
              <div className="notice" style={{ marginTop: 12 }}>
                <strong>Deterministic Compatibility:</strong>{" "}
                {result.compatibility?.compatible ? "Compatible" : "Incompatible"}
                <br />
                <strong>TensorFlow ML Status:</strong>{" "}
                {result.ml_prediction?.model_trained
                  ? `${result.ml_prediction.predicted_category} (${Math.round(
                      (result.ml_prediction.compatibility_probability || 0) * 100
                    )}% confidence, risk: ${result.ml_prediction.risk_classification})`
                  : "ML model not trained (deterministic checks authoritative)"}
                <br />
                <strong>Ready for Simulation:</strong>{" "}
                {result.hybrid_summary?.ready_for_simulation ? "Yes" : "No — resolve checks first"}
              </div>
            </div>
          </div>

          <h2>Generated Protocol JSON</h2>
          <JsonViewer
            value={result.protocol}
            filename={`${result.protocol?.protocol_id || "protocol"}.json`}
            title="AIPG Protocol Definition"
          />
        </>
      )}
    </>
  );
}
