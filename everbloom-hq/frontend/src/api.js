const BASE = "http://127.0.0.1:8000";

async function request(path, { method = "GET", body } = {}) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText} ${text}`);
  }
  return res.json();
}

// Organizations / Departments
export const listOrgs = () => request("/api/organizations");
export const createOrg = (o) => request("/api/organizations", { method: "POST", body: o });
export const listDepts = (orgId) => request(`/api/departments${orgId ? `?org_id=${orgId}` : ""}`);
export const createDept = (d) => request("/api/departments", { method: "POST", body: d });

// Agents / Adapters
export const listAgents = () => request("/api/agents");
export const registerAgent = (a) => request("/api/agents", { method: "POST", body: a });
export const adaptersHealth = () => request("/api/adapters/health");
export const agentStatus = (id) => request(`/api/agents/${id}/status`);
export const runAgent = (id, prompt) => request(`/api/agents/${id}/run`, { method: "POST", body: { prompt } });

// Sessions
export const listSessions = () => request("/api/sessions");
export const createSession = (agentId) => request("/api/sessions", { method: "POST", body: { agent_id: agentId } });

// Projects
export const listProjects = (orgId) => request(`/api/projects${orgId ? `?org_id=${orgId}` : ""}`);
export const createProject = (p) => request("/api/projects", { method: "POST", body: p });

// Tasks
export const listTasks = (projectId) => request(`/api/tasks${projectId ? `?project_id=${projectId}` : ""}`);
export const createTask = (t) => request("/api/tasks", { method: "POST", body: t });
export const getTask = (id) => request(`/api/tasks/${id}`);
export const updateTask = (id, fields) => request(`/api/tasks/${id}`, { method: "PATCH", body: fields });
export const assignTask = (id, agentId) => request(`/api/tasks/${id}/assign`, { method: "POST", body: { agent_id: agentId } });

// Approvals
export const listApprovals = () => request("/api/approvals");
export const createApproval = (a) => request("/api/approvals", { method: "POST", body: a });
export const decideApproval = (id, decision, decidedBy = "ceo") =>
  request(`/api/approvals/${id}/decision`, { method: "POST", body: { decision, decided_by: decidedBy } });

// Logs / Usage / Heartbeat
export const listLogs = (limit = 100) => request(`/api/logs?limit=${limit}`);
export const recordUsage = (u) => request("/api/usage", { method: "POST", body: u });
export const recordHeartbeat = (h) => request("/api/heartbeat", { method: "POST", body: h });
export const agentHeartbeat = (id) => request(`/api/heartbeat/${id}`);

export default { BASE };
