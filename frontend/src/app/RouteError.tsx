import { useEffect, useState } from "react";
import { isRouteErrorResponse, useLocation, useRouteError } from "react-router";
import { Button, ButtonLink, PageHeader, Terminal } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { isChunkLoadError, isServerReachable } from "./stale-chunk";

function technicalText(error: unknown): string {
  if (isRouteErrorResponse(error)) return `${error.status} ${error.statusText}`;
  if (error instanceof Error) return error.message.slice(0, 300);
  return String(error).slice(0, 300);
}

/**
 * Foutscherm van de router (`errorElement`) in de stijl van de app, in plaats van de kale
 * ontwikkelaarsmelding van React Router. Herkent een chunk van een oudere build (de app is
 * bijgewerkt terwijl de tab openstond) en biedt dan "Herladen" aan; antwoordt de server niet, dan
 * zegt het dat de verbinding weg is. Binnen de shell blijven
 * navigatie en terminalbalk staan; `standalone` is voor een fout in de shell zelf.
 */
export function RouteError({ standalone = false }: { standalone?: boolean }) {
  const { t } = useI18n();
  const error = useRouteError();
  const { pathname } = useLocation();
  const chunk = isChunkLoadError(error);
  const [offline, setOffline] = useState(() => !globalThis.navigator.onLine);
  useEffect(() => {
    if (!chunk) return;
    let current = true;
    void isServerReachable().then((yes) => {
      if (current) setOffline(!yes);
    });
    return () => {
      current = false;
    };
  }, [chunk]);
  const kind = !chunk ? "routeError" : offline ? "offline" : "stale";

  return (
    <section className={cn(standalone && "mx-auto max-w-[980px] px-4 py-10")}>
      <PageHeader title={t(`common.${kind}Title`)} hint={t(`common.${kind}Hint`)} />
      <Terminal
        className="mb-4"
        lines={[
          { kind: "cmd", text: `$ lookforge open ${pathname}` },
          {
            kind: "err",
            text: t(`common.${kind}Line`),
          },
          { kind: "dim", text: `# ${technicalText(error)}` },
        ]}
      />
      <div className="flex flex-wrap items-center gap-2.5">
        <Button variant="primary" onClick={() => globalThis.location.reload()}>
          {t("common.reload")}
        </Button>
        <ButtonLink to="/">{t("common.notFoundBack")}</ButtonLink>
      </div>
    </section>
  );
}
