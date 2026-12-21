import { useState } from "react";
import { ArrowRight, CheckCircle2, Eye, EyeOff, Info, LockKeyhole, Mail, ShieldCheck } from "lucide-react";
import { supabase } from "../lib/supabase";
import { BrandLogo } from "./BrandLogo";
import { Icon3D } from "./Icons3D";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validatePasswordPolicy(pw) {
  const rules = [
    { ok: pw.length >= 8, label: "At least 8 characters" },
    { ok: /[A-Z]/.test(pw), label: "One uppercase letter" },
    { ok: /[a-z]/.test(pw), label: "One lowercase letter" },
    { ok: /\d/.test(pw), label: "One number" },
  ];
  return { valid: rules.every((r) => r.ok), rules };
}

export function AuthPages({ sessionNotice, initialMode = "login", recoveryMode = false, onRecoveryDone }) {
  const [mode, setMode] = useState(recoveryMode ? "reset" : initialMode); // "login" | "register" | "forgot" | "reset"
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [needsVerificationEmail, setNeedsVerificationEmail] = useState("");

  function switchMode(nextMode) {
    setMode(nextMode);
    setError("");
    setSuccessMsg("");
    setPassword("");
    setConfirmPassword("");
    setShowPassword(false);
    setShowConfirm(false);
  }

  async function handleSignIn(e) {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const trimmedEmail = email.trim();
    if (!EMAIL_RE.test(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    setBusy(true);
    const { error: authError } = await supabase.auth.signInWithPassword({
      email: trimmedEmail,
      password,
    });
    if (authError) {
      setError(authError.message);
    }
    setBusy(false);
  }

  async function handleRegister(e) {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    setNeedsVerificationEmail("");

    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim();

    if (trimmedName.length < 2) {
      setError("Please enter your full name (at least 2 characters).");
      return;
    }
    if (!EMAIL_RE.test(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    const policy = validatePasswordPolicy(password);
    if (!policy.valid) {
      setError("Password must be at least 8 characters and include uppercase, lowercase, and a number.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Password and Confirm Password do not match.");
      return;
    }

    setBusy(true);
    const { data, error: signUpError } = await supabase.auth.signUp({
      email: trimmedEmail,
      password,
      options: {
        emailRedirectTo: window.location.origin,
        data: {
          full_name: trimmedName,
        },
      },
    });

    if (signUpError) {
      setError(signUpError.message);
      setBusy(false);
      return;
    }

    if (data?.user && !data?.session) {
      setNeedsVerificationEmail(trimmedEmail);
      setSuccessMsg(
        `Account created for ${trimmedName}. A verification link has been sent to ${trimmedEmail}. Please verify your email before signing in.`
      );
      setPassword("");
      setConfirmPassword("");
    } else if (data?.session) {
      setSuccessMsg("Account created and authenticated. Redirecting to National Indian Bank workspace…");
    }
    setBusy(false);
  }

  async function handleResendVerification() {
    if (!needsVerificationEmail) return;
    setBusy(true);
    setError("");
    const { error: resendErr } = await supabase.auth.resend({
      type: "signup",
      email: needsVerificationEmail,
    });
    if (resendErr) {
      setError(resendErr.message);
    } else {
      setSuccessMsg(`Verification email re-sent to ${needsVerificationEmail}. Please check your inbox.`);
    }
    setBusy(false);
  }

  async function handleForgotPassword(e) {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const trimmedEmail = email.trim();
    if (!EMAIL_RE.test(trimmedEmail)) {
      setError("Please enter a valid email address to receive a password reset link.");
      return;
    }
    setBusy(true);
    const { error: resetErr } = await supabase.auth.resetPasswordForEmail(trimmedEmail, {
      redirectTo: window.location.origin,
    });
    if (resetErr) {
      setError(resetErr.message);
    } else {
      setSuccessMsg(
        `If an account exists for ${trimmedEmail}, a password reset link has been sent via Supabase Authentication.`
      );
    }
    setBusy(false);
  }

  async function handleCompleteReset(e) {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const policy = validatePasswordPolicy(password);
    if (!policy.valid) {
      setError("New password must meet all complexity requirements.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    const { error: updateErr } = await supabase.auth.updateUser({ password });
    if (updateErr) {
      setError(updateErr.message);
    } else {
      setSuccessMsg("Your password has been updated successfully.");
      if (onRecoveryDone) onRecoveryDone();
    }
    setBusy(false);
  }

  const pwPolicy = validatePasswordPolicy(password);

  return (
    <main className="auth-shell">
      <section className="auth-showcase" aria-label="National Indian Bank Identity">
        <div
          className="auth-showcase-bg"
          style={{ backgroundImage: "url('/assets/national-indian-bank-branch.jpg')" }}
        />
        <div className="auth-showcase-overlay" />
        <div className="auth-showcase-content">
          <div className="auth-brand-header">
            <BrandLogo size="lg" surface="navy" />
            <div>
              <p className="auth-eyebrow">OFFICIAL TRANSACTION INTELLIGENCE PLATFORM</p>
              <h2>NATIONAL INDIAN BANK</h2>
            </div>
          </div>

          <div className="auth-hero-copy">
            <h1>Four-Agent AI Banking Transaction Intelligence</h1>
            <p>
              Verify payment-mode limits across RBI/NPCI and configurable bank policies, inspect
              evidence-backed fraud indicators, and review consolidated independent verification reports.
            </p>
          </div>

          <div className="auth-pillars">
            <div className="auth-pillar">
              <Icon3D name="analysis" size={28} />
              <div>
                <strong>Transaction Analysis</strong>
                <span>History, baseline & context review</span>
              </div>
            </div>
            <div className="auth-pillar">
              <Icon3D name="fraud" size={28} />
              <div>
                <strong>Fraud Detection</strong>
                <span>Splitting & velocity indicator checks</span>
              </div>
            </div>
            <div className="auth-pillar">
              <Icon3D name="compliance" size={28} />
              <div>
                <strong>Banking Compliance</strong>
                <span>UPI, NEFT, IMPS, RTGS rail limits</span>
              </div>
            </div>
            <div className="auth-pillar">
              <Icon3D name="verification" size={28} />
              <div>
                <strong>Independent Verification</strong>
                <span>Cross-checked final determination</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="auth-card-logo">
            <BrandLogo size="md" surface="navy" />
            <div>
              <span className="eyebrow">NATIONAL INDIAN BANK</span>
              <span className="auth-subbrand">Transaction Intelligence Portal</span>
            </div>
          </div>

          {mode === "login" && (
            <>
              <h1>Sign in to your account</h1>
              <p className="muted">
                Access the National Indian Bank transaction review dashboard with your authorized credentials.
              </p>
            </>
          )}

          {mode === "register" && (
            <>
              <h1>Create an account</h1>
              <p className="muted">
                Register for secure access to the National Indian Bank Transaction Intelligence platform.
              </p>
            </>
          )}

          {mode === "forgot" && (
            <>
              <h1>Reset your password</h1>
              <p className="muted">
                Enter your registered email address and we will send you a secure password recovery link.
              </p>
            </>
          )}

          {mode === "reset" && (
            <>
              <h1>Set a new password</h1>
              <p className="muted">Choose a strong password to complete your account recovery.</p>
            </>
          )}

          {sessionNotice && (
            <div className="notice-banner" role="status">
              <Info size={16} />
              <span>{sessionNotice}</span>
            </div>
          )}

          {successMsg && (
            <div className="success-banner" role="status">
              <CheckCircle2 size={16} />
              <div>
                <span>{successMsg}</span>
                {needsVerificationEmail && (
                  <button
                    type="button"
                    className="inline-action-btn"
                    onClick={handleResendVerification}
                    disabled={busy}
                  >
                    <Mail size={13} />
                    Resend verification email
                  </button>
                )}
              </div>
            </div>
          )}

          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}

          {mode === "login" && (
            <form onSubmit={handleSignIn} className="login-form" noValidate>
              <label>
                Email Address
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="analyst@nationalindianbank.in"
                  required
                  autoComplete="email"
                />
              </label>

              <label>
                Password
                <div className="password-field">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    required
                    autoComplete="current-password"
                  />
                  <button
                    type="button"
                    className="pw-toggle"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </div>
              </label>

              <div className="auth-row-actions">
                <button
                  type="button"
                  className="text-link"
                  onClick={() => switchMode("forgot")}
                >
                  Forgot Password?
                </button>
              </div>

              <button className="primary full" type="submit" disabled={busy}>
                {busy ? "Signing In…" : "Sign In"}
                <ArrowRight size={16} />
              </button>

              <p className="auth-switch">
                New to National Indian Bank?{" "}
                <button type="button" className="text-link strong-link" onClick={() => switchMode("register")}>
                  Create Account
                </button>
              </p>
            </form>
          )}

          {mode === "register" && (
            <form onSubmit={handleRegister} className="login-form" noValidate>
              <label>
                Full Name
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Meena Krishnan"
                  required
                  autoComplete="name"
                />
              </label>

              <label>
                Email Address
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="meena.krishnan@nationalindianbank.in"
                  required
                  autoComplete="email"
                />
              </label>

              <label>
                Password
                <div className="password-field">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Minimum 8 characters"
                    required
                    autoComplete="new-password"
                  />
                  <button
                    type="button"
                    className="pw-toggle"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </div>
              </label>

              {password.length > 0 && (
                <ul className="pw-rules" aria-label="Password requirements">
                  {pwPolicy.rules.map((r) => (
                    <li key={r.label} className={r.ok ? "pw-ok" : "pw-pending"}>
                      {r.ok ? "✓" : "•"} {r.label}
                    </li>
                  ))}
                </ul>
              )}

              <label>
                Confirm Password
                <div className="password-field">
                  <input
                    type={showConfirm ? "text" : "password"}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter your password"
                    required
                    autoComplete="new-password"
                  />
                  <button
                    type="button"
                    className="pw-toggle"
                    onClick={() => setShowConfirm((v) => !v)}
                    aria-label={showConfirm ? "Hide confirm password" : "Show confirm password"}
                  >
                    {showConfirm ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </div>
              </label>

              <button className="primary full" type="submit" disabled={busy}>
                {busy ? "Creating Account…" : "Create Account"}
                <ArrowRight size={16} />
              </button>

              <p className="auth-switch">
                Already have an account?{" "}
                <button type="button" className="text-link strong-link" onClick={() => switchMode("login")}>
                  Sign In
                </button>
              </p>
            </form>
          )}

          {mode === "forgot" && (
            <form onSubmit={handleForgotPassword} className="login-form" noValidate>
              <label>
                Email Address
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your registered email"
                  required
                  autoComplete="email"
                />
              </label>

              <button className="primary full" type="submit" disabled={busy}>
                {busy ? "Sending Reset Link…" : "Send Password Reset Link"}
                <LockKeyhole size={16} />
              </button>

              <p className="auth-switch">
                Remembered your password?{" "}
                <button type="button" className="text-link strong-link" onClick={() => switchMode("login")}>
                  Back to Sign In
                </button>
              </p>
            </form>
          )}

          {mode === "reset" && (
            <form onSubmit={handleCompleteReset} className="login-form" noValidate>
              <label>
                New Password
                <div className="password-field">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Minimum 8 characters"
                    required
                    autoComplete="new-password"
                  />
                  <button
                    type="button"
                    className="pw-toggle"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </div>
              </label>

              <label>
                Confirm New Password
                <div className="password-field">
                  <input
                    type={showConfirm ? "text" : "password"}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter new password"
                    required
                    autoComplete="new-password"
                  />
                  <button
                    type="button"
                    className="pw-toggle"
                    onClick={() => setShowConfirm((v) => !v)}
                    aria-label={showConfirm ? "Hide confirm password" : "Show confirm password"}
                  >
                    {showConfirm ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </div>
              </label>

              <button className="primary full" type="submit" disabled={busy}>
                {busy ? "Updating Password…" : "Update Password"}
                <ArrowRight size={16} />
              </button>
            </form>
          )}

          <p className="login-foot">
            <ShieldCheck size={14} /> Protected by Supabase Authentication. Fictional demonstration data only — no live bank connections.
          </p>
        </div>
      </section>
    </main>
  );
}
