import { useCallback, useEffect, useState } from "react";
import { Clock3, LogOut, Menu, ShieldCheck, X } from "lucide-react";
import { AuthPages } from "./components/AuthPages";
import { BrandLogo } from "./components/BrandLogo";
import { Icon3D } from "./components/Icons3D";
import { ValidationReportView } from "./components/ValidationReportView";
import {
  DashboardRangesView,
  HistoryView,
  ReportsView,
  SettingsView,
  TransactionsView,
} from "./components/WorkspaceViews";
import { supabase, supabaseConfigured } from "./lib/supabase";
import { api, SessionExpiredError } from "./services/api";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: "dashboard" },
  { id: "transactions", label: "Transactions", icon: "transactions" },
  { id: "history", label: "Validation History", icon: "history" },
  { id: "reports", label: "Reports", icon: "reports" },
  { id: "settings", label: "Settings", icon: "settings" },
];

function Workspace({ session, onSessionExpired }) {
  const [activeNav, setActiveNav] = useState("dashboard"); // "dashboard" | "transactions" | "history" | "reports" | "settings"
  const [viewingReport, setViewingReport] = useState(false);
  const [reportReturnNav, setReportReturnNav] = useState("transactions");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const [profile, setProfile] = useState(null);
  const [ranges, setRanges] = useState([]);
  const [selectedRange, setSelectedRange] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [sessionReports, setSessionReports] = useState({});
  const [activeReport, setActiveReport] = useState(null);
  const [history, setHistory] = useState([]);
  const [reportsSummary, setReportsSummary] = useState(null);
  const [rulesData, setRulesData] = useState(null);

  const [loadingRanges, setLoadingRanges] = useState(true);
  const [loadingTx, setLoadingTx] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [loadingRules, setLoadingRules] = useState(false);
  const [validatingId, setValidatingId] = useState("");
  const [error, setError] = useState("");

  const displayName =
    profile?.full_name ||
    session.user.user_metadata?.full_name ||
    session.user.email?.split("@")[0] ||
    "Authorized Analyst";

  const handleApiError = useCallback(
    (err, fallbackMsg) => {
      if (err instanceof SessionExpiredError) {
        onSessionExpired(err.message);
        return;
      }
      setError(err?.message || fallbackMsg);
    },
    [onSessionExpired]
  );

  useEffect(() => {
    let active = true;
    setLoadingRanges(true);

    Promise.all([
      api.getRanges(session.access_token),
      api.getProfile(session.access_token).catch(() => null),
    ])
      .then(([rangeList, userProf]) => {
        if (!active) return;
        setRanges(rangeList);
        if (userProf) setProfile(userProf);
      })
      .catch((err) => {
        if (active) handleApiError(err, "Unable to load National Indian Bank workspace data.");
      })
      .finally(() => {
        if (active) setLoadingRanges(false);
      });

    return () => {
      active = false;
    };
  }, [session.access_token, handleApiError]);

  async function openRange(range) {
    setError("");
    setViewingReport(false);
    setActiveNav("transactions");
    setSelectedRange(range);
    setLoadingTx(true);
    try {
      const list = range
        ? await api.getTransactions(range.id, session.access_token)
        : await api.getAllTransactions(session.access_token);
      setTransactions(list);
    } catch (err) {
      handleApiError(err, "Unable to load transactions.");
    } finally {
      setLoadingTx(false);
    }
  }

  async function handleNavSelect(navId) {
    setError("");
    setViewingReport(false);
    setMobileNavOpen(false);
    setActiveNav(navId);

    if (navId === "transactions") {
      setLoadingTx(true);
      try {
        const list = selectedRange
          ? await api.getTransactions(selectedRange.id, session.access_token)
          : await api.getAllTransactions(session.access_token);
        setTransactions(list);
      } catch (err) {
        handleApiError(err, "Unable to load transactions.");
      } finally {
        setLoadingTx(false);
      }
    } else if (navId === "history") {
      setLoadingHistory(true);
      try {
        const rows = await api.getHistory(session.access_token);
        setHistory(rows);
      } catch (err) {
        handleApiError(err, "Unable to load validation history.");
      } finally {
        setLoadingHistory(false);
      }
    } else if (navId === "reports") {
      setLoadingSummary(true);
      try {
        const sum = await api.getReportsSummary(session.access_token);
        setReportsSummary(sum);
      } catch (err) {
        handleApiError(err, "Unable to load validation reports summary.");
      } finally {
        setLoadingSummary(false);
      }
    } else if (navId === "settings") {
      setLoadingRules(true);
      try {
        const r = await api.getRules(session.access_token);
        setRulesData(r);
      } catch (err) {
        handleApiError(err, "Unable to load banking rules configuration.");
      } finally {
        setLoadingRules(false);
      }
    }
  }

  async function validateOne(txId) {
    if (validatingId) return;
    setError("");
    setValidatingId(txId);
    try {
      const report = await api.validateTransaction(txId, session.access_token);
      setSessionReports((prev) => ({ ...prev, [txId]: report }));
      setActiveReport(report);
      setReportReturnNav("transactions");
      setViewingReport(true);
    } catch (err) {
      handleApiError(err, "Transaction validation failed.");
    } finally {
      setValidatingId("");
    }
  }

  async function openSavedReport(reportId, fromNav = "history") {
    setError("");
    try {
      const report = await api.getReport(reportId, session.access_token);
      setActiveReport(report);
      setReportReturnNav(fromNav);
      setViewingReport(true);
    } catch (err) {
      handleApiError(err, "Unable to load saved validation report.");
    }
  }

  return (
    <div className="dashboard-backdrop-root">
      <div
        className="dashboard-bg-photo"
        style={{ backgroundImage: "url('/assets/national-indian-bank-branch.jpg')" }}
        aria-hidden="true"
      />
      <div className="dashboard-bg-overlay" aria-hidden="true" />

      <div className="dashboard-layout">
        <aside className={`sidebar ${mobileNavOpen ? "sidebar-open" : ""}`}>
          <div className="sidebar-brand">
            <BrandLogo size="md" surface="navy" />
            <div>
              <strong>NATIONAL INDIAN BANK</strong>
              <span>Transaction Intelligence</span>
            </div>
            <button
              type="button"
              className="mobile-close-btn"
              onClick={() => setMobileNavOpen(false)}
              aria-label="Close navigation menu"
            >
              <X size={18} />
            </button>
          </div>

          <div className="sidebar-section-label">WORKSPACE NAVIGATION</div>
          <nav className="sidebar-nav" aria-label="Dashboard navigation">
            {NAV_ITEMS.map((item) => {
              const isSelected = !viewingReport
                ? activeNav === item.id
                : reportReturnNav === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`sidebar-link ${isSelected ? "active" : ""}`}
                  onClick={() => handleNavSelect(item.id)}
                >
                  <Icon3D name={item.icon} size={24} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          <div className="sidebar-footer">
            <div className="sidebar-profile-card">
              <Icon3D name="profile" size={34} />
              <div className="sidebar-profile-info">
                <strong>{displayName}</strong>
                <span>{session.user.email}</span>
              </div>
            </div>
            <button
              type="button"
              className="sidebar-logout-btn"
              onClick={() => supabase.auth.signOut()}
            >
              <LogOut size={15} />
              Sign Out
            </button>
          </div>
        </aside>

        {mobileNavOpen && (
          <div
            className="sidebar-scrim"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
        )}

        <div className="main-column">
          <header className="topbar">
            <div className="topbar-left">
              <button
                type="button"
                className="mobile-menu-btn"
                onClick={() => setMobileNavOpen(true)}
                aria-label="Open navigation menu"
              >
                <Menu size={20} />
              </button>
              <BrandLogo size="sm" surface="navy" />
              <div className="topbar-title">
                <strong>NATIONAL INDIAN BANK</strong>
                <span>AI-Powered Banking Transaction Intelligence</span>
              </div>
            </div>

            <div className="topbar-right">
              <div className="secure-note">
                <ShieldCheck size={15} />
                Authenticated
              </div>
              <button
                type="button"
                className="header-profile-pill"
                onClick={() => handleNavSelect("settings")}
                title="View user profile and settings"
              >
                <Icon3D name="profile" size={24} />
                <span>{displayName}</span>
              </button>
              <button
                className="logout"
                type="button"
                onClick={() => supabase.auth.signOut()}
              >
                <LogOut size={15} />
                Sign Out
              </button>
            </div>
          </header>

          <main className="workspace">
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}

            {viewingReport && activeReport ? (
              <ValidationReportView
                report={activeReport}
                backLabel={
                  reportReturnNav === "history"
                    ? "Back to Validation History"
                    : reportReturnNav === "reports"
                      ? "Back to Reports"
                      : `Back to ${selectedRange?.label || "Transactions"}`
                }
                onBack={() => setViewingReport(false)}
              />
            ) : activeNav === "dashboard" ? (
              <DashboardRangesView
                ranges={ranges}
                loading={loadingRanges}
                onOpenRange={openRange}
                userName={displayName}
              />
            ) : activeNav === "transactions" ? (
              <TransactionsView
                ranges={ranges}
                selectedRange={selectedRange}
                transactions={transactions}
                loading={loadingTx}
                validatingId={validatingId}
                sessionReports={sessionReports}
                onSelectRange={openRange}
                onBackToDashboard={() => {
                  setSelectedRange(null);
                  setActiveNav("dashboard");
                }}
                onValidate={validateOne}
                onViewReport={(rep) => {
                  setActiveReport(rep);
                  setReportReturnNav("transactions");
                  setViewingReport(true);
                }}
              />
            ) : activeNav === "history" ? (
              <HistoryView
                history={history}
                loading={loadingHistory}
                onOpenReport={(id) => openSavedReport(id, "history")}
              />
            ) : activeNav === "reports" ? (
              <ReportsView
                summary={reportsSummary}
                loading={loadingSummary}
                onOpenReport={(id) => openSavedReport(id, "reports")}
              />
            ) : (
              <SettingsView
                session={session}
                profile={profile}
                rulesData={rulesData}
                loadingRules={loadingRules}
                onProfileUpdated={(newName) =>
                  setProfile((prev) => ({ ...(prev || {}), full_name: newName }))
                }
              />
            )}

            <footer className="glass-panel page-foot">
              <Clock3 size={14} />
              <span>
                NATIONAL INDIAN BANK · Fictional demonstration transactions only. This decision-support
                platform never approves, rejects, blocks, or executes real banking payments.
              </span>
            </footer>
          </main>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState("");
  const [recoveryMode, setRecoveryMode] = useState(false);

  useEffect(() => {
    if (!supabaseConfigured || !supabase) {
      setLoading(false);
      return;
    }

    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setLoading(false);
    });

    const { data: listener } = supabase.auth.onAuthStateChange((event, nextSession) => {
      setSession(nextSession);
      if (event === "PASSWORD_RECOVERY") {
        setRecoveryMode(true);
      }
      if (event === "SIGNED_IN") {
        setSessionNotice("");
      }
    });

    return () => listener.subscription.unsubscribe();
  }, []);

  const handleSessionExpired = useCallback(async (message) => {
    setSessionNotice(message || "Your session has expired. Please sign in again.");
    if (supabase) {
      await supabase.auth.signOut();
    }
    setSession(null);
  }, []);

  if (!supabaseConfigured) {
    return (
      <main className="loading-screen">
        <section className="loading-card">
          <BrandLogo size="lg" surface="navy" />
          <h1>NATIONAL INDIAN BANK</h1>
          <p className="muted">
            Supabase setup required: add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to frontend/.env.
          </p>
        </section>
      </main>
    );
  }

  if (loading) {
    return (
      <main className="loading-screen" role="status" aria-live="polite">
        <div className="loading-card">
          <BrandLogo size="lg" surface="navy" />
          <p className="eyebrow">NATIONAL INDIAN BANK</p>
          <h2>Verifying Secure Session…</h2>
          <p className="muted">Initializing four-agent banking transaction intelligence workspace.</p>
        </div>
      </main>
    );
  }

  if (recoveryMode) {
    return (
      <AuthPages
        sessionNotice={sessionNotice}
        recoveryMode
        onRecoveryDone={() => setRecoveryMode(false)}
      />
    );
  }

  return session ? (
    <Workspace session={session} onSessionExpired={handleSessionExpired} />
  ) : (
    <AuthPages sessionNotice={sessionNotice} />
  );
}
