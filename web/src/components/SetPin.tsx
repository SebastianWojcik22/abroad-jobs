"use client";
import { useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { t } from "@/lib/i18n";

/** Ustawienie PIN-u (to hasło konta Supabase) – potem logowanie mailem + PIN, bez maili z kodem. */
export function SetPin() {
  const [pin, setPin] = useState("");
  const [state, setState] = useState<"idle" | "busy" | "ok" | "err">("idle");
  const [msg, setMsg] = useState("");

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setState("busy");
    const { error } = await createClient().auth.updateUser({ password: pin });
    if (error) {
      setMsg(error.message);
      setState("err");
      return;
    }
    setPin("");
    setState("ok");
  }

  return (
    <form onSubmit={save} className="mt-3 flex flex-col gap-2">
      <label htmlFor="pin" className="text-sm font-medium">
        {t("pin.set")}
      </label>
      <div className="flex gap-2">
        <input
          id="pin"
          inputMode="numeric"
          autoComplete="new-password"
          type="password"
          pattern="[0-9]{8,12}"
          minLength={8}
          maxLength={12}
          required
          value={pin}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
          placeholder="••••••"
          className="h-12 min-w-0 flex-1 rounded-xl border border-border bg-bg px-3 text-center text-xl tracking-[0.3em] outline-none focus:border-accent"
        />
        <button
          disabled={state === "busy" || pin.length < 8}
          className="h-12 rounded-xl bg-accent px-4 font-semibold text-white disabled:opacity-50 dark:text-black"
        >
          {t("pin.save")}
        </button>
      </div>
      <p className="text-xs text-muted">{t("pin.help")}</p>
      {state === "ok" && (
        <p className="text-sm text-green-700 dark:text-green-400">
          {t("pin.saved")}
        </p>
      )}
      {state === "err" && (
        <p className="text-sm text-red-600">
          {t("pin.error", { message: msg })}
        </p>
      )}
    </form>
  );
}
