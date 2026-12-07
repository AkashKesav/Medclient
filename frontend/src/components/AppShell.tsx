import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";

const navItems = [
  { to: "/dashboard", label: "Dashboard", icon: DashboardIcon },
  { to: "/history", label: "Chat history", icon: HistoryIcon },
  { to: "/leaderboard", label: "Leaderboard", icon: TrophyIcon },
  { to: "/insights", label: "Patterns and mistakes", icon: BrainIcon },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

export default function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-[#ece9f7]">
      <div className="min-h-screen flex">
        {/* Left ribbon */}
        <aside className="w-[92px] sm:w-[104px] bg-[#171717] border-r border-white/5 flex flex-col items-center py-5 text-white shrink-0 sticky top-0 h-screen">
          <div className="w-11 h-11 rounded-2xl bg-accent flex items-center justify-center font-bold text-lg shadow-lg shadow-violet-900/40">
            M
          </div>
          <div className="mt-8 flex-1 flex flex-col gap-3 w-full px-2 overflow-y-auto">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `group flex flex-col items-center gap-1.5 rounded-2xl px-2 py-3 text-[11px] text-center transition ${
                    isActive ? "bg-white/10 text-white" : "text-white/60 hover:text-white hover:bg-white/5"
                  }`
                }
              >
                <item.icon />
                <span className="leading-tight">{item.label}</span>
              </NavLink>
            ))}
          </div>
          <div className="px-2 w-full mt-4">
            <div className="rounded-2xl bg-white/5 px-2 py-3 text-center">
              <div className="mx-auto mb-2 w-9 h-9 rounded-full bg-gradient-to-br from-violet-400 to-teal-400 flex items-center justify-center text-sm font-semibold">
                {(user?.name || "U").slice(0, 1).toUpperCase()}
              </div>
              <p className="text-[10px] text-white/70 truncate">{user?.name || "User"}</p>
              <button
                onClick={() => { logout(); navigate("/login"); }}
                className="mt-2 text-[10px] text-white/50 hover:text-white underline underline-offset-2"
              >
                Log out
              </button>
            </div>
          </div>
        </aside>

        {/* Main area */}
        <main className="flex-1 min-w-0 bg-[#f7f6fb] min-h-screen">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function IconWrap({ children }: { children: React.ReactNode }) {
  return <div className="w-5 h-5">{children}</div>;
}
function DashboardIcon() {
  return <IconWrap><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-5 h-5"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/></svg></IconWrap>;
}
function HistoryIcon() {
  return <IconWrap><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-5 h-5"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/><path d="M12 7v5l3 2"/></svg></IconWrap>;
}
function TrophyIcon() {
  return <IconWrap><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-5 h-5"><path d="M8 4h8v3a4 4 0 1 1-8 0V4Z"/><path d="M6 4h2v2a2 2 0 1 1-2-2Z"/><path d="M16 4h2a2 2 0 1 1-2 2V4Z"/><path d="M12 11v4"/><path d="M8 20h8"/><path d="M10 15h4v5h-4z"/></svg></IconWrap>;
}
function BrainIcon() {
  return <IconWrap><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-5 h-5"><path d="M9 4a3 3 0 0 0-3 3v1a3 3 0 0 0-1 5.2V14a3 3 0 0 0 3 3h1"/><path d="M15 4a3 3 0 0 1 3 3v1a3 3 0 0 1 1 5.2V14a3 3 0 0 1-3 3h-1"/><path d="M9 4h6v13H9z"/></svg></IconWrap>;
}
function SettingsIcon() {
  return <IconWrap><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="w-5 h-5"><path d="M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z"/><path d="M19 12a7 7 0 0 0-.1-1l2.1-1.6-1.8-3.1-2.5 1a7 7 0 0 0-1.7-1l-.4-2.7h-3.6l-.4 2.7c-.6.2-1.2.6-1.7 1l-2.5-1-1.8 3.1L5.1 11a7 7 0 0 0 0 2l-2.1 1.6 1.8 3.1 2.5-1c.5.4 1.1.8 1.7 1l.4 2.7h3.6l.4-2.7c.6-.2 1.2-.6 1.7-1l2.5 1 1.8-3.1L18.9 13c.1-.3.1-.7.1-1Z"/></svg></IconWrap>;
}
