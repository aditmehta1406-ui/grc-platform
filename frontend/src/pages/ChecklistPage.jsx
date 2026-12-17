import React, { useEffect, useState } from "react";
import { Search, Edit3, Eye, X } from "lucide-react";
import { apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

const STATUS_LABELS = {
  compliant: "Compliant",
  partially_compliant: "Partially Compliant",
  non_compliant: "Non-Compliant",
  not_applicable: "Not Applicable",
  not_yet_assessed: "Not Yet Assessed",
};

export default function ChecklistPage() {
  const { hasPermission } = useAuth();
  const canEdit = hasPermission("checklist:write");
  const canComment = hasPermission("checklist:comment");

  const [data, setData] = useState(null);
  const [owners, setOwners] = useState([]);
  const [viewFilter, setViewFilter] = useState("all"); // all | clauses | Organisational | People | Physical | Technological
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState(null);
  const [formState, setFormState] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [modalError, setModalError] = useState("");

  async function loadData() {
    const params = new URLSearchParams();
    if (viewFilter === "clauses") {
      params.set("item_type", "clause");
    } else if (["Organisational", "People", "Physical", "Technological"].includes(viewFilter)) {
      params.set("item_type", "control");
      params.set("theme", viewFilter);
    }
    if (statusFilter) params.set("status", statusFilter);
    if (search.trim()) params.set("search", search.trim());

    const res = await apiFetch(`/api/checklist?${params.toString()}`);
    setData(res);
  }

  useEffect(() => {
    loadData().catch((err) => setError(err.message));
  }, [viewFilter, statusFilter, search]);

  useEffect(() => {
    apiFetch("/api/auth/owners")
      .then((list) => setOwners(list))
      .catch(() => {});
  }, []);

  function openItem(item) {
    setSelected(item);
    setModalError("");
    setFormState({
      status: item.status,
      applicability: item.applicability,
      rationale: item.rationale || "",
      implementation_notes: item.implementation_notes || "",
      reviewer_comments: item.reviewer_comments || "",
      owner_user_id: item.owner_user_id || "",
    });
  }

  async function handleSaveModal(e) {
    e.preventDefault();
    setModalError("");

    if (
      canEdit &&
      (formState.status === "not_applicable" || formState.applicability === "excluded") &&
      !formState.rationale.trim()
    ) {
      setModalError("A rationale is required when marking a clause or control as Not Applicable / Excluded.");
      return;
    }

    setSaving(true);
    try {
      const payload = canEdit
        ? {
            status: formState.status,
            applicability: formState.status === "not_applicable" ? "excluded" : formState.applicability,
            rationale: formState.rationale,
            implementation_notes: formState.implementation_notes,
            owner_user_id: formState.owner_user_id ? Number(formState.owner_user_id) : null,
            ...(canComment ? { reviewer_comments: formState.reviewer_comments } : {}),
          }
        : {
            reviewer_comments: formState.reviewer_comments,
          };

      await apiFetch(`/api/checklist/${selected.assessment_id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setSelected(null);
      await loadData();
    } catch (err) {
      setModalError(err.message);
    } finally {
      setSaving(false);
    }
  }

  const summary = data?.summary;
  const themes = summary?.control_themes || {};

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Clauses 4–10 & Annex A Control Checklist</h1>
          <p className="page-subtitle">
            Edition: <strong>{data?.edition || "ISO/IEC 27001:2022"}</strong> — Plain-language readiness assessment
            across {summary?.clauses_total || 30} clauses and {summary?.controls_total || 93} Annex A controls.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {summary && (
        <div className="grid-4" style={{ marginBottom: 16 }}>
          <div className="stat-card">
            <div className="stat-label">Organisational (A.5)</div>
            <div className="stat-value">{themes.Organisational ?? 0}</div>
            <div className="stat-sub">ISO/IEC 27001:2022</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">People (A.6)</div>
            <div className="stat-value">{themes.People ?? 0}</div>
            <div className="stat-sub">ISO/IEC 27001:2022</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Physical (A.7)</div>
            <div className="stat-value">{themes.Physical ?? 0}</div>
            <div className="stat-sub">ISO/IEC 27001:2022</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Technological (A.8)</div>
            <div className="stat-value">{themes.Technological ?? 0}</div>
            <div className="stat-sub">Total Annex A: {summary.controls_total}</div>
          </div>
        </div>
      )}

      <div className="card">
        <div className="tabs">
          {[
            { id: "all", label: `All (${(summary?.clauses_total || 0) + (summary?.controls_total || 0)})` },
            { id: "clauses", label: `Clauses 4–10 (${summary?.clauses_total || 0})` },
            { id: "Organisational", label: `Organisational (${themes.Organisational || 0})` },
            { id: "People", label: `People (${themes.People || 0})` },
            { id: "Physical", label: `Physical (${themes.Physical || 0})` },
            { id: "Technological", label: `Technological (${themes.Technological || 0})` },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`tab-btn ${viewFilter === tab.id ? "active" : ""}`}
              onClick={() => setViewFilter(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 14 }}>
          <div style={{ flex: "1 1 280px", position: "relative" }}>
            <Search size={15} style={{ position: "absolute", left: 10, top: 11, color: "#64748b" }} />
            <input
              type="text"
              placeholder="Search by code, title, or plain-language summary..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ paddingLeft: 32 }}
            />
          </div>
          <div style={{ width: 220 }}>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              {Object.entries(STATUS_LABELS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Code</th>
                <th>Theme</th>
                <th>Requirement / Control & Summary</th>
                <th>Applicability</th>
                <th>Status</th>
                <th>Owner</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items || []).map((item) => (
                <tr key={item.assessment_id}>
                  <td>
                    <strong>{item.code}</strong>
                    <div style={{ fontSize: 11, color: "#64748b" }}>{item.item_type}</div>
                  </td>
                  <td>{item.theme}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{item.title}</div>
                    <div style={{ fontSize: 12, color: "#475569", marginTop: 2 }}>{item.summary}</div>
                    {item.rationale && (
                      <div style={{ fontSize: 11.5, color: "#64748b", marginTop: 4 }}>
                        <strong>Rationale:</strong> {item.rationale}
                      </div>
                    )}
                  </td>
                  <td>
                    <span className={`badge badge-${item.applicability}`}>
                      {item.applicability === "excluded" ? "Excluded" : "Applicable"}
                    </span>
                  </td>
                  <td>
                    <span className={`badge badge-${item.status}`}>{STATUS_LABELS[item.status] || item.status}</span>
                  </td>
                  <td>{item.owner_name || <span style={{ color: "#94a3b8" }}>Unassigned</span>}</td>
                  <td>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => openItem(item)}>
                      {canEdit || canComment ? <Edit3 size={13} /> : <Eye size={13} />}
                      {canEdit ? "Assess" : canComment ? "Review" : "View"}
                    </button>
                  </td>
                </tr>
              ))}
              {data?.items?.length === 0 && (
                <tr>
                  <td colSpan={7} style={{ textAlign: "center", color: "#64748b", padding: 24 }}>
                    No clauses or controls match the selected filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selected && formState && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
              <div>
                <span className="badge badge-info">{selected.edition}</span>{" "}
                <span className="badge badge-excluded">{selected.theme}</span>
                <h2 style={{ margin: "8px 0 4px", fontSize: 18 }}>
                  {selected.code} — {selected.title}
                </h2>
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSelected(null)}>
                <X size={15} />
              </button>
            </div>

            <div className="card" style={{ background: "#f8fafc", marginTop: 10, marginBottom: 14 }}>
              <div style={{ fontSize: 13 }}>
                <p style={{ marginTop: 0 }}>
                  <strong>Plain-Language Summary:</strong> {selected.summary}
                </p>
                <p>
                  <strong>Objective:</strong> {selected.objective}
                </p>
                <p>
                  <strong>Implementation Guidance:</strong> {selected.guidance}
                </p>
                <p style={{ marginBottom: 0 }}>
                  <strong>Suggested Evidence:</strong> {selected.evidence_suggestions}
                </p>
              </div>
            </div>

            {modalError && <div className="alert alert-error">{modalError}</div>}

            <form onSubmit={handleSaveModal}>
              <div className="form-grid">
                <div className="form-group">
                  <label htmlFor="modal-status">Implementation Status</label>
                  <select
                    id="modal-status"
                    value={formState.status}
                    disabled={!canEdit}
                    onChange={(e) => {
                      const st = e.target.value;
                      setFormState((prev) => ({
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

                <div className="form-group">
                  <label htmlFor="modal-owner">Control / Clause Owner</label>
                  <select
                    id="modal-owner"
                    value={formState.owner_user_id}
                    disabled={!canEdit}
                    onChange={(e) => setFormState({ ...formState, owner_user_id: e.target.value })}
                  >
                    <option value="">Unassigned</option>
                    {owners.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.full_name} ({u.role_label})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group full">
                  <label htmlFor="modal-rationale">
                    Applicability / Exclusion Rationale{" "}
                    {formState.status === "not_applicable" && <span style={{ color: "#b91c1c" }}>* (Required)</span>}
                  </label>
                  <textarea
                    id="modal-rationale"
                    value={formState.rationale}
                    disabled={!canEdit}
                    placeholder="Explain justification if Not Applicable / Excluded, or scoping context..."
                    onChange={(e) => setFormState({ ...formState, rationale: e.target.value })}
                  />
                </div>

                <div className="form-group full">
                  <label htmlFor="modal-notes">Implementation Notes & Existing Practices</label>
                  <textarea
                    id="modal-notes"
                    value={formState.implementation_notes}
                    disabled={!canEdit}
                    onChange={(e) => setFormState({ ...formState, implementation_notes: e.target.value })}
                  />
                </div>

                <div className="form-group full">
                  <label htmlFor="modal-reviewer">Auditor / Reviewer Comments</label>
                  <textarea
                    id="modal-reviewer"
                    value={formState.reviewer_comments}
                    disabled={!canComment}
                    onChange={(e) => setFormState({ ...formState, reviewer_comments: e.target.value })}
                  />
                </div>
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setSelected(null)}>
                  Close
                </button>
                {(canEdit || canComment) && (
                  <button type="submit" className="btn btn-primary" disabled={saving}>
                    {saving ? "Saving..." : "Save Assessment"}
                  </button>
                )}
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
