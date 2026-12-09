"use client";
import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { LoginHelp } from "@/components/LoginHelp";
import { createClient } from "@/lib/supabase/client";
import { t } from "@/lib/i18n";

type Step = "email" | "code";

const input =
  "h-14 rounded-2xl border border-border bg-card px-4 text-lg outline-none placeholder:text-muted/60 focus:border-accent focus:ring-4 focus:ring-accent/15";
const primary =
  "h-14 rounded-2xl bg-accent text-lg font-bold text-white transition-transform active:scale-[0.98] disabled:opacity-60 dark:text-black";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next");
  const nextQs = next ? `?next=${encodeURIComponent(next)}` : "";
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState(params.get("email") ?? "");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function sendCode(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const { error } = await createClient().auth.signInWithOtp({
      email: email.trim().toLowerCase(),
      options: {
        emailRedirectTo: `${window.location.origin}/auth/callback${nextQs}`,
      },
    });
    setBusy(false);
    if (error) {
      setError(
        /rate limit/i.test(error.message)
          ? t("login.rateLimit")
          : t("login.error", { message: error.message }),
      );
      return;
    }
    setStep("code");
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const { error } = await createClient().auth.verifyOtp({
      email: email.trim().toLowerCase(),
      token: code.trim(),
      type: "email",
    });
    setBusy(false);
    if (error) {
      setError(t("login.codeError", { message: error.message }));
      return;
    }
    router.replace(`/start${nextQs}`);
    router.refresh();
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col px-4 pt-[max(1.25rem,env(safe-area-inset-top))] pb-[max(1.5rem,env(safe-area-inset-bottom))]">
      <Link
        href="/pl"
        className="flex h-11 items-center self-start text-sm font-medium text-accent"
      >
        {t("login.back")}
      </Link>
      <div className="my-auto py-6">
        <h1 className="text-[1.75rem] leading-tight font-extrabold tracking-tight">
          {t("login.title")}
        </h1>
        <p className="mt-2 mb-6 text-sm text-muted">
          {t("login.sub")} {next === "/premium" ? t("login.purchaseHint") : ""}
        </p>

        {step === "email" ? (
          <form onSubmit={sendCode} className="flex flex-col gap-3">
            <label className="text-sm text-muted" htmlFor="email">
              {t("login.email")}
            </label>
            <input
              id="email"
              type="email"
              inputMode="email"
              autoComplete="email"
              required
              placeholder="jan@przyklad.pl"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={input}
            />
            <button type="submit" disabled={busy} className={primary}>
              {t("login.submit")}
            </button>
          </form>
        ) : (
          <form onSubmit={verify} className="flex flex-col gap-3">
            <p className="rounded-2xl bg-card p-4 text-base">
              {t("login.sent", { email })}
            </p>
            <label className="text-sm text-muted" htmlFor="code">
              {t("login.code")}
            </label>
            <input
              id="code"
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6,10}"
              maxLength={10}
              required
              autoFocus
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              className={`${input} text-center text-2xl tracking-[0.4em]`}
            />
            <button
              type="submit"
              disabled={busy || code.length < 6}
              className={primary}
            >
              {t("login.verify")}
            </button>
            <button
              type="button"
              onClick={() => setStep("email")}
              className="h-12 text-sm text-muted"
            >
              {t("login.changeEmail")}
            </button>
          </form>
        )}

        {error && (
          <p
            role="alert"
            className="mt-3 rounded-2xl bg-red-50 p-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300"
          >
            {error}
          </p>
        )}
        <LoginHelp />
      </div>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
