import { useEffect, useState } from "react";
import { api, download } from "../services/api";
import JsonViewer from "../components/JsonViewer";
import Status from "../components/Status";

export default function History() {
  const [protocols, setProtocols] = useState([]);
  const [selected, setSelected] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api
      .protocols()
      .then(setProtocols)
      .catch((e) => setErr(e.message));
  }, []);

  return (
    <>
      <div className="heading">
        <div>
          <small>RECORDS</small>
          <h1>Protocol History</h1>
          <p>Browse, inspect, and export generated AI-to-AI protocol definitions.</p>
        </div>
      </div>

      {err && <p className="error">{err}</p>}

      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Sender</th>
              <th>Receiver</th>
              <th>Version</th>
              <th>Mode</th>
              <th>Validation</th>
              <th>Created</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {protocols.map((x) => (
              <tr key={x.id}>
                <td><strong>{x.name}</strong></td>
                <td>{x.sender_name}</td>
                <td>{x.receiver_name}</td>
                <td>{x.version}</td>
                <td>
                  <Status tone={x.generation_mode === "gemini" ? "good" : "neutral"}>
                    {x.generation_mode || "rule_based"}
                  </Status>
                </td>
                <td>
                  <Status ok={x.validation_status === "valid"}>{x.validation_status}</Status>
                </td>
                <td>{new Date(x.created_at).toLocaleString()}</td>
                <td className="actions-row">
                  <button className="secondary" type="button" onClick={() => setSelected(x.protocol)}>
                    View
                  </button>
                  <button
                    className="secondary"
                    type="button"
                    onClick={() => download(x.protocol, `${x.protocol_id || "protocol"}.json`)}
                  >
                    Export
                  </button>
                </td>
              </tr>
            ))}
            {!protocols.length && (
              <tr>
                <td colSpan="8">No protocols generated yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selected && (
        <div className="panel">
          <div className="panel-header">
            <h2>Protocol Preview: {selected.name}</h2>
            <button className="secondary" type="button" onClick={() => setSelected(null)}>
              Close
            </button>
          </div>
          <JsonViewer value={selected} filename={`${selected.protocol_id || "protocol"}.json`} />
        </div>
      )}
    </>
  );
}
