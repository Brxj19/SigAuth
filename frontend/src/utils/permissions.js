export function getPermissions(claims) {
  return claims?.permissions || [];
}

export function getRoles(claims) {
  return claims?.roles || [];
}

export function matchesPermission(grantedList, required) {
  if (!required || !Array.isArray(grantedList) || grantedList.length === 0) {
    return false;
  }
  if (grantedList.includes('*') || grantedList.includes(required)) {
    return true;
  }
  const parts = required.split('.');
  for (let i = parts.length - 1; i > 0; i -= 1) {
    if (grantedList.includes(`${parts.slice(0, i).join('.')}.*`)) {
      return true;
    }
  }
  return false;
}

export function hasPermission(claims, permission) {
  const permissions = getPermissions(claims);
  return matchesPermission(permissions, permission);
}

export function hasAnyPermission(claims, requiredPermissions = []) {
  if (!requiredPermissions.length) return true;
  return requiredPermissions.some((permission) => hasPermission(claims, permission));
}

export function hasRole(claims, role) {
  const roles = getRoles(claims);
  return roles.includes(role);
}
