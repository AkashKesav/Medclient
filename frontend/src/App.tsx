import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./lib/auth";
import LoginPage from "./features/auth/LoginPage";
import AppShell from "./components/AppShell";
import DashboardPage from "./features/dashboard/DashboardPage";
import HistoryPage from "./features/history/HistoryPage";
import LeaderboardPage from "./features/leaderboard/LeaderboardPage";
import PatternsPage from "./features/insights/PatternsPage";
import SettingsPage from "./features/settings/SettingsPage";
import ChatWorkspacePage from "./features/chat/ChatWorkspacePage";

function Protected({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="min-h-screen bg-topo flex items-center justify-center text-slate-600">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function PublicOnly({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="min-h-screen bg-topo flex items-center justify-center text-slate-600">Loading...</div>;
  if (user) return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<PublicOnly><LoginPage /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><LoginPage initialMode="register" /></PublicOnly>} />
      <Route
        path="/"
        element={
          <Protected>
            <AppShell />
          </Protected>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="leaderboard" element={<LeaderboardPage />} />
        <Route path="insights" element={<PatternsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="chat/:sessionId" element={<ChatWorkspacePage />} />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
