import { useState, useEffect } from "react";
import Header from "./components/Header";
import KPIRow from "./components/KPIRow";
import OrgChart from "./components/OrgChart";
import AgentGrid from "./components/AgentGrid";
import SessionsPanel from "./components/SessionsPanel";
import TasksPanel from "./components/TasksPanel";
import ActivityLog from "./components/ActivityLog";
import UsagePanel from "./components/UsagePanel";
import { adaptersHealth, listAgents, listOrgs } from "./api";

export default function App() {
  const [stats, setStats] = useState({ agents: 0, online: 0, tasks: 0, pendingApprovals: 0 });
  const [agents, setAgents] = useState([]);
  const [orgs, setOrgs] = useState([]);
  const [health, setHealth] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const [ag, h, o] = await Promise.all([listAgents(), adaptersHealth(), listOrgs()]);
      setAgents(ag);
      setHealth(h);
      setOrgs(o);
      setStats({
        agents: ag.length,
        online: h.filter((x) => x.available).length,
        tasks: 0,
        pendingApprovals: 0,
      });
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-[#0b1021] flex items-center justify-center">
        <div className="text-center">
          <div className="w-12 h-12 bg-royal-blue rounded-xl mx-auto mb-3 shadow-[0 0 24px rgba(59,91,255,0.5)]" />
          <h2 className="text-white font-bold">Everbloom HQ</h2>
          <p className="text-white/50 text-sm">Loading dashboard…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#0b1021] text-white">
      <Header />
      <main className="max-w-6xl mx-auto px-5 py-6 space-y-6">

        {/* Hero / KPI */}
        <div>
          <div className="flex items-center justify-between mb-4">
            <div>
              <h1 className="text-xl font-bold text-white tracking-tight">Dashboard</h1>
              <p className="text-xs text-white/50">
                One Organization. Multiple Agents. One Everlasting Bloom.
              </p>
            </div>
            <div className="text-right hidden sm:block">
              <p className="text-xs text-white/40">CEO: Captain Abinav</p>
              <p className="text-xs text-white/60">Termux &bull; localhost:8000</p>
            </div>
          </div>
          <KPIRow stats={stats} />
        </div>

        {/* Adapter health strip */}
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold">Agent Adapters</h2>
            <div className="flex gap-1">
              {health.map((h) => (
                <span
                  key={h.adapter}
                  className={`px-2 py-1 rounded text-[10px] font-bold ${
                    h.available ? "bg-gold/15 text-gold border border-gold/30" : "bg-white/10 text-white/40 border border-white/10"
                  }`}
                >
                  {h.adapter}: {h.available ? "ok" : "down"}
                </span>
              ))}
            </div>
          </div>
        </div>

        <section id="organization">
          <OrgChart />
        </section>

        <section id="agents">
          <AgentGrid agents={agents} />
        </section>

        <section id="sessions">
          <SessionsPanel agents={agents} />
        </section>

        <section id="tasks">
          <TasksPanel agents={agents} />
        </section>

        <ActivityLog />
        <UsagePanel />
      </main>
    </div>
  );
}
