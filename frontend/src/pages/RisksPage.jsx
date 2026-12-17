import React, { useEffect, useState } from "react";
import { CheckCircle2, Plus, ShieldAlert, X } from "lucide-react";
import { apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

function computePreview(l, i) {
  const score = Number(l) * Number(i);
  let rating = "Critical";
  if (score <= 4) rating = "Low";
  else if (score <= 11) rating = "Medium";
  else if (score <= 20) rating = "High";
  return { score, rating };
}

export default function RisksPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("risk:write");
  const canTreat = canWrite || hasPermission("risk:update_treatment");
  const canApproveResidual = hasPermission("risk:approve_residual");

  const [riskData, setRiskData] = useState({ formula: "", items: [] });
  const [owners, setOwners] = useState([]);
  const [showAdd, setShowAdd] = useState(false);
  const [activeRisk, setActiveRisk] = useState(null);
  const [residualTarget, setResidualTarget] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [riskForm, setRiskForm] = useState({
    title: "",
    asset: "",
    threat: "",
    vulnerability: "",
    likelihood: 3,
    impact: 4,
    risk_owner_id: "",
    treatment_decision: "mitigate",
    linked_control_codes: "",
  });

  const [treatForm, setTreatForm] = useState({
    title: "",
    description: "",
    selected_controls: "",
    owner_user_id: "",
    target_date: new Date().toISOString().slice(0, 10),
    progress_pct: 0,
    status: "planned",
  });

  const [resForm, setResForm] = useState({
    residual_likelihood: 1,
    residual_impact: 3,
    acceptance_notes: "",
  });

  async function loadAll() {
    const [r, o] = await Promise.all([apiFetch("/api/risks"), apiFetch("/api/auth/owners")]);
    setRiskData(r);
    setOwners(o);
  }

  useEffect(() => {
    loadAll().catch((err) => setError(err.message));
  }, []);

  async function handleCreateRisk(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      await apiFetch("/api/risks", {
        method: "POST",
        body: JSON.stringify({
          ...riskForm,
          likelihood: Number(riskForm.likelihood),
          impact: Number(riskForm.impact),
          risk_owner_id: riskForm.risk_owner_id ? Number(riskForm.risk_owner_id) : null,
          linked_control_codes: riskForm.linked_control_codes
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      });
      setShowAdd(false);
      setRiskForm({
        title: "",
        asset: "",
        threat: "",
        vulnerability: "",
        likelihood: 3,
        impact: 4,
        risk_owner_id: "",
        treatment_decision: "mitigate",
        linked_control_codes: "",
      });
      setSuccess("Risk added with automated server-side score and rating.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAddTreatment(e) {
    e.preventDefault();
    setError("");
    try {
      await apiFetch(`/api/risks/${activeRisk.id}/treatments`, {
        method: "POST",
        body: JSON.stringify({
          ...treatForm,
          selected_controls: treatForm.selected_controls
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          owner_user_id: treatForm.owner_user_id ? Number(treatForm.owner_user_id) : null,
          progress_pct: Number(treatForm.progress_pct),
        }),
      });
      setTreatForm({
        title: "",
        description: "",
        selected_controls: "",
        owner_user_id: "",
        target_date: new Date().toISOString().slice(0, 10),
        progress_pct: 0,
        status: "planned",
      });
      const updated = await apiFetch("/api/risks");
      setRiskData(updated);
      setActiveRisk(updated.items.find((x) => x.id === activeRisk.id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleUpdateProgress(riskId, actionId, progress_pct, status) {
    try {
      await apiFetch(`/api/risks/${riskId}/treatments/${actionId}`, {
        method: "PATCH",
        body: JSON.stringify({ progress_pct: Number(progress_pct), status }),
      });
      const updated = await apiFetch("/api/risks");
      setRiskData(updated);
      setActiveRisk(updated.items.find((x) => x.id === riskId));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAcceptResidual(e) {
    e.preventDefault();
    setError("");
    try {
      await apiFetch(`/api/risks/${residualTarget.id}/accept-residual`, {
        method: "POST",
        body: JSON.stringify({
          residual_likelihood: Number(resForm.residual_likelihood),
          residual_impact: Number(resForm.residual_impact),
          acceptance_notes: resForm.acceptance_notes,
        }),
      });
      setResidualTarget(null);
      setResForm({ residual_likelihood: 1, residual_impact: 3, acceptance_notes: "" });
      setSuccess("Residual risk formally accepted with approver and timestamp.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  const preview = computePreview(riskForm.likelihood, riskForm.impact);
  const resPreview = computePreview(resForm.residual_likelihood, resForm.residual_impact);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Risk Register & Treatment Plan</h1>
          <p className="page-subtitle">
            Formula: <strong>{riskData.formula}</strong>
          </p>
        </div>
        {canWrite && (
          <button type="button" className="btn btn-primary" onClick={() => setShowAdd(true)}>
            <Plus size={16} /> Add Risk
          </button>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Code</th>
                <th>Risk & Asset</th>
                <th>Threat / Vulnerability</th>
                <th>L × I = Rating</th>
                <th>Decision & Owner</th>
                <th>Treatment & Residual Risk</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {riskData.items.map((r) => (
                <tr key={r.id}>
                  <td>
                    <strong>{r.risk_code}</strong>
                    <div style={{ fontSize: 11, color: "#64748b" }}>{r.status}</div>
                  </td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{r.title}</div>
                    <div style={{ fontSize: 12, color: "#475569" }}>Asset: {r.asset}</div>
                    <div style={{ display: "flex", gap: 4, flexWrap: "wrap", marginTop: 4 }}>
                      {r.linked_control_codes.map((c) => (
                        <span key={c} className="badge badge-excluded">
                          {c}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td style={{ fontSize: 12.5 }}>
                    <div>
                      <strong>Threat:</strong> {r.threat}
                    </div>
                    <div style={{ color: "#475569", marginTop: 2 }}>
                      <strong>Vuln:</strong> {r.vulnerability}
                    </div>
                  </td>
                  <td>
                    <div>
                      {r.likelihood} × {r.impact} = <strong>{r.risk_score}</strong>
                    </div>
                    <span className={`badge badge-${r.risk_rating.toLowerCase()}`}>{r.risk_rating}</span>
                  </td>
                  <td style={{ fontSize: 12.5 }}>
                    <div>
                      <strong style={{ textTransform: "capitalize" }}>{r.treatment_decision}</strong>
                    </div>
                    <div style={{ color: "#475569" }}>{r.risk_owner_name || "Unassigned"}</div>
                  </td>
                  <td style={{ fontSize: 12.5 }}>
                    <div>{r.treatments.length} action(s)</div>
                    {r.residual_accepted ? (
                      <div style={{ marginTop: 4 }}>
                        <span className="badge badge-compliant">
                          <CheckCircle2 size={12} /> Residual: {r.residual_score} ({r.residual_rating})
                        </span>
                        <div style={{ fontSize: 11, color: "#475569", marginTop: 2 }}>
                          Approved by {r.residual_approver_name}
                        </div>
                      </div>
                    ) : (
                      <span className="badge badge-not_yet_assessed">Residual Pending</span>
                    )}
                  </td>
                  <td>
                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setActiveRisk(r)}
                      >
                        Treatment Plan ({r.treatments.length})
                      </button>
                      {canApproveResidual && (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => setResidualTarget(r)}
                        >
                          <ShieldAlert size={13} /> Accept Residual
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {showAdd && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Add Information Security Risk</h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowAdd(false)}>
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleCreateRisk} style={{ marginTop: 12 }}>
              <div className="form-grid">
                <div className="form-group full">
                  <label>Risk Title</label>
                  <input
                    type="text"
                    value={riskForm.title}
                    onChange={(e) => setRiskForm({ ...riskForm, title: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Asset</label>
                  <input
                    type="text"
                    value={riskForm.asset}
                    onChange={(e) => setRiskForm({ ...riskForm, asset: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Risk Owner</label>
                  <select
                    value={riskForm.risk_owner_id}
                    onChange={(e) => setRiskForm({ ...riskForm, risk_owner_id: e.target.value })}
                  >
                    <option value="">Select owner...</option>
                    {owners.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.full_name} ({u.role_label})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Threat</label>
                  <input
                    type="text"
                    value={riskForm.threat}
                    onChange={(e) => setRiskForm({ ...riskForm, threat: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Vulnerability</label>
                  <input
                    type="text"
                    value={riskForm.vulnerability}
                    onChange={(e) => setRiskForm({ ...riskForm, vulnerability: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Likelihood (1–5)</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={riskForm.likelihood}
                    onChange={(e) => setRiskForm({ ...riskForm, likelihood: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Impact (1–5)</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={riskForm.impact}
                    onChange={(e) => setRiskForm({ ...riskForm, impact: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Computed Rating (Formula: L × I)</label>
                  <div style={{ padding: "8px 0" }}>
                    <strong>{preview.score}</strong> —{" "}
                    <span className={`badge badge-${preview.rating.toLowerCase()}`}>{preview.rating}</span>
                  </div>
                </div>
                <div className="form-group">
                  <label>Treatment Decision</label>
                  <select
                    value={riskForm.treatment_decision}
                    onChange={(e) => setRiskForm({ ...riskForm, treatment_decision: e.target.value })}
                  >
                    <option value="mitigate">Mitigate</option>
                    <option value="accept">Accept</option>
                    <option value="transfer">Transfer</option>
                    <option value="avoid">Avoid</option>
                  </select>
                </div>
                <div className="form-group full">
                  <label>Linked Control Codes (comma-separated, e.g., A.8.8, A.8.13)</label>
                  <input
                    type="text"
                    value={riskForm.linked_control_codes}
                    onChange={(e) => setRiskForm({ ...riskForm, linked_control_codes: e.target.value })}
                  />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowAdd(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Risk
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {activeRisk && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 18 }}>
                  {activeRisk.risk_code} — Risk Treatment Plan
                </h2>
                <div style={{ fontSize: 13, color: "#475569" }}>{activeRisk.title}</div>
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setActiveRisk(null)}>
                <X size={15} />
              </button>
            </div>

            <div className="table-wrap" style={{ marginTop: 14 }}>
              <table>
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Controls</th>
                    <th>Owner & Target Date</th>
                    <th>Progress</th>
                  </tr>
                </thead>
                <tbody>
                  {activeRisk.treatments.map((t) => (
                    <tr key={t.id}>
                      <td>
                        <strong>{t.title}</strong>
                        <div style={{ fontSize: 12, color: "#475569" }}>{t.description}</div>
                      </td>
                      <td>{(t.selected_controls || []).join(", ") || "—"}</td>
                      <td style={{ fontSize: 12 }}>
                        <div>{t.owner_name || "Unassigned"}</div>
                        <div style={{ color: "#64748b" }}>Due: {t.target_date || "N/A"}</div>
                      </td>
                      <td>
                        <div>
                          <strong>{t.progress_pct}%</strong> ({t.status})
                        </div>
                        {canTreat && t.status !== "completed" && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            style={{ marginTop: 4 }}
                            onClick={() => handleUpdateProgress(activeRisk.id, t.id, 100, "completed")}
                          >
                            Mark 100% Complete
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {activeRisk.treatments.length === 0 && (
                    <tr>
                      <td colSpan={4} style={{ textAlign: "center", color: "#64748b" }}>
                        No treatment actions added yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {canTreat && (
              <form onSubmit={handleAddTreatment} style={{ marginTop: 18, borderTop: "1px solid #e2e8f0", paddingTop: 14 }}>
                <div style={{ fontWeight: 700, marginBottom: 10 }}>Add Treatment Action</div>
                <div className="form-grid">
                  <div className="form-group full">
                    <label>Action Title</label>
                    <input
                      type="text"
                      value={treatForm.title}
                      onChange={(e) => setTreatForm({ ...treatForm, title: e.target.value })}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Action Owner</label>
                    <select
                      value={treatForm.owner_user_id}
                      onChange={(e) => setTreatForm({ ...treatForm, owner_user_id: e.target.value })}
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
                    <label>Target Date</label>
                    <input
                      type="date"
                      value={treatForm.target_date}
                      onChange={(e) => setTreatForm({ ...treatForm, target_date: e.target.value })}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label>Selected Controls (comma-separated)</label>
                    <input
                      type="text"
                      value={treatForm.selected_controls}
                      onChange={(e) => setTreatForm({ ...treatForm, selected_controls: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label>Progress % (0–100)</label>
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={treatForm.progress_pct}
                      onChange={(e) => setTreatForm({ ...treatForm, progress_pct: e.target.value })}
                    />
                  </div>
                  <div className="form-group full">
                    <label>Description</label>
                    <textarea
                      value={treatForm.description}
                      onChange={(e) => setTreatForm({ ...treatForm, description: e.target.value })}
                    />
                  </div>
                </div>
                <div style={{ display: "flex", justifyContent: "flex-end" }}>
                  <button type="submit" className="btn btn-primary">
                    Add Treatment Action
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {residualTarget && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>
                Accept Residual Risk — {residualTarget.risk_code}
              </h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setResidualTarget(null)}>
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleAcceptResidual} style={{ marginTop: 14 }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Residual Likelihood (1–5)</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={resForm.residual_likelihood}
                    onChange={(e) => setResForm({ ...resForm, residual_likelihood: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Residual Impact (1–5)</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={resForm.residual_impact}
                    onChange={(e) => setResForm({ ...resForm, residual_impact: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group full">
                  <label>Computed Residual Rating</label>
                  <div>
                    <strong>{resPreview.score}</strong> —{" "}
                    <span className={`badge badge-${resPreview.rating.toLowerCase()}`}>{resPreview.rating}</span>
                  </div>
                </div>
                <div className="form-group full">
                  <label>Residual-Risk Acceptance Rationale</label>
                  <textarea
                    value={resForm.acceptance_notes}
                    onChange={(e) => setResForm({ ...resForm, acceptance_notes: e.target.value })}
                    required
                  />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setResidualTarget(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Approve & Accept Residual Risk
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
