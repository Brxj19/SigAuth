import React from 'react';

const FALLBACK_PERMISSIONS = {
  org: ['org.read', 'org.update', 'org.settings.security'],
  users: ['org.users.create', 'org.users.read', 'org.users.update', 'org.users.delete', 'org.users.reset_password'],
  apps: ['org.apps.create', 'org.apps.read', 'org.apps.update', 'org.apps.delete', 'org.apps.groups.assign', 'org.apps.groups.update'],
  groups: ['org.groups.create', 'org.groups.read', 'org.groups.update', 'org.groups.delete', 'org.groups.members.add', 'org.groups.members.remove', 'org.groups.roles.assign', 'org.groups.roles.update'],
  roles: ['org.roles.create', 'org.roles.read', 'org.roles.update', 'org.roles.delete'],
  audit: ['org.audit.read', 'org.audit.export'],
  billing: ['org.billing.read', 'org.billing.manage'],
  webhooks: ['org.webhooks.create', 'org.webhooks.read', 'org.webhooks.update', 'org.webhooks.delete'],
  auth: ['auth.login'],
};

function formatCategory(cat) {
  return cat ? cat.charAt(0).toUpperCase() + cat.slice(1) : 'Other';
}

/**
 * Registry-driven permission selector.
 *
 * Modes:
 * 1. Simple allow-only mode (default): pass `selected` + `onChange(nextList)`.
 * 2. Allow/Deny tri-state mode: pass `triState`, `allowSelected`, `denySelected`, `onChangeGrants({ allow, deny })`.
 */
export default function PermissionCheckbox({
  registryByCategory = null,
  includeWildcards = true,
  selected = [],
  onChange,
  triState = false,
  allowSelected = [],
  denySelected = [],
  onChangeGrants,
  disabled = false,
}) {
  const categories = registryByCategory
    ? Object.entries(registryByCategory).map(([category, items]) => [
        category,
        items.filter((item) => includeWildcards || !item.is_wildcard),
      ]).filter(([, items]) => items.length > 0)
    : Object.entries(FALLBACK_PERMISSIONS).map(([category, keys]) => [
        category,
        keys.map((key) => ({ key, display_name: key, is_wildcard: key === '*' || key.endsWith('.*') })),
      ]);

  const handleSimpleToggle = (permKey) => {
    if (disabled || !onChange) return;
    if (selected.includes(permKey)) {
      onChange(selected.filter((p) => p !== permKey));
    } else {
      onChange([...selected, permKey]);
    }
  };

  const setEffect = (permKey, effect) => {
    if (disabled || !onChangeGrants) return;
    const nextAllow = allowSelected.filter((p) => p !== permKey);
    const nextDeny = denySelected.filter((p) => p !== permKey);
    if (effect === 'allow') nextAllow.push(permKey);
    if (effect === 'deny') nextDeny.push(permKey);
    onChangeGrants({ allow: nextAllow, deny: nextDeny });
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {categories.map(([category, perms]) => (
        <div key={category} className="card">
          <h4 className="text-sm font-semibold text-dark-200 mb-3">{formatCategory(category)}</h4>
          <div className="space-y-2">
            {perms.map((item) => {
              const key = item.key;
              if (!triState) {
                return (
                  <label key={key} className="flex items-center gap-2 cursor-pointer group">
                    <input
                      type="checkbox"
                      checked={selected.includes(key)}
                      disabled={disabled}
                      onChange={() => handleSimpleToggle(key)}
                      className="w-4 h-4 rounded border-dark-500 bg-dark-700 text-primary-500 focus:ring-primary-500/50"
                    />
                    <span className="text-xs font-mono text-dark-300 group-hover:text-dark-100 transition-colors">
                      {key}
                    </span>
                  </label>
                );
              }

              const isAllow = allowSelected.includes(key);
              const isDeny = denySelected.includes(key);
              return (
                <div key={key} className="flex items-center justify-between gap-2 text-xs">
                  <div className="min-w-0 truncate">
                    <span className={`font-mono ${isDeny ? 'text-red-400 line-through' : isAllow ? 'text-emerald-400' : 'text-dark-300'}`}>
                      {key}
                    </span>
                    {item.is_wildcard && (
                      <span className="ml-1.5 rounded bg-dark-700 px-1 py-0.5 text-[10px] text-dark-400">
                        wildcard
                      </span>
                    )}
                  </div>
                  <div className="inline-flex shrink-0 rounded border border-dark-600 overflow-hidden">
                    <button
                      type="button"
                      disabled={disabled}
                      onClick={() => setEffect(key, isAllow ? 'unset' : 'allow')}
                      className={`px-2 py-0.5 text-[11px] font-medium transition-colors ${
                        isAllow ? 'bg-emerald-600 text-white' : 'bg-dark-800 text-dark-400 hover:text-dark-100'
                      }`}
                    >
                      Allow
                    </button>
                    <button
                      type="button"
                      disabled={disabled}
                      onClick={() => setEffect(key, isDeny ? 'unset' : 'deny')}
                      className={`px-2 py-0.5 text-[11px] font-medium border-l border-dark-600 transition-colors ${
                        isDeny ? 'bg-red-600 text-white' : 'bg-dark-800 text-dark-400 hover:text-dark-100'
                      }`}
                    >
                      Deny
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
