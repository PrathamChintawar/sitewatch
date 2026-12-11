"use client";

import { useState, type InputHTMLAttributes } from "react";
import { Eye, EyeOff } from "lucide-react";

type PasswordInputProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & {
  label: string;
  inputClass: string;
};

export function PasswordInput({ label, inputClass, ...inputProps }: PasswordInputProps) {
  const [visible, setVisible] = useState(false);
  return <label className="block text-sm font-medium text-[var(--ink)]">{label}
    <span className="relative mt-2 block">
      <input {...inputProps} type={visible ? "text" : "password"} className={`${inputClass.replace("mt-2 ", "")} pr-12`} />
      <button type="button" onClick={() => setVisible((current) => !current)} aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`} aria-pressed={visible} className="absolute inset-y-0 right-2 grid w-9 place-items-center bg-transparent text-[var(--muted)] transition hover:text-[var(--ink)]">
        {visible ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
      </button>
    </span>
  </label>;
}
