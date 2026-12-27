import { useState, useEffect } from "react";
import { Plus, RefreshCw, Terminal, Monitor } from "lucide-react";
import { listSessions, createSession } from "../api";

export default function SessionsPanel({ agents }) {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(null);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const data = await listSessions();
      setSessions(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreate(agentId) {
    setCreating(agentId);
    try {
      await createSession(agentId);
      load();
    } catch (e) {
      alert("Session create failed: " + e.message);
    } finally {
      setCreating(null);
    }
  }

  if (loading) return <div className="card p-8 text-center text-white/50">Loading sessions…</div>;

  return (
    <div className="card space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold">Agent Sessions</h2>
        <div className="flex gap-2">
          {agents.map((a) => (
            <button
              key={a.id}
              onClick={() => handleCreate(a.id)}
              disabled={creating === a.id}
              className="btn btn-ghost text-xs px-3 py-2 flex items-center gap-1"
            >
              {creating === a.id ? "…" : <Plus className="w-3 h-3 mr-1" />}
              {a.name}
            </button>
          ))}
        </div>
      </div>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th className="w-32">Session ID</th>
              <th className="w-24">Agent</th>
              <th className="w-20">Adapter</th>
              <th className="w-20">Status</th>
            </tr>
          </thead>
          <tbody>
            {sessions.length === 0 ? (
              <tr>
                <td colSpan={4} className="text-center py-6 text-white/50">
                  No sessions yet. Create one above.
                </td>
              </tr>
            ) : (
              sessions.map((s) => (
                <tr key={s.id}>
                  <td className="text-xs text-white/70 truncate max-w-xs">{s.session_id}</td>
                  <td className="text-xs">{s.agent_name}</td>
                  <td className="text-xs">
                    <span className="badge badge-offline">{s.adapter}</span>
                  </td>
                  <td className="text-xs">
                    <span className="badge badge-online">{s.status}</span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
