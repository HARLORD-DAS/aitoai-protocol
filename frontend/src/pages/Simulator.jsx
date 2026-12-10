import { useEffect, useState } from "react";
import { Radio } from "lucide-react";
import { api } from "../services/api";
import JsonViewer from "../components/JsonViewer";
import Status from "../components/Status";

export default function Simulator() {
  const [agents, setAgents] = useState([]);
  const [senderId, setSenderId] = useState("");
  const [receiverId, setReceiverId] = useState("");
  const [logs, setLogs] = useState([]);
  const [output, setOutput] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () =>
    Promise.all([api.agents(), api.logs()])
      .then(([agentList, logList]) => {
        setAgents(agentList);
        setLogs(logList);
        setSenderId((prev) => prev || agentList.find((y) => y.name.includes("Research"))?.id || agentList[0]?.id || "");
        setReceiverId((prev) => prev || agentList.find((y) => y.name.includes("Report"))?.id || agentList[1]?.id || "");
      })
      .catch((e) => setErr(e.message));

  useEffect(() => {
    load();
  }, []);

  async function run() {
    setBusy(true);
    setErr("");
    try {
      const res = await api.simulate({ sender_agent_id: senderId, receiver_agent_id: receiverId });
      setOutput(res);
      await load();
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="heading">
        <div>
          <small>HTTP / JSON WORKFLOW</small>
          <h1>Communication Simulator</h1>
          <p>Execute a validated AI-to-AI message exchange and inspect the receiver response.</p>
        </div>
      </div>

      <p className="notice">
        This demonstration sends an HTTP/JSON request through HTTPX ASGI transport to a local FastAPI receiver.
        No external network agent is contacted.
      </p>

      <div className="panel grid">
        <label>
          Sender Agent
          <select value={senderId} onChange={(e) => setSenderId(e.target.value)}>
            {agents.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Receiver Agent
          <select value={receiverId} onChange={(e) => setReceiverId(e.target.value)}>
            {agents.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </select>
        </label>
        <div className="wide">
          <button
            className="primary"
            type="button"
            disabled={!senderId || !receiverId || senderId === receiverId || busy}
            onClick={run}
          >
            <Radio size={15} />
            {busy ? "Executing simulation..." : "Run simulation"}
          </button>
        </div>
      </div>

      {err && <p className="error">{err}</p>}

      {output && (
        <div className="panel">
          <div className="panel-header">
            <h2>Simulation: {output.status}</h2>
            <Status ok={output.status === "success"}>{output.status}</Status>
          </div>
          {(output.steps || []).map((x, idx) => (
            <p key={idx} style={{ marginBottom: 6 }}>
              {x.success ? "✓" : "✕"} <strong>{x.name}</strong> — {x.message}
            </p>
          ))}
          {output.response && <JsonViewer value={output.response} title="Receiver Response" filename="simulation-response.json" />}
        </div>
      )}

      <h2>Communication logs</h2>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Sender</th>
              <th>Receiver</th>
              <th>Status</th>
              <th>Time</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((x) => (
              <tr key={x.id}>
                <td><code>{x.id.slice(0, 8)}</code></td>
                <td>{x.sender_name}</td>
                <td>{x.receiver_name}</td>
                <td>
                  <Status ok={x.status === "success"}>{x.status}</Status>
                </td>
                <td>{new Date(x.created_at).toLocaleString()}</td>
              </tr>
            ))}
            {!logs.length && (
              <tr>
                <td colSpan="5">No simulations executed yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
