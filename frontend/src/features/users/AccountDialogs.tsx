import { type FormEvent, useId, useRef, useState } from "react";
import { Button, Dialog, Field, Input, Pre, Select, toast } from "@/components/ui";
import { FormDialog } from "@/features/themes/components/FormDialog";
import { copyText } from "@/features/themes/lib/clipboard";
import { errorText } from "@/features/themes/lib/errors";
import { useI18n } from "@/lib/i18n";
import { type NewAccount, type OneTimePassword, useCreateUser } from "./queries";

const ROLES = ["viewer", "editor", "admin"] as const;

/** Het commando op de server voor een nieuw account, zoals in de documentatie. */
export const ACCOUNT_COMMAND = "docker compose exec api cssthema-account new <email> --role viewer";

async function copy(text: string, done: string, failed: string) {
  if (await copyText(text)) toast.ok(done);
  else toast.err(failed);
}

/** Uitleg met het servercommando en een kopieerknop (ook zonder dashboard te gebruiken). */
export function AccountCommand() {
  const { t } = useI18n();
  return (
    <div data-testid="account-command">
      <p className="m-0 mb-2 max-w-[80ch] leading-[1.6] text-muted">{t("users.commandIntro")}</p>
      <Pre>{ACCOUNT_COMMAND}</Pre>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <Button
          variant="alt"
          size="sm"
          onClick={() =>
            void copy(ACCOUNT_COMMAND, t("users.commandCopied"), t("users.copyFailed"))
          }
        >
          <span aria-hidden>⧉</span>
          {t("users.commandCopy")}
        </Button>
        <span className="text-[12px] text-dim">{t("users.commandRoles")}</span>
      </div>
    </div>
  );
}

/** Formulier "Nieuwe gebruiker": e-mailadres, rol (standaard Viewer) en een naam. */
export function NewUserDialog({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (result: OneTimePassword) => void;
}) {
  const i18n = useI18n();
  const { t } = i18n;
  const formId = useId();
  const emailRef = useRef<HTMLInputElement>(null);
  const create = useCreateUser();
  const [form, setForm] = useState<NewAccount>({ email: "", role: "viewer", display_name: "" });
  const [error, setError] = useState<string | null>(null);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const email = form.email.trim();
    if (!email.includes("@")) {
      setError(t("users.emailRequired"));
      return;
    }
    setError(null);
    create.mutate(
      { email, role: form.role, display_name: form.display_name?.trim() || null },
      {
        onSuccess: (result) => onCreated(result),
        onError: (failure) => toast.err(errorText(failure, i18n)),
      },
    );
  };

  return (
    <FormDialog
      onClose={onClose}
      title={t("users.newTitle")}
      description={t("users.newDescription")}
      formId={formId}
      submitLabel={create.isPending ? t("users.creating") : t("users.create")}
      busy={create.isPending}
      initialFocus={emailRef}
      size="sm"
    >
      <form id={formId} onSubmit={submit} noValidate>
        <Field label={t("users.email")} error={error ?? undefined}>
          <Input
            ref={emailRef}
            type="email"
            autoComplete="off"
            value={form.email}
            onChange={(event) => setForm({ ...form, email: event.target.value })}
          />
        </Field>
        <Field label={t("users.role")} hint={t("users.roleHint")}>
          <Select
            value={form.role}
            onChange={(event) =>
              setForm({ ...form, role: event.target.value as NewAccount["role"] })
            }
          >
            {ROLES.map((role) => (
              <option key={role} value={role}>
                {t(`users.role_${role}`)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label={t("users.displayName")} hint={t("users.displayNameHint")}>
          <Input
            value={form.display_name ?? ""}
            maxLength={120}
            onChange={(event) => setForm({ ...form, display_name: event.target.value })}
          />
        </Field>
      </form>
    </FormDialog>
  );
}

/** Het eenmalige wachtwoord, één keer getoond, met een kopieerknop. */
export function OneTimePasswordDialog({
  result,
  onClose,
}: {
  result: OneTimePassword | null;
  onClose: () => void;
}) {
  const { t } = useI18n();
  return (
    <Dialog
      open={result !== null}
      onClose={onClose}
      title={t("users.otpTitle", { email: result?.user.email ?? "" })}
      size="sm"
      footer={<Button onClick={onClose}>{t("users.otpDone")}</Button>}
    >
      {result && (
        <div data-testid="one-time-password">
          <p className="m-0 mb-2 leading-[1.6]">
            {t("users.otpText", { hours: result.valid_hours })}
          </p>
          <Pre className="text-[15px] select-all">{result.one_time_password}</Pre>
          <div className="mt-2.5 flex flex-wrap gap-2">
            <Button
              variant="alt"
              size="sm"
              onClick={() =>
                void copy(result.one_time_password, t("users.otpCopied"), t("users.copyFailed"))
              }
            >
              <span aria-hidden>⧉</span>
              {t("users.otpCopy")}
            </Button>
          </div>
          <p className="m-0 mt-3 text-[12px] leading-[1.55] text-dim">{t("users.otpOnce")}</p>
        </div>
      )}
    </Dialog>
  );
}
