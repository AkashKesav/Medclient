import { useEffect, useState } from "react";
import { getLeaderboard } from "../../lib/api";
import { useToast } from "../../components/Toast";
import { useAuth } from "../../lib/auth";

type Entry = { user_id: number; name: string; attempts: number; total_score: number; average_score: number; best_score: number };

export default function LeaderboardPage() {
  const [rows, setRows] = useState<Entry[]>([]);
  const [loading, setLoading] = useState(true);
  const { push } = useToast();
  const { user } = useAuth();

  useEffect(() => {
    (async () => {
      try { setRows(await getLeaderboard()); }
      catch (e: any) { push(e?.detail || "Could not load leaderboard.", "error"); }
      finally { setLoading(false); }
    })();
  }, [push]);

  return (
    <div className="p-6 sm:p-8">
      <div className="mb-6">
        <p className="text-sm text-slate-500">Left ribbon / Leaderboard</p>
        <h1 className="text-3xl font-semibold text-slate-900 mt-1">Leaderboard</h1>
        <p className="text-slate-500 mt-1">See how your clinical practice scores compare.</p>
      </div>

      <div className="rounded-3xl bg-white border border-slate-200 shadow-soft overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100">
          <h2 className="font-semibold text-slate-900">Top students</h2>
        </div>
        {loading ? <div className="p-6 text-slate-500">Loading leaderboard...</div> : rows.length === 0 ? (
          <div className="p-10 text-center text-slate-500">No scores yet. Complete a diagnosis to appear here.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="text-left px-6 py-3 font-medium">Rank</th>
                  <th className="text-left px-6 py-3 font-medium">Student</th>
                  <th className="text-left px-6 py-3 font-medium">Attempts</th>
                  <th className="text-left px-6 py-3 font-medium">Average</th>
                  <th className="text-left px-6 py-3 font-medium">Best</th>
                  <th className="text-left px-6 py-3 font-medium">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((r, i) => {
                  const mine = user?.id === r.user_id;
                  return (
                    <tr key={r.user_id} className={mine ? "bg-violet-50/60" : ""}>
                      <td className="px-6 py-4 font-medium text-slate-700">#{i + 1}</td>
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <div className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-semibold ${mine ? "bg-accent text-white" : "bg-slate-100 text-slate-700"}`}>
                            {r.name.slice(0, 1).toUpperCase()}
                          </div>
                          <span className={`font-medium ${mine ? "text-accent" : "text-slate-800"}`}>{r.name}{mine ? " (You)" : ""}</span>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-slate-600">{r.attempts}</td>
                      <td className="px-6 py-4 text-slate-700 font-medium">{r.average_score.toFixed(1)}</td>
                      <td className="px-6 py-4 text-slate-600">{r.best_score.toFixed(1)}</td>
                      <td className="px-6 py-4 text-slate-600">{r.total_score.toFixed(1)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
