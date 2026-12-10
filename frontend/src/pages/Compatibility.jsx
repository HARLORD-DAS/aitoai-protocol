import { useEffect, useState } from "react";
import { Cpu, Network, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import Status from "../components/Status";

export default function Compatibility() {
  const [agents, setAgents] = useState([]);
  const [senderId, setSenderId] = useState("");
  const [receiverId, setReceiverId] = useState("");
  const [method, setMethod] = useState("http_json");
  const [requirements, setRequirements] = useState(
    "Transfer structured summary and metrics between agents."
  );
  const [mlStatus, setMlStatus] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [trainReport, setTrainReport] = useState(null);
  const [busyPredict, setBusyPredict] = useState(false);
  const [busyTrain, setBusyTrain] = useState(false);
  const [err, setErr] = useState("");

  const loadInitial = () =>
    Promise.all([api.agents(), api.mlStatus()])
      .then(([agentList, status]) => {
        setAgents(agentList);
        setMlStatus(status);
        setSenderId((prev) => prev || agentList[0]?.id || "");
        setReceiverId((prev) => prev || agentList[1]?.id || "");
      })
      .catch((e) => setErr(e.message));

  useEffect(() => {
    loadInitial();
  }, []);

  async function runPrediction() {
    setErr("");
    setBusyPredict(true);
    try {
      const res = await api.mlPredict({
        sender_agent_id: senderId,
        receiver_agent_id: receiverId,
        requirements,
        communication_method: method,
      });
      setPrediction(res);
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusyPredict(false);
    }
  }

  async function runTraining() {
    setErr("");
    setBusyTrain(true);
    try {
      const report = await api.mlTrain({ num_samples: 600, epochs: 25, test_size: 0.2 });
      setTrainReport(report);
      const status = await api.mlStatus();
      setMlStatus(status);
      if (senderId && receiverId && senderId !== receiverId) {
        const res = await api.mlPredict({
          sender_agent_id: senderId,
          receiver_agent_id: receiverId,
          requirements,
          communication_method: method,
        });
        setPrediction(res);
      }
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusyTrain(false);
    }
  }

  const metrics = trainReport?.metrics || mlStatus?.metrics;

  return (
    <>
      <div className="heading">
        <div>
          <small>INTEROPERABILITY &amp; MACHINE LEARNING</small>
          <h1>ML Compatibility Dashboard</h1>
          <p>
            Evaluate hard deterministic schema compatibility alongside TensorFlow/Keras compatibility risk prediction.
          </p>
        </div>
        <div className="actions-row">
          {mlStatus && (
            <Status tone={mlStatus.model_trained ? "good" : "warn"}>
              {mlStatus.model_trained
                ? `TensorFlow Model Trained${mlStatus.is_synthetic_data ? " (Synthetic)" : ""}`
                : "ML model not trained"}
            </Status>
          )}
          <button
            className="secondary"
            type="button"
            onClick={runTraining}
            disabled={busyTrain || !mlStatus?.tensorflow_available}
          >
            <RefreshCw size={14} />
            {busyTrain ? "Training model..." : "Train Model (Synthetic Test Data)"}
          </button>
        </div>
      </div>

      {err && <p className="error">{err}</p>}

      <div className="panel">
        <div className="grid">
          <label>
            Sender Agent
            <select value={senderId} onChange={(e) => setSenderId(e.target.value)}>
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
              <option value="http_json">http_json</option>
              <option value="webhook_json">webhook_json</option>
              <option value="in_process_json">in_process_json</option>
            </select>
          </label>
          <label>
            Task Context (optional)
            <input
              value={requirements}
              onChange={(e) => setRequirements(e.target.value)}
              placeholder="Describe payload expectations..."
            />
          </label>
        </div>
        <div className="actions-row" style={{ marginTop: 14 }}>
          <button
            className="primary"
            type="button"
            onClick={runPrediction}
            disabled={!senderId || !receiverId || senderId === receiverId || busyPredict}
          >
            <Network size={15} />
            {busyPredict ? "Evaluating..." : "Evaluate Compatibility"}
          </button>
          {senderId === receiverId && senderId && (
            <span className="status bad">Select two distinct agents.</span>
          )}
        </div>
      </div>

      {prediction && (
        <>
          <div className="two-col">
            <div className="panel">
              <div className="panel-header">
                <h2>Deterministic Compatibility Check</h2>
                <Status ok={prediction.deterministic_check?.compatible}>
                  {prediction.deterministic_check?.compatible ? "Compatible" : "Hard Failure"}
                </Status>
              </div>
              <p style={{ marginBottom: 10 }}>
                Rule-based schema comparison is authoritative. Hard schema failures are never overridden by ML predictions.
              </p>
              <div className="table" style={{ margin: "10px 0" }}>
                <table>
                  <thead>
                    <tr>
                      <th>Field</th>
                      <th>Sender Type</th>
                      <th>Receiver Type</th>
                      <th>Result</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(prediction.deterministic_check?.fields || []).map((f) => (
                      <tr key={f.field}>
                        <td><code>{f.field}</code></td>
                        <td>{f.sender_type || "—"}</td>
                        <td>{f.receiver_type || "—"}</td>
                        <td>
                          <Status ok={f.compatible}>
                            {f.compatible ? "Compatible" : f.issue}
                          </Status>
                        </td>
                      </tr>
                    ))}
                    {!prediction.deterministic_check?.fields?.length && (
                      <tr>
                        <td colSpan="4">No schema properties declared to compare.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
              {(prediction.deterministic_check?.suggestions || []).map((s, i) => (
                <p key={i}>• {s}</p>
              ))}
            </div>

            <div className="panel">
              <div className="panel-header">
                <h2>TensorFlow ML Prediction</h2>
                <Status tone={prediction.model_trained ? "good" : "warn"}>
                  {prediction.model_trained ? "TensorFlow Keras" : "ML model not trained"}
                </Status>
              </div>

              <div className={prediction.model_trained ? "notice" : "warn-box"}>
                {prediction.notice}
              </div>

              {prediction.model_trained ? (
                <>
                  <div className="metric-grid" style={{ gridTemplateColumns: "repeat(3, minmax(0, 1fr))" }}>
                    <div className="metric-box">
                      <small>Predicted Class</small>
                      <strong>{prediction.predicted_category}</strong>
                    </div>
                    <div className="metric-box">
                      <small>Compatible Prob.</small>
                      <strong>{Math.round((prediction.compatibility_probability || 0) * 100)}%</strong>
                    </div>
                    <div className="metric-box">
                      <small>Risk Level</small>
                      <strong>{prediction.risk_classification}</strong>
                    </div>
                  </div>
                  {prediction.class_probabilities && (
                    <p style={{ marginTop: 8 }}>
                      Class probabilities — incompatible:{" "}
                      {(prediction.class_probabilities.incompatible * 100).toFixed(1)}%, conditional_risk:{" "}
                      {(prediction.class_probabilities.conditional_risk * 100).toFixed(1)}%, compatible:{" "}
                      {(prediction.class_probabilities.compatible * 100).toFixed(1)}%
                    </p>
                  )}
                </>
              ) : (
                <p>
                  Deterministic fallback risk classification:{" "}
                  <strong>{prediction.risk_classification}</strong>. Click{" "}
                  <em>Train Model (Synthetic Test Data)</em> above to train and evaluate the Keras MLP pipeline.
                </p>
              )}

              <h3 style={{ marginTop: 14 }}>Mismatch &amp; Risk Indicators</h3>
              {prediction.mismatch_indicators?.length ? (
                <ul className="clean-list">
                  {prediction.mismatch_indicators.map((ind, idx) => (
                    <li key={idx}>{ind}</li>
                  ))}
                </ul>
              ) : (
                <p>No mismatch or transport risk indicators flagged.</p>
              )}
            </div>
          </div>

          <h2>Extracted ML Feature Signals</h2>
          <div className="table">
            <table>
              <thead>
                <tr>
                  <th>Feature</th>
                  <th>Value</th>
                  <th>Impact</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                {(prediction.feature_explanations || []).map((feat) => (
                  <tr key={feat.feature}>
                    <td><code>{feat.feature}</code></td>
                    <td>{feat.value}</td>
                    <td>
                      <Status
                        tone={
                          feat.impact === "healthy"
                            ? "good"
                            : feat.impact === "risk"
                            ? "bad"
                            : "neutral"
                        }
                      >
                        {feat.impact}
                      </Status>
                    </td>
                    <td>{feat.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {mlStatus && (
        <div className="panel">
          <div className="panel-header">
            <h2>
              <Cpu size={15} className="icon-blue" /> TensorFlow Model &amp; Evaluation Status
            </h2>
            <Status tone={mlStatus.tensorflow_available ? "good" : "bad"}>
              TensorFlow {mlStatus.tensorflow_version || "unavailable"} · scikit-learn{" "}
              {mlStatus.sklearn_version || "unavailable"}
            </Status>
          </div>
          <p>{mlStatus.disclaimer}</p>
          {metrics && (
            <>
              <div className="metric-grid">
                <div className="metric-box">
                  <small>Test Accuracy (Synthetic)</small>
                  <strong>{(metrics.accuracy * 100).toFixed(1)}%</strong>
                </div>
                <div className="metric-box">
                  <small>Precision (Weighted)</small>
                  <strong>{(metrics.precision_weighted * 100).toFixed(1)}%</strong>
                </div>
                <div className="metric-box">
                  <small>Recall (Weighted)</small>
                  <strong>{(metrics.recall_weighted * 100).toFixed(1)}%</strong>
                </div>
                <div className="metric-box">
                  <small>F1 Score (Weighted)</small>
                  <strong>{(metrics.f1_weighted * 100).toFixed(1)}%</strong>
                </div>
              </div>
              <p>
                Trained at: {mlStatus.trained_at || trainReport?.trained_at} · Dataset source:{" "}
                <code>{mlStatus.dataset_source || trainReport?.dataset_source}</code> · Confusion matrix labels:{" "}
                <code>{(metrics.labels || []).join(", ")}</code> →{" "}
                <code>{JSON.stringify(metrics.confusion_matrix)}</code>
              </p>
            </>
          )}
        </div>
      )}
    </>
  );
}
