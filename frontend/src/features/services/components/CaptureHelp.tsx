import { Pre } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Eenmalig op de pc (zie `scripts/capture/README.md`). */
const setupCommands = (npmHost: string) =>
  [
    "pip install -U playwright",
    "python -m playwright install chromium",
    `python vastleggen.py login --npm http://${npmHost}:81`,
  ].join("\n");

/** Het script met zijn uitleg: het zit niet in de images. */
const SCRIPT_URL = "https://github.com/jbogaert-labs/lookforge/tree/main/scripts/capture";

const RUN_COMMAND = "python vastleggen.py alles";

/** Hoe je een capture-zip maakt: installeren en inloggen, `alles` draaien, de delen uploaden. */
export function CaptureHelp({ className }: { className?: string }) {
  const { t } = useI18n();
  return (
    <ol
      data-capture-help=""
      className={cn(
        "m-0 flex max-w-[80ch] list-decimal flex-col gap-2.5 pl-5 text-[12.5px] leading-[1.6] whitespace-normal text-muted",
        className,
      )}
    >
      <li>
        <a
          href={SCRIPT_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="text-fg underline underline-offset-2 hover:text-white"
        >
          {t("services.helpScript")}
          <span aria-hidden> ↗</span>
        </a>
      </li>
      <li>
        {t("services.helpSetup")}
        <Pre className="mt-1.5">{setupCommands(t("services.helpNpmHost"))}</Pre>
      </li>
      <li>
        {t("services.helpRun")}
        <Pre className="mt-1.5">{RUN_COMMAND}</Pre>
      </li>
      <li>{t("services.helpUpload")}</li>
    </ol>
  );
}
