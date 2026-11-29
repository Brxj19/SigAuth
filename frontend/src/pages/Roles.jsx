import React, { useEffect, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import api from '../api/client';
import RoleBadge from '../components/RoleBadge';
import PermissionCheckbox from '../components/PermissionCheckbox';
import PageHeader from '../components/PageHeader';
import ConfirmDialog from '../components/ConfirmDialog';
import { PlusIcon } from '../components/Icons';
import { hasPermission as userHasPermission } from '../utils/permissions';
import { pushToast } from '../utils/toastBus';

const EMPTY_FORM = {
  name: '',
  description: '',
  allow_permissions: [],
  deny_permissions: [],
  parent_role_ids: [],
};

export default function Roles() {
  const { orgId, claims } = useAuth();
  const [roles, setRoles] = useState([]);
  const [registryByCategory, setRegistryByCategory] = useState(null);
  const [cursor, setCursor] = useState(null);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);

  const canCreateRoles = userHasPermission(claims, 'org.roles.create');
  const canUpdateRoles = userHasPermission(claims, 'org.roles.update');
  const canDeleteRoles = userHasPermission(claims, 'org.roles.delete');

  const fetchRegistry = async () => {
    if (!orgId) return;
    try {
      const res = await api.get(`/api/v1/organizations/${orgId}/permissions`);
      setRegistryByCategory(res.data?.by_category || null);
    } catch {}
  };

  const fetchRoles = async (loadMore = false) => {
    if (!orgId) return;
    if (loadMore) setLoadingMore(true);
    else setLoading(true);
    try {
      const params = new URLSearchParams();
      params.set('limit', '50');
      if (loadMore && cursor) params.set('cursor', cursor);
      const res = await api.get(`/api/v1/organizations/${orgId}/roles?${params}`);
      const data = res.data.data || [];
      const pag = res.data.pagination || {};
      if (loadMore) setRoles((prev) => [...prev, ...data]);
      else setRoles(data);
      setCursor(pag.next_cursor);
      setHasMore(pag.has_more || false);
    } catch {}
    if (loadMore) setLoadingMore(false);
    else setLoading(false);
  };

  useEffect(() => {
    fetchRegistry();
    fetchRoles();
  }, [orgId]);

  const roleNameById = Object.fromEntries(roles.map((r) => [r.id, r.name]));

  const toggleParentRole = (parentId) => {
    setForm((current) => {
      const exists = current.parent_role_ids.includes(parentId);
      return {
        ...current,
        parent_role_ids: exists
          ? current.parent_role_ids.filter((id) => id !== parentId)
          : [...current.parent_role_ids, parentId],
      };
    });
  };

  const handleSave = async () => {
    setCreating(true);
    setFormError('');
    const payload = {
      name: form.name.trim(),
      description: form.description || null,
      allow_permissions: form.allow_permissions,
      deny_permissions: form.deny_permissions,
      parent_role_ids: form.parent_role_ids,
    };
    try {
      if (editingId) {
        await api.patch(`/api/v1/organizations/${orgId}/roles/${editingId}`, payload);
      } else {
        await api.post(`/api/v1/organizations/${orgId}/roles`, payload);
      }
      setEditingId(null);
      setShowCreate(false);
      setForm(EMPTY_FORM);
      fetchRoles();
    } catch (err) {
      setFormError(err.response?.data?.detail?.error_description || 'Failed to save role.');
    }
    setCreating(false);
  };

  const handleDeleteRole = async (role) => {
    try {
      await api.delete(`/api/v1/organizations/${orgId}/roles/${role.id}`);
      if (editingId === role.id) {
        setEditingId(null);
        setForm(EMPTY_FORM);
      }
      fetchRoles();
    } catch {}
  };

  const startEdit = (role) => {
    if (!canUpdateRoles) return;
    if (role.is_system) {
      pushToast({ type: 'info', title: 'Role locked', message: 'System roles cannot be edited.' });
      return;
    }
    setFormError('');
    setEditingId(role.id);
    setForm({
      name: role.name,
      description: role.description || '',
      allow_permissions: role.allow_permissions || role.permissions || [],
      deny_permissions: role.deny_permissions || [],
      parent_role_ids: role.parent_role_ids || [],
    });
    setShowCreate(false);
  };

  if (loading) return <div className="text-center py-20 text-dark-400">Loading...</div>;

  const selectableParents = roles.filter((r) => r.id !== editingId && r.name !== 'super_admin');

  return (
    <div>
      <PageHeader
        eyebrow="Authorization Model"
        title="Roles"
        description="Manage hierarchical roles with allow/deny rules and up to 3 levels of inheritance. Explicit deny always overrides allow."
        actions={
          canCreateRoles ? (
            <button
              onClick={() => {
                setShowCreate(true);
                setEditingId(null);
                setFormError('');
                setForm(EMPTY_FORM);
              }}
              className="btn-primary"
            >
              <PlusIcon className="h-4 w-4" />
              Create role
            </button>
          ) : (
            <button type="button" className="btn-primary cursor-not-allowed opacity-55" disabled>
              <PlusIcon className="h-4 w-4" />
              Create role
            </button>
          )
        }
      />

      {(canCreateRoles || canUpdateRoles) && (showCreate || editingId) && (
        <div className="card mb-6">
          <h2 className="text-lg font-semibold mb-4">{editingId ? 'Edit Role' : 'Create Custom Role'}</h2>
          {formError && (
            <div className="mb-4 rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-400">
              {formError}
            </div>
          )}
          <div className="space-y-5 mb-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-dark-300 mb-1">Name *</label>
                <input
                  value={form.name}
                  onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                  className="input-field"
                  placeholder="e.g. support_agent"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-dark-300 mb-1">Description</label>
                <input
                  value={form.description}
                  onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                  className="input-field"
                  placeholder="e.g. Inherits user:manager but denies org.users.delete"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-dark-300 mb-2">
                Inherits from parent roles (max 3 levels)
              </label>
              <div className="flex flex-wrap gap-2">
                {selectableParents.map((parent) => {
                  const active = form.parent_role_ids.includes(parent.id);
                  return (
                    <button
                      key={parent.id}
                      type="button"
                      onClick={() => toggleParentRole(parent.id)}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                        active
                          ? 'border-primary-500 bg-primary-500/15 text-primary-300'
                          : 'border-dark-600 bg-dark-800 text-dark-300 hover:border-dark-400'
                      }`}
                    >
                      {active ? '✓ ' : '+ '}
                      {parent.name}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-dark-300 mb-2">
                Permissions (Allow / Deny — explicit deny overrides inherited or wildcard allows)
              </label>
              <PermissionCheckbox
                triState
                registryByCategory={registryByCategory}
                allowSelected={form.allow_permissions}
                denySelected={form.deny_permissions}
                onChangeGrants={({ allow, deny }) =>
                  setForm((f) => ({ ...f, allow_permissions: allow, deny_permissions: deny }))
                }
              />
            </div>
          </div>

          <div className="flex gap-3">
            <button onClick={handleSave} disabled={creating || !form.name.trim()} className="btn-primary">
              {creating ? 'Saving...' : editingId ? 'Update Role' : 'Create Role'}
            </button>
            <button
              onClick={() => {
                setShowCreate(false);
                setEditingId(null);
                setFormError('');
              }}
              className="btn-secondary"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      <div className="space-y-3">
        {roles.map((role) => {
          const allows = role.allow_permissions || role.permissions || [];
          const denies = role.deny_permissions || [];
          const parents = role.parent_role_ids || [];
          const effective = role.effective_permissions || [];
          return (
            <div
              key={role.id}
              className={`card flex items-start justify-between gap-4 group ${
                canUpdateRoles && !role.is_system ? 'cursor-pointer' : ''
              }`}
              onClick={() => startEdit(role)}
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 mb-1.5">
                  <RoleBadge role={role.name} />
                  {role.is_system && <span className="badge-gray text-xs">System</span>}
                  {parents.map((pid) => (
                    <span key={pid} className="text-xs rounded border border-dark-600 bg-dark-800 px-2 py-0.5 text-dark-300">
                      extends {roleNameById[pid] || pid.slice(0, 8)}
                    </span>
                  ))}
                  <span className="text-xs font-mono text-dark-400">
                    {effective.length} effective
                  </span>
                </div>
                {role.description && <p className="text-sm text-dark-400">{role.description}</p>}
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {allows.map((p) => (
                    <span key={`allow-${p}`} className="text-xs font-mono text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 px-2 py-0.5 rounded">
                      + {p}
                    </span>
                  ))}
                  {denies.map((p) => (
                    <span key={`deny-${p}`} className="text-xs font-mono text-red-300 bg-red-500/10 border border-red-500/30 px-2 py-0.5 rounded">
                      − {p}
                    </span>
                  ))}
                </div>
              </div>
              {!role.is_system && (
                <div className="flex items-center gap-3 shrink-0" onClick={(e) => e.stopPropagation()}>
                  {canUpdateRoles && (
                    <button
                      type="button"
                      onClick={() => startEdit(role)}
                      className="text-dark-400 hover:text-primary-400 text-sm transition-colors"
                    >
                      Edit
                    </button>
                  )}
                  {canDeleteRoles && (
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(role)}
                      className="text-red-400 hover:text-red-300 text-sm transition-colors"
                    >
                      Delete
                    </button>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {hasMore && (
        <div className="mt-6 text-center">
          <button onClick={() => fetchRoles(true)} disabled={loadingMore} className="btn-secondary">
            {loadingMore ? 'Loading...' : 'Load more'}
          </button>
        </div>
      )}

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete custom role?"
        description={`Role '${deleteTarget?.name || ''}' will be removed from all groups and any role mappings referencing it will be deleted.`}
        confirmLabel="Delete role"
        tone="danger"
        onClose={() => setDeleteTarget(null)}
        onConfirm={async () => {
          const target = deleteTarget;
          setDeleteTarget(null);
          if (target) await handleDeleteRole(target);
        }}
      />
    </div>
  );
}
