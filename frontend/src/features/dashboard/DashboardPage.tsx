import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createRandomSession, getDashboardSummary, type DashboardSummary } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useToast } from "../../components/Toast";

const QUOTES = [
  { text: "Listen to the patient; they are telling you the diagnosis.", author: "William Osler" },
  { text: "Wherever the art of Medicine is loved, there is also a love of Humanity.", author: "Hippocrates" },
  { text: "The good physician treats the disease; the great physician treats the patient who has the disease.", author: "William Osler" },
  { text: "Medicine is a science of uncertainty and an art of probability.", author: "William Osler" },
  { text: "Diagnosis is not the end, but the beginning of practice.", author: "Martin H. Fischer" },
  { text: "The eye sees only what the mind is prepared to comprehend.", author: "Robertson Davies" },
  { text: "In medicine, as in life, the right questions matter as much as the right answers.", author: "Clinical teaching" },
];

function quoteOfDay() {
  const d = new Date();
  const key = Number(`${d.getFullYear()}${d.getMonth() + 1}${d.getDate()}`);
  return QUOTES[key % QUOTES.length];
}

export default function DashboardPage() {
  const { user } = useAuth();
  const { push } = useToast();
  const navigate = useNavigate();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const startingRef = useRef(false);
  const quote = useMemo(() => quoteOfDay(), []);

  useEffect(() => {
    (async () => {
      try {
        setSummary(await getDashboardSummary());
      } catch (e: any) {
        push(e?.detail || "Could not load dashboard.", "error");
      } finally {
        setLoading(false);
      }
    })();
  }, [push]);

  async function startChat() {
    // `starting` is React state and does not update until the next render, so a fast
    // double-click starts two requests — each generating a case and creating a session,
    // with only one navigated to. A ref flips synchronously and blocks the second click.
    if (startingRef.current) return;
    startingRef.current = true;
    setStarting(true);
    try {
      const res = await createRandomSession();
      const sessionId = res?.session?.id;
      if (!sessionId) throw new Error("No session id returned");
      push(`Random case ready: ${res?.case?.title || "New case"}`, "success");
      navigate(`/chat/${sessionId}?entry=1`);
    } catch (e: any) {
      push(e?.detail || "Could not start a chat. Please try again.", "error");
    } finally {
      startingRef.current = false;
      setStarting(false);
    }
  }

  const prev = summary?.previous_score;
  // Average/best only cover model-scored attempts, so distinguish "nothing scored yet" from
  // a genuine zero rather than showing a misleading 0.
  const scoredCount = summary?.stats.scored_attempts_count ?? summary?.stats.attempts_count ?? 0;
  const totalCount = summary?.stats.attempts_count ?? 0;
  const unscoredCount = Math.max(0, totalCount - scoredCount);

  return (
    <div className="min-h-screen flex flex-col bg-[#f7f6fb]">
      <div className="px-6 sm:px-8 pt-7 pb-4 border-b border-slate-200/70 bg-white/70 backdrop-blur">
        <p className="text-sm text-slate-500">Dashboard</p>
        <div className="flex items-end justify-between gap-4 flex-wrap">
          <div>
            <h1 className="text-3xl font-semibold text-slate-900">Welcome back, {user?.name?.trim() || "Student"}</h1>
            <p className="text-slate-500 mt-1">Practice a case, review your feedback, and track your progress.</p>
          </div>
          <div className="text-sm text-slate-500">{new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric", year: "numeric" })}</div>
        </div>
      </div>

      <div className="flex-1 p-6 sm:p-8 space-y-6">
        <div className="grid xl:grid-cols-3 gap-6">
          {/* Previous score */}
          <div className="xl:col-span-2 rounded-3xl bg-white border border-slate-200 shadow-soft p-6">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-sm font-medium text-slate-500">Previous score</p>
                <h2 className="text-xl font-semibold text-slate-900 mt-1">Your latest diagnosis attempt</h2>
              </div>
              <span className="px-3 py-1 rounded-full bg-violet-50 text-accent text-xs font-medium">Performance</span>
            </div>

            {loading ? (
              <div className="mt-8 text-slate-500">Loading score...</div>
            ) : prev ? (
              <div className="mt-6 grid md:grid-cols-[220px_1fr] gap-6 items-center">
                <div className="rounded-3xl bg-gradient-to-br from-accent to-violet-400 text-white p-6 shadow-lg shadow-violet-200">
                  <p className="text-white/80 text-sm">Total score</p>
                  <div className="mt-2 flex items-end gap-2">
                    <span className="text-5xl font-semibold">{Math.round(prev.total_score)}</span>
                    <span className="text-white/80 mb-2">/100</span>
                  </div>
                  <p className="mt-3 text-sm text-white/85 line-clamp-2">{prev.case_title || prev.case_id}</p>
                </div>
                <div className="space-y-4">
                  <ScoreBar label="Diagnosis score" value={prev.diagnosis_score} color="bg-accent" />
                  <ScoreBar label="Process score" value={prev.process_score} color="bg-teal-500" />
                  <div className="grid sm:grid-cols-2 gap-3 pt-1">
                    <MiniStat label="Attempts" value={String(summary?.stats.attempts_count ?? 0)} />
                    <MiniStat label="Average" value={scoredCount > 0 ? String(Math.round(summary?.stats.average_score ?? 0)) : "—"} />
                  </div>
                  {prev.feedback && <p className="text-sm text-slate-600 line-clamp-2"><span className="font-medium text-slate-700">Feedback: </span>{prev.feedback}</p>}
                </div>
              </div>
            ) : totalCount > 0 ? (
              <div className="mt-8 rounded-2xl border border-amber-200 bg-amber-50 p-8 text-center">
                <p className="text-amber-900 font-medium">No scored attempts yet</p>
                <p className="text-amber-800/80 mt-1 text-sm">
                  You have submitted {totalCount === 1 ? "1 attempt" : `${totalCount} attempts`}, but the AI evaluator
                  did not return a usable result for {totalCount === 1 ? "it" : "them"}, so there is no score to show.
                </p>
              </div>
            ) : (
              <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
                <p className="text-slate-800 font-medium">No attempts yet</p>
                <p className="text-slate-500 mt-1 text-sm">Start your first case to see your score and feedback here.</p>
              </div>
            )}
          </div>

          {/* Quote of the day */}
          <div className="rounded-3xl bg-[#1f1b2e] text-white border border-white/5 shadow-soft p-6 relative overflow-hidden">
            <div className="absolute inset-0 opacity-40" style={{ backgroundImage: "radial-gradient(circle at 80% 10%, rgba(108,92,231,.6), transparent 25%), radial-gradient(circle at 20% 90%, rgba(20,184,166,.35), transparent 25%)" }} />
            <div className="relative">
              <p className="text-sm text-white/60">Quote of the day</p>
              <div className="mt-6 text-2xl leading-relaxed font-medium">
                “{quote.text}”
              </div>
              <p className="mt-5 text-sm text-white/60">— {quote.author}</p>
              <div className="mt-10 rounded-2xl bg-white/5 border border-white/10 p-4">
                <p className="text-xs uppercase tracking-wide text-white/50">Today&apos;s focus</p>
                <p className="mt-2 text-sm text-white/80">Ask focused questions, screen red flags early, and explain your reasoning.</p>
              </div>
            </div>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-4">
          <MiniStatCard label="Total attempts" value={String(summary?.stats.attempts_count ?? 0)} hint="Completed diagnosis submissions" />
          <MiniStatCard
            label="Average score"
            value={scoredCount > 0 ? `${Math.round(summary?.stats.average_score ?? 0)}` : "—"}
            hint={scoredCount > 0 ? "Across all scored attempts" : "No AI-scored attempts yet"}
          />
          <MiniStatCard
            label="Best score"
            value={scoredCount > 0 ? `${Math.round(summary?.stats.best_score ?? 0)}` : "—"}
            hint={scoredCount > 0 ? "Your highest total score" : "No AI-scored attempts yet"}
          />
        </div>
        {unscoredCount > 0 && (
          <p className="mt-3 text-xs text-amber-700">
            {unscoredCount} of your {summary?.stats.attempts_count} attempts could not be evaluated by the AI
            evaluator, so they are not included in the average or best score.
          </p>
        )}
      </div>

      {/* Bottom chat bar */}
      <div className="p-4 sm:p-6 border-t border-slate-200/80 bg-white/70 backdrop-blur">
        <div className="max-w-5xl mx-auto flex items-center gap-3 rounded-2xl border border-slate-200 bg-white shadow-soft px-4 py-3">
          <div className="w-10 h-10 rounded-xl bg-violet-100 text-accent flex items-center justify-center shrink-0">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-5 h-5"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-slate-800">Start the chat with the patient</p>
            <p className="text-xs text-slate-500 truncate">A random case will be generated on the spot for your practice session.</p>
          </div>
          <button
            onClick={startChat}
            disabled={starting}
            className="rounded-xl bg-accent px-5 py-3 text-sm font-medium text-white hover:bg-[#5b4bd8] disabled:opacity-60 transition shadow-md shadow-violet-200"
          >
            {starting ? "Starting..." : "Start chat"}
          </button>
        </div>
      </div>
    </div>
  );
}

function ScoreBar({ label, value, color }: { label: string; value: number; color: string }) {
  const v = Math.max(0, Math.min(100, value));
  return (
    <div>
      <div className="flex justify-between text-sm mb-1.5">
        <span className="text-slate-600">{label}</span>
        <span className="font-medium text-slate-800">{Math.round(v)}/100</span>
      </div>
      <div className="h-2.5 rounded-full bg-slate-100 overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${v}%` }} />
      </div>
    </div>
  );
}
function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl bg-slate-50 border border-slate-200 px-4 py-3">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-xl font-semibold text-slate-900 mt-1">{value}</p>
    </div>
  );
}
function MiniStatCard({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="rounded-2xl bg-white border border-slate-200 shadow-soft p-5">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="text-3xl font-semibold text-slate-900 mt-2">{value}</p>
      <p className="text-xs text-slate-400 mt-2">{hint}</p>
    </div>
  );
}
