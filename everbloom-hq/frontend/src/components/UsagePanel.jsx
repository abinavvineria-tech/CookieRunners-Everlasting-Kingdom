import { useState, useEffect } from "react";
import { BarChart2, Monitor } from "lucide-react";
import { listUsage } from "../api";

export default function UsagePanel() {
  const [usage, setUsage] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const data = await listUsage(100);
      setUsage(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  const totalInput = usage.reduce((s, u) => s + (u.input_tokens || 0), 0);
  const totalOutput = usage.reduce((s, u) => s + (u.output_tokens || 0), 0);
  const totalCost = usage.reduce((s, u) => s + (u.cost || 0), 0);

  if (loading) return <div className="card p-8 text-center text-white/50">Loading usage…</div>;

  return (
    <div className="card space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold">Model & API Usage</h2>
        <Monitor className="w-4 h-4 text-gold" />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="eb-glass rounded-xl p-3 border border-white/5">
          <p className="text-xs text-white/50 uppercase">Input Tokens</p>
          <p className="text-lg font-bold text-white">{totalInput.toLocaleString()}</p>
        </div>
        <div className="eb-glass rounded-xl p-3 border border-white/5">
          <p className="text-xs text-white/50 uppercase">Output Tokens</p>
          <p className="text-lg font-bold text-white">{totalOutput.toLocaleString()}</p>
        </div>
        <div className="eb-glass rounded-xl p-3 border border-white/5">
          <p className="text-xs text-white/50 uppercase">Est. Cost</p>
          <p className="text-lg font-bold text-gold">${totalCost.toFixed(4)}</p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th className="w-24">Agent</th>
              <th className="w-20">Adapter</th>
              <th className="w-32">Model</th>
              <th className="w-16">In</th>
              <th className="w-16">Out</th>
              <th className="w-16">Cost</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {usage.slice(0, 20).map((u) => (
              <tr key={u.id}>
                <td className="text-xs text-white">{u.agent_id ?? "—"}</td>
                <td className="text-xs text-white/70">{u.adapter}</td>
                <td className="text-xs text-white/80 truncate max-w-xs">{u.model}</td>
                <td className="text-xs text-white">{u.input_tokens}</td>
                <td className="text-xs text-white">{u.output_tokens}</td>
                <td className="text-xs text-gold">${u.cost}</td>
                <td className="text-xs text-white/50">{new Date(u.created_at).toLocaleString()}</td>
              </tr>
            ))}
            {usage.length === 0 && (
              <tr>
                <td colSpan={7} className="text-center py-6 text-white/50">
                  No usage recorded yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
