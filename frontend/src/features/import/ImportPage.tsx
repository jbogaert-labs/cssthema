import { useSearchParams } from "react-router";
import { usePluginOn } from "@/api/queries/plugins";
import { useShellCommand } from "@/app/shell-command";
import { Callout, PageHeader, TabPanel, Tabs } from "@/components/ui";
import { useRole } from "@/features/auth/queries";
import { useI18n } from "@/lib/i18n";
import { LocalFilesPanel } from "./components/LocalFilesPanel";
import { ScriptsPanel } from "./components/ScriptsPanel";
import { UploadPanel } from "./components/UploadPanel";

type ImportTab = "server" | "upload" | "scripts";

const TABS_ID = "import";

function tabOf(value: string | null, localFiles: boolean, canWrite: boolean): ImportTab {
  if (!canWrite) return "scripts";
  if (value === "upload" || value === "scripts") return value;
  return localFiles ? "server" : "upload";
}

/**
 * Import (`/import`): handgemaakte CSS-bestanden van de server binnenhalen, een `.css` /
 * `.cssthema.zip` / `.js` uploaden, en de thema-scripts (`/<naam>.js`) beheren. Exporteren staat
 * bij het thema zelf (menu op de kaart).
 */
export function ImportPage() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  // Plugin "Lokale CSS-bestanden" uit: geen tab voor de bestanden op de server.
  // A Viewer imports nothing: only the scripts, to look at.
  const { canWrite } = useRole();
  const localFiles = usePluginOn("lokale-bestanden") && canWrite;
  const tab = tabOf(params.get("tab"), localFiles, canWrite);

  // De tab Uploaden zet zijn eigen commando (`lookforge scripts upload …` als er alleen
  // scripts gekozen zijn).
  useShellCommand(
    tab === "server" ? "lookforge import --local" : tab === "scripts" && "lookforge scripts",
  );

  const setTab = (next: ImportTab) =>
    setParams(
      (previous) => {
        const search = new URLSearchParams(previous);
        if (next === (localFiles ? "server" : "upload")) search.delete("tab");
        else search.set("tab", next);
        return search;
      },
      { replace: true },
    );

  return (
    <section>
      <PageHeader title={t("import.title")} hint={t("import.hint")} />
      {!canWrite && (
        <Callout tone="mid" className="mb-3.5">
          {t("import.viewerReadOnly")}
        </Callout>
      )}
      <Tabs<ImportTab>
        id={TABS_ID}
        label={t("import.tabsLabel")}
        value={tab}
        onValueChange={setTab}
        items={[
          ...(localFiles
            ? [{ value: "server" as const, label: `🗄️ ${t("import.tabServer")}` }]
            : []),
          ...(canWrite ? [{ value: "upload" as const, label: `⬆️ ${t("import.tabUpload")}` }] : []),
          { value: "scripts", label: `📜 ${t("import.tabScripts")}` },
        ]}
        className="mb-3.5"
      />
      {localFiles && (
        <TabPanel id={TABS_ID} value="server" selected={tab} className="p-0.5">
          <LocalFilesPanel />
        </TabPanel>
      )}
      {canWrite && (
        <TabPanel id={TABS_ID} value="upload" selected={tab} className="p-0.5">
          <UploadPanel />
        </TabPanel>
      )}
      <TabPanel id={TABS_ID} value="scripts" selected={tab} className="p-0.5">
        <ScriptsPanel />
      </TabPanel>
    </section>
  );
}
