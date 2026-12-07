import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { login, register } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useToast } from "../../components/Toast";

export default function LoginPage({ initialMode = "login" }: { initialMode?: "login" | "register" }) {
  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const { loginWithToken } = useAuth();
  const { push } = useToast();

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (mode === "register") {
      if (name.trim().length < 2) return setError("Please enter your full name.");
      if (password.length < 6) return setError("Password must be at least 6 characters.");
      if (password !== confirm) return setError("Passwords do not match.");
    }

    setLoading(true);
    try {
      const res = mode === "login"
        ? await login(email.trim(), password)
        : await register({ name: name.trim(), email: email.trim(), password, role: "student" });

      await loginWithToken(res.access_token);
      if (res.identity_sync === "degraded") {
        push(res.identity_sync_message || "Signed in successfully. Identity sync will retry later (Dgraph unavailable).", "warning");
      } else {
        push(mode === "login" ? "Welcome back." : "Account created. Welcome to MedSim.", "success");
      }
      navigate("/dashboard");
    } catch (err: any) {
      setError(err?.detail || "Something went wrong. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-topo p-4 sm:p-8 flex items-center justify-center">
      <div className="w-full max-w-6xl rounded-[32px] bg-[#151515] p-3 sm:p-4 shadow-2xl border border-black/10">
        <div className="grid lg:grid-cols-2 min-h-[680px] rounded-[24px] overflow-hidden">
          {/* Left / description */}
          <div className="relative bg-gradient-to-br from-[#1f1b2e] via-[#1a1a1a] to-[#102a2a] text-white p-8 sm:p-12 flex flex-col justify-between overflow-hidden">
            <div className="absolute inset-0 opacity-40 pointer-events-none"
              style={{
                backgroundImage:
                  "radial-gradient(circle at 20% 20%, rgba(108,92,231,.35), transparent 30%), radial-gradient(circle at 80% 30%, rgba(20,184,166,.25), transparent 25%), repeating-radial-gradient(circle at 65% 65%, transparent 0, transparent 18px, rgba(255,255,255,.06) 19px, transparent 20px)",
              }}
            />
            <div className="relative">
              <div className="flex items-center gap-3">
                <div className="w-11 h-11 rounded-2xl bg-accent flex items-center justify-center font-bold text-lg">M</div>
                <div>
                  <p className="font-semibold text-lg leading-none">MedSim</p>
                  <p className="text-white/50 text-sm">Medical training chatbot</p>
                </div>
              </div>
            </div>

            <div className="relative mt-16 lg:mt-0 max-w-md">
              <p className="text-accent/90 text-sm font-medium tracking-wide uppercase mb-3">Clinical reasoning practice</p>
              <h1 className="text-4xl sm:text-5xl font-semibold leading-tight">
                Practice with an AI patient.
                <span className="block text-white/70">Learn from every diagnosis.</span>
              </h1>
              <p className="mt-6 text-white/65 text-base leading-relaxed">
                Take a patient history, ask the right questions, submit your diagnosis, and get rubric-based feedback.
                Track your scores, spot patterns, and improve with each case.
              </p>
              <div className="mt-8 flex flex-wrap gap-3 text-xs text-white/70">
                {["AI patient chat", "Dynamic scoring", "Memory-aware feedback", "Progress insights"].map((t) => (
                  <span key={t} className="px-3 py-1.5 rounded-full bg-white/5 border border-white/10">{t}</span>
                ))}
              </div>
            </div>
          </div>

          {/* Right / form */}
          <div className="bg-[#f7f6fb] p-8 sm:p-12 flex items-center">
            <div className="w-full max-w-md mx-auto">
              <p className="text-sm text-slate-500 mb-2">{mode === "login" ? "Welcome back" : "Get started"}</p>
              <h2 className="text-3xl font-semibold text-slate-900 mb-2">
                {mode === "login" ? "Sign in to MedSim" : "Create your account"}
              </h2>
              <p className="text-slate-500 mb-8">
                {mode === "login"
                  ? "Continue your clinical practice sessions."
                  : "Start practicing diagnosis with AI patients."}
              </p>

              <form onSubmit={onSubmit} className="space-y-4">
                {mode === "register" && (
                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-1.5">Full name</label>
                    <input
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      type="text"
                      required
                      placeholder="Your name"
                      className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-slate-900 outline-none focus:border-accent focus:ring-4 focus:ring-accent/10"
                    />
                  </div>
                )}
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1.5">Email</label>
                  <input
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    type="email"
                    required
                    placeholder="you@example.com"
                    className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-slate-900 outline-none focus:border-accent focus:ring-4 focus:ring-accent/10"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1.5">Password</label>
                  <input
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    type="password"
                    required
                    placeholder={mode === "login" ? "Enter your password" : "At least 6 characters"}
                    className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-slate-900 outline-none focus:border-accent focus:ring-4 focus:ring-accent/10"
                  />
                </div>
                {mode === "register" && (
                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-1.5">Confirm password</label>
                    <input
                      value={confirm}
                      onChange={(e) => setConfirm(e.target.value)}
                      type="password"
                      required
                      placeholder="Re-enter password"
                      className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-slate-900 outline-none focus:border-accent focus:ring-4 focus:ring-accent/10"
                    />
                  </div>
                )}

                {error && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full rounded-xl bg-accent px-4 py-3 font-medium text-white hover:bg-[#5b4bd8] disabled:opacity-60 transition shadow-lg shadow-violet-200"
                >
                  {loading ? "Please wait..." : mode === "login" ? "Login" : "Create account"}
                </button>
              </form>

              <div className="mt-6 text-sm text-slate-600">
                {mode === "login" ? (
                  <>
                    Don&apos;t have an account?{" "}
                    <button onClick={() => { setMode("register"); setError(null); }} className="text-accent font-medium hover:underline">
                      Create account
                    </button>
                  </>
                ) : (
                  <>
                    Already have an account?{" "}
                    <button onClick={() => { setMode("login"); setError(null); }} className="text-accent font-medium hover:underline">
                      Login
                    </button>
                  </>
                )}
              </div>

              <p className="mt-8 text-xs text-slate-400">
                By continuing, you agree to use this training tool for educational practice only.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
