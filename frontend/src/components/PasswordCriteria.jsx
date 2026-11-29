import React from 'react';

export function evaluatePasswordPolicy(password, minLength = 8) {
  const value = password || '';
  return [
    { id: 'min_length', label: `At least ${minLength} characters`, valid: value.length >= minLength },
    { id: 'max_length', label: 'At most 128 characters', valid: value.length > 0 && value.length <= 128 },
    {
      id: 'breach_notice',
      label: 'Checked against known breached passwords on submit',
      valid: value.length >= minLength && value.length <= 128,
    },
  ];
}

export default function PasswordCriteria({ password, minLength = 8 }) {
  const rules = evaluatePasswordPolicy(password, minLength);
  return (
    <div className="password-criteria">
      {rules.map((rule) => (
        <div key={rule.id} className={`password-rule ${rule.valid ? 'valid' : 'invalid'}`}>
          <span className="password-rule-dot" />
          <span>{rule.label}</span>
        </div>
      ))}
    </div>
  );
}
