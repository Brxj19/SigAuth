/* ==========================================================================
   Vaultic Tier 0 Design Prototype — Interactive Controller
   Zero-dependency vanilla JS (file:// safe, strict CSP architecture reference)
   ========================================================================== */
(function () {
  "use strict";

  const stateBarEl = document.getElementById("state-bar");
  const viewRootEl = document.getElementById("view-root");
  const toastStackEl = document.getElementById("toast-stack");
  const menuToggleEl = document.getElementById("menu-toggle");
  const navBackdropEl = document.getElementById("nav-backdrop");
  const topCrumbEl = document.getElementById("top-crumb");

  const appState = {
    route: "/hosted/login",
    loginMode: "default",        // default | error | lockout | loading | enterprise-sso
    signupStep: "register",      // register | verify
    signupEmail: "priya@acme.dev",
    mfaMode: "totp",             // totp | passkey | backup | setup
    mfaShowBackupCodes: false,
    mfaError: "",
    consentMode: "agent",        // oauth | agent
    agentTtl: "1h",              // 15m | 1h | 4h | 8h
    agentScopes: {
      "repos:read": true,
      "pulls:read": true,
      "pulls:write": true,
      "ci:trigger": false,
    },
    resetStep: "request",        // request | sent | new-password | done
    resetEmail: "priya@acme.dev",
    expiredMode: "expired",      // expired | redirecting | logged-out
    errorMode: "invalid_redirect_uri", // invalid_redirect_uri | access_denied | invalid_client | server_error
    lockoutSeconds: 898,
    resendSeconds: 42,
    timers: [],
  };

  /* ---------- Inline SVG Icons (24-unit stroke, zero external icon CDN) ---------- */
  const ICONS = {
    shield: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2.5 4.5 5.8v5.7c0 5 3.2 9.2 7.5 10.5 4.3-1.3 7.5-5.5 7.5-10.5V5.8L12 2.5Z"/><path d="M9.5 12.2 11.3 14l3.5-4"/></svg>',
    lock: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
    eye: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>',
    eyeOff: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.94 17.94A10.94 10.94 0 0 1 12 19c-6.5 0-10-7-10-7a21.8 21.8 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c6.5 0 10 7 10 7a21.8 21.8 0 0 1-2.16 3.19M1 1l22 22"/></svg>',
    alert: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/></svg>',
    warn: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m10.29 3.86-8.4 14.5A2 2 0 0 0 3.6 21h16.8a2 2 0 0 0 1.71-2.64l-8.4-14.5a2 2 0 0 0-3.42 0Z"/><path d="M12 9v4M12 17h.01"/></svg>',
    check: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
    checkCircle: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>',
    info: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>',
    key: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6M15.5 7.5l3 3L22 7l-3-3"/></svg>',
    fingerprint: '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 10a2 2 0 0 0-2 2c0 1.02-.1 2.51-.26 4"/><path d="M14 13.12c0 2.38 0 6.38-1 8.88"/><path d="M17.29 21.02c.12-.6.43-2.3.5-3.02"/><path d="M2 12a10 10 0 0 1 18-6"/><path d="M2 16h.01"/><path d="M21.8 16c.2-2 .131-5.354 0-6"/><path d="M5 19.5C5.5 18 6 15 6 12a6 6 0 0 1 .34-2"/><path d="M8.65 22c.21-.66.45-1.32.57-2"/><path d="M9 6.8a6 6 0 0 1 9 5.2v2"/></svg>',
    bot: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="8" width="18" height="12" rx="3"/><path d="M12 2v6M8 14h.01M16 14h.01M9 17h6"/></svg>',
    arrowRight: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 5l7 7-7 7"/></svg>',
    copy: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
    clock: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>',
    mail: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>',
    google: '<svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true"><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53Z"/><path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82Z"/><path fill="#FBBC05" d="M5.84 14.09a7.12 7.12 0 0 1 0-4.18V7.07H2.18A11.98 11.98 0 0 0 1 12c0 1.94.46 3.77 1.18 4.93l3.66-2.84Z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.86-3c-.98.66-2.23 1.06-3.42 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23Z"/></svg>',
    github: '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.57.1.78-.25.78-.55v-2.16c-3.2.7-3.87-1.35-3.87-1.35-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.71 1.26 3.37.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.25.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.16 1.18a10.9 10.9 0 0 1 5.76 0c2.19-1.49 3.16-1.18 3.16-1.18.62 1.58.23 2.75.11 3.04.74.8 1.18 1.83 1.18 3.08 0 4.41-2.69 5.39-5.26 5.67.41.36.78 1.06.78 2.14v3.18c0 .31.21.66.79.55A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z"/></svg>',
    microsoft: '<svg width="14" height="14" viewBox="0 0 21 21" aria-hidden="true"><rect x="1" y="1" width="9" height="9" fill="#f25022"/><rect x="11" y="1" width="9" height="9" fill="#7fba00"/><rect x="1" y="11" width="9" height="9" fill="#00a4ef"/><rect x="11" y="11" width="9" height="9" fill="#ffb900"/></svg>',
    logout: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/></svg>',
  };

  /* ---------- Utilities ---------- */
  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function clearTimers() {
    while (appState.timers.length) {
      clearInterval(appState.timers.pop());
    }
  }

  function toast(message, kind) {
    const el = document.createElement("div");
    el.className = "toast " + (kind || "info");
    const icon = kind === "ok" ? ICONS.checkCircle : kind === "err" ? ICONS.alert : ICONS.info;
    el.innerHTML = `<span class="callout-icon" style="margin:0;color:var(--${kind === "ok" ? "green" : kind === "err" ? "red" : "blue"})">${icon}</span><span>${escapeHtml(message)}</span>`;
    toastStackEl.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      el.style.transition = "opacity 160ms ease, transform 160ms ease";
      setTimeout(() => el.remove(), 180);
    }, 3200);
  }

  function copyText(text, label) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        () => toast((label || "Value") + " copied to clipboard", "ok"),
        () => toast("Copied: " + text, "info")
      );
    } else {
      toast("Copied: " + text, "info");
    }
  }

  function formatMMSS(sec) {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
  }

  function evaluatePassword(pw) {
    const checks = {
      length: pw.length >= 12,
      caseMix: /[a-z]/.test(pw) && /[A-Z]/.test(pw),
      number: /\d/.test(pw),
      symbol: /[^A-Za-z0-9]/.test(pw),
    };
    const score = Object.values(checks).filter(Boolean).length;
    const labels = ["Enter a password", "Weak", "Fair", "Good", "Strong"];
    return { checks, score, label: pw.length ? labels[score] : labels[0] };
  }

  /* ---------- Hosted Page Shared Chrome (maps to backend/app/templates/base.html) ---------- */
  function hostedWrapper(innerHtml, opts) {
    const o = opts || {};
    const orgName = o.orgName || "Acme Cloud";
    const orgGlyph = o.orgGlyph || "AC";
    const issuer = o.issuer || "auth.acme.dev";
    const wide = o.wide ? " wide" : "";

    return `
      <div class="stage-host">
        <div class="stage-frame">
          <main class="auth-shell" role="main">
            <div class="auth-container${wide}">
              <div class="auth-brand-head">
                <div class="org-lockup">
                  <div class="org-emblem" aria-hidden="true">${escapeHtml(orgGlyph)}</div>
                  <span class="org-name">${escapeHtml(orgName)}</span>
                </div>
                <div class="issuer-pill" title="Verified OIDC Issuer">
                  ${ICONS.lock}
                  <span>https://${escapeHtml(issuer)}</span>
                </div>
              </div>
              ${innerHtml}
              <footer class="auth-footer">
                <div class="row" style="gap:6px">
                  <span style="color:var(--accent-2);display:inline-flex">${ICONS.shield}</span>
                  <span>Secured by <strong>Vaultic</strong></span>
                </div>
                <nav class="auth-footer-links" aria-label="Legal">
                  <a href="#/hosted/login" data-noop="Privacy policy">Privacy</a>
                  <a href="#/hosted/login" data-noop="Terms of service">Terms</a>
                  <a href="#/hosted/login" data-noop="Security &amp; status">Status</a>
                </nav>
              </footer>
            </div>
          </main>
        </div>
      </div>
    `;
  }

  function renderOtpGroup(idPrefix, isError, initialDigits) {
    const vals = (initialDigits || "").split("");
    let cells = "";
    for (let i = 0; i < 6; i++) {
      const v = vals[i] || "";
      cells += `<input type="text" class="otp-cell${v ? " filled" : ""}" id="${idPrefix}-${i}" data-otp-group="${idPrefix}" data-otp-idx="${i}" inputmode="numeric" pattern="[0-9]*" maxlength="1" autocomplete="${i === 0 ? "one-time-code" : "off"}" aria-label="Digit ${i + 1} of 6" value="${escapeHtml(v)}">`;
    }
    return `<div class="otp-group${isError ? " is-error" : ""}" role="group" aria-label="6-digit verification code">${cells}</div>`;
  }

  function renderPasswordMeter(idPrefix, pwValue) {
    const res = evaluatePassword(pwValue || "");
    const item = (met, text) => `
      <li class="${met ? "met" : ""}">
        ${met ? ICONS.check : '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="4"/></svg>'}
        <span>${text}</span>
      </li>
    `;
    return `
      <div class="pw-meter" id="${idPrefix}-meter" aria-live="polite">
        <div class="between" style="font-size:12px">
          <span class="muted">Password strength</span>
          <span class="mono" style="font-size:11.5px;color:var(--${res.score >= 4 ? "green" : res.score === 3 ? "blue" : res.score === 2 ? "amber" : res.score === 1 ? "red" : "muted"})" id="${idPrefix}-strength-lbl">${res.label}</span>
        </div>
        <div class="pw-bars" data-score="${res.score}" id="${idPrefix}-bars">
          <div class="pw-bar"><span></span></div>
          <div class="pw-bar"><span></span></div>
          <div class="pw-bar"><span></span></div>
          <div class="pw-bar"><span></span></div>
        </div>
        <ul class="pw-criteria" id="${idPrefix}-criteria">
          ${item(res.checks.length, "12+ characters")}
          ${item(res.checks.caseMix, "Upper &amp; lowercase")}
          ${item(res.checks.number, "At least 1 number")}
          ${item(res.checks.symbol, "At least 1 symbol")}
        </ul>
      </div>
    `;
  }

  /* ---------- Screen 1: Hosted Login ---------- */
  function renderLogin() {
    const m = appState.loginMode;
    document.title = "Sign in — Vaultic";

    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /authorize/login-page</span>
        <div class="seg" role="group" aria-label="Login screen state">
          <button type="button" class="${m === "default" ? "on" : ""}" data-set="loginMode:default">Default</button>
          <button type="button" class="${m === "error" ? "on" : ""}" data-set="loginMode:error">Invalid credentials</button>
          <button type="button" class="${m === "lockout" ? "on" : ""}" data-set="loginMode:lockout">Account lockout</button>
          <button type="button" class="${m === "loading" ? "on" : ""}" data-set="loginMode:loading">Loading (&gt;3s)</button>
          <button type="button" class="${m === "enterprise-sso" ? "on" : ""}" data-set="loginMode:enterprise-sso">SAML SSO org</button>
        </div>
      </div>
      <div class="row" style="gap:6px">
        <span class="pill blue">PKCE S256</span>
        <span class="pill">CSRF token</span>
      </div>
    `;

    const isError = m === "error";
    const isLockout = m === "lockout";
    const isLoading = m === "loading";
    const isSso = m === "enterprise-sso";

    let alertHtml = "";
    if (isError) {
      alertHtml = `
        <div class="callout err" role="alert" aria-live="assertive" id="login-alert">
          <span class="callout-icon">${ICONS.alert}</span>
          <div>
            <strong>Sign in failed</strong>
            <p>Invalid email or password. Check your credentials and try again.</p>
          </div>
        </div>
      `;
    } else if (isLockout) {
      alertHtml = `
        <div class="callout err" role="alert" aria-live="assertive" id="login-alert">
          <span class="callout-icon">${ICONS.lock}</span>
          <div>
            <strong>Account temporarily locked</strong>
            <p>Too many failed sign-in attempts. A security alert was sent to <code>priya@acme.dev</code>.</p>
            <div class="lockout-timer" id="lockout-clock">
              ${ICONS.clock}
              <span>Retry in ${formatMMSS(appState.lockoutSeconds)}</span>
            </div>
          </div>
        </div>
      `;
    } else if (isLoading) {
      alertHtml = `
        <div class="callout info" role="status" aria-live="polite">
          <span class="callout-icon">${ICONS.info}</span>
          <div>
            <strong>Still working…</strong>
            <p>Verifying your credentials and organization policy with <code>auth.acme.dev</code>.</p>
          </div>
        </div>
      `;
    }

    let bodyHtml = "";
    if (isSso) {
      bodyHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="auth-header">
              <h1 class="auth-title">Sign in to Northstar</h1>
              <p class="auth-subtitle">Your organization enforces single sign-on via <strong>Okta SAML 2.0</strong>.</p>
            </div>
            <div class="account-chip">
              <div class="row">
                <div class="avatar-sm">PN</div>
                <div>
                  <div style="font-size:13px;font-weight:500">priya@northstar.io</div>
                  <div class="mono muted" style="font-size:11px">Domain matched · northstar.io</div>
                </div>
              </div>
              <button type="button" class="btn ghost sm" data-set="loginMode:default">Change</button>
            </div>
            <button type="button" class="btn primary auth" id="sso-continue-btn">
              ${ICONS.shield}
              <span>Continue with Okta SAML</span>
            </button>
            <div class="callout info">
              <span class="callout-icon">${ICONS.info}</span>
              <div>
                <strong>SAML 2.0 Assertion</strong>
                <p>Signed assertion verified via Vaultic SP metadata. Redirects back to <code>RevForge Code</code>.</p>
              </div>
            </div>
          </div>
          <div class="auth-card-foot">
            Admin break-glass? <a href="#/hosted/login" class="link" data-set="loginMode:default">Sign in with local password</a>
          </div>
        </div>
      `;
    } else {
      bodyHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="auth-header">
              <h1 class="auth-title">Sign in</h1>
              <p class="auth-subtitle">Continue to <strong>RevForge Code</strong></p>
            </div>

            ${alertHtml}

            <form class="stack" id="login-form" novalidate>
              <input type="hidden" name="csrf_token" value="vlt_csrf_9a82f4e1c7b03d2a">
              <div class="field">
                <label for="login-email">Email address</label>
                <input
                  class="input auth${isError ? " is-error" : ""}"
                  id="login-email"
                  name="email"
                  type="email"
                  autocomplete="username webauthn"
                  placeholder="name@company.com"
                  value="priya@acme.dev"
                  ${isLockout || isLoading ? "disabled" : ""}
                  required
                >
              </div>

              <div class="field">
                <div class="field-head">
                  <label for="login-password">Password</label>
                  <a href="#/hosted/reset" class="link" style="font-size:12.5px">Forgot password?</a>
                </div>
                <div class="input-wrap auth${isError ? " is-error" : ""}">
                  <input
                    id="login-password"
                    name="password"
                    type="password"
                    autocomplete="current-password"
                    placeholder="Enter your password"
                    value="${isError ? "wrongpass123" : "Vaultic!2026#Secure"}"
                    ${isLockout || isLoading ? "disabled" : ""}
                    required
                  >
                  <button type="button" class="icon-btn" data-toggle-pw="login-password" aria-label="Show password" ${isLockout || isLoading ? "disabled" : ""}>
                    ${ICONS.eye}
                  </button>
                </div>
              </div>

              <label class="chk">
                <input type="checkbox" checked ${isLockout || isLoading ? "disabled" : ""}>
                <span>Keep me signed in on this device for 7 days</span>
              </label>

              <button type="submit" class="btn primary auth" ${isLockout || isLoading ? "disabled" : ""}>
                ${isLoading ? '<span class="spin" aria-hidden="true"></span><span>Signing in…</span>' : isLockout ? "Account locked" : "Sign in"}
              </button>
            </form>

            <div class="divider">or continue with</div>

            <div class="stack-sm">
              <div class="social-grid">
                <button type="button" class="btn-social" data-social="Google" ${isLoading ? "disabled" : ""}>
                  ${ICONS.google}<span>Google</span>
                </button>
                <button type="button" class="btn-social" data-social="GitHub" ${isLoading ? "disabled" : ""}>
                  ${ICONS.github}<span>GitHub</span>
                </button>
                <button type="button" class="btn-social" data-social="Microsoft" ${isLoading ? "disabled" : ""}>
                  ${ICONS.microsoft}<span>Microsoft</span>
                </button>
              </div>
              <button type="button" class="btn auth" id="login-passkey-btn" ${isLoading ? "disabled" : ""}>
                ${ICONS.key}
                <span>Sign in with a passkey</span>
              </button>
            </div>
          </div>
          <div class="auth-card-foot">
            New to Acme Cloud? <a href="#/hosted/signup" class="link">Create an account</a>
          </div>
        </div>
      `;
    }

    viewRootEl.innerHTML = hostedWrapper(bodyHtml, isSso ? { orgName: "Northstar", orgGlyph: "NS", issuer: "id.northstar.io" } : {});

    // Wire interactive login behavior
    const form = document.getElementById("login-form");
    if (form) {
      form.addEventListener("input", () => {
        if (appState.loginMode === "error") {
          const alertEl = document.getElementById("login-alert");
          if (alertEl) alertEl.remove();
          form.querySelectorAll(".is-error").forEach((el) => el.classList.remove("is-error"));
        }
      });
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const email = document.getElementById("login-email").value.trim();
        const pw = document.getElementById("login-password").value;
        if (!email || !pw) {
          appState.loginMode = "error";
          render();
          return;
        }
        toast("Credentials verified — prompting MFA challenge", "ok");
        location.hash = "#/hosted/mfa";
      });
    }

    const passkeyBtn = document.getElementById("login-passkey-btn");
    if (passkeyBtn) {
      passkeyBtn.addEventListener("click", () => {
        appState.mfaMode = "passkey";
        toast("Opening WebAuthn passkey prompt", "info");
        location.hash = "#/hosted/mfa";
      });
    }

    const ssoBtn = document.getElementById("sso-continue-btn");
    if (ssoBtn) {
      ssoBtn.addEventListener("click", () => {
        appState.expiredMode = "redirecting";
        toast("Redirecting to Okta SAML 2.0 IdP", "info");
        location.hash = "#/hosted/expired";
      });
    }

    viewRootEl.querySelectorAll("[data-social]").forEach((btn) => {
      btn.addEventListener("click", () => {
        toast("Starting OAuth 2.1 + PKCE flow with " + btn.dataset.social, "info");
      });
    });

    if (isLockout) {
      const id = setInterval(() => {
        appState.lockoutSeconds = Math.max(0, appState.lockoutSeconds - 1);
        const clk = document.getElementById("lockout-clock");
        if (clk) clk.innerHTML = `${ICONS.clock}<span>Retry in ${formatMMSS(appState.lockoutSeconds)}</span>`;
      }, 1000);
      appState.timers.push(id);
    }
  }

  /* ---------- Screen 2: Hosted Signup & Email Verification ---------- */
  function renderSignup() {
    const step = appState.signupStep;
    document.title = step === "verify" ? "Verify your email — Vaultic" : "Create account — Vaultic";

    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /authorize/signup</span>
        <div class="seg" role="group" aria-label="Signup step">
          <button type="button" class="${step === "register" ? "on" : ""}" data-set="signupStep:register">1. Registration form</button>
          <button type="button" class="${step === "verify" ? "on" : ""}" data-set="signupStep:verify">2. Email verification</button>
        </div>
      </div>
      <div class="row" style="gap:6px">
        <span class="pill green">bcrypt-12</span>
        <span class="pill">HIBP k-anonymity</span>
      </div>
    `;

    let cardHtml = "";
    if (step === "register") {
      const demoPw = "Vaultic!2026#Key";
      cardHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="auth-header">
              <h1 class="auth-title">Create your account</h1>
              <p class="auth-subtitle">Join <strong>Acme Cloud</strong> to access RevForge Code and workspace apps.</p>
            </div>

            <div class="social-grid">
              <button type="button" class="btn-social" data-social="Google">${ICONS.google}<span>Google</span></button>
              <button type="button" class="btn-social" data-social="GitHub">${ICONS.github}<span>GitHub</span></button>
              <button type="button" class="btn-social" data-social="Microsoft">${ICONS.microsoft}<span>Microsoft</span></button>
            </div>

            <div class="divider">or sign up with email</div>

            <form class="stack" id="signup-form" novalidate>
              <div class="field">
                <label for="signup-name">Full name</label>
                <input class="input auth" id="signup-name" type="text" autocomplete="name" placeholder="Priya Nair" value="Priya Nair" required>
              </div>

              <div class="field">
                <label for="signup-email">Work email</label>
                <input class="input auth" id="signup-email" type="email" autocomplete="email" placeholder="name@company.com" value="${escapeHtml(appState.signupEmail)}" required>
              </div>

              <div class="field">
                <div class="field-head">
                  <label for="signup-pw">Password</label>
                  <span class="pill green" style="height:19px;font-size:10.5px">Breach-checked</span>
                </div>
                <div class="input-wrap auth">
                  <input id="signup-pw" type="password" autocomplete="new-password" placeholder="At least 12 characters" value="${demoPw}" required>
                  <button type="button" class="icon-btn" data-toggle-pw="signup-pw" aria-label="Show password">${ICONS.eye}</button>
                </div>
                ${renderPasswordMeter("signup", demoPw)}
              </div>

              <label class="chk">
                <input type="checkbox" id="signup-terms" checked required>
                <span>I agree to the <a href="#/hosted/signup" class="link" data-noop="Terms of service">Terms of Service</a> and <a href="#/hosted/signup" class="link" data-noop="Privacy policy">Privacy Policy</a>.</span>
              </label>

              <button type="submit" class="btn primary auth">Create account</button>
            </form>
          </div>
          <div class="auth-card-foot">
            Already have an account? <a href="#/hosted/login" class="link">Sign in</a>
          </div>
        </div>
      `;
    } else {
      cardHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="passkey-box" style="padding:16px">
              <div class="passkey-orb" style="width:48px;height:48px">${ICONS.mail}</div>
              <div class="auth-header" style="text-align:center">
                <h1 class="auth-title">Verify your email</h1>
                <p class="auth-subtitle">We sent a 6-digit code to <strong>${escapeHtml(appState.signupEmail)}</strong>. Enter it below to activate your account.</p>
              </div>
            </div>

            <form class="stack" id="verify-email-form" novalidate>
              <div class="field">
                <label for="verify-otp-0">Verification code</label>
                ${renderOtpGroup("verify-otp", false, "")}
                <span class="hint">Tip: paste any 6 digits (e.g. <code>482910</code>) to test auto-advance.</span>
              </div>

              <button type="submit" class="btn primary auth">Verify email &amp; continue</button>

              <div class="between" style="font-size:12.5px">
                <button type="button" class="btn ghost sm" id="resend-verify-btn" disabled>
                  Resend code (<span class="tabular mono" id="resend-countdown">${appState.resendSeconds}s</span>)
                </button>
                <button type="button" class="btn ghost sm" data-set="signupStep:register">Use another email</button>
              </div>
            </form>
          </div>
          <div class="auth-card-foot">
            Unverified accounts cannot issue tokens (deny by default).
          </div>
        </div>
      `;
    }

    viewRootEl.innerHTML = hostedWrapper(cardHtml);

    if (step === "register") {
      bindPasswordStrength("signup-pw", "signup");
      const form = document.getElementById("signup-form");
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const email = document.getElementById("signup-email").value.trim();
        const pw = document.getElementById("signup-pw").value;
        const terms = document.getElementById("signup-terms").checked;
        if (!email) return toast("Enter a valid work email", "err");
        if (evaluatePassword(pw).score < 3) return toast("Choose a stronger password meeting at least 3 criteria", "err");
        if (!terms) return toast("Accept Terms of Service to continue", "err");
        appState.signupEmail = email;
        appState.signupStep = "verify";
        appState.resendSeconds = 45;
        toast("Verification code dispatched to " + email, "ok");
        render();
      });
    } else {
      bindOtpGroup("verify-otp");
      const vForm = document.getElementById("verify-email-form");
      vForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const code = getOtpValue("verify-otp");
        if (code.length < 6) return toast("Enter all 6 verification digits", "err");
        toast("Email verified — continuing to MFA setup", "ok");
        appState.mfaMode = "setup";
        location.hash = "#/hosted/mfa";
      });
      const id = setInterval(() => {
        appState.resendSeconds = Math.max(0, appState.resendSeconds - 1);
        const btn = document.getElementById("resend-verify-btn");
        if (!btn) return;
        if (appState.resendSeconds === 0) {
          btn.disabled = false;
          btn.textContent = "Resend verification code";
          clearInterval(id);
        } else {
          const span = document.getElementById("resend-countdown");
          if (span) span.textContent = appState.resendSeconds + "s";
        }
      }, 1000);
      appState.timers.push(id);
      const rBtn = document.getElementById("resend-verify-btn");
      if (rBtn) {
        rBtn.addEventListener("click", () => {
          appState.resendSeconds = 45;
          toast("Sent a fresh 6-digit code to " + appState.signupEmail, "ok");
          render();
        });
      }
    }
  }

  /* ---------- Screen 3: Hosted MFA Challenge & Setup ---------- */
  function renderMfa() {
    const mode = appState.mfaMode;
    document.title = mode === "setup" ? "Set up two-factor authentication — Vaultic" : "Verify your identity — Vaultic";

    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">POST /authorize/mfa-submit</span>
        <div class="seg" role="group" aria-label="MFA mode">
          <button type="button" class="${mode === "totp" ? "on" : ""}" data-set="mfaMode:totp">TOTP app</button>
          <button type="button" class="${mode === "passkey" ? "on" : ""}" data-set="mfaMode:passkey">Passkey / WebAuthn</button>
          <button type="button" class="${mode === "backup" ? "on" : ""}" data-set="mfaMode:backup">Backup code</button>
          <button type="button" class="${mode === "setup" ? "on" : ""}" data-set="mfaMode:setup">First-time setup &amp; QR</button>
        </div>
      </div>
      <div class="row" style="gap:6px">
        <span class="pill accent">RFC 6238 TOTP</span>
        <span class="pill">WebAuthn L3</span>
      </div>
    `;

    const methodSwitcher = mode === "setup" ? "" : `
      <div class="seg auth-tabs" role="tablist" aria-label="MFA verification method">
        <button type="button" role="tab" aria-selected="${mode === "totp"}" class="${mode === "totp" ? "on" : ""}" data-set="mfaMode:totp">Authenticator</button>
        <button type="button" role="tab" aria-selected="${mode === "passkey"}" class="${mode === "passkey" ? "on" : ""}" data-set="mfaMode:passkey">Passkey</button>
        <button type="button" role="tab" aria-selected="${mode === "backup"}" class="${mode === "backup" ? "on" : ""}" data-set="mfaMode:backup">Recovery code</button>
      </div>
    `;

    const errBanner = appState.mfaError ? `
      <div class="callout err" role="alert" aria-live="assertive">
        <span class="callout-icon">${ICONS.alert}</span>
        <div>
          <strong>Verification failed</strong>
          <p>${escapeHtml(appState.mfaError)}</p>
        </div>
      </div>
    ` : "";

    let modeBody = "";
    if (mode === "totp") {
      modeBody = `
        <form class="stack" id="mfa-totp-form" novalidate>
          <div class="field">
            <div class="field-head">
              <label for="mfa-otp-0">6-digit authenticator code</label>
              <button type="button" class="link" style="background:none;border:0;padding:0;font-size:12px" id="mfa-fill-demo">Fill demo code</button>
            </div>
            ${renderOtpGroup("mfa-otp", Boolean(appState.mfaError), "")}
            <span class="hint">Open 1Password, Authy, or Google Authenticator. Enter <code>000000</code> to test error state.</span>
          </div>
          <label class="chk">
            <input type="checkbox" checked>
            <span>Don't ask again on this browser for 30 days</span>
          </label>
          <button type="submit" class="btn primary auth">Verify &amp; continue</button>
        </form>
      `;
    } else if (mode === "passkey") {
      modeBody = `
        <div class="stack">
          <div class="passkey-box">
            <div class="passkey-orb listening">${ICONS.fingerprint}</div>
            <div class="stack-xs" style="justify-items:center">
              <div class="h3">Touch your security key or biometric sensor</div>
              <p class="auth-subtitle">Waiting for WebAuthn assertion from <strong>MacBook Touch ID</strong> or YubiKey 5C…</p>
            </div>
            <div class="row-wrap" style="justify-content:center">
              <span class="chip-mono">rpId: auth.acme.dev</span>
              <span class="chip-mono">uv: required</span>
              <span class="chip-mono">amr: hwk+mfa</span>
            </div>
          </div>
          <button type="button" class="btn primary auth" id="passkey-sim-btn">Simulate passkey verification</button>
        </div>
      `;
    } else if (mode === "backup") {
      modeBody = `
        <form class="stack" id="mfa-backup-form" novalidate>
          <div class="field">
            <label for="backup-code-input">Single-use recovery code</label>
            <input class="input auth mono" id="backup-code-input" type="text" autocomplete="off" placeholder="XXXX-XXXX" value="" style="letter-spacing:.08em;text-transform:uppercase">
            <span class="hint">Each recovery code works once. You have <strong>7 of 8</strong> codes remaining.</span>
          </div>
          <button type="submit" class="btn primary auth">Verify recovery code</button>
        </form>
      `;
    } else if (mode === "setup") {
      if (appState.mfaShowBackupCodes) {
        const codes = ["7K4M-9P2X", "3R8V-6N1Q", "W5D2-8H9L", "B6T4-2C7Y", "9F3J-5M8K", "Q2P7-4X6R", "8L1N-3V5W", "4C9H-7D2B"];
        modeBody = `
          <div class="stack">
            <div class="callout ok">
              <span class="callout-icon">${ICONS.checkCircle}</span>
              <div>
                <strong>Authenticator app linked</strong>
                <p>Save these 8 single-use recovery codes now. They are hashed at rest and will not be shown again.</p>
              </div>
            </div>
            <div class="backup-grid">
              ${codes.map((c) => `<div class="backup-code">${c}</div>`).join("")}
            </div>
            <div class="action-row-2">
              <button type="button" class="btn auth" id="copy-backup-codes">${ICONS.copy}<span>Copy codes</span></button>
              <button type="button" class="btn primary auth" id="finish-mfa-setup">I've saved them</button>
            </div>
          </div>
        `;
      } else {
        // Pure-SVG deterministic QR graphic (HP-03: scales down to 320px without cropping)
        const qrSvg = `
          <svg viewBox="0 0 29 29" shape-rendering="crispEdges" role="img" aria-label="TOTP Authenticator QR Code">
            <rect width="29" height="29" fill="#fff"/>
            <g fill="#09090b">
              <path d="M2,2h7v7h-7zM3,3v5h5v-5zM4,4h3v3h-3z"/>
              <path d="M20,2h7v7h-7zM21,3v5h5v-5zM22,4h3v3h-3z"/>
              <path d="M2,20h7v7h-7zM3,21v5h5v-5zM4,22h3v3h-3z"/>
              <rect x="11" y="2" width="2" height="2"/><rect x="15" y="2" width="3" height="1"/><rect x="13" y="4" width="2" height="3"/>
              <rect x="17" y="4" width="1" height="4"/><rect x="11" y="7" width="3" height="2"/><rect x="15" y="8" width="2" height="2"/>
              <rect x="2" y="11" width="3" height="2"/><rect x="7" y="11" width="2" height="3"/><rect x="11" y="11" width="5" height="2"/>
              <rect x="18" y="11" width="3" height="2"/><rect x="23" y="11" width="4" height="2"/><rect x="3" y="14" width="4" height="2"/>
              <rect x="9" y="14" width="3" height="3"/><rect x="14" y="14" width="2" height="4"/><rect x="18" y="15" width="4" height="2"/>
              <rect x="24" y="14" width="3" height="3"/><rect x="2" y="17" width="2" height="2"/><rect x="6" y="17" width="3" height="2"/>
              <rect x="11" y="18" width="2" height="3"/><rect x="16" y="18" width="3" height="2"/><rect x="21" y="18" width="2" height="4"/>
              <rect x="25" y="19" width="2" height="3"/><rect x="11" y="22" width="4" height="2"/><rect x="17" y="21" width="2" height="4"/>
              <rect x="20" y="23" width="3" height="2"/><rect x="24" y="24" width="3" height="3"/><rect x="12" y="25" width="3" height="2"/>
              <rect x="16" y="26" width="2" height="1"/><rect x="20" y="26" width="2" height="1"/>
            </g>
          </svg>
        `;
        modeBody = `
          <form class="stack" id="mfa-setup-form" novalidate>
            <div class="qr-wrap">
              <div class="qr-frame">${qrSvg}</div>
              <div style="width:100%">
                <div class="muted" style="font-size:11.5px;margin-bottom:5px;text-align:center">Or enter manual setup key</div>
                <div class="copy-line">
                  <span>JBSW Y3DP EHPK 3PXP</span>
                  <button type="button" class="icon-btn sm" id="copy-totp-secret" aria-label="Copy setup key">${ICONS.copy}</button>
                </div>
              </div>
            </div>
            <div class="field">
              <label for="setup-otp-0">Confirm 6-digit code from app</label>
              ${renderOtpGroup("setup-otp", false, "")}
            </div>
            <button type="submit" class="btn primary auth">Enable two-factor auth</button>
          </form>
        `;
      }
    }

    const cardHtml = `
      <div class="auth-card">
        <div class="auth-card-body">
          <div class="auth-header">
            <h1 class="auth-title">${mode === "setup" ? "Set up two-factor auth" : "Verify your identity"}</h1>
            <p class="auth-subtitle">${mode === "setup" ? "Acme Cloud requires MFA for all workspace accounts." : "Confirm it's you before continuing to <strong>RevForge Code</strong>."}</p>
          </div>

          <div class="account-chip">
            <div class="row">
              <div class="avatar-sm">PN</div>
              <div>
                <div style="font-size:13px;font-weight:500">Priya Nair</div>
                <div class="mono muted" style="font-size:11.5px">priya@acme.dev</div>
              </div>
            </div>
            <a href="#/hosted/login" class="btn ghost sm">Switch</a>
          </div>

          ${methodSwitcher}
          ${errBanner}
          ${modeBody}
        </div>
        <div class="auth-card-foot">
          Lost access to your authenticator? <a href="#/hosted/mfa" class="link" data-set="mfaMode:backup">Use a recovery code</a>
        </div>
      </div>
    `;

    viewRootEl.innerHTML = hostedWrapper(cardHtml);

    if (mode === "totp") {
      bindOtpGroup("mfa-otp");
      const fillBtn = document.getElementById("mfa-fill-demo");
      if (fillBtn) {
        fillBtn.addEventListener("click", () => {
          setOtpValue("mfa-otp", "482910");
          appState.mfaError = "";
        });
      }
      const form = document.getElementById("mfa-totp-form");
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const code = getOtpValue("mfa-otp");
        if (code.length < 6) {
          appState.mfaError = "Enter all 6 digits from your authenticator app.";
          return render();
        }
        if (code === "000000") {
          appState.mfaError = "That code is invalid or expired. Check your device clock and try again.";
          return render();
        }
        appState.mfaError = "";
        toast("MFA verified — proceeding to consent", "ok");
        location.hash = "#/hosted/consent";
      });
    } else if (mode === "passkey") {
      const btn = document.getElementById("passkey-sim-btn");
      btn.addEventListener("click", () => {
        toast("Passkey verified (amr: hwk, user, mfa)", "ok");
        location.hash = "#/hosted/consent";
      });
    } else if (mode === "backup") {
      const form = document.getElementById("mfa-backup-form");
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const val = document.getElementById("backup-code-input").value.trim();
        if (val.length < 8) {
          appState.mfaError = "Enter a valid 8-character recovery code (e.g. 7K4M-9P2X).";
          return render();
        }
        appState.mfaError = "";
        toast("Recovery code accepted and burned (6 remaining)", "ok");
        location.hash = "#/hosted/consent";
      });
    } else if (mode === "setup") {
      if (appState.mfaShowBackupCodes) {
        document.getElementById("copy-backup-codes").addEventListener("click", () => {
          copyText("7K4M-9P2X\n3R8V-6N1Q\nW5D2-8H9L\nB6T4-2C7Y\n9F3J-5M8K\nQ2P7-4X6R\n8L1N-3V5W\n4C9H-7D2B", "Recovery codes");
        });
        document.getElementById("finish-mfa-setup").addEventListener("click", () => {
          appState.mfaShowBackupCodes = false;
          toast("MFA enabled — continuing to consent", "ok");
          location.hash = "#/hosted/consent";
        });
      } else {
        bindOtpGroup("setup-otp");
        document.getElementById("copy-totp-secret").addEventListener("click", () => {
          copyText("JBSWY3DPEHPK3PXP", "TOTP secret");
        });
        document.getElementById("mfa-setup-form").addEventListener("submit", (e) => {
          e.preventDefault();
          appState.mfaShowBackupCodes = true;
          toast("TOTP verified — generated 8 backup recovery codes", "ok");
          render();
        });
      }
    }
  }

  /* ---------- Screen 4: Hosted Consent & AI Agent Delegation (HP-06 / AGENT-03) ---------- */
  function renderConsent() {
    const mode = appState.consentMode;
    document.title = mode === "agent" ? "Authorize AI agent delegation — Vaultic" : "Authorize application — Vaultic";

    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /authorize/consent</span>
        <div class="seg" role="group" aria-label="Consent screen mode">
          <button type="button" class="${mode === "oauth" ? "on" : ""}" data-set="consentMode:oauth">OAuth 2.1 app consent</button>
          <button type="button" class="${mode === "agent" ? "on" : ""}" data-set="consentMode:agent">AI agent delegation (RFC 8693)</button>
        </div>
      </div>
      <div class="row" style="gap:6px">
        ${mode === "agent" ? '<span class="pill agent">act claim · depth 1</span><span class="pill amber">non-refreshable</span>' : '<span class="pill blue">OIDC Core</span><span class="pill">1-yr consent</span>'}
      </div>
    `;

    let cardHtml = "";
    if (mode === "oauth") {
      cardHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="auth-header">
              <div class="row" style="gap:8px;margin-bottom:2px">
                <span class="pill blue">OAuth 2.1 · PKCE</span>
                <span class="pill green"><span class="dot"></span>Verified app</span>
              </div>
              <h1 class="auth-title">Authorize RevForge Code</h1>
              <p class="auth-subtitle"><strong>RevForge Code</strong> wants to access your <strong>Acme Cloud</strong> account.</p>
            </div>

            <div class="consent-entities">
              <div class="entity-badge">
                <div class="entity-icon user">PN</div>
                <div style="min-width:0">
                  <div class="entity-label">Priya Nair</div>
                  <div class="entity-sub">priya@acme.dev</div>
                </div>
              </div>
              <span class="muted" aria-hidden="true">${ICONS.arrowRight}</span>
              <div class="entity-badge">
                <div class="entity-icon">RF</div>
                <div style="min-width:0">
                  <div class="entity-label">RevForge Code</div>
                  <div class="entity-sub">revforge.acme.dev</div>
                </div>
              </div>
            </div>

            <div class="stack-xs">
              <div class="between">
                <span style="font-size:12.5px;font-weight:500;color:var(--text-2)">Requested permissions</span>
                <span class="mono muted" style="font-size:11.5px">4 scopes</span>
              </div>
              <div class="scope-list">
                <div class="scope-item">
                  <span style="color:var(--green);margin-top:2px">${ICONS.check}</span>
                  <div class="scope-main">
                    <div class="scope-head"><span class="scope-name">openid profile email</span><span class="pill">Read</span></div>
                    <div class="scope-desc">Verify your identity, name, avatar, and verified email address.</div>
                  </div>
                </div>
                <div class="scope-item">
                  <span style="color:var(--green);margin-top:2px">${ICONS.check}</span>
                  <div class="scope-main">
                    <div class="scope-head"><span class="scope-name">orgs:read</span><span class="pill">Read</span></div>
                    <div class="scope-desc">View your organization memberships, groups, and assigned roles.</div>
                  </div>
                </div>
                <div class="scope-item">
                  <span style="color:var(--amber);margin-top:2px">${ICONS.warn}</span>
                  <div class="scope-main">
                    <div class="scope-head"><span class="scope-name">repos:write</span><span class="pill amber">Write</span></div>
                    <div class="scope-desc">Push changesets and create pull requests in repositories you can access.</div>
                  </div>
                </div>
              </div>
            </div>

            <p class="hint" style="font-size:12px;color:var(--muted);line-height:1.45">
              Redirect URI: <code>https://revforge.acme.dev/auth/callback</code> · Consent expires after 1 year and can be revoked anytime in Account Settings.
            </p>

            <div class="action-row-2">
              <button type="button" class="btn auth" id="consent-deny-btn">Deny</button>
              <button type="button" class="btn primary auth" id="consent-allow-btn">Allow access</button>
            </div>
          </div>
        </div>
      `;
    } else {
      const scopeDefs = [
        { key: "repos:read", risk: "Read", cls: "", desc: "Read repository files, branches, and commit history." },
        { key: "pulls:read", risk: "Read", cls: "", desc: "Inspect open pull requests, diffs, and review comments." },
        { key: "pulls:write", risk: "Write", cls: "amber", desc: "Open draft pull requests and post review comments on your behalf." },
        { key: "ci:trigger", risk: "Write", cls: "amber", desc: "Trigger CI test pipelines on feature branches (capped by agent max_scope)." },
      ];
      const granted = Object.keys(appState.agentScopes).filter((k) => appState.agentScopes[k]);
      const ttlSeconds = { "15m": 900, "1h": 3600, "4h": 14400, "8h": 28800 }[appState.agentTtl];

      cardHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="auth-header">
              <div class="row-wrap" style="gap:6px;margin-bottom:2px">
                <span class="pill agent">${ICONS.bot}<span>AI Agent Delegation</span></span>
                <span class="pill">RFC 8693</span>
                <span class="pill">Interactive</span>
              </div>
              <h1 class="auth-title">Delegate scoped access to Claude Code</h1>
              <p class="auth-subtitle">This agent will act <strong>on your behalf</strong> with attenuated permissions. All actions are audited under both your ID and the agent ID.</p>
            </div>

            <div class="consent-entities">
              <div class="entity-badge">
                <div class="entity-icon user">PN</div>
                <div style="min-width:0">
                  <div class="entity-label">Priya Nair</div>
                  <div class="entity-sub">sub: usr_01J9X</div>
                </div>
              </div>
              <span class="muted" aria-hidden="true">${ICONS.arrowRight}</span>
              <div class="entity-badge">
                <div class="entity-icon agent">${ICONS.bot}</div>
                <div style="min-width:0">
                  <div class="entity-label">Claude Code</div>
                  <div class="entity-sub">act: agent_claude_04</div>
                </div>
              </div>
            </div>

            <div class="stack-xs">
              <div class="between">
                <span style="font-size:12.5px;font-weight:500;color:var(--text-2)">Attenuated scopes <span class="muted">(user ∩ agent max_scope)</span></span>
                <span class="mono muted" style="font-size:11.5px">${granted.length}/${scopeDefs.length} selected</span>
              </div>
              <div class="scope-list">
                ${scopeDefs.map((s) => `
                  <label class="scope-item" style="cursor:pointer">
                    <input type="checkbox" class="agent-scope-cb" data-scope="${s.key}" ${appState.agentScopes[s.key] ? "checked" : ""} style="margin-top:3px;accent-color:var(--agent);width:16px;height:16px;flex-shrink:0">
                    <div class="scope-main">
                      <div class="scope-head">
                        <span class="scope-name">${s.key}</span>
                        <span class="pill ${s.cls}">${s.risk}</span>
                      </div>
                      <div class="scope-desc">${s.desc}</div>
                    </div>
                  </label>
                `).join("")}
              </div>
            </div>

            <div class="stack-xs">
              <div class="between">
                <span style="font-size:12.5px;font-weight:500;color:var(--text-2)">Delegation lifetime (max 8h)</span>
                <span class="mono" style="font-size:11.5px;color:var(--amber)">Non-refreshable</span>
              </div>
              <div class="ttl-group" role="group" aria-label="Delegation token lifetime">
                ${["15m", "1h", "4h", "8h"].map((t) => `<button type="button" class="ttl-btn${appState.agentTtl === t ? " on" : ""}" data-ttl="${t}">${t}${t === "1h" ? " · def" : ""}</button>`).join("")}
              </div>
            </div>

            <details>
              <summary class="mono muted" style="font-size:11.5px;cursor:pointer;user-select:none">Inspect issued JWT claims (RS256 · RFC 8693)</summary>
              <div class="claims-preview" style="margin-top:8px">{
  <span class="k">"sub"</span>: <span class="s">"usr_01J9X4K2M8"</span>,
  <span class="k">"act"</span>: { <span class="k">"sub"</span>: <span class="a">"agent_claude_04"</span> },
  <span class="k">"token_type"</span>: <span class="a">"delegation"</span>,
  <span class="k">"scope"</span>: <span class="s">"${escapeHtml(granted.join(" "))}"</span>,
  <span class="k">"exp_in"</span>: ${ttlSeconds},
  <span class="k">"jti"</span>: <span class="s">"dlg_94a7c2e1f0b8"</span>
}</div>
            </details>

            <div class="callout agent">
              <span class="callout-icon">${ICONS.shield}</span>
              <div>
                <strong>Strict depth-1 boundary</strong>
                <p>This agent cannot re-delegate to sub-agents, cannot refresh this token, and is rate-limited to 50% of your quota.</p>
              </div>
            </div>

            <div class="action-row-2">
              <button type="button" class="btn auth" id="consent-deny-btn">Deny</button>
              <button type="button" class="btn primary auth" id="consent-allow-btn" ${granted.length === 0 ? "disabled" : ""}>Approve for ${appState.agentTtl}</button>
            </div>
          </div>
        </div>
      `;
    }

    viewRootEl.innerHTML = hostedWrapper(cardHtml, { wide: true });

    viewRootEl.querySelectorAll(".agent-scope-cb").forEach((cb) => {
      cb.addEventListener("change", () => {
        appState.agentScopes[cb.dataset.scope] = cb.checked;
        render();
      });
    });

    viewRootEl.querySelectorAll("[data-ttl]").forEach((btn) => {
      btn.addEventListener("click", () => {
        appState.agentTtl = btn.dataset.ttl;
        render();
      });
    });

    document.getElementById("consent-deny-btn").addEventListener("click", () => {
      toast("Access denied — redirecting with error=access_denied", "err");
    });

    document.getElementById("consent-allow-btn").addEventListener("click", () => {
      appState.expiredMode = "redirecting";
      toast(mode === "agent" ? `Issued ${appState.agentTtl} RFC 8693 delegation token (audited)` : "Authorization code issued with PKCE S256", "ok");
      location.hash = "#/hosted/expired";
    });
  }

  /* ---------- Screen 5: Password Reset Flow (4 Steps) ---------- */
  function renderReset() {
    const step = appState.resetStep;
    const stepIndex = { request: 1, sent: 2, "new-password": 3, done: 4 }[step];
    document.title = "Reset your password — Vaultic";

    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">Hosted password reset flow</span>
        <div class="seg" role="group" aria-label="Password reset step">
          <button type="button" class="${step === "request" ? "on" : ""}" data-set="resetStep:request">1. Request</button>
          <button type="button" class="${step === "sent" ? "on" : ""}" data-set="resetStep:sent">2. Check inbox</button>
          <button type="button" class="${step === "new-password" ? "on" : ""}" data-set="resetStep:new-password">3. New password</button>
          <button type="button" class="${step === "done" ? "on" : ""}" data-set="resetStep:done">4. Complete</button>
        </div>
      </div>
      <div class="row" style="gap:6px">
        <span class="pill">15m token TTL</span>
        <span class="pill green">Anti-enumeration</span>
      </div>
    `;

    const stepper = `
      <div class="stepper" role="progressbar" aria-valuenow="${stepIndex}" aria-valuemin="1" aria-valuemax="4" aria-label="Password reset step ${stepIndex} of 4">
        ${[1, 2, 3, 4].map((n) => `<div class="step-seg ${n < stepIndex ? "done" : n === stepIndex ? "active" : ""}"></div>`).join("")}
      </div>
    `;

    let body = "";
    if (step === "request") {
      body = `
        <div class="auth-header">
          <h1 class="auth-title">Reset your password</h1>
          <p class="auth-subtitle">Enter the email associated with your account and we'll send a single-use reset link.</p>
        </div>
        <form class="stack" id="reset-req-form" novalidate>
          <div class="field">
            <label for="reset-email">Email address</label>
            <input class="input auth" id="reset-email" type="email" autocomplete="email" value="${escapeHtml(appState.resetEmail)}" placeholder="name@company.com" required>
          </div>
          <button type="submit" class="btn primary auth">Send reset link</button>
        </form>
      `;
    } else if (step === "sent") {
      body = `
        <div class="passkey-box">
          <div class="passkey-orb" style="width:50px;height:50px">${ICONS.mail}</div>
          <div class="auth-header" style="text-align:center">
            <h1 class="auth-title">Check your inbox</h1>
            <p class="auth-subtitle">If an account exists for <strong>${escapeHtml(appState.resetEmail)}</strong>, a reset link is on its way. The link expires in 15 minutes.</p>
          </div>
        </div>
        <button type="button" class="btn primary auth" data-set="resetStep:new-password">Open demo reset link</button>
        <div class="between" style="font-size:12.5px">
          <button type="button" class="btn ghost sm" id="reset-resend-btn">Resend email</button>
          <button type="button" class="btn ghost sm" data-set="resetStep:request">Try another email</button>
        </div>
      `;
    } else if (step === "new-password") {
      const sample = "NewVault!2026#Reset";
      body = `
        <div class="auth-header">
          <h1 class="auth-title">Choose a new password</h1>
          <p class="auth-subtitle">Setting a new password for <strong>${escapeHtml(appState.resetEmail)}</strong>.</p>
        </div>
        <form class="stack" id="reset-new-form" novalidate>
          <div class="field">
            <label for="reset-pw">New password</label>
            <div class="input-wrap auth">
              <input id="reset-pw" type="password" autocomplete="new-password" value="${sample}" required>
              <button type="button" class="icon-btn" data-toggle-pw="reset-pw" aria-label="Show password">${ICONS.eye}</button>
            </div>
            ${renderPasswordMeter("reset", sample)}
          </div>
          <div class="field">
            <label for="reset-pw-confirm">Confirm new password</label>
            <input class="input auth" id="reset-pw-confirm" type="password" autocomplete="new-password" value="${sample}" required>
          </div>
          <div class="callout warn">
            <span class="callout-icon">${ICONS.warn}</span>
            <div>
              <strong>Active sessions will be revoked</strong>
              <p>All existing browser sessions, refresh tokens, and derived AI agent delegation tokens will be invalidated.</p>
            </div>
          </div>
          <button type="submit" class="btn primary auth">Update password</button>
        </form>
      `;
    } else {
      body = `
        <div class="passkey-box">
          <div class="passkey-orb" style="width:52px;height:52px;border-color:var(--green-line);background:var(--green-bg);color:var(--green)">${ICONS.checkCircle}</div>
          <div class="auth-header" style="text-align:center">
            <h1 class="auth-title">Password updated</h1>
            <p class="auth-subtitle">Your password has been changed and all previous sessions were signed out. You can now sign in with your new credentials.</p>
          </div>
        </div>
        <a href="#/hosted/login" class="btn primary auth">Return to sign in</a>
      `;
    }

    const cardHtml = `
      <div class="auth-card">
        <div class="auth-card-body">
          ${stepper}
          ${body}
        </div>
        ${step !== "done" ? `<div class="auth-card-foot"><a href="#/hosted/login" class="link">Back to sign in</a></div>` : ""}
      </div>
    `;

    viewRootEl.innerHTML = hostedWrapper(cardHtml);

    if (step === "request") {
      document.getElementById("reset-req-form").addEventListener("submit", (e) => {
        e.preventDefault();
        appState.resetEmail = document.getElementById("reset-email").value.trim() || "priya@acme.dev";
        appState.resetStep = "sent";
        toast("Reset request processed (anti-enumeration response)", "info");
        render();
      });
    } else if (step === "sent") {
      document.getElementById("reset-resend-btn").addEventListener("click", () => {
        toast("Dispatched another reset link to " + appState.resetEmail, "ok");
      });
    } else if (step === "new-password") {
      bindPasswordStrength("reset-pw", "reset");
      document.getElementById("reset-new-form").addEventListener("submit", (e) => {
        e.preventDefault();
        const pw1 = document.getElementById("reset-pw").value;
        const pw2 = document.getElementById("reset-pw-confirm").value;
        if (evaluatePassword(pw1).score < 3) return toast("Choose a stronger password", "err");
        if (pw1 !== pw2) return toast("Passwords do not match", "err");
        appState.resetStep = "done";
        toast("Password updated and active sessions revoked (audited)", "ok");
        render();
      });
    }
  }

  /* ---------- Screen 6: Session Expired, Redirecting & Logged Out ---------- */
  function renderExpired() {
    const m = appState.expiredMode;
    document.title = m === "redirecting" ? "Redirecting — Vaultic" : m === "logged-out" ? "Signed out — Vaultic" : "Session expired — Vaultic";

    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">Session lifecycle &amp; interstitials</span>
        <div class="seg" role="group" aria-label="Session state">
          <button type="button" class="${m === "expired" ? "on" : ""}" data-set="expiredMode:expired">Session expired</button>
          <button type="button" class="${m === "redirecting" ? "on" : ""}" data-set="expiredMode:redirecting">Redirecting (pure CSS)</button>
          <button type="button" class="${m === "logged-out" ? "on" : ""}" data-set="expiredMode:logged-out">Signed out</button>
        </div>
      </div>
      <div class="row" style="gap:6px">
        <span class="pill green">Zero Lottie CDN (HP-07)</span>
      </div>
    `;

    let cardHtml = "";
    if (m === "expired") {
      cardHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="passkey-box">
              <div class="passkey-orb" style="width:52px;height:52px;border-color:var(--amber-line);background:var(--amber-bg);color:var(--amber)">${ICONS.clock}</div>
              <div class="auth-header" style="text-align:center">
                <h1 class="auth-title">Your session expired</h1>
                <p class="auth-subtitle">For your security, browser sessions expire after inactivity or when a refresh token rotates out.</p>
              </div>
            </div>

            <div class="callout info">
              <span class="callout-icon">${ICONS.info}</span>
              <div>
                <strong>Your place is saved</strong>
                <p>After signing in, you'll return to <code>revforge.acme.dev/r/sigma-reckitt/pulls/7</code>.</p>
              </div>
            </div>

            <div class="stack-sm">
              <a href="#/hosted/login" class="btn primary auth">Sign in again as priya@acme.dev</a>
              <a href="#/hosted/login" class="btn auth">Use a different account</a>
            </div>
          </div>
          <div class="auth-card-foot">
            Refresh token rotation · jti <code>rt_84c1…9a2f</code> expired
          </div>
        </div>
      `;
    } else if (m === "redirecting") {
      cardHtml = `
        <div class="auth-card">
          <div class="auth-card-body" style="text-align:center;padding:32px 24px">
            <div class="redirect-ring" role="status" aria-label="Redirecting"></div>
            <div class="auth-header" style="text-align:center">
              <h1 class="auth-title">Redirecting to RevForge Code</h1>
              <p class="auth-subtitle">Exchanging authorization code with PKCE <code>S256</code> verification…</p>
            </div>
            <div class="row-wrap" style="justify-content:center">
              <span class="pill green"><span class="dot"></span>Authenticated</span>
              <span class="chip-mono">state: st_94b1e7</span>
            </div>
            <p class="hint" style="font-size:12px;color:var(--muted)">
              Not redirected automatically? <a href="#/hosted/login" class="link">Continue manually</a>
            </p>
          </div>
        </div>
      `;
    } else {
      cardHtml = `
        <div class="auth-card">
          <div class="auth-card-body">
            <div class="passkey-box">
              <div class="passkey-orb" style="width:52px;height:52px;border-color:var(--green-line);background:var(--green-bg);color:var(--green)">${ICONS.logout}</div>
              <div class="auth-header" style="text-align:center">
                <h1 class="auth-title">You've been signed out</h1>
                <p class="auth-subtitle">Your browser SSO cookie and active refresh token family for <strong>Acme Cloud</strong> have been revoked.</p>
              </div>
            </div>
            <div class="callout ok">
              <span class="callout-icon">${ICONS.checkCircle}</span>
              <div>
                <strong>Session cleared</strong>
                <p>Cookie <code>__Host-vaultic_sso</code> removed. Close shared browser windows for maximum security.</p>
              </div>
            </div>
            <a href="#/hosted/login" class="btn primary auth">Sign in again</a>
          </div>
        </div>
      `;
    }

    viewRootEl.innerHTML = hostedWrapper(cardHtml);
  }

  /* ---------- Screen 7: Design System & UI Kit (#/ui) ---------- */
  function renderUiKit() {
    document.title = "Design System & UI Kit — Vaultic";
    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">Vaultic Design System v0.1</span>
        <span class="pill accent">Dark-first</span>
        <span class="pill">IBM Plex Sans + Mono</span>
        <span class="pill green">WCAG 2.1 AA</span>
      </div>
      <a href="#/hosted/login" class="btn primary sm">Open hosted auth pages ${ICONS.arrowRight}</a>
    `;

    const swatches = [
      { name: "--bg", hex: "#000000", desc: "Canvas backdrop", bg: "var(--bg)" },
      { name: "--raised", hex: "#060606", desc: "Inputs & recessed wells", bg: "var(--raised)" },
      { name: "--surface", hex: "#0b0b0b", desc: "Auth & admin cards", bg: "var(--surface)" },
      { name: "--surface-2", hex: "#121212", desc: "Chips & active nav", bg: "var(--surface-2)" },
      { name: "--border / -2", hex: "#1f1f1f / #2c2c2c", desc: "Hairlines & controls", bg: "var(--border-2)" },
      { name: "--accent", hex: "#10b981", desc: "Vaultic Emerald CTA", bg: "var(--accent)" },
      { name: "--green", hex: "#34d399", desc: "Verified / strong", bg: "var(--green)" },
      { name: "--blue", hex: "#58a6ff", desc: "OIDC / info metadata", bg: "var(--blue)" },
      { name: "--amber", hex: "#e3b341", desc: "Warn / write scope", bg: "var(--amber)" },
      { name: "--red", hex: "#f85149", desc: "Error / lockout / revoke", bg: "var(--red)" },
      { name: "--agent", hex: "#c084fc", desc: "AI Agent (RFC 8693 act)", bg: "var(--agent)" },
    ];

    viewRootEl.innerHTML = `
      <div class="doc-page">
        <div class="stack-xs">
          <div class="row-wrap">
            <span class="pill accent">Tier 0 Foundation</span>
            <span class="pill">tokens.css</span>
            <span class="pill">primitives.css</span>
            <span class="pill">hosted-auth.css</span>
          </div>
          <h1 class="h1" style="font-size:26px">Vaultic Design System &amp; UI Kit</h1>
          <p class="lead" style="max-width:70ch">
            Dark-first, cryptographic identity interface tokens built for strict-CSP Jinja2 SSR hosted auth pages and the React 18 admin console.
          </p>
        </div>

        <section class="stack">
          <div class="between">
            <h2 class="h2">Color tokens</h2>
            <span class="mono muted" style="font-size:12px">All text pairs exceed 4.5:1 WCAG AA</span>
          </div>
          <div class="swatch-grid">
            ${swatches.map((s) => `
              <div class="swatch">
                <div class="swatch-color" style="background:${s.bg}"></div>
                <div class="swatch-meta">
                  <span class="swatch-name">${s.name}</span>
                  <span class="swatch-hex">${s.hex}</span>
                  <span class="muted" style="font-size:11.5px;margin-top:2px">${s.desc}</span>
                </div>
              </div>
            `).join("")}
          </div>
        </section>

        <section class="kit-grid">
          <div class="card">
            <div class="card-h"><h3 class="h3">Typography (IBM Plex Sans + Mono)</h3><span class="chip-mono">Sentence case</span></div>
            <div class="card-b stack">
              <div><div class="h1">Auth that ships with orgs, roles, and SSO</div><div class="muted" style="font-size:12px">h1 · 22px / 600 · -0.02em</div></div>
              <div><div class="h2">Verify your identity before continuing</div><div class="muted" style="font-size:12px">h2 · 16px / 600 · -0.01em</div></div>
              <div><div class="lead">Plain, calm, specific copy. Errors state what happened and how to fix it without leaking internal state.</div><div class="muted" style="font-size:12px">body · 14px / 1.5</div></div>
              <div class="copy-line">
                <span>sub: usr_01J9X4K2 · act: agent_claude_04 · RS256</span>
                <button type="button" class="icon-btn sm" id="ui-copy-demo" aria-label="Copy example">${ICONS.copy}</button>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-h"><h3 class="h3">Buttons &amp; press states</h3><span class="chip-mono">scale(0.98) · 120ms</span></div>
            <div class="card-b stack">
              <div class="row-wrap">
                <button type="button" class="btn primary" data-toast-demo="Primary CTA clicked|ok">Sign in</button>
                <button type="button" class="btn" data-toast-demo="Secondary action|info">Cancel</button>
                <button type="button" class="btn ghost">Ghost</button>
                <button type="button" class="btn danger" data-toast-demo="Revocation dialog triggered|err">Revoke token</button>
                <button type="button" class="btn danger-solid">Delete org</button>
              </div>
              <div class="row-wrap">
                <button type="button" class="btn primary sm">Small primary</button>
                <button type="button" class="btn primary" disabled><span class="spin" aria-hidden="true"></span><span>Signing in…</span></button>
                <button type="button" class="btn" disabled>Disabled</button>
              </div>
              <button type="button" class="btn primary auth" data-toast-demo="44px WCAG 2.5.5 touch target|ok">44px Hosted Auth Button</button>
            </div>
          </div>

          <div class="card">
            <div class="card-h"><h3 class="h3">Inputs, OTP &amp; password meter</h3><span class="chip-mono">Interactive</span></div>
            <div class="card-b stack">
              <div class="field">
                <label for="kit-email">Email (error state)</label>
                <input class="input is-error" id="kit-email" type="email" value="not-an-email">
                <span class="err-msg" role="alert">${ICONS.alert}<span>Enter a valid work email address.</span></span>
              </div>
              <div class="field">
                <label for="kit-otp-0">6-digit TOTP input</label>
                ${renderOtpGroup("kit-otp", false, "482")}
              </div>
              <div class="field">
                <label for="kit-pw">Live password strength</label>
                <input class="input" id="kit-pw" type="text" value="Vaultic!2026" placeholder="Type to test criteria…">
                ${renderPasswordMeter("kit", "Vaultic!2026")}
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-h"><h3 class="h3">Pills, badges &amp; callouts</h3><span class="chip-mono">Status + text</span></div>
            <div class="card-b stack">
              <div class="row-wrap">
                <span class="pill green"><span class="dot"></span>Verified</span>
                <span class="pill blue">OIDC Core</span>
                <span class="pill amber">Write scope</span>
                <span class="pill red">Locked out</span>
                <span class="pill agent">${ICONS.bot}<span>Agent delegation</span></span>
                <span class="chip-mono">jti: dlg_94a7c2</span>
              </div>
              <div class="callout ok"><span class="callout-icon">${ICONS.checkCircle}</span><div><strong>MFA enabled</strong><p>Recovery codes stored hashed with bcrypt-12.</p></div></div>
              <div class="callout warn"><span class="callout-icon">${ICONS.warn}</span><div><strong>Expiring delegation</strong><p>Non-refreshable token expires in 42 minutes.</p></div></div>
              <div class="callout err"><span class="callout-icon">${ICONS.alert}</span><div><strong>Invalid credentials</strong><p>Generic error prevents account enumeration.</p></div></div>
              <div class="callout agent"><span class="callout-icon">${ICONS.bot}</span><div><strong>RFC 8693 actor claim</strong><p>Scoped to intersection of human permissions and agent max_scope.</p></div></div>
            </div>
          </div>
        </section>
      </div>
    `;

    bindOtpGroup("kit-otp");
    bindPasswordStrength("kit-pw", "kit");
    document.getElementById("ui-copy-demo").addEventListener("click", () => {
      copyText("sub: usr_01J9X4K2 · act: agent_claude_04 · RS256", "Token summary");
    });
    viewRootEl.querySelectorAll("[data-toast-demo]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [msg, kind] = btn.dataset.toastDemo.split("|");
        toast(msg, kind);
      });
    });
  }

  /* ---------- Screen 8: Screens & Spec Map (#/map) ---------- */
  function renderSpecMap() {
    document.title = "Screens & Spec Map — Vaultic";
    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">Tier 0–3 Screen ↔ Spec &amp; API Contract</span>
      </div>
      <span class="pill green">19 / 19 screens built</span>
    `;

    const rows = [
      ["Login", "#/hosted/login", "Hosted (Jinja2 SSR)", "GET /authorize/login-page · POST /authorize/submit", "HP-01–05, SEC-01, REB-04", "ready"],
      ["Signup & email verify", "#/hosted/signup", "Hosted (Jinja2 SSR)", "POST /api/v1/auth/signup · /verify-email", "HP-02–04, SEC-03", "ready"],
      ["MFA challenge & setup", "#/hosted/mfa", "Hosted (Jinja2 SSR)", "POST /authorize/mfa-submit · WebAuthn L3", "HP-02–03, PASSKEY", "ready"],
      ["Consent & AI delegation", "#/hosted/consent", "Hosted (Jinja2 SSR)", "GET/POST /authorize/consent · RFC 8693", "HP-06, OIDC-02, AGENT-03", "ready"],
      ["Password reset flow", "#/hosted/reset", "Hosted (Jinja2 SSR)", "POST /auth/password-reset/request & confirm", "HP-02–04, SEC-03", "ready"],
      ["Session expired & transitions", "#/hosted/expired", "Hosted (Jinja2 SSR)", "GET /logout · redirect interstitial", "HP-07 (zero Lottie)", "ready"],
      ["Auth error page", "#/hosted/error", "Hosted (Jinja2 SSR)", "login_error_page (OIDC/OAuth error states)", "HP-02–04, SEC-02", "ready"],
      ["Admin: Dashboard", "#/admin/dashboard", "Admin Console (React 18)", "GET /api/v1/orgs/{org}/analytics", "admin-analytics", "ready"],
      ["Admin: Users list + detail", "#/admin/users", "Admin Console (React 18)", "GET/PATCH /api/v1/users", "data-model, permission-rework", "ready"],
      ["Admin: Organizations", "#/admin/orgs", "Admin Console (React 18)", "CRUD /api/v1/organizations", "multi-tenancy, org-policies", "ready"],
      ["Admin: Applications & OIDC", "#/admin/apps", "Admin Console (React 18)", "CRUD /api/v1/applications · /.well-known/*", "oidc-compliance", "ready"],
      ["Admin: Roles, perms, groups", "#/admin/roles", "Admin Console (React 18)", "CRUD /api/v1/roles · /api/v1/groups", "permission-rework", "ready"],
      ["Admin: Security hardening", "#/admin/security", "Admin Console (React 18)", "GET /api/v1/orgs/{org}/security-config", "SEC-01–09", "ready"],
      ["Admin: Health & observability", "#/admin/health", "Admin Console (React 18)", "GET /health/ready · /health/live · logs", "OBS-01–06", "ready"],
      ["Admin: Settings", "#/admin/settings", "Admin Console (React 18)", "GET/PUT /api/v1/orgs/{org}/settings", "org-policies", "ready"],
      ["Admin: SAML connections", "#/admin/saml", "Admin Console (React 18)", "CRUD /api/v1/orgs/{org}/saml (ee/)", "saml (pysaml2)", "ready"],
      ["Admin: Branding settings", "#/admin/branding", "Admin Console (React 18)", "GET/PUT /api/v1/orgs/{org}/branding", "org-branding", "ready"],
      ["Admin: Audit log", "#/admin/audit", "Admin Console (React 18)", "GET /api/v1/audit (human vs agent filter)", "audit-export, AGENT-05", "ready"],
      ["Admin: Agent identity", "#/admin/agents", "Admin Console (React 18)", "Agent apps, max_scope, active delegations, revoke", "AGENT-01–07", "ready"],
    ];

    viewRootEl.innerHTML = `
      <div class="doc-page">
        <div class="stack-xs">
          <h1 class="h1" style="font-size:24px">Screens &amp; Spec Map</h1>
          <p class="lead">Every screen in the Vaultic prototype mapped to its rendering surface, backend route, and feature spec.</p>
        </div>

        <div class="card">
          <div class="table-wrap">
            <table class="t">
              <thead>
                <tr>
                  <th>Screen</th>
                  <th>Surface</th>
                  <th>Backend / protocol</th>
                  <th>Specs</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                ${rows.map(([name, href, surface, api, spec, status]) => `
                  <tr>
                    <td>${href !== "—" ? `<a href="${href}" class="link">${name}</a>` : `<span style="color:var(--text)">${name}</span>`}</td>
                    <td>${surface}</td>
                    <td><code>${api}</code></td>
                    <td class="mono" style="font-size:12px">${spec}</td>
                    <td>${status === "ready" ? '<span class="pill green"><span class="dot"></span>Built</span>' : '<span class="pill">Part 2</span>'}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  }

  /* ---------- Interactive Widget Binders ---------- */
  function bindOtpGroup(prefix) {
    const inputs = Array.from(document.querySelectorAll(`[data-otp-group="${prefix}"]`));
    inputs.forEach((inp, idx) => {
      inp.addEventListener("input", () => {
        const clean = inp.value.replace(/\D/g, "");
        if (clean.length > 1) {
          clean.slice(0, 6).split("").forEach((ch, k) => {
            if (inputs[k]) {
              inputs[k].value = ch;
              inputs[k].classList.add("filled");
            }
          });
          const next = inputs[Math.min(clean.length, 5)];
          if (next) next.focus();
          return;
        }
        inp.value = clean;
        inp.classList.toggle("filled", Boolean(clean));
        if (clean && inputs[idx + 1]) inputs[idx + 1].focus();
      });

      inp.addEventListener("keydown", (e) => {
        if (e.key === "Backspace" && !inp.value && inputs[idx - 1]) {
          inputs[idx - 1].focus();
          inputs[idx - 1].value = "";
          inputs[idx - 1].classList.remove("filled");
        } else if (e.key === "ArrowLeft" && inputs[idx - 1]) {
          e.preventDefault();
          inputs[idx - 1].focus();
        } else if (e.key === "ArrowRight" && inputs[idx + 1]) {
          e.preventDefault();
          inputs[idx + 1].focus();
        }
      });

      inp.addEventListener("paste", (e) => {
        const text = (e.clipboardData || window.clipboardData).getData("text").replace(/\D/g, "");
        if (!text) return;
        e.preventDefault();
        text.slice(0, 6).split("").forEach((ch, k) => {
          if (inputs[k]) {
            inputs[k].value = ch;
            inputs[k].classList.add("filled");
          }
        });
        const target = inputs[Math.min(text.length, 5)];
        if (target) target.focus();
      });
    });
  }

  function getOtpValue(prefix) {
    return Array.from(document.querySelectorAll(`[data-otp-group="${prefix}"]`)).map((i) => i.value).join("");
  }

  function setOtpValue(prefix, digits) {
    const inputs = Array.from(document.querySelectorAll(`[data-otp-group="${prefix}"]`));
    digits.split("").slice(0, 6).forEach((ch, idx) => {
      if (inputs[idx]) {
        inputs[idx].value = ch;
        inputs[idx].classList.add("filled");
      }
    });
  }

  function bindPasswordStrength(inputId, meterPrefix) {
    const inp = document.getElementById(inputId);
    if (!inp) return;
    inp.addEventListener("input", () => {
      const meter = document.getElementById(meterPrefix + "-meter");
      if (!meter) return;
      const wrapper = document.createElement("div");
      wrapper.innerHTML = renderPasswordMeter(meterPrefix, inp.value);
      meter.replaceWith(wrapper.firstElementChild);
    });
  }

  function bindCommonInteractions() {
    // State switch buttons inside state-bar or cards
    document.querySelectorAll("[data-set]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        if (btn.tagName === "A") e.preventDefault();
        const [key, val] = btn.dataset.set.split(":");
        appState[key] = val;
        if (key === "mfaMode") {
          appState.mfaError = "";
          appState.mfaShowBackupCodes = false;
        }
        render();
      });
    });

    // Password visibility toggles
    viewRootEl.querySelectorAll("[data-toggle-pw]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = document.getElementById(btn.dataset.togglePw);
        if (!target) return;
        const showing = target.type === "text";
        target.type = showing ? "password" : "text";
        btn.innerHTML = showing ? ICONS.eye : ICONS.eyeOff;
        btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      });
    });

    // Legal / demo noop links
    viewRootEl.querySelectorAll("[data-noop]").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        toast(a.dataset.noop + " (demo link)", "info");
      });
    });
  }

  /* ---------- Screen 6b: Hosted Auth Error Page (login_error_page) ---------- */
  function renderErrorPage() {
    const m = appState.errorMode;
    document.title = "Authentication error — Vaultic";

    stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">login_error_page (generic safe errors)</span>
        <div class="seg" role="group" aria-label="Auth error state">
          <button type="button" class="${m === "invalid_redirect_uri" ? "on" : ""}" data-set="errorMode:invalid_redirect_uri">invalid_redirect_uri</button>
          <button type="button" class="${m === "access_denied" ? "on" : ""}" data-set="errorMode:access_denied">access_denied</button>
          <button type="button" class="${m === "invalid_client" ? "on" : ""}" data-set="errorMode:invalid_client">invalid_client</button>
          <button type="button" class="${m === "server_error" ? "on" : ""}" data-set="errorMode:server_error">server_error</button>
        </div>
      </div>
      <span class="pill red">Zero internal stack trace</span>
    `;

    const copy = {
      invalid_redirect_uri: {
        title: "Redirect address not allowed",
        body: "The application requested a return URL that is not registered for this client. Contact your organization administrator to update the allowed redirect URIs.",
        action: "Return to sign in",
      },
      access_denied: {
        title: "Access not authorized",
        body: "Your account does not have permission to sign in to this application, or the authorization request was cancelled.",
        action: "Try another account",
      },
      invalid_client: {
        title: "Application not recognized",
        body: "The requested application identifier could not be verified for Acme Cloud. Launch sign-in again from the application.",
        action: "Return to sign in",
      },
      server_error: {
        title: "Unable to complete sign-in",
        body: "Vaultic encountered a temporary error while processing this request. Try again in a moment or share the correlation ID below with support.",
        action: "Try again",
      },
    }[m];

    const reqId = "req_01J9Z9E4K2M7";
    const cardHtml = `
      <div class="auth-card">
        <div class="auth-card-body">
          <div class="passkey-box">
            <div class="passkey-orb" style="width:52px;height:52px;border-color:var(--red-line);background:var(--red-bg);color:var(--red)">${ICONS.alert}</div>
            <div class="auth-header" style="text-align:center">
              <span class="pill red" style="margin:0 auto 6px">${escapeHtml(m)}</span>
              <h1 class="auth-title">${copy.title}</h1>
              <p class="auth-subtitle">${copy.body}</p>
            </div>
          </div>

          <div class="field">
            <span class="lbl">Support correlation ID</span>
            <div class="copy-line">
              <span>${reqId}</span>
              <button type="button" class="icon-btn sm" id="copy-err-reqid" aria-label="Copy request ID">${ICONS.copy}</button>
            </div>
          </div>

          <a href="#/hosted/login" class="btn primary auth">${copy.action}</a>
        </div>
      </div>
    `;

    viewRootEl.innerHTML = hostedWrapper(cardHtml);
    document.getElementById("copy-err-reqid").addEventListener("click", () => {
      copyText(reqId, "Request ID");
    });
  }

  /* ---------- Router & Studio Chrome Controls ---------- */
  function parseRoute() {
    const raw = (location.hash || "#/hosted/login").replace(/^#/, "");
    const valid = [
      "/ui", "/map",
      "/hosted/login", "/hosted/signup", "/hosted/mfa", "/hosted/consent", "/hosted/reset", "/hosted/expired", "/hosted/error",
      "/admin/dashboard", "/admin/users", "/admin/orgs", "/admin/apps", "/admin/roles", "/admin/security", "/admin/health", "/admin/settings",
      "/admin/saml", "/admin/branding", "/admin/audit", "/admin/agents",
    ];
    return valid.includes(raw) ? raw : "/hosted/login";
  }

  const ROUTE_LABELS = {
    "/ui": ["Foundation", "UI kit & tokens"],
    "/map": ["Foundation", "Screens & API map"],
    "/hosted/login": ["Hosted auth", "Login"],
    "/hosted/signup": ["Hosted auth", "Signup & verify"],
    "/hosted/mfa": ["Hosted auth", "MFA challenge"],
    "/hosted/consent": ["Hosted auth", "Consent & delegation"],
    "/hosted/reset": ["Hosted auth", "Password reset"],
    "/hosted/expired": ["Hosted auth", "Session & transitions"],
    "/hosted/error": ["Hosted auth", "Auth error page"],
    "/admin/dashboard": ["Admin console", "Dashboard"],
    "/admin/users": ["Admin console", "Users"],
    "/admin/orgs": ["Admin console", "Organizations"],
    "/admin/apps": ["Admin console", "Applications & OIDC"],
    "/admin/roles": ["Admin console", "Roles & groups"],
    "/admin/security": ["Admin console", "Security"],
    "/admin/health": ["Admin console", "Health & logs"],
    "/admin/settings": ["Admin console", "Settings"],
    "/admin/saml": ["Admin console", "SAML connections"],
    "/admin/branding": ["Admin console", "Branding"],
    "/admin/audit": ["Admin console", "Audit log"],
    "/admin/agents": ["Admin console", "Agent identity"],
  };

  function syncNav() {
    document.querySelectorAll(".studio-side .nav-item[data-route]").forEach((item) => {
      const active = item.dataset.route === appState.route;
      item.classList.toggle("on", active);
      if (active) item.setAttribute("aria-current", "page");
      else item.removeAttribute("aria-current");
    });

    if (topCrumbEl) {
      const [section, name] = ROUTE_LABELS[appState.route] || ["Hosted auth", "Login"];
      topCrumbEl.innerHTML = `<span class="muted">${escapeHtml(section)}</span><span class="subtle">/</span><span>${escapeHtml(name)}</span>`;
    }
  }

  function render() {
    clearTimers();
    appState.route = parseRoute();
    syncNav();

    if (appState.route.startsWith("/admin/") && window.VaulticAdmin) {
      window.VaulticAdmin.render(appState.route, {
        stateBarEl,
        viewRootEl,
        toast,
        copyText,
        escapeHtml,
        ICONS,
      });
    } else {
      switch (appState.route) {
        case "/ui": renderUiKit(); break;
        case "/map": renderSpecMap(); break;
        case "/hosted/login": renderLogin(); break;
        case "/hosted/signup": renderSignup(); break;
        case "/hosted/mfa": renderMfa(); break;
        case "/hosted/consent": renderConsent(); break;
        case "/hosted/reset": renderReset(); break;
        case "/hosted/expired": renderExpired(); break;
        case "/hosted/error": renderErrorPage(); break;
        default: renderLogin();
      }
    }

    bindCommonInteractions();
    document.getElementById("studio-scroll").scrollTop = 0;
  }

  function closeMobileNav() {
    document.body.classList.remove("nav-open");
    menuToggleEl.setAttribute("aria-expanded", "false");
  }

  menuToggleEl.addEventListener("click", () => {
    const open = document.body.classList.toggle("nav-open");
    menuToggleEl.setAttribute("aria-expanded", String(open));
  });

  navBackdropEl.addEventListener("click", closeMobileNav);
  window.addEventListener("hashchange", () => {
    closeMobileNav();
    render();
  });

  // Initial render
  if (!location.hash) location.hash = "#/hosted/login";
  render();
})();
