import { useEffect, useMemo, useRef, useState } from "react";
import { Dialog } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import { type ThemeColor, replaceColors, themeColors } from "../lib/theme-colors";
import { formatColor, parseColor } from "../template/generate";

/** Zo lang na de laatste wijziging gaat de nieuwe CSS naar de editor (en de preview). */
const APPLY_DELAY_MS = 120;

export interface ThemeColorsDialogProps {
  /** De CSS toen het paneel openging, of `null` als het dicht is. Ook "terug naar origineel". */
  base: string | null;
  onClose: () => void;
  /** Naar de eerste plek van een kleur in de editor springen. */
  onPick: (color: ThemeColor) => void;
  /** Nieuwe CSS met de gekozen kleuren: de editor (en dus de preview) volgt meteen. */
  onApply: (css: string) => void;
  /** Bewaren als nieuw thema met deze kleuren; dit thema gaat terug naar het origineel. */
  onSaveVariant?: (name: string, css: string) => Promise<boolean>;
  variantName?: string;
  readOnly?: boolean;
}

/**
 * Het kleurpaneel (R11-4, R12-2): elke kleur van het thema als staal, met hex en RGB. Een
 * wijziging staat meteen in de editor en de preview. Werkt op elk thema, ook zonder palet: de
 * kleuren komen uit de CSS zelf, en bij een kleur in een eigen variabele (`--x: #123`) staat de
 * naam erbij. Ongedaan maken met "Terug naar origineel" of Ctrl+Z.
 */
export function ThemeColorsDialog(props: ThemeColorsDialogProps) {
  const { t } = useI18n();
  return (
    <Dialog
      open={props.base !== null}
      onClose={props.onClose}
      title={t("editor.colorsTitle")}
      description={t("editor.colorsPanelHint")}
    >
      {props.base !== null && <ColorPanel {...props} base={props.base} />}
    </Dialog>
  );
}

function ColorPanel({
  base,
  onClose,
  onPick,
  onApply,
  onSaveVariant,
  variantName = "",
  readOnly = false,
}: ThemeColorsDialogProps & { base: string }) {
  const { t, tc } = useI18n();
  const colors = useMemo(() => themeColors(base), [base]);
  const [changes, setChanges] = useState<ReadonlyMap<string, string>>(new Map());
  const [name, setName] = useState(variantName);
  const [saving, setSaving] = useState(false);
  const applied = useRef(false);

  useEffect(() => {
    if (!applied.current && changes.size === 0) return;
    applied.current = true;
    const timer = window.setTimeout(
      () => onApply(replaceColors(base, changes).css),
      APPLY_DELAY_MS,
    );
    return () => window.clearTimeout(timer);
  }, [base, changes, onApply]);

  const change = (from: string, to: string) =>
    setChanges((current) => {
      const next = new Map(current);
      if (to === from) next.delete(from);
      else next.set(from, to);
      return next;
    });

  const reset = () => {
    setChanges(new Map());
    onApply(base);
  };

  const saveVariant = async () => {
    if (!onSaveVariant || !name.trim() || changes.size === 0) return;
    setSaving(true);
    try {
      if (await onSaveVariant(name.trim(), replaceColors(base, changes).css)) {
        applied.current = false;
        setChanges(new Map());
        onApply(base);
        onClose();
      }
    } finally {
      setSaving(false);
    }
  };

  if (colors.length === 0)
    return <p className="m-0 text-[13px] text-white/70">{t("editor.colorsEmpty")}</p>;

  return (
    <div className="grid gap-3">
      <p className="m-0 text-[12.5px] text-white/70">{tc("editor.colorsHint", colors.length)}</p>
      <ul className="m-0 flex max-h-[50vh] list-none flex-col gap-1.5 overflow-y-auto p-0">
        {colors.map((color) => (
          <ColorRow
            key={color.value}
            color={color}
            current={changes.get(color.value) ?? color.value}
            readOnly={readOnly}
            onChange={(to) => change(color.value, to)}
            onPick={() => onPick(color)}
          />
        ))}
      </ul>
      {!readOnly && (
        <div className="grid gap-2 border-t border-white/10 pt-3">
          {onSaveVariant && (
            <div className="flex flex-wrap items-center gap-2">
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                aria-label={t("editor.colorsVariantName")}
                placeholder={t("editor.colorsVariantName")}
                maxLength={120}
                className="min-w-0 flex-1 rounded border border-white/20 bg-black/40 px-2 py-1 text-[12.5px]"
                data-testid="colors-variant-name"
              />
              <button
                type="button"
                disabled={saving || changes.size === 0 || !name.trim()}
                onClick={() => void saveVariant()}
                className="rounded border border-white/20 px-2.5 py-1 text-[12.5px] hover:bg-white/8 disabled:opacity-50"
                data-testid="colors-save-variant"
              >
                {t("editor.colorsSaveVariant")}
              </button>
            </div>
          )}
          <div className="flex flex-wrap items-center justify-end gap-2">
            <span className="mr-auto text-[12px] text-white/60" data-testid="colors-changed">
              {tc("editor.colorsChanged", changes.size)}
            </span>
            <button
              type="button"
              disabled={changes.size === 0}
              onClick={reset}
              className="rounded px-2.5 py-1 text-[12.5px] text-white/80 hover:bg-white/8 disabled:opacity-50"
              data-testid="colors-reset"
            >
              {t("editor.colorsReset")}
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded border border-white/20 px-2.5 py-1 text-[12.5px] hover:bg-white/8"
              data-testid="colors-done"
            >
              {t("editor.colorsKeep")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

const clamp = (value: number) => Math.max(0, Math.min(255, Math.round(value)));

function ColorRow({
  color,
  current,
  readOnly,
  onChange,
  onPick,
}: {
  color: ThemeColor;
  current: string;
  readOnly: boolean;
  onChange: (to: string) => void;
  onPick: () => void;
}) {
  const { t, tc } = useI18n();
  const rgba = parseColor(current);
  const hex = rgba ? formatColor({ ...rgba, a: 1 }) : null;
  // Wat je typt, tot Enter of het veld verlaten; daarna weer de huidige waarde.
  const [typed, setTyped] = useState<string | null>(null);
  const text = typed ?? current;
  const changed = current !== color.value;

  const setChannel = (channel: "r" | "g" | "b", raw: string) => {
    if (!rgba) return;
    const value = Number(raw);
    if (!Number.isFinite(value)) return;
    onChange(formatColor({ ...rgba, [channel]: clamp(value) }));
  };
  const setHex = (value: string) => {
    const picked = parseColor(value);
    if (!picked) return;
    // De doorzichtigheid van de oorspronkelijke kleur blijft.
    onChange(formatColor({ ...picked, a: rgba?.a ?? 1 }));
  };
  const commitText = () => {
    const value = text.trim().toLowerCase();
    setTyped(null);
    if (!value || value === current) return;
    if (parseColor(value) || /^hsla?\([^()]*\)$/.test(value)) onChange(value);
  };

  return (
    <li
      className="grid gap-1.5 rounded border border-white/10 px-2 py-1.5"
      data-testid={`color-${color.value}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        {hex && !readOnly ? (
          <input
            type="color"
            value={hex}
            onChange={(event) => setHex(event.target.value)}
            aria-label={t("editor.colorsPick", { color: color.value })}
            className="h-6 w-8 shrink-0 cursor-pointer rounded border border-white/30 bg-transparent p-0"
          />
        ) : (
          <span
            aria-hidden="true"
            className="h-6 w-8 shrink-0 rounded border border-white/30"
            style={{ background: current }}
          />
        )}
        <button
          type="button"
          onClick={onPick}
          title={t("editor.colorsJump", { line: color.line })}
          className="flex min-w-0 flex-1 items-center gap-2 rounded px-1 text-left text-[12.5px] hover:bg-white/8"
        >
          <code className="truncate font-mono text-[12px]">
            {changed ? (
              <>
                <s className="text-white/50">{color.value}</s> {current}
              </>
            ) : (
              color.value
            )}
          </code>
          {color.variables?.length ? (
            <span className="truncate font-mono text-[11.5px] text-white/60">
              {color.variables.join(", ")}
            </span>
          ) : null}
          <span className="ml-auto shrink-0 text-[12px] text-white/60">
            {tc("editor.colorsCount", color.count)}
          </span>
        </button>
        {changed && !readOnly && (
          <button
            type="button"
            onClick={() => onChange(color.value)}
            aria-label={t("editor.colorsUndoOne", { color: color.value })}
            title={t("editor.colorsUndoOne", { color: color.value })}
            className="rounded px-1.5 text-[13px] hover:bg-white/8"
          >
            ↺
          </button>
        )}
      </div>
      {!readOnly && (
        <div className="flex flex-wrap items-center gap-1.5 pl-10 text-[12px]">
          <input
            value={text}
            onChange={(event) => setTyped(event.target.value)}
            onBlur={commitText}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                commitText();
              }
            }}
            aria-label={t("editor.colorsValue", { color: color.value })}
            className="w-36 min-w-0 rounded border border-white/20 bg-black/40 px-1.5 py-0.5 font-mono"
            data-testid={`color-text-${color.value}`}
          />
          {rgba &&
            (["r", "g", "b"] as const).map((channel) => (
              <label key={channel} className="inline-flex items-center gap-1">
                <span className="font-mono text-white/60 uppercase">{channel}</span>
                <input
                  type="number"
                  min={0}
                  max={255}
                  value={rgba[channel]}
                  onChange={(event) => setChannel(channel, event.target.value)}
                  aria-label={t("editor.colorsChannel", {
                    channel: channel.toUpperCase(),
                    color: color.value,
                  })}
                  className="w-14 rounded border border-white/20 bg-black/40 px-1 py-0.5 font-mono"
                />
              </label>
            ))}
        </div>
      )}
    </li>
  );
}
