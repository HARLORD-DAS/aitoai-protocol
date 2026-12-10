import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Boxes, Cpu, GitBranch, Radio, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "../services/api";
import Status from "../components/Status";

export default function Dashboard() {
  const [data, setData] = useState({ agents: [], protocols: [], logs: [], health: null });
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([api.agents(), api.protocols(), api.logs(), api.health()])
      .then(([agents, protocols, logs, health]) => setData({ agents, protocols, logs, health }))
      .catch((e) => setErr(e.message));
  }, []);

  const cards = [
    ["Registered agents", data.agents.length, Boxes],
    ["Protocols generated", data.protocols.length, GitBranch],
    [
      "Valid protocols",
      data.protocols.filter((x) => x.validation_status === "valid").length,
      ShieldCheck,
    ],
    ["Simulations", data.logs.length, Radio],
  ];

  const llm = data.health?.llm;
  const ml = data.health?.ml;
  const db = data.health?.persistence;

  return (
    <>
      <div className="heading">
        <div>
          <small>OVERVIEW</small>
          <h1>Dashboard</h1>
          <p>Monitor registered agents, AI protocol generation, ML readiness, and simulation activity.</p>
        </div>
        <Link className="primary" to="/generator">
          <Sparkles size={15} />
          AI Protocol Generator
        </Link>
      </div>

      {err && <p className="error">{err} · Ensure the FastAPI backend is running.</p>}

      <div className="stats">
        {cards.map(([label, value, Icon]) => (
          <article key={label}>
            <Icon size={20} />
            <strong>{value}</strong>
            <p>{label}</p>
          </article>
        ))}
      </div>

      {data.health && (
        <div className="panel">
          <div className="panel-header">
            <h2>Platform Integration Status</h2>
            <Link className="secondary" to="/settings">
              Manage &amp; Test Connections
            </Link>
          </div>
          <div className="actions-row">
            <div>
              <Sparkles size={14} className="icon-blue" /> Gemini LLM:{" "}
              <Status
                tone={
                  llm?.connection_verified
                    ? "good"
                    : llm?.configured
                    ? "warn"
                    : "neutral"
                }
              >
                {llm?.connection_verified
                  ? `Connected (${llm.model})`
                  : llm?.configured
                  ? `Configured · Untested (${llm.model})`
                  : "Rule-based fallback (key not set)"}
              </Status>
            </div>
            <div>
              <Cpu size={14} className="icon-blue" /> TensorFlow ML:{" "}
              <Status tone={ml?.model_trained ? "good" : "warn"}>
                {ml?.model_trained ? "Model trained" : "ML model not trained"}
              </Status>
            </div>
            <div>
              Persistence:{" "}
              <Status tone={db?.connection_verified ? "good" : "neutral"}>
                {db?.mode === "supabase" ? "Supabase configured" : "Local demo mode"}
              </Status>
            </div>
          </div>
        </div>
      )}

      <h2>Recent communication activity</h2>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Event</th>
              <th>Sender</th>
              <th>Receiver</th>
              <th>Status</th>
              <th>Time</th>
            </tr>
          </thead>
          <tbody>
            {data.logs.slice(0, 10).map((item) => (
              <tr key={item.id}>
                <td>{item.event}</td>
                <td>{item.sender_name}</td>
                <td>{item.receiver_name}</td>
                <td>
                  <Status ok={item.status === "success"}>{item.status}</Status>
                </td>
                <td>{new Date(item.created_at).toLocaleString()}</td>
              </tr>
            ))}
            {!data.logs.length && (
              <tr>
                <td colSpan="5">No activity recorded yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
