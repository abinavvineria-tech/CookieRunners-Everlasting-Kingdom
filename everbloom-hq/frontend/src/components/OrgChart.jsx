import { useState, useEffect } from "react";
import { Users, Building2, DepartmentStore } from "lucide-react";
import { listOrgs, listDepts, listAgents } from "../api";

export default function OrgChart() {
  const [orgs, setOrgs] = useState([]);
  const [depts, setDepts] = useState([]);
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedOrg, setSelectedOrg] = useState(null);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const [o, d, a] = await Promise.all([listOrgs(), listDepts(), listAgents()]);
      setOrgs(o);
      setDepts(d);
      setAgents(a);
      if (o.length) setSelectedOrg(o[0].id);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  const orgDepts = depts.filter((d) => selectedOrg == null ? true : d.org_id == selectedOrg);

  if (loading) return <div className="card p-8 text-center text-white/50">Loading organization…</div>;

  return (
    <div className="card space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold">Organization Chart</h2>
        <Building2 className="w-4 h-4 text-gold" />
      </div>

      <div className="flex gap-2 overflow-x-auto pb-3">
        {orgs.map((o) => (
          <button
            key={o.id}
            onClick={() => setSelectedOrg(o.id)}
            className={`px-3 py-1.5 rounded-xl text-xs font-medium transition-all ${
              selectedOrg == o.id
                ? "bg-royal-blue text-white shadow-[0 0 16px rgba(59,91,255,0.35)]"
                : "bg-dark-soft border border-white/10 text-white/60 hover:text-white"
            }`}
          >
            {o.name}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2">
          <div className="flex items-center gap-2 mb-3">
            <DepartmentStore className="w-4 h-4 text-white/60" />
            <span className="text-xs font-semibold text-white">Departments</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {orgDepts.map((d) => {
              const deptAgents = agents.filter((a) => a.department_id === d.id);
              return (
                <div key={d.id} className="eb-glass rounded-xl p-3 border border-white/5">
                  <div className="flex justify-between items-start mb-2">
                    <span className="text-sm font-semibold text-white">{d.name}</span>
                    <span className="badge badge-online text-[10px]">{deptAgents.length} agents</span>
                  </div>
                  <div className="space-y-1.5">
                    {deptAgents.length ? (
                      deptAgents.map((a) => (
                        <div key={a.id} className="flex items-center gap-2 px-2 py-1.5 rounded-lg bg-white/3 text-xs">
                          <span
                            className={`badge ${
                              a.status === "online" ? "badge-online" : "badge-offline"
                            }`}
                            style={{ fontSize: "9px", padding: "1px 6px" }}
                          >
                            {a.status}
                          </span>
                          <span className="text-white/80 truncate">{a.name}</span>
                          <span className="ml-auto text-xs text-white/40">{a.adapter}</span>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-white/50 text-center py-2">
                        No agents assigned
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div>
          <div className="flex items-center gap-2 mb-3">
            <Users className="w-4 h-4 text-white/60" />
            <span className="text-xs font-semibold text-white">All Agents</span>
          </div>
          <div className="space-y-2">
            {agents.length ? (
              agents.map((a) => (
                <div key={a.id} className="eb-glass rounded-xl p-3 border border-white/5 flex items-center justify-between">
                  <div>
                    <div className="text-xs font-semibold text-white">{a.name}</div>
                    <div className="text-xs text-white/50">
                      {a.adapter} &bull; {a.adapter_ref}
                    </div>
                  </div>
                  <span className={`badge ${
                    a.status === "online" ? "badge-online" : "badge-offline"
                  }`}>
                    {a.status}
                  </span>
                </div>
              ))
            ) : (
              <p className="text-xs text-white/50 text-center py-4">No agents</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
