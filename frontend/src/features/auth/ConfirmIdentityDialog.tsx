import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { api, isApiError, send } from "@/api/client";
import { setConfirmPrompt } from "@/api/confirm-identity";
import { Button, Callout, Dialog, Field, Input } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import { useAuthState } from "./queries";

/**
 * Vraagt wachtwoord en MFA-code als de api daarom vraagt (`api/confirm-identity.ts`). Een
 * account zonder eigen wachtwoord meldt zich opnieuw aan bij Authentik; dat verlaat de pagina,
 * dus daarna doe je de wijziging opnieuw.
 */
export function ConfirmIdentityDialog() {
  const { t } = useI18n();
  const { data: state } = useAuthState();
  const resolver = useRef<((confirmed: boolean) => void) | null>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const formId = useId();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const unregister = setConfirmPrompt(
      () =>
        new Promise<boolean>((resolve) => {
          resolver.current = resolve;
          setOpen(true);
        }),
    );
    return () => {
      unregister();
      resolver.current?.(false);
      resolver.current = null;
    };
  }, []);

  const finish = (confirmed: boolean) => {
    setOpen(false);
    setPassword("");
    setCode("");
    setError(null);
    setBusy(false);
    resolver.current?.(confirmed);
    resolver.current = null;
  };

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (err) {
      const field = isApiError(err) ? err.errors.find((e) => typeof e.msg === "string") : null;
      setError(field ? String(field.msg) : err instanceof Error ? err.message : String(err));
      setCode("");
      setBusy(false);
    }
  };

  const viaAuthentik = state !== undefined && !state.local_login;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      await send(
        api.POST("/api/v1/auth/confirm", { body: { password, code: code.trim() || null } }),
      );
      finish(true);
    });
  };

  const goToAuthentik = () =>
    void run(async () => {
      const { data } = await send(
        api.POST("/api/v1/auth/sso/reauth", { body: { purpose: "scripts" } }),
      );
      window.location.assign(data.redirect_to);
    });

  return (
    <Dialog
      open={open}
      onClose={() => finish(false)}
      title={t("auth.confirmTitle")}
      command="confirm"
      size="sm"
      dismissible={!busy}
      initialFocus={passwordRef}
      footer={
        <>
          {viaAuthentik ? (
            <Button disabled={busy} onClick={goToAuthentik}>
              {t("auth.confirmAuthentik")}
            </Button>
          ) : (
            <Button type="submit" form={formId} disabled={busy || !password}>
              {t("common.confirm")}
            </Button>
          )}
          <Button variant="alt" disabled={busy} onClick={() => finish(false)}>
            {t("common.cancel")}
          </Button>
        </>
      }
    >
      <p className="mt-0">{t(viaAuthentik ? "auth.confirmTextAuthentik" : "auth.confirmText")}</p>
      {!viaAuthentik && (
        <form id={formId} onSubmit={submit} noValidate>
          <Field label={t("beheer.ssoPassword")}>
            <Input
              ref={passwordRef}
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </Field>
          <Field label={t("beheer.ssoCode")}>
            <Input
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={8}
              value={code}
              onChange={(event) => setCode(event.target.value)}
            />
          </Field>
        </form>
      )}
      {error && (
        <Callout tone="err" role="alert" className="mt-3">
          {error}
        </Callout>
      )}
    </Dialog>
  );
}
