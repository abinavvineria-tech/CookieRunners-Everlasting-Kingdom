import { useState, useEffect } from "react";
import { Play, RefreshCw, Bot, Terminal, Monitor, Wifi } from "lucide-react";
import { listAgents, agentStatus, runAgent } from "../api";

export default function AgentGrid() {
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState({});

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const data = await listAgents();
      setAgents(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  async function refreshStatus(id) {
    try {
      const s = await agentStatus(id);
      setAgents((prev) => prev.map((a) => (a.id === id ? { ...a, live: s.live } : a)));
    } catch (e) {
      console.error(e);
    }
  }

  async function handleRun(id, adapter) {
    setRunning((prev) => ({ ...prev, [id]: true }));
    try {
      const res = await runAgent(id, "Hello from Everbloom HQ dashboard. Please report your status and capabilities briefly.");
      setAgents((prev) =>
        prev.map((a) => (a.id === id ? { ...a, lastRun: res.result.output || res.result.error } : a))
      );
    } catch (e) {
      alert("Agent run failed: " + e.message);
    } finally {
      setRunning((prev) => ({ ...prev, [id]: false }));
    }
  }

  const statusColor = (status) => {
    switch (status) {
      case "online": return "badge-online";
      case "offline": return "badge-offline";
      case "pending": return "badge-pending";
      default: return "badge-offline";
    }
  };

  if (loading) {
    return <div className="card p-8 text-center text-white/50">Loading agents...</div>;
  }

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-bold">Agent Registry</h2>
        <button
          onClick={load}
          className="btn btn-ghost text-xs"
          disabled={loading}
        >
          <RefreshCw className="w-3 h-3 mr-1" /> Refresh
        </button>
      </div>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th className="w-24">Agent</th>
              <th className="w-20">Adapter</th>
              <th className="w-20">Status</th>
              <th className="w-24">Department</th>
              <th className="w-16">Live</th>
              <th className="w-20">Last run output</th>
              <th className="w-24">Actions</th>
            </tr>
          </thead>
          <tbody>
            {agents.map((a) => (
              <tr key={a.id}>
                <td className="font-medium">{a.name}</td>
                <td>
                  <span className="badge badge-offline">{a.adapter}</span>
                </td>
                <td>
                  <span className={`badge ${statusColor(a.status)}`}>{a.status}</span>
                </td>
                <td className="text-white/60 text-xs">{a.department_name || "—"}</td>
                <td>
                  {a.live ? (
                    <span className="text-xs flex items-center gap-1">
                      <Wifi className="w-3 h-3 text-botanical" />
                      {a.live.status || "online"}
                    </span>
                  ) : (
                    <span className="text-xs text-white/40">—</span>
                  )}
                </td>
                <td className="text-white/60 text-xs truncate max-w-xs">
                  {a.lastRun || "—"}
                </td>
                <td>
                  <div className="flex gap-2">
                    <button
                      onClick={() => refreshStatus(a.id)}
                      className="btn btn-ghost text-xs px-2 py-2"
                      title="Refresh status"
                    >
                      <RefreshCw className="w-3 h-3" />
                    </button>
                    <button
                      onClick={() => handleRun(a.id, a.adapter)}
                      disabled={running[a.id]}
                      className="btn btn-primary text-xs px-3 py-2"
                    >
                      {running[a.id] ? "…" : <Play className="w-3 h-3 mr-1" />}Run
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
