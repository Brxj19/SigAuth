/* ==========================================================================
   Vaultic Tier 0 Prototype — Admin Console & Agent Identity Harness (Part 2)
   Screens: Dashboard, Users, Applications/OIDC, Roles/Groups, SAML (ee/),
            Branding, Audit Log, Agent Identity (RFC 8693 AGENT-01–07).
   ========================================================================== */
(function () {
  "use strict";

  const DATA = {
    org: {
      id: "org_01J8ACME99",
      slug: "acme-cloud",
      name: "Acme Cloud",
      issuer: "https://auth.acme.dev",
      plan: "Enterprise EE",
    },

    users: [
      {
        id: "usr_01J9X4K2",
        name: "Priya Nair",
        initials: "PN",
        email: "priya@acme.dev",
        role: "admin",
        status: "active",
        mfa: "Passkey + TOTP",
        verified: true,
        groups: ["Platform Eng", "Security Admins"],
        lastLogin: "4m ago",
        sessions: [
          { id: "ses_84a1", device: "Chrome 131 · macOS", ip: "103.21.58.14", created: "2h ago" },
          { id: "ses_79c4", device: "RevForge CLI · macOS", ip: "103.21.58.14", created: "1d ago" },
        ],
      },
      {
        id: "usr_01J9M7Q1",
        name: "Arjun Mehta",
        initials: "AM",
        email: "arjun@acme.dev",
        role: "manager",
        status: "active",
        mfa: "TOTP",
        verified: true,
        groups: ["Platform Eng", "Release Leads"],
        lastLogin: "22m ago",
        sessions: [{ id: "ses_61b2", device: "Safari 18 · macOS", ip: "49.36.112.9", created: "5h ago" }],
      },
      {
        id: "usr_01J9B2W8",
        name: "Elena Rostova",
        initials: "ER",
        email: "elena@acme.dev",
        role: "member",
        status: "active",
        mfa: "Passkey",
        verified: true,
        groups: ["Frontend Guild"],
        lastLogin: "1h ago",
        sessions: [{ id: "ses_55e9", device: "Firefox 132 · Linux", ip: "185.44.19.82", created: "1h ago" }],
      },
      {
        id: "usr_01J9C8T4",
        name: "Marcus Chen",
        initials: "MC",
        email: "marcus@acme.dev",
        role: "member",
        status: "locked",
        mfa: "TOTP",
        verified: true,
        groups: ["Support Ops"],
        lastLogin: "Locked (5 fails)",
        sessions: [],
      },
      {
        id: "usr_01J9D3N5",
        name: "Sana Kapoor",
        initials: "SK",
        email: "sana@acme.dev",
        role: "viewer",
        status: "unverified",
        mfa: "None",
        verified: false,
        groups: ["Auditors"],
        lastLogin: "Invite pending",
        sessions: [],
      },
      {
        id: "usr_01J9F1P0",
        name: "David Kim",
        initials: "DK",
        email: "david@acme.dev",
        role: "member",
        status: "inactive",
        mfa: "TOTP",
        verified: true,
        groups: ["Platform Eng"],
        lastLogin: "38d ago",
        sessions: [],
      },
    ],

    apps: [
      {
        id: "app_revforge_01",
        name: "RevForge Code",
        glyph: "RF",
        type: "web",
        clientId: "vlt_cli_rf92a8e4c1b7",
        secretPreview: "vlt_sec_••••••••••••9f2a",
        firstParty: true,
        pkceRequired: true,
        explicitRoleMappings: true,
        redirectUris: ["https://revforge.acme.dev/auth/callback", "http://localhost:5173/auth/callback"],
        grants: ["authorization_code", "refresh_token"],
        scopes: ["openid", "profile", "email", "orgs:read", "repos:write"],
        groups: ["Platform Eng", "Frontend Guild", "Release Leads"],
        activeUsers: 1842,
      },
      {
        id: "app_admin_02",
        name: "Acme Billing Portal",
        glyph: "BP",
        type: "spa",
        clientId: "vlt_cli_bp44d1f0e8a2",
        secretPreview: "Public client (PKCE only)",
        firstParty: false,
        pkceRequired: true,
        explicitRoleMappings: false,
        redirectUris: ["https://billing.acme.dev/callback"],
        grants: ["authorization_code", "refresh_token"],
        scopes: ["openid", "profile", "email", "billing:read"],
        groups: ["Security Admins", "Support Ops"],
        activeUsers: 412,
      },
      {
        id: "app_scim_sync_03",
        name: "Telemetry Ingest Worker",
        glyph: "TW",
        type: "m2m",
        clientId: "vlt_cli_tw77c9a0b3e5",
        secretPreview: "vlt_sec_••••••••••••3d1c",
        firstParty: true,
        pkceRequired: false,
        explicitRoleMappings: true,
        redirectUris: [],
        grants: ["client_credentials"],
        scopes: ["audit:read", "metrics:write"],
        groups: [],
        activeUsers: 0,
      },
      {
        id: "agent_claude_04",
        name: "Claude Code Agent",
        glyph: "AI",
        type: "agent",
        clientId: "agent_claude_04",
        secretPreview: "vlt_sec_••••••••••••8a4f",
        firstParty: false,
        pkceRequired: true,
        explicitRoleMappings: true,
        redirectUris: ["http://127.0.0.1:41920/callback"],
        grants: ["urn:ietf:params:oauth:grant-type:token-exchange"],
        scopes: ["repos:read", "pulls:read", "pulls:write", "ci:trigger"],
        groups: ["Platform Eng"],
        activeUsers: 128,
      },
    ],

    samlConnections: [
      {
        id: "saml_okta_01",
        name: "Okta Workforce SSO",
        provider: "Okta",
        status: "active",
        domains: ["acme.dev", "acme-corp.com"],
        entityId: "https://auth.acme.dev/saml/sp/org_01J8ACME99",
        acsUrl: "https://auth.acme.dev/saml/acs/saml_okta_01",
        certDaysLeft: 214,
        certFingerprint: "SHA256:9F:3A:81:C2:E4:7B:0D:11:A9:5E",
        jitProvisioning: true,
        defaultGroup: "Platform Eng",
        enforced: true,
        signIns30d: 9420,
      },
      {
        id: "saml_entra_02",
        name: "Microsoft Entra ID (EU)",
        provider: "Entra ID",
        status: "expiring",
        domains: ["eu.acme.dev"],
        entityId: "https://auth.acme.dev/saml/sp/org_01J8ACME99",
        acsUrl: "https://auth.acme.dev/saml/acs/saml_entra_02",
        certDaysLeft: 18,
        certFingerprint: "SHA256:4B:12:D9:0F:6E:3C:88:7A:21:04",
        jitProvisioning: true,
        defaultGroup: "Support Ops",
        enforced: false,
        signIns30d: 1890,
      },
    ],

    agents: [
      {
        id: "agent_claude_04",
        name: "Claude Code Agent",
        trustLevel: "interactive",
        maxScope: ["repos:read", "pulls:read", "pulls:write", "ci:trigger"],
        rateLimitPct: 50,
        maxTtlHours: 8,
        activeTokens: 3,
        status: "active",
      },
      {
        id: "agent_ci_triage_09",
        name: "CI Triage Bot",
        trustLevel: "background",
        maxScope: ["repos:read", "pulls:read", "ci:read"],
        rateLimitPct: 50,
        maxTtlHours: 4,
        activeTokens: 2,
        status: "active",
      },
      {
        id: "agent_docs_sync_12",
        name: "Docs Sync Assistant",
        trustLevel: "interactive",
        maxScope: ["repos:read", "docs:write"],
        rateLimitPct: 40,
        maxTtlHours: 2,
        activeTokens: 0,
        status: "paused",
      },
    ],

    delegations: [
      {
        jti: "dlg_94a7c2e1f0b8",
        userId: "usr_01J9X4K2",
        userEmail: "priya@acme.dev",
        agentId: "agent_claude_04",
        agentName: "Claude Code Agent",
        scopes: ["repos:read", "pulls:read", "pulls:write"],
        issuedAt: "18m ago",
        expiresIn: "42m left",
        ttlCap: "1h",
        reqUsed: 142,
        reqCap: 300,
      },
      {
        jti: "dlg_71b3e9a4c2d5",
        userId: "usr_01J9M7Q1",
        userEmail: "arjun@acme.dev",
        agentId: "agent_claude_04",
        agentName: "Claude Code Agent",
        scopes: ["repos:read", "pulls:read"],
        issuedAt: "1h ago",
        expiresIn: "2h 55m left",
        ttlCap: "4h",
        reqUsed: 84,
        reqCap: 300,
      },
      {
        jti: "dlg_52f8a1d7e3c0",
        userId: "usr_01J9B2W8",
        userEmail: "elena@acme.dev",
        agentId: "agent_ci_triage_09",
        agentName: "CI Triage Bot",
        scopes: ["repos:read", "ci:read"],
        issuedAt: "9m ago",
        expiresIn: "3h 51m left",
        ttlCap: "4h",
        reqUsed: 27,
        reqCap: 300,
      },
    ],

    auditEvents: [
      {
        id: "evt_01J9Z8A1",
        time: "2m ago",
        action: "token.delegation.issued",
        actorType: "agent",
        actorEmail: "priya@acme.dev",
        agentId: "agent_claude_04",
        jti: "dlg_94a7c2e1f0b8",
        severity: "info",
        ip: "103.21.58.14",
        summary: "Issued 1h non-refreshable RFC 8693 delegation token for Claude Code Agent",
      },
      {
        id: "evt_01J9Z7F4",
        time: "8m ago",
        action: "auth.login.lockout",
        actorType: "human",
        actorEmail: "marcus@acme.dev",
        agentId: null,
        jti: null,
        severity: "err",
        ip: "203.0.113.44",
        summary: "Account locked for 15 minutes after 5 failed password attempts; alert dispatched",
      },
      {
        id: "evt_01J9Z6C9",
        time: "19m ago",
        action: "pulls.comment.created",
        actorType: "agent",
        actorEmail: "arjun@acme.dev",
        agentId: "agent_claude_04",
        jti: "dlg_71b3e9a4c2d5",
        severity: "info",
        ip: "49.36.112.9",
        summary: "Delegated API request executed via RS256 token (sub=usr_01J9M7Q1, act=agent_claude_04)",
      },
      {
        id: "evt_01J9Z5B2",
        time: "41m ago",
        action: "saml.certificate.expiring",
        actorType: "system",
        actorEmail: "system@vaultic",
        agentId: null,
        jti: null,
        severity: "warn",
        ip: "internal",
        summary: "Dedicated SAML signing certificate for Microsoft Entra ID (EU) expires in 18 days",
      },
      {
        id: "evt_01J9Z4E8",
        time: "1h ago",
        action: "role.permissions.updated",
        actorType: "human",
        actorEmail: "priya@acme.dev",
        agentId: null,
        jti: null,
        severity: "info",
        ip: "103.21.58.14",
        summary: "Added custom.repos.write permission to Platform Eng group on RevForge Code",
      },
      {
        id: "evt_01J9Z3D0",
        time: "2h ago",
        action: "token.delegation.denied",
        actorType: "agent",
        actorEmail: "elena@acme.dev",
        agentId: "agent_ci_triage_09",
        jti: null,
        severity: "warn",
        ip: "185.44.19.82",
        summary: "Rejected scope billing:write (exceeds agent max_scope ceiling)",
      },
    ],
  };

  const ui = {
    userSearch: "",
    userStatus: "all",
    selectedUserId: "usr_01J9X4K2",
    selectedAppId: "app_revforge_01",
    revealedSecretAppId: null,
    rolesTab: "matrix", // matrix | groups
    selectedSamlId: "saml_okta_01",
    branding: {
      orgName: "Acme Cloud",
      glyph: "AC",
      domain: "auth.acme.dev",
      accent: "emerald",
      theme: "dark",
      hidePoweredBy: false,
    },
    auditFilter: "all", // all | human | agent | warn
    selectedAuditId: "evt_01J9Z8A1",
    agentTab: "delegations", // delegations | registry | introspect
    selectedDelegationJti: "dlg_94a7c2e1f0b8",
    modalOpen: null, // null | "register-agent" | "invite-user"
  };

  let ctx = null;

  function rolePill(role) {
    const map = {
      platform_admin: "agent",
      admin: "accent",
      manager: "blue",
      member: "",
      viewer: "",
    };
    return `<span class="pill ${map[role] || ""}">${ctx.escapeHtml(role)}</span>`;
  }

  function statusPill(status) {
    if (status === "active") return '<span class="pill green"><span class="dot"></span>Active</span>';
    if (status === "locked") return '<span class="pill red"><span class="dot"></span>Locked</span>';
    if (status === "unverified") return '<span class="pill amber"><span class="dot"></span>Unverified</span>';
    if (status === "expiring") return '<span class="pill amber"><span class="dot"></span>Cert expiring</span>';
    if (status === "paused") return '<span class="pill amber"><span class="dot"></span>Paused</span>';
    return '<span class="pill"><span class="dot"></span>Inactive</span>';
  }

  function sparklineSvg(points, color) {
    const max = Math.max(...points);
    const min = Math.min(...points);
    const span = max - min || 1;
    const coords = points.map((v, i) => {
      const x = (i / (points.length - 1)) * 80 + 2;
      const y = 21 - ((v - min) / span) * 17;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const last = coords[coords.length - 1].split(",");
    return `
      <svg class="sparkline" viewBox="0 0 84 24" aria-hidden="true">
        <polyline fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" points="${coords.join(" ")}"/>
        <circle cx="${last[0]}" cy="${last[1]}" r="2.5" fill="${color}"/>
      </svg>
    `;
  }

  /* ---------- 1. Admin Dashboard ---------- */
  function renderDashboard() {
    document.title = "Dashboard — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/orgs/acme-cloud/analytics</span>
        <span class="pill green"><span class="dot"></span>RLS org_id isolated</span>
      </div>
      <div class="row" style="gap:6px">
        <span class="chip-mono">org: ${DATA.org.slug}</span>
        <span class="pill accent">${DATA.org.plan}</span>
      </div>
    `;

    const bars = [
      { d: "16", h: 52, a: 14, f: 4 },
      { d: "17", h: 61, a: 18, f: 3 },
      { d: "18", h: 58, a: 22, f: 5 },
      { d: "19", h: 70, a: 25, f: 2 },
      { d: "20", h: 66, a: 29, f: 4 },
      { d: "21", h: 42, a: 19, f: 1 },
      { d: "22", h: 38, a: 15, f: 2 },
      { d: "23", h: 74, a: 31, f: 3 },
      { d: "24", h: 78, a: 34, f: 6 },
      { d: "25", h: 82, a: 38, f: 2 },
      { d: "26", h: 76, a: 41, f: 3 },
      { d: "27", h: 84, a: 44, f: 4 },
      { d: "28", h: 79, a: 46, f: 2 },
      { d: "29", h: 88, a: 52, f: 5 },
    ];

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Organization overview</h1>
            <p class="lead">Live identity posture for <strong>${DATA.org.name}</strong> · Issuer <code>${DATA.org.issuer}</code></p>
          </div>
          <div class="row-wrap">
            <a href="#/admin/users" class="btn sm">Invite user</a>
            <a href="#/admin/agents" class="btn primary sm">Manage AI agents</a>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label"><span>Monthly active users</span><span class="pill green">+12.4%</span></div>
            <div class="kpi-value">14,820</div>
            <div class="kpi-foot"><span>94.2% MFA enrolled</span>${sparklineSvg([112, 118, 121, 127, 134, 139, 148], "var(--accent)")}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Registered apps</span><span class="chip-mono">RS256</span></div>
            <div class="kpi-value">${DATA.apps.length}</div>
            <div class="kpi-foot"><span>3 OIDC · 1 AI agent</span>${sparklineSvg([2, 2, 3, 3, 3, 4, 4], "var(--blue)")}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Active agent delegations</span><span class="pill agent">RFC 8693</span></div>
            <div class="kpi-value">${DATA.delegations.length}</div>
            <div class="kpi-foot"><span>Depth-1 · max 8h TTL</span>${sparklineSvg([1, 2, 4, 3, 5, 4, DATA.delegations.length], "var(--agent)")}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Auth failures (24h)</span><span class="pill amber">1 lockout</span></div>
            <div class="kpi-value">47</div>
            <div class="kpi-foot"><span>0.31% of 15.1k logins</span>${sparklineSvg([62, 54, 48, 70, 41, 44, 47], "var(--amber)")}</div>
          </div>
        </div>

        <div class="admin-grid-2">
          <div class="card">
            <div class="card-h">
              <div>
                <h2 class="h3">Token issuances (14 days)</h2>
                <div class="muted" style="font-size:12px">Human OIDC sign-ins vs RFC 8693 AI agent delegations</div>
              </div>
              <div class="row" style="gap:10px;font-size:11.5px">
                <span class="row" style="gap:5px"><i style="width:8px;height:8px;border-radius:2px;background:var(--accent)"></i>Human</span>
                <span class="row" style="gap:5px"><i style="width:8px;height:8px;border-radius:2px;background:var(--agent)"></i>Agent</span>
                <span class="row" style="gap:5px"><i style="width:8px;height:8px;border-radius:2px;background:var(--red)"></i>Denied</span>
              </div>
            </div>
            <div class="card-b">
              <div class="bar-chart" role="img" aria-label="14-day token issuance bar chart">
                ${bars.map((b) => `
                  <div class="bar-col" title="Nov ${b.d}: ${b.h * 12} human · ${b.a * 4} agent · ${b.f * 3} denied">
                    <div class="bar-stack">
                      <div class="bar-seg fail" style="height:${b.f}%"></div>
                      <div class="bar-seg agent" style="height:${Math.round(b.a * 0.45)}%"></div>
                      <div class="bar-seg human" style="height:${Math.round(b.h * 0.65)}%"></div>
                    </div>
                    <span class="bar-lbl">${b.d}</span>
                  </div>
                `).join("")}
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-h">
              <h2 class="h3">Security posture</h2>
              <span class="pill green">Healthy</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">JWKS RS256 key rotation</div>
                <div class="set-row-desc">Active <code>kid: vlt_2026_11</code> · rotates in 19 days</div>
              </div>
              <a href="#/admin/apps" class="btn ghost sm">Inspect</a>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">SAML signing cert warning</div>
                <div class="set-row-desc">Microsoft Entra ID (EU) cert expires in 18 days</div>
              </div>
              <a href="#/admin/saml" class="btn sm">Rotate</a>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">Audit log partitioning</div>
                <div class="set-row-desc"><code>audit_log_2026_11</code> · 182,410 immutable rows</div>
              </div>
              <a href="#/admin/audit" class="btn ghost sm">View</a>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-h">
            <h2 class="h3">Recent audit events</h2>
            <a href="#/admin/audit" class="link" style="font-size:12.5px">View full audit log</a>
          </div>
          <div class="table-wrap">
            <table class="t">
              <thead>
                <tr>
                  <th>Event</th>
                  <th>Actor</th>
                  <th>Summary</th>
                  <th>Time</th>
                </tr>
              </thead>
              <tbody>
                ${DATA.auditEvents.slice(0, 5).map((e) => `
                  <tr>
                    <td><code>${ctx.escapeHtml(e.action)}</code></td>
                    <td>
                      <div class="row" style="gap:6px">
                        ${e.actorType === "agent" ? `<span class="pill agent">Agent</span>` : e.actorType === "system" ? `<span class="pill">System</span>` : `<span class="pill">Human</span>`}
                        <span>${ctx.escapeHtml(e.actorEmail)}</span>
                      </div>
                    </td>
                    <td>${ctx.escapeHtml(e.summary)}</td>
                    <td class="mono muted">${e.time}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  }

  /* ---------- 2. Users List + Detail ---------- */
  function renderUsers() {
    document.title = "Users — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/users?org_id=${DATA.org.id}</span>
        <span class="pill">Deny-by-default unverified/inactive</span>
      </div>
      <span class="mono muted" style="font-size:12px">${DATA.users.length} users in org</span>
    `;

    const q = ui.userSearch.toLowerCase();
    const filtered = DATA.users.filter((u) => {
      if (ui.userStatus !== "all" && u.status !== ui.userStatus) return false;
      if (q && !u.name.toLowerCase().includes(q) && !u.email.toLowerCase().includes(q)) return false;
      return true;
    });

    const selected = DATA.users.find((u) => u.id === ui.selectedUserId) || filtered[0] || DATA.users[0];
    const userDelegations = DATA.delegations.filter((d) => d.userId === selected.id);

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Users</h1>
            <p class="lead">Directory scoped to <strong>${DATA.org.name}</strong>. Select a user to inspect sessions, MFA, and AI agent delegations.</p>
          </div>
          <button type="button" class="btn primary sm" id="invite-user-btn">Invite user</button>
        </div>

        <div class="toolbar">
          <div class="toolbar-left">
            <div class="search-box">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
              <input type="search" class="input" id="user-search-input" placeholder="Search name or email…" value="${ctx.escapeHtml(ui.userSearch)}">
            </div>
            <div class="seg" role="group" aria-label="Filter by status">
              ${["all", "active", "locked", "unverified", "inactive"].map((s) => `
                <button type="button" class="${ui.userStatus === s ? "on" : ""}" data-user-status="${s}">${s === "all" ? "All" : s[0].toUpperCase() + s.slice(1)}</button>
              `).join("")}
            </div>
          </div>
        </div>

        <div class="admin-split-detail">
          <div class="card">
            <div class="table-wrap">
              <table class="t">
                <thead>
                  <tr>
                    <th>User</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>MFA</th>
                    <th>Last activity</th>
                  </tr>
                </thead>
                <tbody>
                  ${filtered.length ? filtered.map((u) => `
                    <tr class="clickable${u.id === selected.id ? " selected" : ""}" data-select-user="${u.id}">
                      <td>
                        <div class="cell-id">
                          <div class="avatar-sm">${ctx.escapeHtml(u.initials)}</div>
                          <div style="min-width:0">
                            <div class="cell-title">${ctx.escapeHtml(u.name)}</div>
                            <div class="cell-sub">${ctx.escapeHtml(u.email)}</div>
                          </div>
                        </div>
                      </td>
                      <td>${rolePill(u.role)}</td>
                      <td>${statusPill(u.status)}</td>
                      <td class="mono" style="font-size:12px">${ctx.escapeHtml(u.mfa)}</td>
                      <td class="muted" style="font-size:12.5px">${ctx.escapeHtml(u.lastLogin)}</td>
                    </tr>
                  `).join("") : `<tr><td colspan="5" style="text-align:center;padding:28px;color:var(--muted)">No users match this filter.</td></tr>`}
                </tbody>
              </table>
            </div>
          </div>

          <aside class="detail-pane" aria-label="User details">
            <div class="detail-section">
              <div class="between">
                <div class="cell-id">
                  <div class="avatar-sm">${ctx.escapeHtml(selected.initials)}</div>
                  <div style="min-width:0">
                    <div class="h3">${ctx.escapeHtml(selected.name)}</div>
                    <div class="cell-sub">${ctx.escapeHtml(selected.email)}</div>
                  </div>
                </div>
                ${statusPill(selected.status)}
              </div>
              <div class="kv-list">
                <div class="kv-row"><span class="k">User ID</span><span class="v mono">${selected.id}</span></div>
                <div class="kv-row"><span class="k">Role</span><span class="v">${rolePill(selected.role)}</span></div>
                <div class="kv-row"><span class="k">Email verified</span><span class="v">${selected.verified ? "Yes" : "Pending (access denied)"}</span></div>
                <div class="kv-row"><span class="k">MFA methods</span><span class="v mono">${ctx.escapeHtml(selected.mfa)}</span></div>
              </div>
            </div>

            <div class="detail-section">
              <div class="detail-section-title"><span>Groups</span><span class="mono">${selected.groups.length}</span></div>
              <div class="row-wrap">
                ${selected.groups.map((g) => `<span class="chip-mono">${ctx.escapeHtml(g)}</span>`).join("")}
              </div>
            </div>

            <div class="detail-section">
              <div class="detail-section-title"><span>Active browser sessions</span><span class="mono">${selected.sessions.length}</span></div>
              ${selected.sessions.length ? selected.sessions.map((s) => `
                <div class="between" style="font-size:12.5px">
                  <div>
                    <div style="color:var(--text)">${ctx.escapeHtml(s.device)}</div>
                    <div class="mono muted" style="font-size:11px">${s.ip} · ${s.created}</div>
                  </div>
                  <button type="button" class="btn ghost sm" data-revoke-session="${selected.id}:${s.id}">Revoke</button>
                </div>
              `).join("") : '<span class="muted" style="font-size:12.5px">No active browser sessions.</span>'}
            </div>

            <div class="detail-section">
              <div class="detail-section-title"><span>Authorized AI agents (RFC 8693)</span><span class="mono">${userDelegations.length}</span></div>
              ${userDelegations.length ? userDelegations.map((d) => `
                <div class="between" style="font-size:12.5px">
                  <div>
                    <div class="row" style="gap:6px"><span class="pill agent">${ctx.escapeHtml(d.agentName)}</span></div>
                    <div class="mono muted" style="font-size:11px;margin-top:4px">${d.scopes.join(" ")} · ${d.expiresIn}</div>
                  </div>
                  <button type="button" class="btn danger sm" data-revoke-dlg="${d.jti}">Revoke</button>
                </div>
              `).join("") : '<span class="muted" style="font-size:12.5px">No active agent delegations.</span>'}
            </div>

            <div class="detail-section">
              <div class="row-wrap">
                <button type="button" class="btn sm" id="user-toggle-lock-btn">${selected.status === "locked" ? "Unlock account" : "Lock account"}</button>
                <button type="button" class="btn sm" id="user-reset-mfa-btn">Reset MFA</button>
                <button type="button" class="btn danger sm" id="user-revoke-all-btn">Revoke all tokens</button>
              </div>
            </div>
          </aside>
        </div>
      </div>
    `;

    const searchEl = document.getElementById("user-search-input");
    searchEl.addEventListener("input", () => {
      ui.userSearch = searchEl.value;
      renderUsers();
      const refocused = document.getElementById("user-search-input");
      if (refocused) {
        refocused.focus();
        refocused.setSelectionRange(refocused.value.length, refocused.value.length);
      }
    });

    ctx.viewRootEl.querySelectorAll("[data-user-status]").forEach((btn) => {
      btn.addEventListener("click", () => {
        ui.userStatus = btn.dataset.userStatus;
        renderUsers();
      });
    });

    ctx.viewRootEl.querySelectorAll("[data-select-user]").forEach((row) => {
      row.addEventListener("click", () => {
        ui.selectedUserId = row.dataset.selectUser;
        renderUsers();
      });
    });

    ctx.viewRootEl.querySelectorAll("[data-revoke-session]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [uid, sid] = btn.dataset.revokeSession.split(":");
        const u = DATA.users.find((x) => x.id === uid);
        if (u) u.sessions = u.sessions.filter((s) => s.id !== sid);
        ctx.toast("Browser session revoked (audited)", "ok");
        renderUsers();
      });
    });

    ctx.viewRootEl.querySelectorAll("[data-revoke-dlg]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const jti = btn.dataset.revokeDlg;
        DATA.delegations = DATA.delegations.filter((d) => d.jti !== jti);
        ctx.toast("Revoked delegation token " + jti, "ok");
        renderUsers();
      });
    });

    document.getElementById("user-toggle-lock-btn").addEventListener("click", () => {
      selected.status = selected.status === "locked" ? "active" : "locked";
      ctx.toast(`${selected.email} marked ${selected.status} (audited)`, "ok");
      renderUsers();
    });

    document.getElementById("user-reset-mfa-btn").addEventListener("click", () => {
      ctx.toast(`MFA reset link queued for ${selected.email} (audited)`, "info");
    });

    document.getElementById("user-revoke-all-btn").addEventListener("click", () => {
      selected.sessions = [];
      DATA.delegations = DATA.delegations.filter((d) => d.userId !== selected.id);
      ctx.toast(`All refresh + derived agent tokens revoked for ${selected.email}`, "ok");
      renderUsers();
    });

    document.getElementById("invite-user-btn").addEventListener("click", () => {
      ctx.toast("Invite email modal ready — onboarding link expires in 24h", "info");
    });
  }

  /* ---------- 3. Applications & OIDC Config ---------- */
  function renderApps() {
    document.title = "Applications & OIDC — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/applications · /.well-known/openid-configuration</span>
      </div>
      <div class="row" style="gap:6px">
        <span class="pill green">RS256 JWKS active</span>
        <span class="pill blue">OAuth 2.1 + PKCE</span>
      </div>
    `;

    const selected = DATA.apps.find((a) => a.id === ui.selectedAppId) || DATA.apps[0];
    const showSecret = ui.revealedSecretAppId === selected.id;

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Applications &amp; OIDC</h1>
            <p class="lead">Registered OAuth 2.1 clients, redirect URI allowlists, and RS256 signing keys.</p>
          </div>
          <button type="button" class="btn primary sm" id="new-app-btn">Register application</button>
        </div>

        <div class="admin-split-detail">
          <div class="stack">
            <div class="card">
              <div class="table-wrap">
                <table class="t">
                  <thead>
                    <tr>
                      <th>Application</th>
                      <th>Type</th>
                      <th>Client ID</th>
                      <th>Grant types</th>
                      <th>Active users</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${DATA.apps.map((a) => `
                      <tr class="clickable${a.id === selected.id ? " selected" : ""}" data-select-app="${a.id}">
                        <td>
                          <div class="cell-id">
                            <div class="entity-icon${a.type === "agent" ? " agent" : ""}">${ctx.escapeHtml(a.glyph)}</div>
                            <div style="min-width:0">
                              <div class="cell-title">${ctx.escapeHtml(a.name)}</div>
                              <div class="cell-sub">${a.firstParty ? "First-party · skips consent" : "Third-party · consent required"}</div>
                            </div>
                          </div>
                        </td>
                        <td><span class="pill ${a.type === "agent" ? "agent" : a.type === "web" ? "blue" : ""}">${a.type}</span></td>
                        <td class="mono" style="font-size:12px">${ctx.escapeHtml(a.clientId)}</td>
                        <td class="mono muted" style="font-size:11.5px">${a.grants[0].replace("urn:ietf:params:oauth:grant-type:", "")}</td>
                        <td class="mono tabular">${a.activeUsers.toLocaleString()}</td>
                      </tr>
                    `).join("")}
                  </tbody>
                </table>
              </div>
            </div>

            <div class="card">
              <div class="card-h">
                <h2 class="h3">OIDC Discovery &amp; RS256 Signing Keys</h2>
                <span class="pill green"><span class="dot"></span>Auto-rotation enabled</span>
              </div>
              <div class="card-b stack-sm">
                <div class="copy-line">
                  <span>${DATA.org.issuer}/.well-known/openid-configuration</span>
                  <button type="button" class="icon-btn sm" data-copy-val="${DATA.org.issuer}/.well-known/openid-configuration" aria-label="Copy discovery URL">${ctx.ICONS.copy}</button>
                </div>
                <div class="copy-line">
                  <span>${DATA.org.issuer}/.well-known/jwks.json</span>
                  <button type="button" class="icon-btn sm" data-copy-val="${DATA.org.issuer}/.well-known/jwks.json" aria-label="Copy JWKS URL">${ctx.ICONS.copy}</button>
                </div>
                <div class="row-wrap" style="padding-top:4px">
                  <span class="chip-mono">Active kid: vlt_2026_11 (RS256)</span>
                  <span class="chip-mono">Previous kid: vlt_2026_10 (grace 7d)</span>
                </div>
              </div>
            </div>
          </div>

          <aside class="detail-pane" aria-label="Application configuration">
            <div class="detail-section">
              <div class="between">
                <div class="h3">${ctx.escapeHtml(selected.name)}</div>
                <span class="pill ${selected.type === "agent" ? "agent" : "blue"}">${selected.type}</span>
              </div>
              <div class="field">
                <span class="lbl">Client ID</span>
                <div class="copy-line">
                  <span>${ctx.escapeHtml(selected.clientId)}</span>
                  <button type="button" class="icon-btn sm" data-copy-val="${ctx.escapeHtml(selected.clientId)}" aria-label="Copy client ID">${ctx.ICONS.copy}</button>
                </div>
              </div>
              <div class="field">
                <div class="field-head">
                  <span class="lbl">Client secret</span>
                  ${selected.type !== "spa" ? `<button type="button" class="btn ghost sm" id="rotate-secret-btn">Rotate secret</button>` : ""}
                </div>
                <div class="copy-line">
                  <span>${showSecret ? "vlt_sec_7f9a2e1c4b8d0f6e3a1c9f2a" : ctx.escapeHtml(selected.secretPreview)}</span>
                  ${showSecret ? `<button type="button" class="icon-btn sm" data-copy-val="vlt_sec_7f9a2e1c4b8d0f6e3a1c9f2a" aria-label="Copy new secret">${ctx.ICONS.copy}</button>` : ""}
                </div>
                ${showSecret ? '<span class="hint" style="color:var(--amber)">Shown once only — stored hashed with bcrypt-12.</span>' : ""}
              </div>
            </div>

            <div class="detail-section">
              <div class="detail-section-title"><span>Registered redirect URIs</span></div>
              ${selected.redirectUris.length ? selected.redirectUris.map((u) => `<div class="chip-mono" style="justify-content:flex-start;overflow:hidden;text-overflow:ellipsis">${ctx.escapeHtml(u)}</div>`).join("") : '<span class="muted" style="font-size:12px">No redirect URIs (machine-to-machine).</span>'}
            </div>

            <div class="detail-section">
              <div class="detail-section-title"><span>Allowed scopes</span></div>
              <div class="row-wrap">
                ${selected.scopes.map((s) => `<span class="chip-mono">${ctx.escapeHtml(s)}</span>`).join("")}
              </div>
            </div>

            <div class="detail-section">
              <div class="between">
                <span style="font-size:12.5px">Require PKCE (S256)</span>
                <label class="sw"><input type="checkbox" ${selected.pkceRequired ? "checked" : ""} data-app-flag="pkceRequired"><span></span></label>
              </div>
              <div class="between">
                <span style="font-size:12.5px">First-party (skip consent)</span>
                <label class="sw"><input type="checkbox" ${selected.firstParty ? "checked" : ""} data-app-flag="firstParty"><span></span></label>
              </div>
              <div class="between">
                <span style="font-size:12.5px">Explicit role mappings</span>
                <label class="sw"><input type="checkbox" ${selected.explicitRoleMappings ? "checked" : ""} data-app-flag="explicitRoleMappings"><span></span></label>
              </div>
            </div>
          </aside>
        </div>
      </div>
    `;

    ctx.viewRootEl.querySelectorAll("[data-select-app]").forEach((row) => {
      row.addEventListener("click", () => {
        ui.selectedAppId = row.dataset.selectApp;
        ui.revealedSecretAppId = null;
        renderApps();
      });
    });

    const rotBtn = document.getElementById("rotate-secret-btn");
    if (rotBtn) {
      rotBtn.addEventListener("click", () => {
        ui.revealedSecretAppId = selected.id;
        ctx.toast("New client secret generated (shown once; previous secret invalidated)", "ok");
        renderApps();
      });
    }

    ctx.viewRootEl.querySelectorAll("[data-app-flag]").forEach((cb) => {
      cb.addEventListener("change", () => {
        selected[cb.dataset.appFlag] = cb.checked;
        ctx.toast("Updated " + cb.dataset.appFlag + " on " + selected.name + " (audited)", "ok");
        renderApps();
      });
    });

    document.getElementById("new-app-btn").addEventListener("click", () => {
      ctx.toast("Register application wizard — supports web, spa, native, m2m, agent", "info");
    });
  }

  /* ---------- 4. Roles, Permissions & Groups ---------- */
  function renderRoles() {
    document.title = "Roles & Groups — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/roles · /api/v1/groups</span>
        <div class="seg" role="group" aria-label="RBAC view">
          <button type="button" class="${ui.rolesTab === "matrix" ? "on" : ""}" data-roles-tab="matrix">Role permission matrix</button>
          <button type="button" class="${ui.rolesTab === "groups" ? "on" : ""}" data-roles-tab="groups">Groups &amp; app assignments</button>
        </div>
      </div>
      <span class="pill">Max inheritance depth: 3</span>
    `;

    const perms = [
      ["org.settings.read", "Browse org settings, users, apps, roles", "A", "A", "A", "A", "A"],
      ["profile.self.manage", "Manage own profile, MFA, sessions, agents", "—", "A", "A", "A", "A"],
      ["users.manage", "Invite, lock, assign roles/groups in org", "—", "—", "A", "A", "A"],
      ["apps.manage", "Register OIDC apps, rotate secrets, scopes", "—", "—", "A", "A", "A"],
      ["agents.preapprove", "Pre-approve background AI agents org-wide", "—", "—", "—", "A", "A"],
      ["org.saml.manage", "Configure SAML 2.0 connections & certs (ee/)", "—", "—", "—", "A", "A"],
      ["org.billing.manage", "Manage org subscription, branding, webhooks", "—", "—", "—", "A", "A"],
      ["platform.orgs.manage", "Global multi-org platform administration", "—", "—", "—", "—", "A"],
      ["user.credentials.read", "Access raw user passwords or tokens", "D", "D", "D", "D", "D"],
    ];

    const groups = [
      { name: "Platform Eng", members: 18, roles: ["manager"], apps: ["RevForge Code", "Claude Code Agent"] },
      { name: "Security Admins", members: 4, roles: ["admin"], apps: ["RevForge Code", "Acme Billing Portal"] },
      { name: "Frontend Guild", members: 11, roles: ["member"], apps: ["RevForge Code"] },
      { name: "Release Leads", members: 6, roles: ["manager"], apps: ["RevForge Code"] },
      { name: "Support Ops", members: 9, roles: ["member"], apps: ["Acme Billing Portal"] },
      { name: "Auditors", members: 3, roles: ["viewer"], apps: ["RevForge Code"] },
    ];

    const mark = (v) => v === "A"
      ? '<span class="perm-mark allow" title="Allow">✓</span>'
      : v === "D"
        ? '<span class="perm-mark deny" title="Explicit deny">✕</span>'
        : '<span class="perm-mark none">—</span>';

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Roles, permissions &amp; groups</h1>
            <p class="lead">Deny-by-default RBAC with explicit deny overrides and namespaced <code>custom.*</code> app permissions.</p>
          </div>
          <button type="button" class="btn primary sm" id="new-role-btn">${ui.rolesTab === "matrix" ? "Create custom permission" : "Create group"}</button>
        </div>

        ${ui.rolesTab === "matrix" ? `
          <div class="card">
            <div class="card-h">
              <h2 class="h3">Semantic role hierarchy</h2>
              <span class="mono muted" style="font-size:12px">viewer → member → manager → admin · platform_admin</span>
            </div>
            <div class="table-wrap">
              <table class="perm-grid">
                <thead>
                  <tr>
                    <th>Permission key</th>
                    <th>viewer</th>
                    <th>member</th>
                    <th>manager</th>
                    <th>admin</th>
                    <th>platform_admin</th>
                  </tr>
                </thead>
                <tbody>
                  ${perms.map(([key, desc, r1, r2, r3, r4, r5]) => `
                    <tr>
                      <td>
                        <div class="mono" style="color:var(--text)">${key}</div>
                        <div class="muted" style="font-size:11.5px">${desc}</div>
                      </td>
                      <td>${mark(r1)}</td>
                      <td>${mark(r2)}</td>
                      <td>${mark(r3)}</td>
                      <td>${mark(r4)}</td>
                      <td>${mark(r5)}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>
        ` : `
          <div class="card">
            <div class="table-wrap">
              <table class="t">
                <thead>
                  <tr>
                    <th>Group</th>
                    <th>Members</th>
                    <th>Assigned roles</th>
                    <th>App access assignments</th>
                  </tr>
                </thead>
                <tbody>
                  ${groups.map((g) => `
                    <tr>
                      <td style="color:var(--text);font-weight:500">${ctx.escapeHtml(g.name)}</td>
                      <td class="mono tabular">${g.members}</td>
                      <td>${g.roles.map(rolePill).join(" ")}</td>
                      <td><div class="row-wrap">${g.apps.map((a) => `<span class="chip-mono">${ctx.escapeHtml(a)}</span>`).join("")}</div></td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>
        `}
      </div>
    `;

    ctx.viewRootEl.querySelectorAll("[data-roles-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        ui.rolesTab = btn.dataset.rolesTab;
        renderRoles();
      });
    });

    document.getElementById("new-role-btn").addEventListener("click", () => {
      ctx.toast(ui.rolesTab === "matrix" ? "Custom permissions use namespace custom.<key>" : "New group created in " + DATA.org.name, "info");
    });
  }

  /* ---------- 5. SAML 2.0 Connections (ee/) ---------- */
  function renderSaml() {
    document.title = "SAML Connections — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/orgs/acme-cloud/saml</span>
        <span class="pill accent">ee/ Commercial</span>
        <span class="pill">pysaml2 · defusedxml</span>
      </div>
      <span class="mono muted" style="font-size:12px">Dedicated X.509 signing keys</span>
    `;

    const selected = DATA.samlConnections.find((c) => c.id === ui.selectedSamlId) || DATA.samlConnections[0];

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">SAML 2.0 connections</h1>
            <p class="lead">Enterprise SSO federation with signed assertions, dedicated X.509 keys, and domain-based IdP routing.</p>
          </div>
          <button type="button" class="btn primary sm" id="new-saml-btn">Add SAML connection</button>
        </div>

        <div class="admin-split-detail">
          <div class="card">
            <div class="table-wrap">
              <table class="t">
                <thead>
                  <tr>
                    <th>Connection</th>
                    <th>Domains</th>
                    <th>Status</th>
                    <th>Cert TTL</th>
                    <th>30d sign-ins</th>
                  </tr>
                </thead>
                <tbody>
                  ${DATA.samlConnections.map((c) => `
                    <tr class="clickable${c.id === selected.id ? " selected" : ""}" data-select-saml="${c.id}">
                      <td>
                        <div class="cell-title">${ctx.escapeHtml(c.name)}</div>
                        <div class="cell-sub">${ctx.escapeHtml(c.provider)} · JIT → ${ctx.escapeHtml(c.defaultGroup)}</div>
                      </td>
                      <td><div class="row-wrap">${c.domains.map((d) => `<span class="chip-mono">${ctx.escapeHtml(d)}</span>`).join("")}</div></td>
                      <td>${statusPill(c.status)}</td>
                      <td class="mono" style="color:var(--${c.certDaysLeft < 30 ? "amber" : "green"})">${c.certDaysLeft}d</td>
                      <td class="mono tabular">${c.signIns30d.toLocaleString()}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>

          <aside class="detail-pane" aria-label="SAML connection details">
            <div class="detail-section">
              <div class="between">
                <div class="h3">${ctx.escapeHtml(selected.name)}</div>
                ${statusPill(selected.status)}
              </div>
              <div class="field">
                <span class="lbl">SP Entity ID</span>
                <div class="copy-line">
                  <span>${ctx.escapeHtml(selected.entityId)}</span>
                  <button type="button" class="icon-btn sm" data-copy-val="${ctx.escapeHtml(selected.entityId)}" aria-label="Copy Entity ID">${ctx.ICONS.copy}</button>
                </div>
              </div>
              <div class="field">
                <span class="lbl">ACS Callback URL</span>
                <div class="copy-line">
                  <span>${ctx.escapeHtml(selected.acsUrl)}</span>
                  <button type="button" class="icon-btn sm" data-copy-val="${ctx.escapeHtml(selected.acsUrl)}" aria-label="Copy ACS URL">${ctx.ICONS.copy}</button>
                </div>
              </div>
              <div class="field">
                <span class="lbl">Dedicated X.509 Fingerprint</span>
                <div class="chip-mono" style="justify-content:flex-start">${ctx.escapeHtml(selected.certFingerprint)}</div>
              </div>
            </div>

            <div class="detail-section">
              <div class="between">
                <span style="font-size:12.5px">Enforce SSO for matched domains</span>
                <label class="sw"><input type="checkbox" ${selected.enforced ? "checked" : ""} id="saml-enforced-sw"><span></span></label>
              </div>
              <div class="between">
                <span style="font-size:12.5px">JIT user provisioning</span>
                <label class="sw"><input type="checkbox" ${selected.jitProvisioning ? "checked" : ""} id="saml-jit-sw"><span></span></label>
              </div>
            </div>

            <div class="detail-section">
              <div class="row-wrap">
                <button type="button" class="btn primary sm" id="saml-test-btn">Test SAML handshake</button>
                <button type="button" class="btn sm" id="saml-meta-btn">Download SP XML</button>
              </div>
            </div>
          </aside>
        </div>
      </div>
    `;

    ctx.viewRootEl.querySelectorAll("[data-select-saml]").forEach((row) => {
      row.addEventListener("click", () => {
        ui.selectedSamlId = row.dataset.selectSaml;
        renderSaml();
      });
    });

    document.getElementById("saml-enforced-sw").addEventListener("change", (e) => {
      selected.enforced = e.target.checked;
      ctx.toast("SSO enforcement " + (selected.enforced ? "enabled" : "disabled") + " (audited)", "ok");
    });

    document.getElementById("saml-jit-sw").addEventListener("change", (e) => {
      selected.jitProvisioning = e.target.checked;
      ctx.toast("JIT provisioning updated (audited)", "ok");
    });

    document.getElementById("saml-test-btn").addEventListener("click", () => {
      ctx.toast("Signed SAML 2.0 assertion verified via pysaml2 (0 XML warnings)", "ok");
    });

    document.getElementById("saml-meta-btn").addEventListener("click", () => {
      ctx.copyText(selected.entityId + "/metadata.xml", "SP metadata URL");
    });

    document.getElementById("new-saml-btn").addEventListener("click", () => {
      ctx.toast("SAML setup accepts IdP metadata XML URL or X.509 cert upload", "info");
    });
  }

  /* ---------- 6. Organization Branding Settings ---------- */
  function renderBranding() {
    document.title = "Branding Settings — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">PUT /api/v1/orgs/acme-cloud/branding</span>
        <span class="pill">Injected into Jinja2 SSR CSS vars</span>
      </div>
      <span class="mono muted" style="font-size:12px">Raster PNG/WebP only (no SVG upload)</span>
    `;

    const b = ui.branding;
    const accents = {
      emerald: { main: "#10b981", ink: "#031912", glow: "rgba(16,185,129,.14)" },
      cyan: { main: "#06b6d4", ink: "#02181d", glow: "rgba(6,182,212,.14)" },
      blue: { main: "#3b82f6", ink: "#ffffff", glow: "rgba(59,130,246,.15)" },
      amber: { main: "#f59e0b", ink: "#1a1002", glow: "rgba(245,158,11,.14)" },
    };
    const ac = accents[b.accent] || accents.emerald;
    const isLight = b.theme === "light";

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Hosted page branding</h1>
            <p class="lead">Customize how your organization's login, MFA, and consent screens look to end users.</p>
          </div>
          <button type="button" class="btn primary sm" id="save-branding-btn">Publish branding</button>
        </div>

        <div class="admin-grid-eq">
          <div class="card">
            <div class="card-h"><h2 class="h3">Brand configuration</h2></div>
            <div class="card-b stack">
              <div class="field">
                <label for="brand-org-name">Organization display name</label>
                <input class="input" id="brand-org-name" type="text" value="${ctx.escapeHtml(b.orgName)}">
              </div>

              <div class="field">
                <label for="brand-domain">Custom issuer domain</label>
                <input class="input mono" id="brand-domain" type="text" value="${ctx.escapeHtml(b.domain)}">
                <span class="hint">TLS certificate provisioned automatically via ACME DNS-01.</span>
              </div>

              <div class="field">
                <span class="lbl">Primary accent color</span>
                <div class="brand-swatch-row">
                  ${Object.entries(accents).map(([k, v]) => `
                    <button type="button" class="brand-swatch-btn${b.accent === k ? " on" : ""}" data-brand-accent="${k}">
                      <i style="background:${v.main}"></i>
                      <span>${k[0].toUpperCase() + k.slice(1)}</span>
                    </button>
                  `).join("")}
                </div>
              </div>

              <div class="field">
                <span class="lbl">Hosted page theme policy</span>
                <div class="seg" role="group" aria-label="Hosted page theme">
                  ${["dark", "light", "auto"].map((t) => `
                    <button type="button" class="${b.theme === t ? "on" : ""}" data-brand-theme="${t}">${t === "auto" ? "Auto (prefers-color-scheme)" : t[0].toUpperCase() + t.slice(1)}</button>
                  `).join("")}
                </div>
              </div>

              <div class="between" style="padding-top:4px">
                <div>
                  <div style="font-size:13px;font-weight:500">Hide "Secured by Vaultic" footer</div>
                  <div class="muted" style="font-size:12px">Available on Pro / Enterprise plans and self-hosted OSS</div>
                </div>
                <label class="sw"><input type="checkbox" id="brand-hide-footer" ${b.hidePoweredBy ? "checked" : ""}><span></span></label>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-h">
              <h2 class="h3">Live hosted login preview</h2>
              <span class="chip-mono">${b.theme} · ${b.accent}</span>
            </div>
            <div class="card-b">
              <div class="brand-preview-stage" style="--preview-bg:${isLight ? "#f6f7f9" : "#000000"};--preview-surface:${isLight ? "#ffffff" : "#0b0b0b"};--preview-border:${isLight ? "#dfe3e8" : "#1f1f1f"};--preview-text:${isLight ? "#0f1419" : "#ededed"};--preview-glow:${ac.glow}">
                <div class="row" style="gap:8px">
                  <div class="org-emblem" style="width:30px;height:30px;font-size:12px;border-color:${ac.main};color:${ac.main};background:${ac.glow}">${ctx.escapeHtml(b.orgName.slice(0, 2).toUpperCase())}</div>
                  <strong style="font-size:14px">${ctx.escapeHtml(b.orgName)}</strong>
                </div>
                <div class="mono" style="font-size:11px;opacity:.65">https://${ctx.escapeHtml(b.domain)}</div>

                <div class="brand-preview-card">
                  <div>
                    <div style="font-weight:600;font-size:16px">Sign in</div>
                    <div style="font-size:12px;opacity:.65;margin-top:2px">Continue to RevForge Code</div>
                  </div>
                  <div style="display:grid;gap:8px">
                    <div style="height:34px;border-radius:6px;border:1px solid var(--preview-border);padding:0 10px;display:flex;align-items:center;font-size:12px;opacity:.7">priya@acme.dev</div>
                    <div style="height:34px;border-radius:6px;border:1px solid var(--preview-border);padding:0 10px;display:flex;align-items:center;font-size:12px;opacity:.7">••••••••••••</div>
                    <div style="height:36px;border-radius:6px;background:${ac.main};color:${ac.ink};font-weight:600;font-size:13px;display:grid;place-items:center">Sign in</div>
                  </div>
                </div>

                ${b.hidePoweredBy ? "" : '<div style="font-size:11px;opacity:.55">Secured by Vaultic</div>'}
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    const nameInp = document.getElementById("brand-org-name");
    nameInp.addEventListener("input", () => {
      ui.branding.orgName = nameInp.value || "Acme Cloud";
      renderBranding();
      const el = document.getElementById("brand-org-name");
      if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
    });

    const domInp = document.getElementById("brand-domain");
    domInp.addEventListener("input", () => {
      ui.branding.domain = domInp.value || "auth.acme.dev";
      renderBranding();
      const el = document.getElementById("brand-domain");
      if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
    });

    ctx.viewRootEl.querySelectorAll("[data-brand-accent]").forEach((btn) => {
      btn.addEventListener("click", () => {
        ui.branding.accent = btn.dataset.brandAccent;
        renderBranding();
      });
    });

    ctx.viewRootEl.querySelectorAll("[data-brand-theme]").forEach((btn) => {
      btn.addEventListener("click", () => {
        ui.branding.theme = btn.dataset.brandTheme;
        renderBranding();
      });
    });

    document.getElementById("brand-hide-footer").addEventListener("change", (e) => {
      ui.branding.hidePoweredBy = e.target.checked;
      renderBranding();
    });

    document.getElementById("save-branding-btn").addEventListener("click", () => {
      ctx.toast("Branding CSS variables published for " + ui.branding.orgName + " (audited)", "ok");
    });
  }

  /* ---------- 7. Audit Log (Human vs AI Agent Filter — AGENT-05) ---------- */
  function renderAudit() {
    document.title = "Audit Log — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/audit?org_id=${DATA.org.id}</span>
        <div class="seg" role="group" aria-label="Filter audit actor type">
          <button type="button" class="${ui.auditFilter === "all" ? "on" : ""}" data-audit-f="all">All events</button>
          <button type="button" class="${ui.auditFilter === "human" ? "on" : ""}" data-audit-f="human">Humans only</button>
          <button type="button" class="${ui.auditFilter === "agent" ? "on" : ""}" data-audit-f="agent">AI agents only</button>
          <button type="button" class="${ui.auditFilter === "warn" ? "on" : ""}" data-audit-f="warn">Warnings &amp; denials</button>
        </div>
      </div>
      <button type="button" class="btn sm" id="export-audit-btn">Export CSV / SIEM</button>
    `;

    const filtered = DATA.auditEvents.filter((e) => {
      if (ui.auditFilter === "human") return e.actorType === "human";
      if (ui.auditFilter === "agent") return e.actorType === "agent";
      if (ui.auditFilter === "warn") return e.severity === "warn" || e.severity === "err";
      return true;
    });

    const selected = DATA.auditEvents.find((e) => e.id === ui.selectedAuditId) || filtered[0] || DATA.auditEvents[0];

    const payloadJson = JSON.stringify({
      event_id: selected.id,
      org_id: DATA.org.id,
      action: selected.action,
      actor_type: selected.actorType,
      actor_email: selected.actorEmail,
      ip_address: selected.ip,
      metadata: {
        ...(selected.agentId ? { agent_id: selected.agentId } : {}),
        ...(selected.jti ? { delegation_token_jti: selected.jti } : {}),
        summary: selected.summary,
      },
    }, null, 2);

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Immutable audit log</h1>
            <p class="lead">Every login, role edit, secret rotation, and RFC 8693 AI agent action logged with dual identity provenance.</p>
          </div>
          <span class="chip-mono">Partition: audit_log_2026_11</span>
        </div>

        <div class="admin-split-detail">
          <div class="card">
            <div class="table-wrap">
              <table class="t">
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Actor type</th>
                    <th>Principal</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  ${filtered.map((e) => `
                    <tr class="clickable${e.id === selected.id ? " selected" : ""}" data-select-audit="${e.id}">
                      <td>
                        <div class="mono" style="color:var(--text)">${ctx.escapeHtml(e.action)}</div>
                        <div class="muted" style="font-size:12px">${ctx.escapeHtml(e.summary)}</div>
                      </td>
                      <td>
                        ${e.actorType === "agent"
                          ? '<span class="pill agent">AI Agent</span>'
                          : e.actorType === "system"
                            ? '<span class="pill">System</span>'
                            : '<span class="pill">Human</span>'}
                      </td>
                      <td>
                        <div>${ctx.escapeHtml(e.actorEmail)}</div>
                        ${e.agentId ? `<div class="mono" style="font-size:11px;color:var(--agent)">act: ${ctx.escapeHtml(e.agentId)}</div>` : ""}
                      </td>
                      <td class="mono muted">${e.time}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>

          <aside class="detail-pane" aria-label="Audit event payload">
            <div class="detail-section">
              <div class="between">
                <code style="color:var(--text)">${ctx.escapeHtml(selected.action)}</code>
                <span class="pill ${selected.severity === "err" ? "red" : selected.severity === "warn" ? "amber" : "blue"}">${selected.severity}</span>
              </div>
              <p class="muted" style="font-size:12.5px">${ctx.escapeHtml(selected.summary)}</p>
            </div>
            <div class="detail-section">
              <div class="detail-section-title">
                <span>Structured JSON payload</span>
                <button type="button" class="icon-btn sm" data-copy-val="${ctx.escapeHtml(payloadJson)}" aria-label="Copy JSON">${ctx.ICONS.copy}</button>
              </div>
              <pre class="json-block">${ctx.escapeHtml(payloadJson)}</pre>
            </div>
          </aside>
        </div>
      </div>
    `;

    ctx.viewRootEl.querySelectorAll("[data-audit-f]").forEach((btn) => {
      btn.addEventListener("click", () => {
        ui.auditFilter = btn.dataset.auditF;
        renderAudit();
      });
    });

    ctx.viewRootEl.querySelectorAll("[data-select-audit]").forEach((row) => {
      row.addEventListener("click", () => {
        ui.selectedAuditId = row.dataset.selectAudit;
        renderAudit();
      });
    });

    document.getElementById("export-audit-btn").addEventListener("click", () => {
      ctx.toast("Queued signed audit export (CSV + SIEM webhook stream)", "ok");
    });
  }

  /* ---------- 8. AI Agent Identity & Delegation Harness (AGENT-01–07) ---------- */
  function renderAgents() {
    document.title = "Agent Identity — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">RFC 8693 Token Exchange · AGENT-01–07</span>
        <div class="seg" role="group" aria-label="Agent identity tabs">
          <button type="button" class="${ui.agentTab === "delegations" ? "on" : ""}" data-agent-tab="delegations">Active delegations (${DATA.delegations.length})</button>
          <button type="button" class="${ui.agentTab === "registry" ? "on" : ""}" data-agent-tab="registry">Registered agents (${DATA.agents.length})</button>
          <button type="button" class="${ui.agentTab === "introspect" ? "on" : ""}" data-agent-tab="introspect">RFC 7662 introspect</button>
        </div>
      </div>
      <div class="row" style="gap:6px">
        <span class="pill agent">Depth-1 only</span>
        <span class="pill amber">Non-refreshable · max 8h</span>
      </div>
    `;

    const activeDlg = DATA.delegations.find((d) => d.jti === ui.selectedDelegationJti) || DATA.delegations[0];

    let tabHtml = "";
    if (ui.agentTab === "delegations") {
      tabHtml = `
        <div class="card">
          <div class="card-h">
            <div>
              <h2 class="h3">Active delegation tokens</h2>
              <div class="muted" style="font-size:12px">Separated from browser login sessions (AGENT-06). Revoking a user token revokes all derived agent tokens.</div>
            </div>
            ${DATA.delegations.length ? `<button type="button" class="btn danger sm" id="revoke-all-org-dlg">Revoke all org-wide</button>` : ""}
          </div>
          <div class="table-wrap">
            <table class="t">
              <thead>
                <tr>
                  <th>Delegation chain (sub → act)</th>
                  <th>Attenuated scopes</th>
                  <th>TTL / quota</th>
                  <th>jti</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                ${DATA.delegations.length ? DATA.delegations.map((d) => `
                  <tr>
                    <td>
                      <div class="delegation-chain">
                        <span class="chip-mono">${ctx.escapeHtml(d.userEmail)}</span>
                        <span class="muted">→</span>
                        <span class="pill agent">${ctx.escapeHtml(d.agentName)}</span>
                      </div>
                    </td>
                    <td><div class="row-wrap">${d.scopes.map((s) => `<span class="chip-mono">${ctx.escapeHtml(s)}</span>`).join("")}</div></td>
                    <td>
                      <div class="mono" style="font-size:12px;color:var(--amber)">${d.expiresIn} <span class="muted">/ ${d.ttlCap}</span></div>
                      <div class="mono muted" style="font-size:11px">Rate: ${d.reqUsed}/${d.reqCap} rpm (50% cap)</div>
                    </td>
                    <td class="mono muted" style="font-size:11.5px">${d.jti}</td>
                    <td style="text-align:right">
                      <button type="button" class="btn danger sm" data-revoke-agent-dlg="${d.jti}">Revoke</button>
                    </td>
                  </tr>
                `).join("") : `<tr><td colspan="5" style="text-align:center;padding:30px;color:var(--muted)">No active AI agent delegation tokens. <a href="#/hosted/consent" class="link">Simulate interactive consent →</a></td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      `;
    } else if (ui.agentTab === "registry") {
      tabHtml = `
        <div class="card">
          <div class="table-wrap">
            <table class="t">
              <thead>
                <tr>
                  <th>Agent application</th>
                  <th>Trust level</th>
                  <th>max_scope ceiling</th>
                  <th>Policy</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                ${DATA.agents.map((a) => `
                  <tr>
                    <td>
                      <div class="cell-id">
                        <div class="entity-icon agent">${ctx.ICONS.bot}</div>
                        <div>
                          <div class="cell-title">${ctx.escapeHtml(a.name)}</div>
                          <div class="cell-sub">${ctx.escapeHtml(a.id)} · type=agent</div>
                        </div>
                      </div>
                    </td>
                    <td>
                      <span class="pill ${a.trustLevel === "background" ? "blue" : "agent"}">${a.trustLevel === "background" ? "background (org pre-approved)" : "interactive (per-user consent)"}</span>
                    </td>
                    <td><div class="row-wrap">${a.maxScope.map((s) => `<span class="chip-mono">${ctx.escapeHtml(s)}</span>`).join("")}</div></td>
                    <td class="mono muted" style="font-size:12px">max ${a.maxTtlHours}h · ${a.rateLimitPct}% user quota</td>
                    <td>${statusPill(a.status)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
    } else {
      const introspectJson = activeDlg ? JSON.stringify({
        active: true,
        token_type: "delegation",
        iss: DATA.org.issuer,
        sub: activeDlg.userId,
        act: { sub: activeDlg.agentId },
        client_id: activeDlg.agentId,
        scope: activeDlg.scopes.join(" "),
        jti: activeDlg.jti,
        exp: 1796028000,
        delegation_depth: 1,
        refreshable: false,
      }, null, 2) : JSON.stringify({ active: false }, null, 2);

      tabHtml = `
        <div class="admin-grid-eq">
          <div class="card">
            <div class="card-h">
              <h2 class="h3">RFC 7662 Token Introspection</h2>
              <span class="pill green">POST /api/v1/auth/introspect</span>
            </div>
            <div class="card-b stack">
              <div class="field">
                <label for="introspect-select">Select active delegation token</label>
                <select class="select mono" id="introspect-select">
                  ${DATA.delegations.length ? DATA.delegations.map((d) => `<option value="${d.jti}" ${activeDlg && d.jti === activeDlg.jti ? "selected" : ""}>${d.jti} (${d.userEmail} → ${d.agentId})</option>`).join("") : '<option value="">No active tokens (returns active: false)</option>'}
                </select>
              </div>
              <pre class="json-block">${ctx.escapeHtml(introspectJson)}</pre>
            </div>
          </div>

          <div class="card">
            <div class="card-h">
              <h2 class="h3">Resource server SDK consumption (AGENT-04)</h2>
              <span class="chip-mono">vaultic-python</span>
            </div>
            <div class="card-b stack">
              <pre class="json-block">user = auth.require_auth(request)

user.sub          # "${activeDlg ? activeDlg.userId : "usr_01J9X4K2"}"  (human principal)
user.actor        # "${activeDlg ? activeDlg.agentId : "agent_claude_04"}" (AI agent actor)
user.is_delegated # True
user.scopes       # ${JSON.stringify(activeDlg ? activeDlg.scopes : [])}</pre>
              <div class="callout agent">
                <span class="callout-icon">${ctx.ICONS.shield}</span>
                <div>
                  <strong>Scope attenuation enforced server-side</strong>
                  <p>Effective scope is always <code>user_permissions ∩ agent.max_scope ∩ requested_scope</code>. Sub-agent re-delegation (depth &gt; 1) is rejected with <code>403 delegation_depth_exceeded</code>.</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    const modalHtml = ui.modalOpen === "register-agent" ? `
      <div class="modal-backdrop" id="agent-modal-backdrop">
        <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="reg-agent-title">
          <div class="card-h">
            <h2 class="h3" id="reg-agent-title">Register AI agent (AGENT-01)</h2>
            <button type="button" class="icon-btn sm" id="close-agent-modal" aria-label="Close">✕</button>
          </div>
          <form class="card-b stack" id="register-agent-form">
            <div class="field">
              <label for="new-agent-name">Agent name</label>
              <input class="input" id="new-agent-name" type="text" placeholder="e.g. Cursor Code Reviewer" required>
            </div>
            <div class="field">
              <label for="new-agent-trust">Trust level</label>
              <select class="select" id="new-agent-trust">
                <option value="interactive">interactive — requires per-user consent screen</option>
                <option value="background">background — org admin pre-approved</option>
              </select>
            </div>
            <div class="field">
              <label for="new-agent-scopes">max_scope ceiling (space-separated)</label>
              <input class="input mono" id="new-agent-scopes" type="text" value="repos:read pulls:read">
            </div>
            <div class="between">
              <button type="button" class="btn sm" id="cancel-agent-modal">Cancel</button>
              <button type="submit" class="btn primary sm">Register agent</button>
            </div>
          </form>
        </div>
      </div>
    ` : "";

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">AI agent identity &amp; delegations</h1>
            <p class="lead">First-class RFC 8693 delegation tokens with scoped attenuation, per-pair rate limits, and instant revocation.</p>
          </div>
          <div class="row-wrap">
            <a href="#/hosted/consent" class="btn sm">Preview consent screen</a>
            <button type="button" class="btn primary sm" id="open-agent-modal-btn">Register agent</button>
          </div>
        </div>
        ${tabHtml}
      </div>
      ${modalHtml}
    `;

    ctx.viewRootEl.querySelectorAll("[data-agent-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        ui.agentTab = btn.dataset.agentTab;
        renderAgents();
      });
    });

    ctx.viewRootEl.querySelectorAll("[data-revoke-agent-dlg]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const jti = btn.dataset.revokeAgentDlg;
        DATA.delegations = DATA.delegations.filter((d) => d.jti !== jti);
        ctx.toast("Revoked delegation token " + jti + " (audited)", "ok");
        renderAgents();
      });
    });

    const revAll = document.getElementById("revoke-all-org-dlg");
    if (revAll) {
      revAll.addEventListener("click", () => {
        const count = DATA.delegations.length;
        DATA.delegations = [];
        ctx.toast(`Revoked all ${count} org-wide agent delegation tokens (audited)`, "ok");
        renderAgents();
      });
    }

    const sel = document.getElementById("introspect-select");
    if (sel) {
      sel.addEventListener("change", () => {
        ui.selectedDelegationJti = sel.value;
        renderAgents();
      });
    }

    document.getElementById("open-agent-modal-btn").addEventListener("click", () => {
      ui.modalOpen = "register-agent";
      renderAgents();
    });

    if (ui.modalOpen === "register-agent") {
      const closeModal = () => { ui.modalOpen = null; renderAgents(); };
      document.getElementById("close-agent-modal").addEventListener("click", closeModal);
      document.getElementById("cancel-agent-modal").addEventListener("click", closeModal);
      document.getElementById("register-agent-form").addEventListener("submit", (e) => {
        e.preventDefault();
        const name = document.getElementById("new-agent-name").value.trim();
        const trust = document.getElementById("new-agent-trust").value;
        const scopes = document.getElementById("new-agent-scopes").value.trim().split(/\s+/).filter(Boolean);
        if (!name) return;
        const slug = "agent_" + name.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 14) + "_" + (DATA.agents.length + 10);
        DATA.agents.unshift({
          id: slug,
          name,
          trustLevel: trust,
          maxScope: scopes.length ? scopes : ["repos:read"],
          rateLimitPct: 50,
          maxTtlHours: 8,
          activeTokens: 0,
          status: "active",
        });
        ui.modalOpen = null;
        ui.agentTab = "registry";
        ctx.toast(`Registered agent ${slug} (application_type='agent')`, "ok");
        renderAgents();
      });
    }
  }

  /* ---------- 9. Organizations ---------- */
  function renderOrgs() {
    document.title = "Organizations — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/organizations</span>
        <span class="pill green"><span class="dot"></span>Multi-tenant isolation</span>
      </div>
      <div class="row" style="gap:6px">
        <span class="chip-mono">RLS org_id</span>
        <span class="pill">PostgreSQL 16</span>
      </div>
    `;

    const orgs = [
      { id: "org_01J8ACME99", slug: "acme-cloud", name: "Acme Cloud", glyph: "AC", plan: "Enterprise EE", users: 6, apps: 4, status: "active", issuer: "auth.acme.dev", created: "2024-08-14" },
      { id: "org_01J8NRTH01", slug: "northstar", name: "Northstar", glyph: "NS", plan: "Team", users: 42, apps: 2, status: "active", issuer: "id.northstar.io", created: "2025-01-20" },
      { id: "org_01J8BETA02", slug: "beta-labs", name: "Beta Labs", glyph: "BL", plan: "Free", users: 3, apps: 1, status: "active", issuer: "auth.betalabs.dev", created: "2026-09-05" },
      { id: "org_01J8SUSP03", slug: "old-co", name: "Old Co (suspended)", glyph: "OC", plan: "Free", users: 0, apps: 0, status: "suspended", issuer: "auth.old-co.com", created: "2024-02-11" },
    ];

    const sel = orgs[0];

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Organizations</h1>
            <p class="lead">Multi-tenant workspaces with isolated data, roles, and OIDC issuers. Each org gets its own <code>org_id</code> RLS boundary.</p>
          </div>
          <button type="button" class="btn primary sm" id="org-new-btn">Create organization</button>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label"><span>Total organizations</span></div>
            <div class="kpi-value">${orgs.length}</div>
            <div class="kpi-foot"><span>${orgs.filter(o => o.status === "active").length} active · ${orgs.filter(o => o.status === "suspended").length} suspended</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Total users across orgs</span></div>
            <div class="kpi-value">${orgs.reduce((s, o) => s + o.users, 0)}</div>
            <div class="kpi-foot"><span>Isolated per-org RLS</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Registered applications</span></div>
            <div class="kpi-value">${orgs.reduce((s, o) => s + o.apps, 0)}</div>
            <div class="kpi-foot"><span>OIDC + M2M + Agent</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Plans breakdown</span></div>
            <div class="kpi-value" style="font-size:16px">${["Enterprise EE", "Team", "Free"].map(p => `<span class="pill" style="font-size:11px">${p}: ${orgs.filter(o => o.plan === p).length}</span>`).join(" ")}</div>
          </div>
        </div>

        <div class="admin-split-detail">
          <div class="card">
            <div class="card-h">
              <h2 class="h3">All organizations</h2>
              <span class="mono muted" style="font-size:12px">${orgs.length} orgs</span>
            </div>
            <div class="table-wrap">
              <table class="t">
                <thead>
                  <tr>
                    <th>Organization</th>
                    <th>Plan</th>
                    <th>Users</th>
                    <th>Apps</th>
                    <th>Status</th>
                    <th>Created</th>
                  </tr>
                </thead>
                <tbody>
                  ${orgs.map(o => `
                    <tr class="clickable${o.id === sel.id ? " selected" : ""}">
                      <td>
                        <div class="cell-id">
                          <div class="org-card-icon" style="width:32px;height:32px;border-radius:7px;font-size:12px">${ctx.escapeHtml(o.glyph)}</div>
                          <div>
                            <div class="cell-title">${ctx.escapeHtml(o.name)}</div>
                            <div class="cell-sub">${ctx.escapeHtml(o.slug)}</div>
                          </div>
                        </div>
                      </td>
                      <td><span class="pill${o.plan === "Enterprise EE" ? " accent" : ""}">${o.plan}</span></td>
                      <td class="tabular">${o.users}</td>
                      <td class="tabular">${o.apps}</td>
                      <td>${o.status === "active" ? '<span class="pill green"><span class="dot"></span>Active</span>' : '<span class="pill red"><span class="dot"></span>Suspended</span>'}</td>
                      <td class="mono muted">${o.created}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div class="detail-pane">
            <div class="detail-section">
              <div class="detail-section-title">Organization details</div>
              <div class="row" style="gap:10px">
                <div class="org-card-icon">${ctx.escapeHtml(sel.glyph)}</div>
                <div>
                  <div style="font:600 15px/1.2 var(--sans)">${ctx.escapeHtml(sel.name)}</div>
                  <div class="mono muted" style="font-size:11.5px">${sel.id}</div>
                </div>
              </div>
            </div>
            <div class="detail-section">
              <div class="detail-section-title">Configuration</div>
              <div class="kv-list">
                <div class="kv-row"><span class="k">Slug</span><span class="v mono">${sel.slug}</span></div>
                <div class="kv-row"><span class="k">OIDC Issuer</span><span class="v mono">${sel.issuer}</span></div>
                <div class="kv-row"><span class="k">Plan</span><span class="v">${sel.plan}</span></div>
                <div class="kv-row"><span class="k">Status</span><span class="v">${statusPill(sel.status)}</span></div>
                <div class="kv-row"><span class="k">Members</span><span class="v tabular">${sel.users}</span></div>
                <div class="kv-row"><span class="k">Applications</span><span class="v tabular">${sel.apps}</span></div>
                <div class="kv-row"><span class="k">Created</span><span class="v mono">${sel.created}</span></div>
              </div>
            </div>
            <div class="detail-section">
              <div class="detail-section-title">Actions</div>
              <div class="stack-sm">
                <a href="#/admin/users" class="btn sm full">Manage members</a>
                <a href="#/admin/apps" class="btn sm full">Manage applications</a>
                <a href="#/admin/settings" class="btn sm full">Organization settings</a>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    document.getElementById("org-new-btn").addEventListener("click", () => {
      ctx.toast("Create organization dialog would open here", "info");
    });
  }

  /* ---------- 10. Security Hardening ---------- */
  function renderSecurity() {
    document.title = "Security — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/orgs/acme-cloud/security-config</span>
        <span class="pill green"><span class="dot"></span>All SEC checks passing</span>
      </div>
      <div class="row" style="gap:6px">
        <span class="chip-mono">SEC-01–09</span>
        <span class="pill accent">Tier 0</span>
      </div>
    `;

    const headers = [
      { name: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains", status: "ok", spec: "SEC-02" },
      { name: "X-Content-Type-Options", value: "nosniff", status: "ok", spec: "SEC-02" },
      { name: "X-Frame-Options", value: "DENY", status: "ok", spec: "SEC-02" },
      { name: "Content-Security-Policy", value: "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'", status: "ok", spec: "SEC-02" },
      { name: "Referrer-Policy", value: "strict-origin-when-cross-origin", status: "ok", spec: "SEC-02" },
      { name: "Cache-Control", value: "no-store (auth endpoints)", status: "ok", spec: "SEC-02" },
      { name: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()", status: "ok", spec: "SEC-02" },
    ];

    const rateLimits = [
      { endpoint: "POST /authorize/submit", limit: "5 req/15s per IP", window: "15 seconds", burst: 5, spec: "SEC-05" },
      { endpoint: "POST /authorize/mfa-submit", limit: "5 req/15s per IP", window: "15 seconds", burst: 5, spec: "SEC-05" },
      { endpoint: "POST /api/v1/auth/signup", limit: "5 req/min per IP", window: "60 seconds", burst: 5, spec: "SEC-03b" },
      { endpoint: "POST /password-reset/request", limit: "3 req/min per IP", window: "60 seconds", burst: 3, spec: "SEC-03a" },
      { endpoint: "POST /api/v1/token", limit: "10 req/min per client", window: "60 seconds", burst: 10, spec: "SEC-05" },
      { endpoint: "POST /api/v1/token (refresh)", limit: "20 req/min per user", window: "60 seconds", burst: 20, spec: "SEC-05" },
    ];

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Security hardening</h1>
            <p class="lead">Runtime security controls for <strong>${DATA.org.name}</strong>. All Tier 0 (SEC-01 through SEC-09) checks active.</p>
          </div>
          <div class="row-wrap">
            <span class="pill green"><span class="dot"></span>9/9 controls active</span>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label"><span>CSRF protection</span><span class="pill green">SEC-01</span></div>
            <div class="kpi-value" style="font-size:16px">Double-submit cookie</div>
            <div class="kpi-foot"><span>__Host-csrf · SameSite=Strict</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Password hashing</span><span class="pill green">bcrypt-12</span></div>
            <div class="kpi-value" style="font-size:16px">bcrypt cost 12</div>
            <div class="kpi-foot"><span>HIBP k-anonymity breach check</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>JWT signing</span><span class="pill blue">RS256</span></div>
            <div class="kpi-value" style="font-size:16px">RS256 auto-rotate</div>
            <div class="kpi-foot"><span>kid: vlt_2026_11 · 19d to rotate</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label"><span>Enumeration defense</span><span class="pill green">SEC-03</span></div>
            <div class="kpi-value" style="font-size:16px">Constant-time</div>
            <div class="kpi-foot"><span>Login + reset + signup paths</span></div>
          </div>
        </div>

        <div class="sec-grid">
          <div class="sec-card">
            <div class="sec-card-head">
              <h2 class="h3">HTTP security headers (SEC-02)</h2>
              <span class="pill green">${headers.length}/${headers.length}</span>
            </div>
            <div class="sec-card-body">
              ${headers.map(h => `
                <div class="set-row">
                  <div class="set-row-info">
                    <div class="set-row-title" style="font-size:12.5px"><code>${ctx.escapeHtml(h.name)}</code></div>
                    <div class="set-row-desc" style="font-size:11.5px">${ctx.escapeHtml(h.value)}</div>
                  </div>
                  <span class="pill green" style="flex-shrink:0">${ctx.escapeHtml(h.spec)}</span>
                </div>
              `).join("")}
            </div>
          </div>

          <div class="sec-card">
            <div class="sec-card-head">
              <h2 class="h3">Rate limiting (SEC-05)</h2>
              <span class="pill green">Redis sliding window</span>
            </div>
            <div class="sec-card-body">
              ${rateLimits.map(r => `
                <div class="set-row">
                  <div class="set-row-info">
                    <div class="set-row-title" style="font-size:12.5px"><code>${ctx.escapeHtml(r.endpoint)}</code></div>
                    <div class="set-row-desc" style="font-size:11.5px">${r.limit} · window ${r.window}</div>
                  </div>
                  <span class="pill" style="flex-shrink:0">${ctx.escapeHtml(r.spec)}</span>
                </div>
              `).join("")}
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-h">
            <h2 class="h3">Session & cookie security (SEC-04/06)</h2>
            <span class="pill green">Hardened</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Browser SSO cookie</div>
              <div class="set-row-desc"><code>__Host-vaultic_sso</code> · HttpOnly · Secure · SameSite=Lax · Path=/</div>
            </div>
            <span class="pill green">SEC-04</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">CSRF cookie</div>
              <div class="set-row-desc"><code>__Host-csrf</code> · Secure · SameSite=Strict · Path=/ · Double-submit validated</div>
            </div>
            <span class="pill green">SEC-01</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Refresh token rotation</div>
              <div class="set-row-desc">Old token invalidated on use · reuse detection triggers family revocation</div>
            </div>
            <span class="pill green">OIDC-05</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Account lockout policy</div>
              <div class="set-row-desc">5 failed attempts → 15 min lock · Redis counter per user · audit event + email alert</div>
            </div>
            <span class="pill green">SEC-06</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Redirect URI validation</div>
              <div class="set-row-desc">Exact match against registered URIs · no wildcards · no open redirects · dangerous schemes blocked</div>
            </div>
            <span class="pill green">SEC-07</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Generic error responses</div>
              <div class="set-row-desc">No internal state, stack traces, or database errors exposed to users</div>
            </div>
            <span class="pill green">SEC-08</span>
          </div>
        </div>
      </div>
    `;
  }

  /* ---------- 11. Health & Observability ---------- */
  function renderHealth() {
    document.title = "Health & Logs — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /health/ready · /health/live · structlog</span>
        <span class="pill green"><span class="dot"></span>All systems operational</span>
      </div>
      <div class="row" style="gap:6px">
        <span class="chip-mono">OBS-01–06</span>
        <span class="pill accent">Tier 0</span>
      </div>
    `;

    const services = [
      { name: "FastAPI application", check: "/health/live", status: "up", latency: "1ms", detail: "PID 42891 · uvicorn · 121 routes loaded" },
      { name: "PostgreSQL 16", check: "/health/ready → db", status: "up", latency: "4ms", detail: "asyncpg pool 5/20 · RLS enabled · alembic head" },
      { name: "Redis 7", check: "/health/ready → redis", status: "up", latency: "2ms", detail: "Sessions + rate limits + background jobs (ARQ)" },
    ];

    const logs = [
      { ts: "14:32:08", lvl: "info", event: "auth.login.success", msg: "user=priya@acme.dev org=acme-cloud client=revforge_code", rid: "req_a4c1" },
      { ts: "14:32:04", lvl: "info", event: "token.issued", msg: "type=access jti=at_91b2 user=usr_01J9X4K2 expires_in=900", rid: "req_a4c1" },
      { ts: "14:31:52", lvl: "info", event: "request.completed", msg: "POST /authorize/submit status=302 duration=142ms", rid: "req_a4c1" },
      { ts: "14:31:48", lvl: "warn", event: "rate_limit.exceeded", msg: "ip=203.0.113.44 path=/authorize/submit limit=5/15s", rid: "req_b7e3" },
      { ts: "14:31:22", lvl: "info", event: "token.delegation.issued", msg: "jti=dlg_94a7 agent=claude_04 scope=repos:read,pulls:read ttl=3600", rid: "req_c2f9" },
      { ts: "14:31:18", lvl: "info", event: "request.completed", msg: "POST /api/v1/token status=200 duration=89ms", rid: "req_c2f9" },
      { ts: "14:30:55", lvl: "warn", event: "auth.login.lockout", msg: "user=marcus@acme.dev ip=203.0.113.44 failed_attempts=5 locked_until=14:45:55", rid: "req_d4a2" },
      { ts: "14:30:41", lvl: "error", event: "redis.connection.error", msg: "ConnectionResetError: peer closed connection (reconnected in 12ms)", rid: "req_e1b8" },
      { ts: "14:30:12", lvl: "info", event: "request.completed", msg: "GET /health/ready status=200 duration=6ms", rid: "req_f9c4" },
      { ts: "14:29:58", lvl: "info", event: "token.revoked", msg: "jti=rt_84c1 reason=rotation user=usr_01J9M7Q1", rid: "req_g3d7" },
      { ts: "14:29:44", lvl: "debug", event: "db.query.slow", msg: "SELECT audit_log duration=512ms (threshold 500ms)", rid: "req_h6e1" },
      { ts: "14:29:30", lvl: "info", event: "app.startup", msg: "version=0.1.0 environment=development log_level=INFO routes=121", rid: "—" },
    ];

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Health &amp; observability</h1>
            <p class="lead">Service health probes, structured log stream, and request correlation for <strong>${DATA.org.name}</strong>.</p>
          </div>
          <div class="row-wrap">
            <span class="pill green"><span class="dot"></span>All systems up</span>
            <span class="chip-mono">X-Request-Id tracing</span>
          </div>
        </div>

        <div class="health-grid">
          ${services.map(s => `
            <div class="health-card">
              <div class="health-card-head">
                <div class="health-card-title">${ctx.escapeHtml(s.name)}</div>
                <div class="health-dot ${s.status}" title="${s.status}"></div>
              </div>
              <div class="kv-list">
                <div class="kv-row"><span class="k">Probe</span><span class="v mono">${ctx.escapeHtml(s.check)}</span></div>
                <div class="kv-row"><span class="k">Latency</span><span class="v mono">${s.latency}</span></div>
              </div>
              <div class="health-card-meta">${ctx.escapeHtml(s.detail)}</div>
            </div>
          `).join("")}
        </div>

        <div class="admin-grid-eq">
          <div class="card">
            <div class="card-h">
              <h2 class="h3">Observability config (OBS-01–03)</h2>
              <span class="pill accent">structlog</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">Log format</div>
                <div class="set-row-desc">JSON in production · colored console in development</div>
              </div>
              <span class="chip-mono">structlog</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">Log level</div>
                <div class="set-row-desc">INFO (configurable via LOG_LEVEL env var)</div>
              </div>
              <span class="chip-mono">INFO</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">Request ID middleware</div>
                <div class="set-row-desc">UUID per request · X-Request-Id header · contextvars propagation</div>
              </div>
              <span class="pill green">Active</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">Health probe logging</div>
                <div class="set-row-desc">/health/* logged at DEBUG level to reduce noise</div>
              </div>
              <span class="pill">DEBUG</span>
            </div>
          </div>

          <div class="card">
            <div class="card-h">
              <h2 class="h3">Health probes (OBS-04–06)</h2>
              <span class="pill green">3 endpoints</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title"><code>GET /health/live</code></div>
                <div class="set-row-desc">Liveness probe — returns 200 if process is alive (no dep checks)</div>
              </div>
              <span class="pill green">OK</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title"><code>GET /health/ready</code></div>
                <div class="set-row-desc">Readiness probe — checks PostgreSQL + Redis connectivity</div>
              </div>
              <span class="pill green">OK</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title"><code>GET /health</code></div>
                <div class="set-row-desc">Alias for /health/ready · used by Docker HEALTHCHECK</div>
              </div>
              <span class="pill green">OK</span>
            </div>
            <div class="set-row">
              <div class="set-row-info">
                <div class="set-row-title">Error response policy</div>
                <div class="set-row-desc">Generic <code>{"db":"error","redis":"error"}</code> — no internal details exposed</div>
              </div>
              <span class="pill green">SEC-08</span>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-h">
            <div>
              <h2 class="h3">Structured log stream (OBS-01–03)</h2>
              <div class="muted" style="font-size:12px">Last 12 events · JSON format · request_id correlated</div>
            </div>
            <div class="row" style="gap:6px;font-size:11.5px">
              <span class="row" style="gap:5px"><i style="width:8px;height:8px;border-radius:2px;background:var(--blue)"></i>Info</span>
              <span class="row" style="gap:5px"><i style="width:8px;height:8px;border-radius:2px;background:var(--amber)"></i>Warn</span>
              <span class="row" style="gap:5px"><i style="width:8px;height:8px;border-radius:2px;background:var(--red)"></i>Error</span>
            </div>
          </div>
          <div class="log-viewer">
            ${logs.map(l => `
              <div class="log-row">
                <span class="log-ts">${l.ts}</span>
                <span class="log-lvl ${l.lvl}">${l.lvl}</span>
                <span class="log-event">${ctx.escapeHtml(l.event)}</span>
                <span class="log-msg">${ctx.escapeHtml(l.msg)}</span>
                <span class="log-rid">${l.rid}</span>
              </div>
            `).join("")}
          </div>
        </div>
      </div>
    `;
  }

  /* ---------- 12. Settings ---------- */
  function renderSettings() {
    document.title = "Settings — Vaultic Admin";
    ctx.stateBarEl.innerHTML = `
      <div class="state-bar-left">
        <span class="state-label">GET /api/v1/orgs/acme-cloud/settings</span>
        <span class="pill">Organization configuration</span>
      </div>
      <span class="chip-mono">org: ${DATA.org.slug}</span>
    `;

    ctx.viewRootEl.innerHTML = `
      <div class="admin-page">
        <div class="admin-head">
          <div class="admin-head-title">
            <h1 class="h1">Organization settings</h1>
            <p class="lead">General configuration for <strong>${DATA.org.name}</strong>. Changes here affect all users and applications in this organization.</p>
          </div>
        </div>

        <div class="settings-section">
          <div class="settings-section-head">
            <h2 class="h3">General</h2>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Organization name</div>
              <div class="set-row-desc">Displayed on hosted auth pages and admin console</div>
            </div>
            <div class="row" style="gap:8px">
              <span class="mono">${DATA.org.name}</span>
              <button type="button" class="btn ghost sm" data-settings-action="edit-name">Edit</button>
            </div>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Organization slug</div>
              <div class="set-row-desc">URL-safe identifier used in API paths and issuer URLs</div>
            </div>
            <div class="copy-line" style="max-width:220px">
              <span>${DATA.org.slug}</span>
              <button type="button" class="icon-btn sm" data-copy-val="${DATA.org.slug}" aria-label="Copy slug">${ctx.ICONS.copy}</button>
            </div>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">OIDC Issuer URL</div>
              <div class="set-row-desc">Published at <code>/.well-known/openid-configuration</code></div>
            </div>
            <div class="copy-line" style="max-width:280px">
              <span>${DATA.org.issuer}</span>
              <button type="button" class="icon-btn sm" data-copy-val="${DATA.org.issuer}" aria-label="Copy issuer">${ctx.ICONS.copy}</button>
            </div>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Organization ID</div>
              <div class="set-row-desc">Immutable identifier for API calls and audit logs</div>
            </div>
            <div class="copy-line" style="max-width:220px">
              <span>${DATA.org.id}</span>
              <button type="button" class="icon-btn sm" data-copy-val="${DATA.org.id}" aria-label="Copy org ID">${ctx.ICONS.copy}</button>
            </div>
          </div>
        </div>

        <div class="settings-section">
          <div class="settings-section-head">
            <h2 class="h3">Authentication policies</h2>
            <span class="pill accent">Deny by default</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Require MFA for all users</div>
              <div class="set-row-desc">Enforce TOTP, passkey, or backup code on every sign-in</div>
            </div>
            <label class="sw"><input type="checkbox" checked><span></span></label>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Require email verification</div>
              <div class="set-row-desc">Unverified accounts cannot issue tokens or access applications</div>
            </div>
            <label class="sw"><input type="checkbox" checked><span></span></label>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Allow password-based login</div>
              <div class="set-row-desc">Disable to enforce SSO-only (SAML/social) for this organization</div>
            </div>
            <label class="sw"><input type="checkbox" checked><span></span></label>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Allow social login</div>
              <div class="set-row-desc">Google, GitHub, Microsoft OAuth providers on hosted auth pages</div>
            </div>
            <label class="sw"><input type="checkbox" checked><span></span></label>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Allow self-service signup</div>
              <div class="set-row-desc">New users can create accounts without an admin invite</div>
            </div>
            <label class="sw"><input type="checkbox"><span></span></label>
          </div>
        </div>

        <div class="settings-section">
          <div class="settings-section-head">
            <h2 class="h3">Token lifetimes</h2>
            <span class="chip-mono">RFC 6749 / 8693</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Access token TTL</div>
              <div class="set-row-desc">Maximum lifetime for issued access tokens (JWT)</div>
            </div>
            <span class="chip-mono">15 minutes</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Refresh token TTL</div>
              <div class="set-row-desc">Maximum lifetime with rotation · reuse detection</div>
            </div>
            <span class="chip-mono">7 days</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Delegation token max TTL</div>
              <div class="set-row-desc">RFC 8693 AI agent tokens · non-refreshable · audited</div>
            </div>
            <span class="chip-mono">8 hours</span>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title">Browser session TTL</div>
              <div class="set-row-desc">__Host-vaultic_sso cookie lifetime after last activity</div>
            </div>
            <span class="chip-mono">24 hours</span>
          </div>
        </div>

        <div class="settings-section">
          <div class="settings-section-head">
            <h2 class="h3">Danger zone</h2>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title" style="color:var(--red)">Revoke all sessions</div>
              <div class="set-row-desc">Sign out all users and invalidate all refresh tokens for this organization</div>
            </div>
            <button type="button" class="btn danger sm" id="revoke-all-btn">Revoke all</button>
          </div>
          <div class="set-row">
            <div class="set-row-info">
              <div class="set-row-title" style="color:var(--red)">Suspend organization</div>
              <div class="set-row-desc">Block all logins and token issuance. Users see a suspension notice on hosted pages.</div>
            </div>
            <button type="button" class="btn danger-solid sm" id="suspend-org-btn">Suspend org</button>
          </div>
        </div>
      </div>
    `;

    const revokeBtn = document.getElementById("revoke-all-btn");
    if (revokeBtn) revokeBtn.addEventListener("click", () => ctx.toast("Confirmation dialog would open here", "info"));

    const suspendBtn = document.getElementById("suspend-org-btn");
    if (suspendBtn) suspendBtn.addEventListener("click", () => ctx.toast("Confirmation dialog would open here", "info"));

    ctx.viewRootEl.querySelectorAll("[data-settings-action]").forEach(btn => {
      btn.addEventListener("click", () => ctx.toast("Edit dialog would open here", "info"));
    });
  }

  function bindCopyButtons() {
    ctx.viewRootEl.querySelectorAll("[data-copy-val]").forEach((btn) => {
      btn.addEventListener("click", () => ctx.copyText(btn.dataset.copyVal, "Value"));
    });
  }

  window.VaulticAdmin = {
    render(route, sharedCtx) {
      ctx = sharedCtx;
      switch (route) {
        case "/admin/dashboard": renderDashboard(); break;
        case "/admin/users": renderUsers(); break;
        case "/admin/apps": renderApps(); break;
        case "/admin/roles": renderRoles(); break;
        case "/admin/saml": renderSaml(); break;
        case "/admin/branding": renderBranding(); break;
        case "/admin/audit": renderAudit(); break;
        case "/admin/agents": renderAgents(); break;
        case "/admin/orgs": renderOrgs(); break;
        case "/admin/security": renderSecurity(); break;
        case "/admin/health": renderHealth(); break;
        case "/admin/settings": renderSettings(); break;
        default: renderDashboard();
      }
      bindCopyButtons();
    },
  };
})();
