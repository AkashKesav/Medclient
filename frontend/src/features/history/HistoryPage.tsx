import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listSessions } from "../../lib/api";
import { useToast } from "../../components/Toast";

type SessionItem = {
  session_id: number;
  case_id: string;
  case_title?: string | null;
  status: string;
  created_at: string;
  updated_at: string;
  latest_total_score?: number | null;
};

export default function HistoryPage() {
  const [items, setItems] = useState<SessionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const { push } = useToast();

  useEffect(() => {
    (async () => {
      try {
        setItems(await listSessions());
      } catch (e: any) {
        push(e?.detail || "Could not load chat history.", "error");
      } finally {
        setLoading(false);
      }
    })();
  }, [push]);

  return (
    <div className="p-6 sm:p-8">
      <div className="mb-6">
        <p className="text-sm text-slate-500">Left ribbon / History</p>
        <h1 className="text-3xl font-semibold text-slate-900 mt-1">Chat history</h1>
        <p className="text-slate-500 mt-1">Resume active sessions or review completed consultations.</p>
      </div>

      <div className="rounded-3xl bg-white border border-slate-200 shadow-soft overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <h2 className="font-semibold text-slate-900">Your sessions</h2>
          <span className="text-sm text-slate-500">{items.length} total</span>
        </div>
        {loading ? (
          <div className="p-6 text-slate-500">Loading sessions...</div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center">
            <p className="font-medium text-slate-800">No chats yet</p>
            <p className="text-sm text-slate-500 mt-1">Start a chat from the dashboard to see it here.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {items.map((s) => (
              <div key={s.session_id} className="px-6 py-4 flex items-center gap-4 hover:bg-slate-50/70">
                <div className="w-11 h-11 rounded-2xl bg-violet-100 text-accent flex items-center justify-center font-semibold shrink-0">
                  {(s.case_title || "C").slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <p className="font-medium text-slate-900 truncate">{s.case_title || s.case_id}</p>
                    <StatusPill status={s.status} />
                  </div>
                  <p className="text-sm text-slate-500 mt-0.5">
                    Updated {new Date(s.updated_at).toLocaleString()}
                    {s.latest_total_score != null && <span className="ml-2 text-slate-400">• Score {Math.round(s.latest_total_score)}</span>}
                  </p>
                </div>
                <Link
                  to={`/chat/${s.session_id}`}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-white hover:border-accent/30 hover:text-accent transition"
                >
                  {s.status === "active" ? "Resume" : "View"}
                </Link>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatusPill({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: "bg-emerald-50 text-emerald-700 border-emerald-200",
    submitted: "bg-violet-50 text-violet-700 border-violet-200",
    closed: "bg-slate-100 text-slate-600 border-slate-200",
  };
  return <span className={`px-2.5 py-1 rounded-full text-xs border ${styles[status] || styles.closed}`}>{status}</span>;
}
