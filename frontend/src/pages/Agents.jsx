import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { api } from "../services/api";
import Status from "../components/Status";

const INITIAL_FORM = {
  name: "",
  language: "Python",
  framework: "FastAPI",
  role: "general",
  auth_scheme: "none",
  capabilities: "",
  input_schema: '{"type":"object","properties":{}}',
  output_schema: '{"type":"object","properties":{}}',
  endpoint_url: "",
};

export default function Agents() {
  const [agents, setAgents] = useState([]);
  const [show, setShow] = useState(false);
  const [err, setErr] = useState("");
  const [form, setForm] = useState(INITIAL_FORM);

  const load = () =>
    api
      .agents()
      .then(setAgents)
      .catch((e) => setErr(e.message));

  useEffect(() => {
    load();
  }, []);

  const onChange = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function save(e) {
    e.preventDefault();
    setErr("");
    try {
      await api.register({
        name: form.name,
        language: form.language,
        framework: form.framework,
        role: form.role,
        auth_scheme: form.auth_scheme,
        capabilities: form.capabilities
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
        input_schema: JSON.parse(form.input_schema),
        output_schema: JSON.parse(form.output_schema),
        endpoint_url: form.endpoint_url.trim() || null,
      });
      setForm(INITIAL_FORM);
      setShow(false);
      load();
    } catch (error) {
      setErr(error.message);
    }
  }

  return (
    <>
      <div className="heading">
        <div>
          <small>WORKSPACE</small>
          <h1>Agent Registry</h1>
          <p>Register heterogeneous AI agents with capabilities, roles, authentication, and JSON Schema contracts.</p>
        </div>
        <button className="primary" type="button" onClick={() => setShow(!show)}>
          <Plus size={15} />
          Register agent
        </button>
      </div>

      {err && <p className="error">{err}</p>}

      {show && (
        <form className="panel" onSubmit={save}>
          <div className="grid">
            <label>
              Agent Name
              <input name="name" value={form.name} onChange={onChange} required placeholder="e.g. Python Anomaly Detector" />
            </label>
            <label>
              Language
              <select name="language" value={form.language} onChange={onChange}>
                <option>Python</option>
                <option>JavaScript</option>
                <option>TypeScript</option>
                <option>Java</option>
                <option>Go</option>
              </select>
            </label>
            <label>
              Framework
              <input name="framework" value={form.framework} onChange={onChange} />
            </label>
            <label>
              Role
              <select name="role" value={form.role} onChange={onChange}>
                <option value="general">general</option>
                <option value="producer">producer</option>
                <option value="consumer">consumer</option>
                <option value="orchestrator">orchestrator</option>
              </select>
            </label>
            <label>
              Capabilities (comma-separated)
              <input
                name="capabilities"
                value={form.capabilities}
                onChange={onChange}
                placeholder="data_analysis, anomaly_detection"
              />
            </label>
            <label>
              Authentication Scheme
              <select name="auth_scheme" value={form.auth_scheme} onChange={onChange}>
                <option value="none">none</option>
                <option value="bearer">bearer</option>
                <option value="api_key">api_key</option>
                <option value="oauth2">oauth2</option>
              </select>
            </label>
            <label className="wide">
              Endpoint URL (optional)
              <input
                name="endpoint_url"
                value={form.endpoint_url}
                onChange={onChange}
                placeholder="https://agent.example.com/receive"
              />
            </label>
            <label>
              Input Schema (JSON)
              <textarea className="code" rows="5" name="input_schema" value={form.input_schema} onChange={onChange} />
            </label>
            <label>
              Output Schema (JSON)
              <textarea className="code" rows="5" name="output_schema" value={form.output_schema} onChange={onChange} />
            </label>
          </div>
          <div className="actions-row" style={{ marginTop: 14 }}>
            <button className="primary" type="submit">Save agent</button>
            <button className="secondary" type="button" onClick={() => setShow(false)}>Cancel</button>
          </div>
        </form>
      )}

      <h2>Registered agents ({agents.length})</h2>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Language</th>
              <th>Framework</th>
              <th>Role</th>
              <th>Capabilities</th>
              <th>Auth</th>
              <th>Endpoint</th>
            </tr>
          </thead>
          <tbody>
            {agents.map((item) => (
              <tr key={item.id}>
                <td><strong>{item.name}</strong></td>
                <td>{item.language}</td>
                <td>{item.framework}</td>
                <td>{item.role || "general"}</td>
                <td>{(item.capabilities || []).join(", ") || "—"}</td>
                <td>
                  <Status tone={item.auth_scheme && item.auth_scheme !== "none" ? "good" : "neutral"}>
                    {item.auth_scheme || "none"}
                  </Status>
                </td>
                <td>{item.endpoint_url || "Internal"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
