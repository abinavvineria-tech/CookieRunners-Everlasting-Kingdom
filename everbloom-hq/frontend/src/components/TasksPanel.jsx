import { useState, useEffect } from "react";
import { Plus, CheckCircle, Clock, User, Target, ArrowRight } from "lucide-react";
import {
  listProjects,
  createProject,
  listTasks,
  createTask,
  assignTask,
  updateTask,
  listApprovals,
  createApproval,
  decideApproval,
} from "../api";

export default function TasksPanel({ agents }) {
  const [projects, setProjects] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newProject, setNewProject] = useState({ name: "", slug: "", description: "" });
  const [newTask, setNewTask] = useState({ project_id: "", title: "", description: "", priority: "medium" });
  const [activeProjectId, setActiveProjectId] = useState(null);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    try {
      const [p, t, a] = await Promise.all([listProjects(), listTasks(), listApprovals()]);
      setProjects(p);
      setTasks(t);
      setApprovals(a);
      if (p.length && activeProjectId === null) setActiveProjectId(p[0].id);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  async function addProject() {
    try {
      const p = await createProject(newProject);
      setProjects([...projects, p]);
      setNewProject({ name: "", slug: "", description: "" });
    } catch (e) {
      alert("Project create failed: " + e.message);
    }
  }

  async function addTask() {
    try {
      const t = await createTask({ ...newTask, project_id: Number(newTask.project_id) });
      setTasks([...tasks, t]);
      setNewTask({ project_id: "", title: "", description: "", priority: "medium" });
    } catch (e) {
      alert("Task create failed: " + e.message);
    }
  }

  async function handleAssign(taskId, agentId) {
    try {
      await assignTask(taskId, agentId);
      setTasks(tasks.map((t) => (t.id === taskId ? { ...t, assignee_agent_id: agentId, status: "in_progress" } : t)));
    } catch (e) {
      alert("Assign failed: " + e.message);
    }
  }

  async function handleDecide(approvalId, decision) {
    try {
      await decideApproval(approvalId, decision);
      setApprovals(approvals.map((a) => (a.id === approvalId ? { ...a, status: decision } : a)));
      load();
    } catch (e) {
      alert("Decision failed: " + e.message);
    }
  }

  const projectTasks = tasks.filter((t) => activeProjectId == null ? true : t.project_id == activeProjectId);
  const pendingApprovals = approvals.filter((a) => a.status === "pending");

  if (loading) return <div className="card p-8 text-center text-white/50">Loading…</div>;

  return (
    <div className="card space-y-5">
      <div className="flex items-center justify-between mb-2">
        <h2 className="text-sm font-bold">Projects & Tasks</h2>
      </div>

      {/* Project create */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
        <input
          className="input"
          placeholder="Project name"
          value={newProject.name}
          onChange={(e) => setNewProject({ ...newProject, name: e.target.value })}
        />
        <input
          className="input"
          placeholder="slug"
          value={newProject.slug}
          onChange={(e) => setNewProject({ ...newProject, slug: e.target.value })}
        />
        <button onClick={addProject} className="btn btn-primary text-xs py-2.5">
          <Plus className="w-3 h-3 mr-1" /> Create
        </button>
      </div>

      {/* Project picker */}
      <div className="flex gap-2 overflow-x-auto pb-2">
        {projects.map((p) => (
          <button
            key={p.id}
            onClick={() => setActiveProjectId(p.id)}
            className={`px-3 py-1.5 rounded-xl text-xs font-medium transition-all ${
              activeProjectId == p.id
                ? "bg-royal-blue text-white shadow-[0 0 16px rgba(59,91,255,0.35)]"
                : "bg-dark-soft border border-white/10 text-white/60 hover:text-white"
            }`}
          >
            {p.name}
          </button>
        ))}
      </div>

      {/* Task create */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
        <select
          className="input"
          value={newTask.project_id}
          onChange={(e) => setNewTask({ ...newTask, project_id: e.target.value })}
        >
          <option value="">Project</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <input
          className="input"
          placeholder="Task title"
          value={newTask.title}
          onChange={(e) => setNewTask({ ...newTask, title: e.target.value })}
        />
        <select
          className="input"
          value={newTask.priority}
          onChange={(e) => setNewTask({ ...newTask, priority: e.target.value })}
        >
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
          <option value="critical">Critical</option>
        </select>
        <button onClick={addTask} className="btn btn-primary text-xs py-2.5">
          <Plus className="w-3 h-3 mr-1" /> Add Task
        </button>
      </div>

      {/* Tasks list */}
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              <th className="w-48">Title</th>
              <th className="w-16">Priority</th>
              <th className="w-16">Status</th>
              <th className="w-20">Assignee</th>
              <th className="w-20">Approval</th>
              <th className="w-24">Actions</th>
            </tr>
          </thead>
          <tbody>
            {projectTasks.map((t) => {
              const agent = agents.find((a) => a.id === t.assignee_agent_id);
              const ap = approvals.find((a) => a.task_id === t.id);
              return (
                <tr key={t.id}>
                  <td className="font-medium truncate max-w-xs">{t.title}</td>
                  <td>
                    <span className={`badge badge-${t.priority}`}>{t.priority}</span>
                  </td>
                  <td>
                    <span className={`badge badge-${t.status}`}>{t.status}</span>
                  </td>
                  <td>
                    {agent ? (
                      <span className="text-xs flex items-center gap-1">
                        <User className="w-3 h-3" /> {agent.name}
                      </span>
                    ) : (
                      <span className="text-xs text-white/40">—</span>
                    )}
                  </td>
                  <td>
                    {ap ? (
                      <span className={`badge badge-${ap.status}`}>{ap.status}</span>
                    ) : (
                      <span className="badge badge-offline text-[10px]">none</span>
                    )}
                  </td>
                  <td>
                    <div className="flex gap-1">
                      {!t.assignee_agent_id && agents.length > 0 ? (
                        <select
                          className="input input-xs text-xs border-0 bg-transparent p-0 w-24 text-white/60 focus:ring-0"
                          onChange={(e) => handleAssign(t.id, Number(e.target.value))}
                        >
                          <option value="">Assign…</option>
                          {agents.map((a) => (
                            <option key={a.id} value={a.id}>
                              {a.name}
                            </option>
                          ))}
                        </select>
                      ) : t.assignee_agent_id ? (
                        <button onClick={() => handleAssign(t.id, null)} className="btn btn-ghost text-xs px-2 py-2">
                          Clear
                        </button>
                      ) : null}
                      {!ap && t.assignee_agent_id ? (
                        <button
                          onClick={() => {
                            const a = agents.find((x) => x.id === t.assignee_agent_id);
                            createApproval({
                              task_id: t.id,
                              requested_by: a ? a.name : "agent",
                              requested_to: "ceo",
                              reason: `Task "${t.title}" needs approval to proceed`,
                            })
                              .then((created) => {
                                setApprovals([...approvals, created]);
                                setTasks(tasks.map((x) => (x.id === t.id ? { ...x, approval_status: "pending" } : x)));
                              });
                          }}
                          className="btn btn-gold text-xs px-2 py-2"
                        >
                          Request Approval
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pending approvals for CEO */}
      {pendingApprovals.length > 0 && (
        <div className="border-t border-white/10 pt-4">
          <h3 className="text-xs font-bold text-white mb-3 flex items-center gap-1">
            <Clock className="w-3 h-3" /> CEO Approvals Pending
          </h3>
          <div className="space-y-2">
            {pendingApprovals.map((ap) => {
              const t = tasks.find((x) => x.id === ap.task_id);
              return (
                <div key={ap.id} className="eb-glass rounded-xl p-3 border border-white/5">
                  <div className="flex justify-between items-start mb-2">
                    <span className="text-xs font-medium text-white">{t ? t.title : "Task"}</span>
                    <span className="badge badge-pending">Pending</span>
                  </div>
                  <p className="text-xs text-white/60 mb-3">{ap.reason}</p>
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleDecide(ap.id, "approved")}
                      className="btn btn-success text-xs px-3 py-2 flex items-center gap-1"
                    >
                      <CheckCircle className="w-3 h-3" /> Approve
                    </button>
                    <button
                      onClick={() => handleDecide(ap.id, "rejected")}
                      className="btn btn-danger text-xs px-3 py-2 flex items-center gap-1"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
