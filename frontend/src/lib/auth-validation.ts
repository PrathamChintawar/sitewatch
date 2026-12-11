export const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const passwordRules = [
  { label: "an uppercase letter", matches: (value: string) => /[A-Z]/.test(value) },
  { label: "a lowercase letter", matches: (value: string) => /[a-z]/.test(value) },
  { label: "a number", matches: (value: string) => /\d/.test(value) },
  { label: "a symbol", matches: (value: string) => /[^A-Za-z0-9\s]/.test(value) },
];

export function passwordValidationError(value: string): string | null {
  if (value.length < 8) return "Password must be at least 8 characters long.";
  if (value.length > 128) return "Password must be 128 characters or fewer.";
  const missing = passwordRules.filter((rule) => !rule.matches(value));
  if (missing.length) return "Password must include " + missing.map((rule) => rule.label).join(", ") + ".";
  return null;
}

export function passwordRuleChecks(value: string) {
  return [
    { label: "At least 8 characters", valid: value.length >= 8 },
    { label: "An uppercase letter", valid: /[A-Z]/.test(value) },
    { label: "A lowercase letter", valid: /[a-z]/.test(value) },
    { label: "A number", valid: /\d/.test(value) },
    { label: "A symbol", valid: /[^A-Za-z0-9\s]/.test(value) },
  ];
}
