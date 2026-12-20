import { useEffect, useState } from "react";
import { Activity, ArrowRight, CheckCircle2, CircleAlert, Clock3, LogOut, ShieldCheck, WalletCards } from "lucide-react";
import { supabase, supabaseConfigured } from "./lib/supabase";
import { api } from "./services/api";

const RUNS = [
  { id: "run-1", title: "Run 1", label: "Normal transaction", description: "A routine purchase with a familiar merchant, expected amount and consistent account activity.", tone: "normal" },
  { id: "run-2", title: "Run 2", label: "Suspicious transaction", description: "A demonstration transaction with unusual amount, location and activity patterns for the agents to review.", tone: "risk" },
];

function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function signIn(event) {
    event.preventDefault(); setBusy(true); setError("");
    const { error: authError } = await supabase.auth.signInWithPassword({ email, password });
    if (authError) setError(authError.message);
    setBusy(false);
  }
  return <main className="login-wrap"><section className="login-card">
    <div className="brand-mark"><ShieldCheck size={24}/></div>
    <p className="eyebrow">AIPG · TRANSACTION INTELLIGENCE</p><h1>Welcome back</h1>
    <p className="muted">Sign in to run the two transaction demonstrations.</p>
    <form onSubmit={signIn} className="login-form">
      <label>Email address<input type="email" value={email} onChange={e=>setEmail(e.target.value)} autoComplete="username" required placeholder="you@example.com"/></label>
      <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password" required placeholder="Enter your password"/></label>
      {error && <p className="error">{error}</p>}
      <button className="primary full" disabled={busy}>{busy ? "Signing in…" : "Sign in"} <ArrowRight size={16}/></button>
    </form><p className="login-foot">Access is restricted to authorized accounts.</p>
  </section></main>;
}

function ResultPanel({ result }) {
  if (!result) return null;
  const risky = result.outcome === "review_required";
  return <section className="result-panel">
    <div className="result-heading"><div><p className="eyebrow">ANALYSIS COMPLETE</p><h2>{result.run_title} · Results</h2></div><span className={risky ? "pill pill-risk" : "pill pill-good"}>{risky ? "Review required" : "No major issues identified"}</span></div>
    <div className="outcome-card"><div className={risky ? "outcome-icon risk-icon" : "outcome-icon good-icon"}>{risky ? <CircleAlert/> : <CheckCircle2/>}</div><div><span className="muted small">OVERALL ASSESSMENT</span><h3>{result.clear_outcome.title}</h3><p>{result.clear_outcome.explanation}</p></div></div>
    <div className="result-grid">
      <article className="result-box"><h3>Clear outcome</h3><p>{result.clear_outcome.details}</p><span className="muted small">RECOMMENDED ACTION</span><p className="action-text">{result.clear_outcome.recommended_action}</p></article>
      <article className="result-box"><h3>Issues identified</h3>{result.issues?.length ? <ul>{result.issues.map((issue,i)=><li key={i}><strong>{issue.title}</strong><span>{issue.explanation}</span></li>)}</ul> : <p>No material issues were identified by the review agents.</p>}</article>
    </div>
    <div className="agents-summary"><h3>Four-agent review</h3><div className="agent-list">{(result.agents || []).map(agent=><div className="agent-row" key={agent.name}><span className="agent-dot"/><div><strong>{agent.name}</strong><p>{agent.summary}</p></div><span className="agent-status">Completed</span></div>)}</div></div>
    <p className="disclaimer">{result.disclaimer}</p>
  </section>;
}

function Workspace({ session }) {
  const [results, setResults] = useState({});
  const [running, setRunning] = useState("");
  const [error, setError] = useState("");
  async function run(id) {
    setRunning(id); setError("");
    try { const result = await api.runTransaction(id, session.access_token); setResults(current => ({ ...current, [id]: result })); }
    catch (err) { setError(err.message || "The transaction could not be analysed."); }
    finally { setRunning(""); }
  }
  async function signOut() { await supabase.auth.signOut(); }
  return <div className="app-shell">
    <header className="topbar"><div className="brand"><div className="brand-mark small-mark"><ShieldCheck size={19}/></div><div><strong>AIPG</strong><span>Transaction Intelligence</span></div></div><div className="account"><span>{session.user.email}</span><button className="logout" onClick={signOut}><LogOut size={15}/> Sign out</button></div></header>
    <main className="workspace"><div className="welcome"><div><p className="eyebrow">SECURE WORKSPACE</p><h1>Transaction analysis</h1><p className="muted">Choose one of the two prepared transactions. Four specialist agents will review it and return a clear assessment.</p></div><div className="secure-note"><ShieldCheck size={18}/> Authorized access</div></div>
      {error && <p className="error">{error}</p>}
      <div className="run-grid">{RUNS.map(item=><article className="run-card" key={item.id}><div className="run-card-top"><div className={item.tone==="risk"?"run-icon risk-icon":"run-icon"}><WalletCards size={22}/></div><span className={item.tone==="risk"?"pill pill-risk":"pill pill-neutral"}>{item.label}</span></div><p className="eyebrow">{item.title.toUpperCase()}</p><h2>{item.label}</h2><p className="muted">{item.description}</p><button className="primary full" disabled={Boolean(running)} onClick={()=>run(item.id)}>{running===item.id ? <><span className="spinner"/> Running four agents…</> : <>Run transaction <ArrowRight size={16}/></>}</button>{results[item.id] && <div className="completed"><CheckCircle2 size={15}/> Analysis completed</div>}</article>)}</div>
      {running && <div className="processing"><span className="spinner dark-spinner"/> Four agents are reviewing the transaction. This may take a moment.</div>}
      {RUNS.filter(item=>results[item.id]).map(item=><ResultPanel key={item.id} result={results[item.id]}/>)}
      <footer className="page-foot"><Clock3 size={14}/> Demonstration scenarios only. This tool does not authorize, block or execute real bank payments.</footer>
    </main>
  </div>;
}

export default function App() {
  const [session, setSession] = useState(null); const [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!supabaseConfigured) { setLoading(false); return; }
    supabase.auth.getSession().then(({ data }) => { setSession(data.session); setLoading(false); });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, nextSession) => setSession(nextSession));
    return () => listener.subscription.unsubscribe();
  }, []);
  if (!supabaseConfigured) return <main className="login-wrap"><section className="login-card"><div className="brand-mark"><ShieldCheck/></div><h1>Supabase setup required</h1><p className="muted">Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to the frontend environment before starting AIPG.</p></section></main>;
  if (loading) return <main className="login-wrap"><p className="muted">Loading secure session…</p></main>;
  return session ? <Workspace session={session}/> : <Login/>;
}
