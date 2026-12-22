import { Callout, Code } from "@/components/ui";
import { useMeta } from "@/features/themes/hooks/use-meta";
import { useI18n } from "@/lib/i18n";
import { isLocalBaseUrl } from "../lib/base-url";

/**
 * Right after an install `PUBLIC_BASE_URL` is still `http://localhost:8080`. The NPM rule then
 * points every app at its own machine, so nothing gets themed. Shown on the dashboard and on
 * Hosts until the address is set, with the file and the command to do that.
 */
export function LocalBaseUrlCallout() {
  const { t } = useI18n();
  const meta = useMeta();
  const base = meta.data?.public_base_url;
  if (!isLocalBaseUrl(base)) return null;
  return (
    <Callout tone="err" data-testid="local-base-url" title={`⚠ ${t("hosts.localBaseTitle")}`}>
      <p className="m-0">{t("hosts.localBaseText", { url: base ?? "" })}</p>
      <ul className="m-0 mt-1.5 list-disc pl-5">
        <li>
          {t("hosts.localBaseDocker")} <Code>/opt/cssthema/.env</Code> →{" "}
          <Code>cd /opt/cssthema && sudo docker compose up -d</Code>
        </li>
        <li>
          {t("hosts.localBaseDebian")} <Code>/etc/cssthema/cssthema.env</Code> →{" "}
          <Code>sudo systemctl restart cssthema-api cssthema-worker</Code>
        </li>
      </ul>
      <p className="m-0 mt-1.5">{t("hosts.localBaseExample")}</p>
    </Callout>
  );
}
