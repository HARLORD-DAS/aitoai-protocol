import { useCallback, useEffect, useState } from "react";
import { LayoutGrid, LogOut, Menu, ShieldCheck, X } from "lucide-react";
import { AuthPages } from "./components/AuthPages";
import { BrandLogo } from "./components/BrandLogo";
import { Icon3D } from "./components/Icons3D";
import { ModuleSelector } from "./components/ModuleSelector";
import { SpreadsheetAnalytics } from "./components/SpreadsheetAnalytics";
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

const TX_NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: "dashboard" },
  { id: "transactions", label: "Transactions", icon: "transactions" },
  { id: "history", label: "Validation History", icon: "history" },
  { id: "reports", label: "Reports", icon: "reports" },
  { id: "settings", label: "Settings", icon: "settings" },
];

function Workspace({ session, onSessionExpired }) {
  const [activeModule, setActiveModule] = useState(null); // null | "transactions" | "spreadsheet"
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

  const [loadingRanges, setLoadingRanges] = useState(false);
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
    "User";

  const handleApiError = useCallback(
    (err, fallbackMsg) => {
      if (err instanceof SessionExpiredError) {
        onSessionExpired(err.message);
        return;
      }
      if (fallbackMsg) setError(err?.message || fallbackMsg);
    },
    [onSessionExpired]
  );

  useEffect(() => {
    let active = true;
    api
      .getProfile(session.access_token)
      .then((userProf) => {
        if (active && userProf) setProfile(userProf);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [session.access_token]);

  useEffect(() => {
    if (activeModule !== "transactions" || ranges.length > 0) return;
    let active = true;
    setLoadingRanges(true);
    api
      .getRanges(session.access_token)
      .then((rangeList) => {
        if (active) setRanges(rangeList);
      })
      .catch((err) => {
        if (active) handleApiError(err, "Unable to load amount ranges.");
      })
      .finally(() => {
        if (active) setLoadingRanges(false);
      });
    return () => {
      active = false;
    };
  }, [activeModule, ranges.length, session.access_token, handleApiError]);

  function openModule(mod) {
    setError("");
    setViewingReport(false);
    setMobileNavOpen(false);
    setActiveModule(mod);
    if (mod === "transactions") {
      setActiveNav("dashboard");
    }
  }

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
        handleApiError(err, "Unable to load validation reports.");
      } finally {
        setLoadingSummary(false);
      }
    } else if (navId === "settings") {
      setLoadingRules(true);
      try {
        const r = await api.getRules(session.access_token);
        setRulesData(r);
      } catch (err) {
        handleApiError(err, "Unable to load banking rules.");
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
      handleApiError(err, "Unable to load validation report.");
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
        {activeModule === "transactions" && (
          <>
            <aside className={`sidebar ${mobileNavOpen ? "sidebar-open" : ""}`}>
              <div className="sidebar-brand">
                <BrandLogo size="md" surface="navy" />
                <div>
                  <strong>NATIONAL INDIAN BANK</strong>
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

              <nav className="sidebar-nav" aria-label="Transaction Intelligence navigation">
                <button
                  type="button"
                  className="sidebar-link"
                  onClick={() => openModule(null)}
                >
                  <LayoutGrid size={20} />
                  <span>Modules</span>
                </button>
                {TX_NAV_ITEMS.map((item) => {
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
          </>
        )}

        <div className="main-column">
          <header className="topbar">
            <div className="topbar-left">
              {activeModule === "transactions" && (
                <button
                  type="button"
                  className="mobile-menu-btn"
                  onClick={() => setMobileNavOpen(true)}
                  aria-label="Open navigation menu"
                >
                  <Menu size={20} />
                </button>
              )}
              <button
                type="button"
                className="topbar-brand-btn"
                onClick={() => openModule(null)}
              >
                <BrandLogo size="sm" surface="navy" />
                <strong>NATIONAL INDIAN BANK</strong>
              </button>

              {activeModule !== null && (
                <div className="module-switcher">
                  <button
                    type="button"
                    className={`module-switch-pill ${activeModule === "transactions" ? "active" : ""}`}
                    onClick={() => openModule("transactions")}
                  >
                    Transaction Intelligence
                  </button>
                  <button
                    type="button"
                    className={`module-switch-pill ${activeModule === "spreadsheet" ? "active" : ""}`}
                    onClick={() => openModule("spreadsheet")}
                  >
                    Spreadsheet Analytics
                  </button>
                </div>
              )}
            </div>

            <div className="topbar-right">
              <div className="secure-note">
                <ShieldCheck size={15} />
                Authenticated
              </div>
              <div className="header-profile-pill">
                <Icon3D name="profile" size={24} />
                <span>{displayName}</span>
              </div>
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

            {activeModule === null && <ModuleSelector onSelectModule={openModule} />}

            {activeModule === "transactions" && (
              <>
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
              </>
            )}

            {activeModule === "spreadsheet" && (
              <SpreadsheetAnalytics
                token={session.access_token}
                onApiError={handleApiError}
              />
            )}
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
            Configure VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in frontend/.env.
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
          <h2>NATIONAL INDIAN BANK</h2>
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
