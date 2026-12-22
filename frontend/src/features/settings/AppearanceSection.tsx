import { type ChangeEvent, useState } from "react";
import { isApiError } from "@/api/client";
import {
  type AppearanceKind,
  type AppearanceView,
  useAppearanceSettings,
  useDeleteAppearanceImage,
  useSaveAppearance,
  useUploadAppearanceImage,
} from "@/api/queries/appearance";
import { useDisabledPlugins } from "@/api/queries/plugins";
import { Button, Category, Checkbox, Field, Input, Loading, Tag, toast } from "@/components/ui";
import { contrast, parseHex, readableOn, textOn, toHex } from "@/lib/appearance";
import { useI18n } from "@/lib/i18n";

const MAX_BYTES: Record<AppearanceKind, number> = {
  logo: 1024 * 1024,
  achtergrond: 5 * 1024 * 1024,
};
const ACCEPT = "image/png,image/jpeg,image/webp";
const DARK = { r: 0, g: 0, b: 0 };
const LIGHT = { r: 255, g: 255, b: 255 };

function errorText(error: unknown): string {
  if (isApiError(error)) return error.detail ?? error.title;
  return error instanceof Error ? error.message : String(error);
}

/**
 * Beheer › Uiterlijk van LookForge, plugin uiterlijk (alleen Admin): accent, achtergrondfoto en
 * logo van het dashboard en het aanmeldscherm. Zonder keuze verandert er niets.
 */
export function AppearanceSection() {
  const { t } = useI18n();
  const disabled = useDisabledPlugins();
  const on =
    (disabled.isSuccess || disabled.isError) && !(disabled.data ?? []).includes("uiterlijk");
  const query = useAppearanceSettings(on);
  if (!on) return null;
  if (query.isError && isApiError(query.error) && [403, 404].includes(query.error.status))
    return null;
  const custom = Boolean(query.data?.accent || query.data?.logo_url || query.data?.has_background);
  return (
    <Category
      title={t("beheer.appearance")}
      meta={
        query.data ? (
          <Tag tone={custom ? "ok" : undefined} data-testid="appearance-status">
            {custom ? t("beheer.appearanceCustom") : t("beheer.appearanceDefault")}
          </Tag>
        ) : null
      }
      defaultOpen={false}
      storageKey="cssthema.beheer.appearance"
    >
      <div className="grid gap-4 px-3.5 pb-3" data-testid="appearance-settings">
        {query.isPending ? (
          <Loading />
        ) : !query.data ? (
          <p className="m-0 text-err">{errorText(query.error)}</p>
        ) : (
          <>
            <p className="m-0 text-[12.5px] text-muted">{t("beheer.appearanceHint")}</p>
            <AccentForm key={query.data.accent ?? ""} data={query.data} />
            <ImageField kind="logo" data={query.data} />
            <ImageField kind="achtergrond" data={query.data} />
          </>
        )}
      </div>
    </Category>
  );
}

function AccentForm({ data }: { data: AppearanceView }) {
  const { t } = useI18n();
  const save = useSaveAppearance();
  const [hex, setHex] = useState(data.accent ?? "#3b82f6");
  const rgb = parseHex(hex);

  const submit = (accent: string | null) =>
    save.mutate(
      { accent, background_on: data.background_on },
      {
        onSuccess: () =>
          toast.ok(accent ? t("beheer.appearanceAccentSaved") : t("beheer.appearanceAccentReset")),
        onError: (error) => toast.err(errorText(error)),
      },
    );
  const setChannel = (channel: "r" | "g" | "b", raw: string) => {
    if (!rgb) return;
    const value = Math.max(0, Math.min(255, Math.round(Number(raw) || 0)));
    setHex(toHex({ ...rgb, [channel]: value }));
  };

  return (
    <fieldset disabled={save.isPending} className="m-0 grid gap-2 border-0 p-0">
      <legend className="mb-1 p-0 text-[13px] font-bold">{t("beheer.appearanceAccent")}</legend>
      <div className="flex flex-wrap items-end gap-2">
        <input
          type="color"
          value={rgb ? hex : "#000000"}
          onChange={(event) => setHex(event.target.value)}
          aria-label={t("beheer.appearanceAccentPick")}
          className="h-10 w-12 shrink-0 cursor-pointer rounded border border-line bg-transparent p-0"
        />
        <Field
          label="Hex"
          className="w-28"
          error={rgb ? undefined : t("beheer.appearanceHexInvalid")}
        >
          <Input
            value={hex}
            maxLength={7}
            onChange={(event) => setHex(event.target.value.trim().toLowerCase())}
            data-testid="appearance-hex"
          />
        </Field>
        {(["r", "g", "b"] as const).map((channel) => (
          <Field key={channel} label={channel.toUpperCase()} className="w-[4.5rem]">
            <Input
              type="number"
              min={0}
              max={255}
              value={rgb ? rgb[channel] : ""}
              disabled={!rgb}
              onChange={(event) => setChannel(channel, event.target.value)}
            />
          </Field>
        ))}
      </div>
      {rgb && <AccentPreview hex={hex} />}
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          size="sm"
          disabled={!rgb || hex === data.accent}
          onClick={() => submit(hex)}
          data-testid="appearance-accent-save"
        >
          {t("beheer.appearanceAccentSave")}
        </Button>
        <Button
          type="button"
          size="sm"
          variant="alt"
          disabled={!data.accent}
          onClick={() => submit(null)}
          data-testid="appearance-accent-reset"
        >
          {t("beheer.appearanceReset")}
        </Button>
      </div>
    </fieldset>
  );
}

/** Een knop in het accent en wat links worden in de donkere en de lichte modus. */
function AccentPreview({ hex }: { hex: string }) {
  const { t } = useI18n();
  const rgb = parseHex(hex)!;
  const modes = [
    { name: t("beheer.appearanceDark"), background: DARK },
    { name: t("beheer.appearanceLight"), background: LIGHT },
  ];
  return (
    <div className="grid gap-1.5 text-[12.5px]" data-testid="appearance-preview">
      <span
        className="inline-flex w-fit items-center rounded-[10px] px-3 py-1.5 font-bold"
        style={{ background: hex, color: textOn(rgb) }}
      >
        {t("beheer.appearanceButton")}
      </span>
      {modes.map(({ name, background }) => {
        const link = readableOn(rgb, background);
        return (
          <span
            key={name}
            className="w-fit rounded px-2 py-1"
            style={{ background: toHex(background), color: toHex(link) }}
          >
            {t("beheer.appearanceLink", {
              mode: name,
              color: toHex(link),
              ratio: contrast(link, background).toFixed(1),
            })}
          </span>
        );
      })}
    </div>
  );
}

function ImageField({ kind, data }: { kind: AppearanceKind; data: AppearanceView }) {
  const { t } = useI18n();
  const upload = useUploadAppearanceImage();
  const remove = useDeleteAppearanceImage();
  const save = useSaveAppearance();
  const busy = upload.isPending || remove.isPending || save.isPending;
  const isLogo = kind === "logo";
  const present = isLogo ? Boolean(data.logo_url) : data.has_background;
  const preview = isLogo ? data.logo_url : data.background_url;

  const pick = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!ACCEPT.split(",").includes(file.type)) {
      toast.err(t("beheer.appearanceTypeRefused"));
      return;
    }
    if (file.size > MAX_BYTES[kind]) {
      toast.err(isLogo ? t("beheer.appearanceLogoTooLarge") : t("beheer.appearanceBgTooLarge"));
      return;
    }
    upload.mutate(
      { kind, file },
      {
        onSuccess: () => toast.ok(t("beheer.appearanceImageSaved")),
        onError: (error) => toast.err(errorText(error)),
      },
    );
  };

  return (
    <fieldset disabled={busy} className="m-0 grid gap-2 border-0 p-0">
      <legend className="mb-1 p-0 text-[13px] font-bold">
        {isLogo ? t("beheer.appearanceLogo") : t("beheer.appearanceBackground")}
      </legend>
      <p className="m-0 text-[12px] text-dim">
        {isLogo ? t("beheer.appearanceLogoHint") : t("beheer.appearanceBgHint")}
      </p>
      {preview && (
        <img
          src={preview}
          alt=""
          className={
            isLogo
              ? "h-10 w-auto max-w-[200px] object-contain"
              : "h-24 w-full max-w-[320px] rounded border border-line object-cover"
          }
        />
      )}
      <div className="flex flex-wrap items-center gap-2">
        <label className="ui-btn inline-flex cursor-pointer items-center rounded-[10px] border border-line px-3.5 py-2 text-[13px] hover:bg-white/8">
          {present ? t("beheer.appearanceReplace") : t("beheer.appearanceUpload")}
          <input
            type="file"
            accept={ACCEPT}
            className="sr-only"
            onChange={pick}
            data-testid={`appearance-file-${kind}`}
          />
        </label>
        {present && (
          <Button
            type="button"
            size="sm"
            variant="alt"
            onClick={() =>
              remove.mutate(kind, {
                onSuccess: () => toast.ok(t("beheer.appearanceImageRemoved")),
                onError: (error) => toast.err(errorText(error)),
              })
            }
            data-testid={`appearance-remove-${kind}`}
          >
            {t("beheer.appearanceReset")}
          </Button>
        )}
      </div>
      {!isLogo && data.has_background && (
        <Checkbox
          label={t("beheer.appearanceBgOn")}
          checked={data.background_on}
          onChange={(event) =>
            save.mutate(
              { accent: data.accent ?? null, background_on: event.target.checked },
              { onError: (error) => toast.err(errorText(error)) },
            )
          }
          data-testid="appearance-bg-on"
        />
      )}
    </fieldset>
  );
}
