import { useState, useEffect } from "react";
import { RefreshCw, List } from "lucide-react";
import { listLogs } from "../api";

export default function ActivityLog() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const data = await listLogs(50);
      setLogs(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  const timeAgo = (iso) => {
    const d = new Date(iso);
    const now = new Date();
    const sec = Math.floor((now - d) / 1000);
    if (sec < 60) return "just now";
    const min = Math.floor(sec / 60);
    if (min < 60) return `${min}m ago`;
    const h = Math.floor(min / 60);
    return `${h}h ago`;
  };

  if (loading) return <div className="card p-8 text-center text-white/50">Loading logs…</div>;

  return (
    <div className="card space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold">Activity Logs</h2>
        <button
          onClick={load}
          className="btn btn-ghost text-xs px-2 py-2 flex items-center gap-1"
        >
          <RefreshCw className="w-3 h-3" /> Refresh
        </button>
      </div>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th className="w-20">Time</th>
              <th className="w-24">Actor</th>
              <th className="w-32">Action</th>
              <th className="w-24">Entity</th>
              <th className="w-16">ID</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((l) => (
              <tr key={l.id}>
                <td className="text-xs text-white/60">{timeAgo(l.created_at)}</td>
                <td className="text-xs text-white">{l.actor}</td>
                <td className="text-xs text-white/80">{l.action}</td>
                <td className="text-xs text-white/60">{l.entity_type}</td>
                <td className="text-xs text-white/50">{l.entity_id ?? "—"}</td>
                <td className="text-xs text-white/40 truncate max-w-xs" title={l.details || ""}>
                  {l.details || "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
