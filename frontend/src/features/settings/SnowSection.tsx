import { type FormEvent, useState } from "react";
import { isApiError } from "@/api/client";
import { useDisabledPlugins } from "@/api/queries/plugins";
import { type SnowTheme, useSaveSnowSettings, useSnowSettings } from "@/api/queries/snow";
import { useThemeIndex } from "@/api/queries/themes";
import {
  Button,
  Category,
  Checkbox,
  Field,
  Input,
  Loading,
  Select,
  Tag,
  toast,
} from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import { validDay } from "./snow-day";

function errorText(error: unknown): string {
  if (isApiError(error)) return error.detail ?? error.title;
  return error instanceof Error ? error.message : String(error);
}

/**
 * Beheer > Sneeuw, plugin sneeuw (alleen Admin): per thema het winter-effect aan of uit, met een
 * periode die elk jaar terugkomt en een hoeveelheid. Hosts volgen zonder opnieuw te publiceren.
 */
export function SnowSection() {
  const { t } = useI18n();
  const disabled = useDisabledPlugins();
  const on = (disabled.isSuccess || disabled.isError) && !(disabled.data ?? []).includes("sneeuw");
  const query = useSnowSettings(on);
  if (!on) return null;
  if (query.isError && isApiError(query.error) && [403, 404].includes(query.error.status))
    return null;
  const count = query.data?.themes.filter((item) => item.enabled).length ?? 0;
  return (
    <Category
      title={t("beheer.snow")}
      meta={
        query.data ? (
          <Tag tone={count > 0 ? "ok" : undefined} data-testid="snow-status">
            {count > 0 ? t("beheer.snowCount", { count }) : t("beheer.snowNone")}
          </Tag>
        ) : null
      }
      defaultOpen={false}
      storageKey="cssthema.beheer.snow"
    >
      <div className="px-3.5 pb-3" data-testid="snow-settings">
        {query.isPending ? (
          <Loading />
        ) : !query.data ? (
          <p className="m-0 text-err">{errorText(query.error)}</p>
        ) : (
          <SnowForm initial={query.data.themes} />
        )}
      </div>
    </Category>
  );
}

function SnowForm({ initial }: { initial: SnowTheme[] }) {
  const { t } = useI18n();
  const save = useSaveSnowSettings();
  const index = useThemeIndex();
  const [rows, setRows] = useState<SnowTheme[]>(initial);
  const [adding, setAdding] = useState("");
  const names = new Map((index.data ?? []).map((theme) => [theme.slug, theme.name]));
  const free = (index.data ?? []).filter((theme) => !rows.some((row) => row.slug === theme.slug));
  const invalid = rows.some((row) => !validDay(row.start) || !validDay(row.end));

  const change = (slug: string, patch: Partial<SnowTheme>) =>
    setRows((current) => current.map((row) => (row.slug === slug ? { ...row, ...patch } : row)));

  const add = () => {
    if (!adding) return;
    setRows((current) => [
      ...current,
      { slug: adding, enabled: true, start: "12-01", end: "02-29", density: 1 },
    ]);
    setAdding("");
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (invalid) return;
    save.mutate(rows, {
      onSuccess: (data) => {
        setRows(data.themes);
        toast.ok(t("beheer.snowSaved"));
      },
      onError: (error) => toast.err(errorText(error)),
    });
  };

  return (
    <form onSubmit={submit} className="grid gap-3" aria-label={t("beheer.snow")}>
      <p className="m-0 text-[12.5px] text-muted">{t("beheer.snowHint")}</p>
      <fieldset disabled={save.isPending} className="m-0 grid gap-3 border-0 p-0">
        {rows.length === 0 && (
          <p className="m-0 text-[12.5px]" data-testid="snow-empty">
            {t("beheer.snowEmpty")}
          </p>
        )}
        {rows.map((row) => (
          <div
            key={row.slug}
            className="grid gap-2 rounded-md border border-border p-2.5"
            data-testid={`snow-row-${row.slug}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Checkbox
                label={names.get(row.slug) ?? row.slug}
                checked={row.enabled}
                onChange={(e) => change(row.slug, { enabled: e.target.checked })}
                data-testid={`snow-on-${row.slug}`}
              />
              <Button
                type="button"
                variant="alt"
                size="sm"
                onClick={() => setRows((current) => current.filter((r) => r.slug !== row.slug))}
              >
                {t("beheer.snowRemove")}
              </Button>
            </div>
            <div className="grid gap-2 sm:grid-cols-3">
              <Field
                label={t("beheer.snowFrom")}
                error={validDay(row.start) ? undefined : t("beheer.snowDayInvalid")}
              >
                <Input
                  value={row.start}
                  inputMode="numeric"
                  placeholder="12-01"
                  maxLength={5}
                  onChange={(e) => change(row.slug, { start: e.target.value.trim() })}
                  data-testid={`snow-from-${row.slug}`}
                />
              </Field>
              <Field
                label={t("beheer.snowTo")}
                error={validDay(row.end) ? undefined : t("beheer.snowDayInvalid")}
              >
                <Input
                  value={row.end}
                  inputMode="numeric"
                  placeholder="02-29"
                  maxLength={5}
                  onChange={(e) => change(row.slug, { end: e.target.value.trim() })}
                  data-testid={`snow-to-${row.slug}`}
                />
              </Field>
              <Field
                id={`snow-density-${row.slug}`}
                label={t("beheer.snowDensity", { value: (row.density ?? 1).toFixed(1) })}
              >
                <input
                  id={`snow-density-${row.slug}`}
                  type="range"
                  min={0.1}
                  max={3}
                  step={0.1}
                  value={row.density ?? 1}
                  onChange={(e) => change(row.slug, { density: Number(e.target.value) })}
                  className="w-full accent-fg"
                  data-testid={`snow-density-${row.slug}`}
                />
              </Field>
            </div>
          </div>
        ))}
        <div className="flex flex-wrap items-end gap-2">
          <Field label={t("beheer.snowAdd")} className="min-w-0 flex-1">
            <Select
              value={adding}
              onChange={(e) => setAdding(e.target.value)}
              data-testid="snow-add-theme"
            >
              <option value="">{t("beheer.snowPick")}</option>
              {free.map((theme) => (
                <option key={theme.slug} value={theme.slug}>
                  {theme.name}
                </option>
              ))}
            </Select>
          </Field>
          <Button type="button" variant="alt" disabled={!adding} onClick={add}>
            {t("beheer.snowAddButton")}
          </Button>
        </div>
        <div>
          <Button type="submit" disabled={save.isPending || invalid} data-testid="snow-save">
            {t("beheer.snowSave")}
          </Button>
        </div>
      </fieldset>
    </form>
  );
}
