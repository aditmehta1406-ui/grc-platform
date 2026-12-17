import React, { useEffect, useState } from "react";
import { Edit3, X } from "lucide-react";
import { apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

const STATUS_LABELS = {
  compliant: "Compliant",
  partially_compliant: "Partially Compliant",
  non_compliant: "Non-Compliant",
  not_applicable: "Not Applicable",
  not_yet_assessed: "Not Yet Assessed",
};

export default function SoAPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("soa:write");

  const [soa, setSoa] = useState(null);
  const [filterApp, setFilterApp] = useState("all");
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ applicability: "applicable", status: "not_yet_assessed", rationale: "" });
  const [error, setError] = useState("");
  const [modalError, setModalError] = useState("");

  async function loadSoa() {
    const res = await apiFetch("/api/soa");
    setSoa(res);
  }

  useEffect(() => {
    loadSoa().catch((err) => setError(err.message));
  }, []);

  function openEdit(item) {
    setEditing(item);
    setModalError("");
    setForm({
      applicability: item.applicability,
      status: item.status,
      rationale: item.rationale || "",
    });
  }

  async function handleSave(e) {
    e.preventDefault();
    setModalError("");
    if ((form.applicability === "excluded" || form.status === "not_applicable") && !form.rationale.trim()) {
      setModalError("Justification is required when excluding a control from the SoA.");
      return;
    }
    try {
      await apiFetch(`/api/soa/${editing.assessment_id}`, {
        method: "PATCH",
        body: JSON.stringify(form),
      });
      setEditing(null);
      await loadSoa();
    } catch (err) {
      setModalError(err.message);
    }
  }

  const items = (soa?.items || []).filter((item) =>
    filterApp === "all" ? true : item.applicability === filterApp
  );

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Statement of Applicability (SoA) Builder</h1>
          <p className="page-subtitle">
            Edition: <strong>{soa?.edition || "ISO/IEC 27001:2022"}</strong> — Records included & excluded Annex A
            controls with inclusion/exclusion justifications and live implementation status.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {soa && (
        <div className="grid-4" style={{ marginBottom: 16 }}>
          <div className="stat-card">
            <div className="stat-label">Total Annex A Controls</div>
            <div className="stat-value">{soa.summary.total_controls}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Applicable (Included)</div>
            <div className="stat-value">{soa.summary.included}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Excluded (Not Applicable)</div>
            <div className="stat-value">{soa.summary.excluded}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Implemented (Compliant)</div>
            <div className="stat-value">{soa.summary.implemented}</div>
          </div>
        </div>
      )}

      <div className="card">
        <div className="tabs">
          {[
            { id: "all", label: `All Controls (${soa?.summary.total_controls || 93})` },
            { id: "applicable", label: `Included (${soa?.summary.included || 0})` },
            { id: "excluded", label: `Excluded (${soa?.summary.excluded || 0})` },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              className={`tab-btn ${filterApp === t.id ? "active" : ""}`}
              onClick={() => setFilterApp(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Code</th>
                <th>Theme</th>
                <th>Control & Objective</th>
                <th>Applicability</th>
                <th>Implementation Status</th>
                <th>Justification / Rationale</th>
                <th>Evidence</th>
                {canWrite && <th>Action</th>}
              </tr>
            </thead>
            <tbody>
              {items.map((row) => (
                <tr key={row.assessment_id}>
                  <td>
                    <strong>{row.code}</strong>
                  </td>
                  <td>{row.theme}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{row.title}</div>
                    <div style={{ fontSize: 12, color: "#475569" }}>{row.objective}</div>
                  </td>
                  <td>
                    <span className={`badge badge-${row.applicability}`}>
                      {row.applicability === "excluded" ? "Excluded" : "Included"}
                    </span>
                  </td>
                  <td>
                    <span className={`badge badge-${row.status}`}>{STATUS_LABELS[row.status] || row.status}</span>
                  </td>
                  <td style={{ fontSize: 12.5 }}>{row.rationale || <span style={{ color: "#94a3b8" }}>—</span>}</td>
                  <td>{row.evidence_count}</td>
                  {canWrite && (
                    <td>
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => openEdit(row)}>
                        <Edit3 size={13} /> Edit SoA
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {editing && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>
                SoA Entry — {editing.code} {editing.title}
              </h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(null)}>
                <X size={15} />
              </button>
            </div>
            {modalError && <div className="alert alert-error" style={{ marginTop: 12 }}>{modalError}</div>}
            <form onSubmit={handleSave} style={{ marginTop: 12 }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Applicability</label>
                  <select
                    value={form.applicability}
                    onChange={(e) => {
                      const app = e.target.value;
                      setForm((prev) => ({
                        ...prev,
                        applicability: app,
                        status: app === "excluded" ? "not_applicable" : prev.status === "not_applicable" ? "not_yet_assessed" : prev.status,
                      }));
                    }}
                  >
                    <option value="applicable">Included (Applicable)</option>
                    <option value="excluded">Excluded (Not Applicable)</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Implementation Status</label>
                  <select
                    value={form.status}
                    onChange={(e) => {
                      const st = e.target.value;
                      setForm((prev) => ({
                        ...prev,
                        status: st,
                        applicability: st === "not_applicable" ? "excluded" : "applicable",
                      }));
                    }}
                  >
                    {Object.entries(STATUS_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group full">
                  <label>Inclusion / Exclusion Justification</label>
                  <textarea
                    value={form.rationale}
                    onChange={(e) => setForm({ ...form, rationale: e.target.value })}
                    placeholder="Provide clear justification for inclusion or exclusion..."
                  />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setEditing(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save SoA Entry
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
