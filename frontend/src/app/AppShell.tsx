import { useEffect, useRef } from "react";
import { Outlet, ScrollRestoration, useLocation } from "react-router";
import { BackgroundCanvas } from "@/components/BackgroundCanvas";
import { useDisabledPlugins } from "@/api/queries/plugins";
import { ButtonLink, Card, CardBody, TerminalBar, Toaster } from "@/components/ui";
import { AppLogo } from "./AppLogo";
import { SHAKE_TARGET_ID } from "@/lib/fx";
import { useI18n } from "@/lib/i18n";
import { useGoKeys } from "@/lib/go-keys";
import { useSlashSearch } from "@/lib/slash-search";
import { useReducedMotion } from "@/lib/motion";
import type { NetworkMode } from "@/lib/particles";
import { useAuthState } from "@/features/auth/queries";
import { isNavItemActive, isWideRoute, mainNav } from "./nav";
import { AppShortcuts } from "./AppShortcuts";
import { OpenDashboardBanner } from "./OpenDashboardBanner";
import { SessionExpiredBanner } from "./SessionExpired";
import { routeCommand } from "./shell-command";
import {
  BackgroundToggle,
  LanguageToggle,
  LogoutButton,
  SystemStatus,
  ThemeSelect,
} from "./ShellControls";
import { useUiStore } from "./ui-store";

function MainNav({ pathname }: { pathname: string }) {
  const { t } = useI18n();
  const { data: auth } = useAuthState();
  const admin = !!auth && auth.mode !== "geen" && auth.user?.role === "admin";
  const off = useDisabledPlugins().data ?? [];
  const listRef = useRef<HTMLUListElement>(null);
  // Op een smal scherm is het menu één rij die horizontaal scrolt: houd de huidige pagina in
  // beeld.
  useEffect(() => {
    const current = listRef.current?.querySelector<HTMLElement>('[aria-current="page"]');
    if (current && typeof current.scrollIntoView === "function") {
      current.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }, [pathname]);
  return (
    <nav aria-label={t("nav.label")} className="min-w-0">
      <ul
        ref={listRef}
        className="m-0 flex list-none flex-wrap gap-2.5 p-0 max-sm:-mx-1 max-sm:flex-nowrap max-sm:gap-1.5 max-sm:overflow-x-auto max-sm:px-1 max-sm:pb-1 max-sm:[scrollbar-width:thin]"
      >
        {mainNav
          .filter((item) => admin || !item.adminOnly)
          .filter((item) => !item.plugin || !off.includes(item.plugin))
          .map((item) => (
            <li key={item.to} className="max-sm:shrink-0">
              <ButtonLink
                to={item.to}
                active={isNavItemActive(item, pathname)}
                className="max-sm:gap-1.5 max-sm:px-3 max-sm:py-2"
              >
                <span aria-hidden>{item.emoji}</span>
                {t(item.labelKey)}
              </ButtonLink>
            </li>
          ))}
      </ul>
    </nav>
  );
}

/**
 * App-shell zoals aiverslag: één gecentreerde glazen kaart met terminalbalk, daaronder de
 * navigatieknoppen met rechts systeemstatus, achtergrond- en taalschakelaar, en de pagina.
 */
export function AppShell() {
  const { t } = useI18n();
  const { pathname } = useLocation();
  const wide = isWideRoute(pathname);
  const reducedMotion = useReducedMotion();
  useSlashSearch();
  useGoKeys();
  const backgroundEnabled = useUiStore((state) => state.backgroundEnabled);
  const commandOverride = useUiStore((state) => state.commandOverride);
  const mode: NetworkMode =
    !backgroundEnabled || reducedMotion ? "off" : wide ? "paused" : "running";

  return (
    <div className="ui-stage">
      <BackgroundCanvas mode={mode} />
      <a
        href="#main"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("main")?.focus();
        }}
        className="sr-only rounded-[10px] bg-btn px-4 py-2 font-bold text-btn-fg focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[90]"
      >
        {t("common.skipToContent")}
      </a>
      <div id={SHAKE_TARGET_ID} className="ui-wrap" data-wide={wide}>
        <Card>
          <TerminalBar command={commandOverride ?? routeCommand(pathname)} />
          <CardBody>
            <header className="mb-[22px] flex flex-wrap items-center gap-x-2.5 gap-y-3 border-b border-line pb-[18px]">
              <AppLogo />
              <MainNav pathname={pathname} />
              <div className="ml-auto flex flex-wrap items-center gap-1.5">
                <SystemStatus />
                <BackgroundToggle />
                <ThemeSelect />
                <LanguageToggle />
                <LogoutButton />
              </div>
            </header>
            <SessionExpiredBanner />
            <OpenDashboardBanner />
            <main id="main" tabIndex={-1} className="min-w-0 outline-none">
              <Outlet />
            </main>
          </CardBody>
        </Card>
      </div>
      <Toaster />
      <AppShortcuts />
      <ScrollRestoration />
    </div>
  );
}
