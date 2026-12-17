import React, { useEffect, useState } from "react";
import { CheckCircle2, ClipboardList, Plus, ShieldAlert, X } from "lucide-react";
import { apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

export default function AuditsPage() {
  const { hasPermission } = useAuth();
  const canAuditWrite = hasPermission("audit:write");
  const canVerify = hasPermission("audit:verify");
  const canAct = canAuditWrite || hasPermission("checklist:write");

  const [audits, setAudits] = useState([]);
  const [ncs, setNcs] = useState([]);
  const [owners, setOwners] = useState([]);
  const [showNewAudit, setShowNewAudit] = useState(false);
  const [showNewNC, setShowNewNC] = useState(false);
  const [caTargetNC, setCaTargetNC] = useState(null);
  const [verifyTargetCA, setVerifyTargetCA] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [auditForm, setAuditForm] = useState({
    title: "",
    scope: "",
    criteria: "ISO/IEC 27001:2022 Clauses 4-10 & Annex A",
    scheduled_date: new Date().toISOString().slice(0, 10),
    findings_summary: "",
  });

  const [ncForm, setNcForm] = useState({
    audit_id: "",
    title: "",
    severity: "minor",
    clause_or_control_code: "",
    description: "",
    root_cause: "",
    owner_user_id: "",
    due_date: new Date().toISOString().slice(0, 10),
  });

  const [caForm, setCaForm] = useState({
    title: "",
    action_plan: "",
    root_cause_notes: "",
    owner_user_id: "",
    due_date: new Date().toISOString().slice(0, 10),
  });

  const [verifyNotes, setVerifyNotes] = useState("");

  async function loadAll() {
    const [a, n, o] = await Promise.all([
      apiFetch("/api/audits"),
      apiFetch("/api/audits/nonconformities"),
      apiFetch("/api/auth/owners"),
    ]);
    setAudits(a);
    setNcs(n);
    setOwners(o);
  }

  useEffect(() => {
    loadAll().catch((err) => setError(err.message));
  }, []);

  async function handleCreateAudit(e) {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/audits", { method: "POST", body: JSON.stringify(auditForm) });
      setShowNewAudit(false);
      setAuditForm({
        title: "",
        scope: "",
        criteria: "ISO/IEC 27001:2022 Clauses 4-10 & Annex A",
        scheduled_date: new Date().toISOString().slice(0, 10),
        findings_summary: "",
      });
      setSuccess("Internal audit created.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateNC(e) {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/audits/nonconformities", {
        method: "POST",
        body: JSON.stringify({
          ...ncForm,
          audit_id: ncForm.audit_id ? Number(ncForm.audit_id) : null,
          owner_user_id: ncForm.owner_user_id ? Number(ncForm.owner_user_id) : null,
        }),
      });
      setShowNewNC(false);
      setNcForm({
        audit_id: "",
        title: "",
        severity: "minor",
        clause_or_control_code: "",
        description: "",
        root_cause: "",
        owner_user_id: "",
        due_date: new Date().toISOString().slice(0, 10),
      });
      setSuccess("Nonconformity logged.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateCA(e) {
    e.preventDefault();
    setError("");
    try {
      await apiFetch(`/api/audits/nonconformities/${caTargetNC.id}/actions`, {
        method: "POST",
        body: JSON.stringify({
          ...caForm,
          owner_user_id: caForm.owner_user_id ? Number(caForm.owner_user_id) : null,
        }),
      });
      setCaTargetNC(null);
      setCaForm({
        title: "",
        action_plan: "",
        root_cause_notes: "",
        owner_user_id: "",
        due_date: new Date().toISOString().slice(0, 10),
      });
      setSuccess("Corrective action with root cause added.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleVerifyCA(e) {
    e.preventDefault();
    setError("");
    try {
      await apiFetch(`/api/audits/actions/${verifyTargetCA.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          status: "verified_closed",
          effectiveness_verified: true,
          effectiveness_check_notes: verifyNotes,
        }),
      });
      setVerifyTargetCA(null);
      setVerifyNotes("");
      setSuccess("Corrective action effectiveness verified.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCloseNC(nc) {
    setError("");
    setSuccess("");
    try {
      await apiFetch(`/api/audits/nonconformities/${nc.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "closed" }),
      });
      setSuccess(`${nc.nc_code} closed after root-cause and effectiveness verification.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Internal Audits, Nonconformities & Corrective Actions</h1>
          <p className="page-subtitle">
            Plan internal audits, log findings, require root-cause analysis and effectiveness verification before closure.
          </p>
        </div>
        {canAuditWrite && (
          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" className="btn btn-secondary" onClick={() => setShowNewAudit(true)}>
              <ClipboardList size={15} /> Plan Audit
            </button>
            <button type="button" className="btn btn-primary" onClick={() => setShowNewNC(true)}>
              <Plus size={15} /> Raise Nonconformity
            </button>
          </div>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card">
        <div className="card-title">Internal Audit Programme</div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Code</th>
                <th>Title & Scope</th>
                <th>Criteria</th>
                <th>Lead Auditor</th>
                <th>Date</th>
                <th>Status</th>
                <th>Findings / NCs</th>
              </tr>
            </thead>
            <tbody>
              {audits.map((a) => (
                <tr key={a.id}>
                  <td><strong>{a.audit_code}</strong></td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{a.title}</div>
                    <div style={{ fontSize: 12, color: "#475569" }}>{a.scope}</div>
                  </td>
                  <td style={{ fontSize: 12.5 }}>{a.criteria}</td>
                  <td>{a.lead_auditor_name || "—"}</td>
                  <td>{a.scheduled_date || "—"}</td>
                  <td><span className="badge badge-info">{a.status.replace("_", " ")}</span></td>
                  <td>{a.nonconformity_count} NC(s)</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <div className="card-title">Nonconformities & Corrective Action Tracker (CAPA)</div>
        {ncs.map((nc) => (
          <div key={nc.id} style={{ border: "1px solid #e2e8f0", borderRadius: 10, padding: 14, marginBottom: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <strong>{nc.nc_code} — {nc.title}</strong>
                  <span className={`badge badge-${nc.severity === "major" ? "critical" : "medium"}`}>{nc.severity}</span>
                  <span className={`badge badge-${nc.status}`}>{nc.status.replace("_", " ")}</span>
                  {nc.is_overdue && <span className="badge badge-overdue">OVERDUE</span>}
                </div>
                <div style={{ fontSize: 12.5, color: "#475569", marginTop: 4 }}>
                  Control/Clause: <strong>{nc.clause_or_control_code || "General"}</strong> | Owner:{" "}
                  {nc.owner_name || "Unassigned"} | Due: {nc.due_date || "—"}
                </div>
                <div style={{ fontSize: 13, marginTop: 6 }}>{nc.description}</div>
                <div style={{ fontSize: 12.5, color: "#334155", marginTop: 4 }}>
                  <strong>Root Cause:</strong> {nc.root_cause || <span style={{ color: "#b91c1c" }}>Not recorded yet</span>}
                </div>
              </div>

              <div style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
                {canAct && nc.status !== "closed" && (
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setCaTargetNC(nc)}>
                    <Plus size={13} /> Add Corrective Action
                  </button>
                )}
                {canVerify && nc.status !== "closed" && (
                  <button type="button" className="btn btn-primary btn-sm" onClick={() => handleCloseNC(nc)}>
                    <CheckCircle2 size={13} /> Close Nonconformity
                  </button>
                )}
              </div>
            </div>

            {nc.corrective_actions.length > 0 && (
              <div className="table-wrap" style={{ marginTop: 10 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Corrective Action & Root Cause</th>
                      <th>Owner & Due Date</th>
                      <th>Status & Verification</th>
                      {canVerify && <th>Verify</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {nc.corrective_actions.map((ca) => (
                      <tr key={ca.id}>
                        <td>
                          <strong>{ca.title}</strong>
                          <div style={{ fontSize: 12, color: "#475569" }}>{ca.action_plan}</div>
                          <div style={{ fontSize: 11.5, color: "#334155" }}>
                            <strong>Root Cause Notes:</strong> {ca.root_cause_notes}
                          </div>
                        </td>
                        <td style={{ fontSize: 12 }}>
                          <div>{ca.owner_name || "Unassigned"}</div>
                          <div>Due: {ca.due_date || "—"}</div>
                          {ca.is_overdue && <span className="badge badge-overdue">OVERDUE</span>}
                        </td>
                        <td>
                          <span className={`badge badge-${ca.effectiveness_verified ? "compliant" : "in_progress"}`}>
                            {ca.status.replace("_", " ")}
                          </span>
                          {ca.effectiveness_verified && (
                            <div style={{ fontSize: 11.5, color: "#15803d", marginTop: 4 }}>
                              Verified by {ca.verified_by_name}: {ca.effectiveness_check_notes}
                            </div>
                          )}
                        </td>
                        {canVerify && (
                          <td>
                            {!ca.effectiveness_verified && (
                              <button
                                type="button"
                                className="btn btn-primary btn-sm"
                                onClick={() => setVerifyTargetCA(ca)}
                              >
                                <ShieldAlert size={13} /> Verify Effectiveness
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ))}
      </div>

      {showNewAudit && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Plan Internal Audit</h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowNewAudit(false)}>
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleCreateAudit} style={{ marginTop: 12 }}>
              <div className="form-group">
                <label>Audit Title</label>
                <input
                  type="text"
                  value={auditForm.title}
                  onChange={(e) => setAuditForm({ ...auditForm, title: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Scope</label>
                <input
                  type="text"
                  value={auditForm.scope}
                  onChange={(e) => setAuditForm({ ...auditForm, scope: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Scheduled Date</label>
                <input
                  type="date"
                  value={auditForm.scheduled_date}
                  onChange={(e) => setAuditForm({ ...auditForm, scheduled_date: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label>Findings Summary</label>
                <textarea
                  value={auditForm.findings_summary}
                  onChange={(e) => setAuditForm({ ...auditForm, findings_summary: e.target.value })}
                />
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowNewAudit(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Audit
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showNewNC && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Raise Nonconformity</h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowNewNC(false)}>
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleCreateNC} style={{ marginTop: 12 }}>
              <div className="form-grid">
                <div className="form-group full">
                  <label>Title</label>
                  <input
                    type="text"
                    value={ncForm.title}
                    onChange={(e) => setNcForm({ ...ncForm, title: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Severity</label>
                  <select value={ncForm.severity} onChange={(e) => setNcForm({ ...ncForm, severity: e.target.value })}>
                    <option value="minor">Minor</option>
                    <option value="major">Major</option>
                    <option value="observation">Observation</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Clause / Control Code</label>
                  <input
                    type="text"
                    placeholder="e.g., A.8.15"
                    value={ncForm.clause_or_control_code}
                    onChange={(e) => setNcForm({ ...ncForm, clause_or_control_code: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Owner</label>
                  <select
                    value={ncForm.owner_user_id}
                    onChange={(e) => setNcForm({ ...ncForm, owner_user_id: e.target.value })}
                  >
                    <option value="">Unassigned</option>
                    {owners.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.full_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Due Date</label>
                  <input
                    type="date"
                    value={ncForm.due_date}
                    onChange={(e) => setNcForm({ ...ncForm, due_date: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Description</label>
                  <textarea
                    value={ncForm.description}
                    onChange={(e) => setNcForm({ ...ncForm, description: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group full">
                  <label>Initial Root Cause (optional now, required before closure)</label>
                  <textarea
                    value={ncForm.root_cause}
                    onChange={(e) => setNcForm({ ...ncForm, root_cause: e.target.value })}
                  />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowNewNC(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Log Nonconformity
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {caTargetNC && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Add Corrective Action — {caTargetNC.nc_code}</h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setCaTargetNC(null)}>
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleCreateCA} style={{ marginTop: 12 }}>
              <div className="form-group">
                <label>Corrective Action Title</label>
                <input
                  type="text"
                  value={caForm.title}
                  onChange={(e) => setCaForm({ ...caForm, title: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Root Cause Analysis Notes *</label>
                <textarea
                  value={caForm.root_cause_notes}
                  onChange={(e) => setCaForm({ ...caForm, root_cause_notes: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Action Plan</label>
                <textarea
                  value={caForm.action_plan}
                  onChange={(e) => setCaForm({ ...caForm, action_plan: e.target.value })}
                />
              </div>
              <div className="form-grid">
                <div className="form-group">
                  <label>Owner</label>
                  <select
                    value={caForm.owner_user_id}
                    onChange={(e) => setCaForm({ ...caForm, owner_user_id: e.target.value })}
                  >
                    <option value="">Current user</option>
                    {owners.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.full_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Due Date</label>
                  <input
                    type="date"
                    value={caForm.due_date}
                    onChange={(e) => setCaForm({ ...caForm, due_date: e.target.value })}
                  />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setCaTargetNC(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Corrective Action
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {verifyTargetCA && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Verify Corrective Action Effectiveness</h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setVerifyTargetCA(null)}>
                <X size={15} />
              </button>
            </div>
            <p style={{ fontSize: 13, color: "#475569" }}>{verifyTargetCA.title}</p>
            <form onSubmit={handleVerifyCA}>
              <div className="form-group">
                <label>Effectiveness Verification Notes *</label>
                <textarea
                  value={verifyNotes}
                  onChange={(e) => setVerifyNotes(e.target.value)}
                  placeholder="Document how effectiveness was tested and confirmed..."
                  required
                />
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setVerifyTargetCA(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Confirm Verification & Close Action
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
