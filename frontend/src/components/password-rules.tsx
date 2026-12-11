import { Check, Circle } from "lucide-react";
import { passwordRuleChecks } from "@/lib/auth-validation";

export function PasswordRules({ value }: { value: string }) {
  return <ul className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] text-[var(--muted)] sm:grid-cols-3" aria-label="Password requirements">
    {passwordRuleChecks(value).map((rule) => {
      const valid = rule.valid;
      return <li key={rule.label} className={`inline-flex items-center gap-1.5 ${valid ? "text-[var(--status-active-ink)]" : ""}`}>
        {valid ? <Check className="size-3" aria-hidden="true" /> : <Circle className="size-2.5" aria-hidden="true" />}{rule.label}
      </li>;
    })}
    {/* <li className={`col-span-2 sm:col-span-3 ${value.length <= 128 ? "" : "text-[var(--danger-ink)]"}`}>128 characters maximum</li> */}
  </ul>;
}
