import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  Boxes,
  GitBranch,
  History,
  Network,
  Radio,
  Settings,
  ShieldCheck,
  Workflow,
} from "lucide-react";

const links = [
  ["/", "Dashboard", Activity],
  ["/agents", "Agent Registry", Boxes],
  ["/generator", "Protocol Generator", GitBranch],
  ["/validator", "Protocol Validator", ShieldCheck],
  ["/compatibility", "Compatibility", Network],
  ["/simulator", "Communication Simulator", Radio],
  ["/history", "Protocol History", History],
  ["/settings", "Settings", Settings],
];

export default function AppLayout() {
  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <Workflow size={22} />
          <b>AIPG</b>
          <small>AI Protocol Generator</small>
        </div>
        <label>WORKSPACE</label>
        {links.map(([to, name, Icon]) => (
          <NavLink
            end={to === "/"}
            key={to}
            to={to}
            className={({ isActive }) => (isActive ? "active" : "")}
          >
            <Icon size={17} />
            {name}
          </NavLink>
        ))}
        <footer>AIPG Platform v2.0</footer>
      </aside>
      <main>
        <header>
          <span>Workspace / AI-to-AI Protocol Generator</span>
          <span>Gemini + TensorFlow + FastAPI</span>
        </header>
        <section>
          <Outlet />
        </section>
      </main>
    </div>
  );
}
