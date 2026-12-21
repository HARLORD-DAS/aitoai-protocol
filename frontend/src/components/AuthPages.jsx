import { useState } from "react";
import { ArrowRight, CheckCircle2, Eye, EyeOff, Info, LockKeyhole, Mail } from "lucide-react";
import { supabase } from "../lib/supabase";
import { BrandLogo } from "./BrandLogo";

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
  const [mode, setMode] = useState(recoveryMode ? "reset" : initialMode);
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
      setSuccessMsg(`Account created. Verification email sent to ${trimmedEmail}.`);
      setPassword("");
      setConfirmPassword("");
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
      setSuccessMsg(`Verification email re-sent to ${needsVerificationEmail}.`);
    }
    setBusy(false);
  }

  async function handleForgotPassword(e) {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const trimmedEmail = email.trim();
    if (!EMAIL_RE.test(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    setBusy(true);
    const { error: resetErr } = await supabase.auth.resetPasswordForEmail(trimmedEmail, {
      redirectTo: window.location.origin,
    });
    if (resetErr) {
      setError(resetErr.message);
    } else {
      setSuccessMsg(`Password reset instructions sent to ${trimmedEmail}.`);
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
      setSuccessMsg("Password updated.");
      if (onRecoveryDone) onRecoveryDone();
    }
    setBusy(false);
  }

  const pwPolicy = validatePasswordPolicy(password);

  return (
    <main className="auth-shell">
      <div
        className="auth-fullscreen-bg"
        style={{ backgroundImage: "url('/assets/national-indian-bank-branch.jpg')" }}
        aria-hidden="true"
      />
      <div className="auth-fullscreen-overlay" aria-hidden="true" />

      <div className="auth-layout-grid">
        <section className="auth-showcase" aria-label="National Indian Bank">
          <div className="auth-brand-center">
            <BrandLogo size="lg" surface="navy" />
            <h1>NATIONAL INDIAN BANK</h1>
          </div>
        </section>

        <section className="auth-panel">
          <div className="auth-card">
            <div className="auth-card-logo">
              <BrandLogo size="md" surface="navy" />
              <span className="auth-card-bank-name">NATIONAL INDIAN BANK</span>
            </div>

            {mode === "login" && <h2>Sign In</h2>}
            {mode === "register" && <h2>Create Account</h2>}
            {mode === "forgot" && <h2>Forgot Password</h2>}
            {mode === "reset" && <h2>Set New Password</h2>}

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
                    placeholder="name@nationalindianbank.in"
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
                      placeholder="Enter password"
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
                  New user?{" "}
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
                    placeholder="Full Name"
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
                    placeholder="name@nationalindianbank.in"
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
                      placeholder="Confirm Password"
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
                    placeholder="Enter registered email"
                    required
                    autoComplete="email"
                  />
                </label>

                <button className="primary full" type="submit" disabled={busy}>
                  {busy ? "Sending…" : "Send Reset Link"}
                  <LockKeyhole size={16} />
                </button>

                <p className="auth-switch">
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
                      placeholder="Confirm Password"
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
                  {busy ? "Updating…" : "Update Password"}
                  <ArrowRight size={16} />
                </button>
              </form>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
