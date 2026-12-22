import { Link } from "react-router";
import { DEFAULT_HOST, useHosts } from "@/api/queries/hosts";
import { Category } from "@/components/ui";
import { isLocalBaseUrl } from "@/features/hosts/lib/base-url";
import { useMeta } from "@/features/themes/hooks/use-meta";
import { listOf } from "@/features/themes/lib/list";
import { type MessageKey, useI18n } from "@/lib/i18n";

type Step = { done: boolean; title: MessageKey; text: MessageKey; to?: string };

/**
 * "First steps" on the dashboard of a new install: what to do before any app gets a look. Each
 * step is ticked off from what the install already has; the card disappears once every step is
 * done.
 */
export function FirstSteps() {
  const { t } = useI18n();
  const meta = useMeta();
  const hosts = useHosts();
  if (!meta.isSuccess || !hosts.isSuccess) return null;
  const list = listOf(hosts.data);
  const own = list.filter((host) => host.hostname !== DEFAULT_HOST);
  const steps: Step[] = [
    {
      done: !isLocalBaseUrl(meta.data.public_base_url),
      title: "dashboard.firstAddressTitle",
      text: "dashboard.firstAddressText",
    },
    {
      done: list.some((host) => host.hostname === DEFAULT_HOST),
      title: "dashboard.firstDefaultTitle",
      text: "dashboard.firstDefaultText",
      to: "/hosts",
    },
    {
      done: own.length > 0,
      title: "dashboard.firstHostsTitle",
      text: "dashboard.firstHostsText",
      to: "/hosts",
    },
    {
      done: own.length > 0,
      title: "dashboard.firstRuleTitle",
      text: "dashboard.firstRuleText",
      to: "/hosts",
    },
  ];
  if (steps.every((step) => step.done)) return null;
  const left = steps.filter((step) => !step.done).length;
  return (
    <Category
      title={`🚀 ${t("dashboard.firstTitle")}`}
      count={left}
      storageKey="dashboard.firstSteps"
      defaultOpen
    >
      <ol className="m-0 grid list-none gap-2 p-0" data-testid="first-steps">
        {steps.map((step) => (
          <li key={step.title} className="flex gap-2" data-done={step.done || undefined}>
            <span aria-hidden className={step.done ? "text-ok" : "text-muted"}>
              {step.done ? "✓" : "○"}
            </span>
            <div className="min-w-0">
              <p className="m-0 font-bold">
                {step.to && !step.done ? (
                  <Link to={step.to} className="underline">
                    {t(step.title)}
                  </Link>
                ) : (
                  t(step.title)
                )}
                {step.done && <span className="sr-only"> ({t("dashboard.firstDone")})</span>}
              </p>
              {!step.done && <p className="m-0 text-[13px] text-muted">{t(step.text)}</p>}
            </div>
          </li>
        ))}
      </ol>
    </Category>
  );
}
