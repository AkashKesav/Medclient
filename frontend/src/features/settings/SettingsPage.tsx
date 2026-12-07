import { useAuth } from "../../lib/auth";

export default function SettingsPage() {
  const { user, logout } = useAuth();
  return (
    <div className="p-6 sm:p-8">
      <div className="mb-6">
        <p className="text-sm text-slate-500">Left ribbon / Settings</p>
        <h1 className="text-3xl font-semibold text-slate-900 mt-1">Settings</h1>
        <p className="text-slate-500 mt-1">Manage your account and session preferences.</p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6 max-w-5xl">
        <div className="rounded-3xl bg-white border border-slate-200 shadow-soft p-6">
          <h2 className="font-semibold text-slate-900">Profile</h2>
          <p className="text-sm text-slate-500 mt-1 mb-5">Your account information.</p>
          <div className="space-y-4">
            <Field label="Name" value={user?.name || "-"} />
            <Field label="Email" value={user?.email || "-"} />
            <Field label="Role" value={user?.role || "-"} />
          </div>
        </div>

        <div className="rounded-3xl bg-white border border-slate-200 shadow-soft p-6">
          <h2 className="font-semibold text-slate-900">Session</h2>
          <p className="text-sm text-slate-500 mt-1 mb-5">Local session settings for this device.</p>
          <div className="rounded-2xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-600">
            <p className="font-medium text-slate-800">Authentication</p>
            <p className="mt-1">You are signed in with a local browser session token (localStorage). Logging out will clear it from this device.</p>
          </div>
          <button
            onClick={logout}
            className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm font-medium text-red-700 hover:bg-red-100 transition"
          >
            Log out
          </button>
        </div>
      </div>
    </div>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-slate-400 mb-1">{label}</p>
      <p className="text-slate-800">{value}</p>
    </div>
  );
}
