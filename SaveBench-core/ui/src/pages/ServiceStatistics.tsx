import { useCallback, useEffect, useState } from "react";
import { Activity, RefreshCw } from "lucide-react";
import { useLocale } from "@/lib/locale";

type Operation = { operation?: string; done?: number | null; failed?: number | null; total?: number | null; rate?: number | null };
type ServiceStats = {
  ok: boolean; stale?: boolean; age?: number | null; closed?: boolean | null; cooldown?: boolean | null;
  reopenIn?: number | null; onlineNow?: number | null; totalUsers?: number | null; usersPerDay?: number | null;
  weeklyActiveUsers?: number | null; weeklyJobs?: number | null; savesPerMin?: number | null;
  resignRate?: number | null; successRate?: number | null; done?: number | null; failed?: number | null;
  total?: number | null; operations?: Operation[] | null;
};

export default function ServiceStatistics() {
  const { t } = useLocale();
  const [data, setData] = useState<ServiceStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const response = await fetch("/api/garlic/stats", { credentials: "same-origin", cache: "no-store" });
      if (!response.ok) throw new Error("Statistics unavailable");
      const next = await response.json() as ServiceStats;
      setData(next.ok ? next : null);
      setFailed(!next.ok);
    } catch { setData(null); setFailed(true); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const initial = window.setTimeout(() => void refresh(), 0);
    const timer = window.setInterval(() => void refresh(), 15000);
    return () => { window.clearTimeout(initial); window.clearInterval(timer); };
  }, [refresh]);
  const number = (value?: number | null) => typeof value === "number" && Number.isFinite(value) ? new Intl.NumberFormat().format(value) : "—";
  const rate = (value?: number | null) => typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(1)}%` : "—";
  const metrics = [
    ["Online now", number(data?.onlineNow)], ["Total users", number(data?.totalUsers)],
    ["Users per day", number(data?.usersPerDay)], ["Weekly active", number(data?.weeklyActiveUsers)],
    ["Weekly jobs", number(data?.weeklyJobs)], ["Saves per minute", number(data?.savesPerMin)],
    ["Resign rate", rate(data?.resignRate)], ["Success rate", rate(data?.successRate)],
  ];
  const queue = !data ? t("Unavailable") : data.closed ? t("Closed") : data.cooldown ? t("Cooldown") : data.closed === false ? t("Open") : t("Unknown");
  const percent = data?.total && data.done != null ? Math.min(100, Math.max(0, data.done / data.total * 100)) : 0;
  return <section className="public-stats" aria-label={t("GarlicSaves service statistics")}>
    <div className="public-stats-heading"><div><span className="workspace-eyebrow">{t("PUBLIC SERVICE DATA")}</span><h2>{t("GarlicSaves service statistics")}</h2><p>{t("Public queue and processing figures. Updates while this page is open.")}</p></div>
      <button type="button" className="workspace-link-button" onClick={() => void refresh()} disabled={loading}><RefreshCw />{loading ? t("Updating…") : t("Refresh")}</button></div>
    <div className="public-stats-status"><span><Activity aria-hidden="true" />{t("Free queue")} · <strong>{queue}</strong></span><small>{data ? `${data.stale ? t("Last good update") : t("Updated")} · ${number(data.age)}s` : failed ? t("Service statistics unavailable") : t("Checking…")}</small></div>
    <div className="public-stats-grid">{metrics.map(([label, value]) => <div key={label}><span>{t(label)}</span><strong>{value}</strong></div>)}</div>
    <div className="public-stats-detail"><h3>{t("All jobs")}</h3><div className="public-stats-bar" role="progressbar" aria-label={t("Completed jobs")} aria-valuenow={Math.round(percent)} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${percent}%` }} /></div><p>{number(data?.done)} {t("completed")} · {number(data?.failed)} {t("failed")} · {number(data?.total)} {t("total")}</p></div>
    <div className="public-stats-detail"><h3>{t("Operations")}</h3><div className="public-stats-table"><table><thead><tr>{["Operation", "Completed", "Failed", "Total", "Success"].map(label => <th key={label} scope="col">{t(label)}</th>)}</tr></thead><tbody>
      {data?.operations?.length ? data.operations.map((op, index) => <tr key={`${op.operation}-${index}`}><td>{op.operation || "—"}</td><td>{number(op.done)}</td><td>{number(op.failed)}</td><td>{number(op.total)}</td><td>{rate(op.rate)}</td></tr>) : <tr><td colSpan={5}>{t("No operation breakdown reported.")}</td></tr>}
    </tbody></table></div></div>
  </section>;
}
