import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { getCase, getSession, sendSessionMessage, submitDiagnosis } from "../../lib/api";
import { useToast } from "../../components/Toast";

type Msg = { id: number; role: "student" | "patient" | "system"; content: string; created_at?: string };

export default function ChatWorkspacePage() {
  const { sessionId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const sid = Number(sessionId);
  const { push } = useToast();

  const [session, setSession] = useState<any>(null);
  const [caseInfo, setCaseInfo] = useState<any>(null);
  // A session whose case can no longer be resolved cannot be chatted with or scored: every
  // turn returns 409. Track that explicitly so the UI disables the controls and says why,
  // instead of showing the raw case id and letting the student type into a dead room.
  const [caseMissing, setCaseMissing] = useState(false);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const sendingRef = useRef(false);
  const [diagnosis, setDiagnosis] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);
  const [result, setResult] = useState<any>(null);
  const [showEntry, setShowEntry] = useState(searchParams.get("entry") === "1");
  const [sendFxKey, setSendFxKey] = useState(0);

  const bottomRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    (async () => {
      try {
        const s = await getSession(sid);
        setSession(s);
        setMessages(s.messages || []);
        if (s?.latest_attempt) setResult(s.latest_attempt);
        if (s?.case_id) {
          try {
            setCaseInfo(await getCase(s.case_id));
            setCaseMissing(false);
          } catch (err: any) {
            // 404 here means the case is gone and this session can no longer be scored.
            if (err?.status === 404) {
              setCaseMissing(true);
            }
          }
        }
      } catch (e: any) {
        push(e?.detail || "Could not load chat session.", "error");
      } finally {
        setLoading(false);
      }
    })();
  }, [sid, push]);

  const scrollRef = useRef<HTMLDivElement | null>(null);
  const nearBottomRef = useRef(true);

  function onChatScroll() {
    const el = scrollRef.current;
    if (!el) return;
    const remaining = el.scrollHeight - el.scrollTop - el.clientHeight;
    nearBottomRef.current = remaining < 120;
  }

  const lastMsgIdRef = useRef<number | null>(null);
  useEffect(() => {
    const lastId = messages.length ? messages[messages.length - 1].id : null;
    const isNewMessage = lastId !== null && lastId !== lastMsgIdRef.current;
    lastMsgIdRef.current = lastId;
    if (!isNewMessage) return;
    if (!nearBottomRef.current) return;
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (!showEntry) return;
    // Start the dismissal timer only once the room is actually on screen. On a cold load
    // the loading gate renders first and fetching the session/case can exceed the timer,
    // which used to swallow the entry animation entirely.
    if (loading) return;
    const t = setTimeout(() => {
      setShowEntry(false);
      searchParams.delete("entry");
      setSearchParams(searchParams, { replace: true });
    }, 1400);
    return () => clearTimeout(t);
  }, [showEntry, loading, searchParams, setSearchParams]);

  // A session whose case is gone cannot accept turns or a diagnosis (the API returns 409),
  // so gate the controls on it rather than letting the request fail after the fact.
  const canChat = session?.status === "active" && !submitting && !caseMissing;

  async function onSend(e?: FormEvent) {
    e?.preventDefault();
    const content = input.trim();
    if (!content || !canChat || sending || sendingRef.current) return;
    sendingRef.current = true;
    setInput("");
    setSending(true);
    setSendFxKey((k) => k + 1);
    window.setTimeout(() => setSendFxKey(0), 450);
    try {
      const res = await sendSessionMessage(sid, content);
      const um = res.user_message;
      const am = res.assistant_message;
      setMessages((prev) => [...prev, um, am]);
      if (res.degraded) {
        push(
          res.degraded_reason === "provider_error"
            ? "The AI patient is temporarily unavailable (model provider error). Your messages are saved; try again shortly."
            : "The AI patient is running in a limited mode right now.",
          "error"
        );
      }
    } catch (e: any) {
      push(e?.detail || "Failed to send message.", "error");
      setInput(content);
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  }

  async function onSubmitDiagnosis(e: FormEvent) {
    e.preventDefault();
    if (!diagnosis.trim() || !session || session.status !== "active") return;
    // `submitting` state lags a render, so a fast double-submit sent two scoring requests
    // (the second 400s, but only after the server had already started evaluating).
    if (submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    try {
      const res = await submitDiagnosis(sid, diagnosis.trim());
      setResult(res);
      setSession((s: any) => ({ ...s, status: "submitted" }));
      if (res?.rubric_json?.degraded) {
        push(
          "This attempt was scored with the built-in heuristic evaluator, not the AI evaluator, " +
            "so treat the breakdown as approximate. Retry for a full evaluation. " +
            (res.feedback || ""),
          "warning"
        );
      } else {
        push("Diagnosis submitted and scored.", "success");
      }
    } catch (e: any) {
      push(e?.detail || "Could not submit diagnosis.", "error");
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  // Never fall back to the raw case_id: it is an internal identifier and reads as gibberish
  // to a student (e.g. "case-ghost-ui-001" as the page heading).
  const title = caseInfo?.title || (caseMissing ? "This case is no longer available" : "Clinical case");

  const statusBadge = useMemo(() => {
    const s = session?.status || "loading";
    const map: Record<string, string> = {
      active: "bg-emerald-50 text-emerald-700 border-emerald-200",
      submitted: "bg-violet-50 text-violet-700 border-violet-200",
      closed: "bg-slate-100 text-slate-600 border-slate-200",
      loading: "bg-slate-100 text-slate-600 border-slate-200",
    };
    return <span className={`px-2.5 py-1 rounded-full text-xs border ${map[s] || map.loading}`}>{s}</span>;
  }, [session?.status]);

  if (loading) {
    // Show the room-entry overlay immediately so a direct link to a session still plays the
    // arrival animation instead of being swallowed by the loading gate.
    return (
      <div className="min-h-screen relative flex items-center justify-center bg-gradient-to-b from-[#f8f7fc] to-[#efeafd]">
        {showEntry && <RoomEntryOverlay title="Patient room" />}
        <div className="p-8 text-slate-500">Loading chat...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#f7f6fb]">
      <div className="px-6 py-4 border-b border-slate-200 bg-white/80 backdrop-blur flex items-center justify-between gap-4">
        <div>
          <p className="text-sm text-slate-500">AI patient consultation</p>
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
            {statusBadge}
          </div>
          <p className="text-sm text-slate-500 mt-1">{caseMissing ? "This session cannot be scored." : caseInfo?.specialty ? `${caseInfo.specialty} • ${caseInfo.difficulty || "case"}` : "Take history and submit your diagnosis when ready."}</p>
        </div>
      </div>

      <div className="flex-1 min-h-0 grid xl:grid-cols-[1fr_360px]">
        {/* Chat area */}
        <div className="relative min-h-0 flex flex-col border-r border-slate-200 bg-gradient-to-b from-[#f8f7fc] to-[#efeafd]">
          {/* Vertical room-entry animation (no zoom) */}
          {showEntry && <RoomEntryOverlay title={title} />}

          {/* send animation */}
          {sendFxKey > 0 && <div key={sendFxKey} className="send-pulse z-10" />}

          <div ref={scrollRef} onScroll={onChatScroll} className="flex-1 overflow-auto p-6 space-y-4">
            {messages.length === 0 && !sending && (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white/70 p-6 text-sm text-slate-500">
                The consultation room is ready. Start by asking the patient what brought them in.
              </div>
            )}
            {messages.map((m) => (
              <MessageBubble key={m.id} role={m.role} content={m.content} />
            ))}
            {caseMissing && (
              <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-800">
                This case is no longer available, so the conversation and scoring are disabled.
                Start a new chat from the dashboard.
              </div>
            )}
            {sending && (
              <div className="flex justify-start">
                <div className="max-w-[75%] rounded-2xl rounded-bl-md bg-white border border-slate-200 px-4 py-3 text-sm text-slate-500 shadow-sm">
                  Patient is responding...
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <div className="p-4 border-t border-slate-200 bg-white/80 backdrop-blur">
            <form onSubmit={onSend} className="flex items-end gap-3">
              <div className="flex-1">
                <textarea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void onSend(); }
                  }}
                  rows={2}
                  placeholder={session?.status === "active" ? "Ask the patient a question..." : "This session is no longer active."}
                  disabled={!canChat || sending}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none focus:border-accent focus:ring-4 focus:ring-accent/10 resize-none disabled:bg-slate-50"
                />
                <p className="text-[11px] text-slate-400 mt-1">Press Enter to send, Shift+Enter for a new line.</p>
              </div>
              <button
                type="submit"
                disabled={!canChat || sending || !input.trim()}
                className="rounded-2xl bg-accent px-5 py-3 text-sm font-medium text-white hover:bg-[#5b4bd8] disabled:opacity-50 transition shadow-md shadow-violet-200"
              >
                Send
              </button>
            </form>
          </div>
        </div>

        {/* Right panel */}
        <aside className="min-h-0 overflow-auto bg-white p-5 space-y-5">
          <div className="rounded-2xl border border-slate-200 p-4">
            <p className="text-xs uppercase tracking-wide text-slate-400">Case brief</p>
            <h2 className="mt-2 font-semibold text-slate-900">{title}</h2>
            <p className="mt-2 text-sm text-slate-600">{caseMissing ? "The clinical details for this case are unavailable." : caseInfo?.description || "Gather history, ask focused questions, and form a diagnosis."}</p>
            {Array.isArray(caseInfo?.symptoms) && caseInfo.symptoms.length > 0 && (
              <div className="mt-3">
                <p className="text-xs font-medium text-slate-500 mb-2">Possible presenting areas (for simulation)</p>
                <div className="flex flex-wrap gap-2">
                  {caseInfo.symptoms.slice(0, 5).map((s: string) => (
                    <span key={s} className="px-2 py-1 rounded-full bg-slate-100 text-slate-600 text-xs">{s}</span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 p-4">
            <p className="text-xs uppercase tracking-wide text-slate-400">Submit diagnosis</p>
            <p className="text-sm text-slate-500 mt-1">When ready, submit your final diagnosis for scoring.</p>
            <form onSubmit={onSubmitDiagnosis} className="mt-3 space-y-3">
              <textarea
                value={diagnosis}
                onChange={(e) => setDiagnosis(e.target.value)}
                rows={4}
                placeholder="e.g. Acute coronary syndrome"
                disabled={session?.status !== "active" || submitting || caseMissing}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-accent focus:ring-4 focus:ring-accent/10 disabled:bg-slate-50"
              />
              <button
                type="submit"
                disabled={session?.status !== "active" || submitting || caseMissing || !diagnosis.trim()}
                className="w-full rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? "Scoring..." : session?.status === "submitted" ? "Diagnosis submitted" : "Submit diagnosis"}
              </button>
            </form>
          </div>

          {result && (
            <div className="rounded-2xl border border-violet-200 bg-violet-50/50 p-4">
              <p className="text-xs uppercase tracking-wide text-violet-500">Score result</p>
              <div className="mt-3 flex items-end gap-2">
                <span className="text-4xl font-semibold text-slate-900">{Math.round(result.total_score)}</span>
                <span className="text-slate-500 mb-1">/100</span>
              </div>
              <div className="mt-3 space-y-2 text-sm">
                <div className="flex justify-between"><span className="text-slate-600">Diagnosis</span><span className="font-medium">{Math.round(result.diagnosis_score)}</span></div>
                <div className="flex justify-between"><span className="text-slate-600">Process</span><span className="font-medium">{Math.round(result.process_score)}</span></div>
              </div>
              {result.feedback && <p className="mt-3 text-sm text-slate-700 leading-relaxed">{result.feedback}</p>}
              {result.rubric_json?.degraded && (
                <p className="mt-2 text-xs text-amber-700">
                  Scored with the built-in heuristic evaluator, not the AI evaluator — treat the
                  breakdown as approximate and retry for a full evaluation.
                </p>
              )}
              {renderRubric(result.rubric_json)}
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

function RoomEntryOverlay({ title }: { title: string }) {
  return (
    <div className="room-entry-overlay absolute inset-0 z-20 overflow-hidden pointer-events-none">
      <div className="corridor-lines" />
      <div className="room-doors" />
      <div className="absolute inset-0 flex items-center justify-center">
        <div className="rounded-2xl bg-white/90 backdrop-blur border border-white/70 shadow-soft px-6 py-4 text-center">
          <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Entering room</p>
          <p className="mt-2 text-lg font-semibold text-slate-900">{title}</p>
          <p className="text-sm text-slate-500 mt-1">Patient is being seated...</p>
        </div>
      </div>
    </div>
  );
}

function renderRubric(rubricJson: any) {
  const rubric = rubricJson?.rubric;
  if (!rubric || typeof rubric !== "object") return null;
  const rows = Object.entries(rubric).filter(([, v]) => v && typeof v === "object");
  if (!rows.length) return null;
  return (
    <div className="mt-4 border-t border-violet-200 pt-3">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Score breakdown</p>
      <div className="mt-2 space-y-1.5">
        {rows.map(([key, value]: [string, any]) => (
          <div key={key} className="flex justify-between gap-3 text-xs">
            <span className="text-slate-600">{key.replace(/_/g, " ")}</span>
            <span className="font-medium text-slate-800">{Math.round(Number(value.score) || 0)}</span>
          </div>
        ))}
      </div>
      {Array.isArray(rubricJson?.areas_for_improvement) && rubricJson.areas_for_improvement.length > 0 && (
        <div className="mt-3">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Focus next</p>
          <ul className="mt-1.5 space-y-1">
            {rubricJson.areas_for_improvement.slice(0, 4).map((item: string, i: number) => (
              <li key={i} className="text-xs text-slate-600">{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function MessageBubble({ role, content }: { role: Msg["role"]; content: string }) {
  const isStudent = role === "student";
  return (
    <div className={`flex ${isStudent ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[78%] rounded-2xl px-4 py-3 text-sm shadow-sm border ${isStudent ? "bg-accent text-white border-accent rounded-br-md" : "bg-white text-slate-800 border-slate-200 rounded-bl-md"}`}>
        <p className={`text-[11px] mb-1 ${isStudent ? "text-white/70" : "text-slate-400"}`}>{isStudent ? "You (student)" : "Patient"}</p>
        <p className="whitespace-pre-wrap leading-relaxed">{content}</p>
      </div>
    </div>
  );
}
