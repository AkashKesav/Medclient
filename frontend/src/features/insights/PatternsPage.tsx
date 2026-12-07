import { useEffect, useState } from "react";
import { getPatterns } from "../../lib/api";
import { useToast } from "../../components/Toast";

export default function PatternsPage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const { push } = useToast();

  useEffect(() => {
    (async () => {
      try { setData(await getPatterns()); }
      catch (e: any) { push(e?.detail || "Could not load patterns.", "error"); }
      finally { setLoading(false); }
    })();
  }, [push]);

  const weak = data?.weak_areas || [];
  const mistakes = data?.common_mistakes || [];
  const strengths = data?.strengths || [];
  const trend = data?.score_trend || [];

  return (
    <div className="p-6 sm:p-8">
      <div className="mb-6">
        <p className="text-sm text-slate-500">Left ribbon / Patterns and mistakes</p>
        <h1 className="text-3xl font-semibold text-slate-900 mt-1">Patterns and mistakes</h1>
        <p className="text-slate-500 mt-1">See where you are improving and what to focus on next.</p>
      </div>

      {loading ? <div className="text-slate-500">Loading insights...</div> : (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-3 gap-6">
            <InsightCard title="Weak areas" subtitle="Lowest average rubric areas" empty="No rubric data yet." hasContent={weak.length > 0}>
              <div className="space-y-3">
                {weak.map((w: any) => (
                  <div key={w.label}>
                    <div className="flex justify-between text-sm mb-1">
                      <span className="text-slate-700">{w.label}</span>
                      <span className="text-slate-500">{Number(w.value).toFixed(0)}/100</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full bg-amber-400 rounded-full" style={{ width: `${Math.min(100, Number(w.value))}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </InsightCard>

            <InsightCard title="Common mistakes" subtitle="Repeated improvement areas" empty="No repeated mistakes identified yet." hasContent={mistakes.length > 0}>
              <ul className="space-y-2">
                {mistakes.map((m: any) => (
                  <li key={m.label} className="flex items-start gap-2 text-sm text-slate-700">
                    <span className="mt-1 w-1.5 h-1.5 rounded-full bg-rose-400 shrink-0" />
                    <span className="flex-1">{m.label}</span>
                    <span className="text-xs text-slate-400">{m.value}x</span>
                  </li>
                ))}
              </ul>
            </InsightCard>

            <InsightCard title="Strengths" subtitle="What you do consistently well" empty="Strengths will appear after scored attempts." hasContent={strengths.length > 0}>
              <ul className="space-y-2">
                {strengths.map((s: any) => (
                  <li key={s.label} className="flex items-start gap-2 text-sm text-slate-700">
                    <span className="mt-1 w-1.5 h-1.5 rounded-full bg-emerald-500 shrink-0" />
                    <span className="flex-1">{s.label}</span>
                    <span className="text-xs text-slate-400">{s.value}x</span>
                  </li>
                ))}
              </ul>
            </InsightCard>
          </div>

          <div className="rounded-3xl bg-white border border-slate-200 shadow-soft p-6">
            <div className="flex items-center justify-between gap-4 mb-4">
              <div>
                <h2 className="font-semibold text-slate-900">Score trend</h2>
                <p className="text-sm text-slate-500">Recent attempt scores (total).</p>
              </div>
              <span className="text-sm text-slate-500">{data?.total_attempts || 0} attempts</span>
            </div>
            {trend.length === 0 ? (
              <div className="text-sm text-slate-500 py-6">No score trend yet.</div>
            ) : (
              <div className="flex items-end gap-3 h-52 pt-4">
                {trend.map((t: any) => (
                  <div key={t.attempt_id} className="flex-1 flex flex-col items-center gap-2 min-w-0">
                    <div className="text-xs text-slate-500">{Math.round(t.total_score)}</div>
                    <div className="w-full bg-slate-100 rounded-t-xl relative flex items-end" style={{ height: "160px" }}>
                      <div className="w-full bg-gradient-to-t from-accent to-violet-400 rounded-t-xl" style={{ height: `${Math.max(4, Math.min(100, t.total_score))}%` }} />
                    </div>
                    <div className="text-[11px] text-slate-400 truncate w-full text-center">{(t.date || "").slice(5)}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function InsightCard({
  title,
  subtitle,
  empty,
  children,
  hasContent,
}: {
  title: string;
  subtitle: string;
  empty: string;
  children: React.ReactNode;
  hasContent: boolean;
}) {
  return (
    <div className="rounded-3xl bg-white border border-slate-200 shadow-soft p-6">
      <h2 className="font-semibold text-slate-900">{title}</h2>
      <p className="text-sm text-slate-500 mt-1 mb-4">{subtitle}</p>
      {hasContent ? children : <p className="text-sm text-slate-500">{empty}</p>}
    </div>
  );
}
