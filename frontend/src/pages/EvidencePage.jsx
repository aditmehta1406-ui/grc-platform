import React, { useEffect, useState } from "react";
import { Download, FileUp, History, Link2, Plus, X } from "lucide-react";
import { apiDownload, apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

export default function EvidencePage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("evidence:write");
  const canReview = hasPermission("checklist:comment") || hasPermission("evidence:write");

  const [evidenceList, setEvidenceList] = useState([]);
  const [checklistItems, setChecklistItems] = useState([]);
  const [showUpload, setShowUpload] = useState(false);
  const [versionTarget, setVersionTarget] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [form, setForm] = useState({
    title: "",
    description: "",
    collection_date: new Date().toISOString().slice(0, 10),
    selectedIds: [],
    version_notes: "",
    external_link: "",
    file: null,
  });

  const [verForm, setVerForm] = useState({
    version_notes: "",
    external_link: "",
    file: null,
  });

  async function loadAll() {
    const [evs, chk] = await Promise.all([
      apiFetch("/api/evidence"),
      apiFetch("/api/checklist"),
    ]);
    setEvidenceList(evs);
    setChecklistItems(chk.items || []);
  }

  useEffect(() => {
    loadAll().catch((err) => setError(err.message));
  }, []);

  async function handleUpload(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const fd = new FormData();
      fd.append("title", form.title);
      fd.append("description", form.description);
      fd.append("collection_date", form.collection_date);
      fd.append("assessment_item_ids", form.selectedIds.join(","));
      fd.append("version_notes", form.version_notes);
      fd.append("external_link", form.external_link);
      if (form.file) fd.append("file", form.file);

      await apiFetch("/api/evidence", { method: "POST", body: fd });
      setShowUpload(false);
      setForm({
        title: "",
        description: "",
        collection_date: new Date().toISOString().slice(0, 10),
        selectedIds: [],
        version_notes: "",
        external_link: "",
        file: null,
      });
      setSuccess("Evidence saved (new version added if title already existed) and encrypted at rest.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleNewVersion(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const fd = new FormData();
      fd.append("version_notes", verForm.version_notes);
      fd.append("external_link", verForm.external_link);
      if (verForm.file) fd.append("file", verForm.file);

      await apiFetch(`/api/evidence/${versionTarget.id}/versions`, { method: "POST", body: fd });
      setVersionTarget(null);
      setVerForm({ version_notes: "", external_link: "", file: null });
      setSuccess("New evidence version uploaded; previous versions remain intact.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleReview(evId, status) {
    try {
      await apiFetch(`/api/evidence/${evId}/review?review_status=${status}`, { method: "PATCH" });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  function toggleMappingId(id) {
    setForm((prev) => ({
      ...prev,
      selectedIds: prev.selectedIds.includes(id)
        ? prev.selectedIds.filter((x) => x !== id)
        : [...prev.selectedIds, id],
    }));
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Evidence Management & Version History</h1>
          <p className="page-subtitle">
            Upload encrypted evidence files or links mapped to ISO/IEC 27001 clauses and Annex A controls with full version history.
          </p>
        </div>
        {canWrite && (
          <button type="button" className="btn btn-primary" onClick={() => setShowUpload(true)}>
            <Plus size={16} /> Upload / Link Evidence
          </button>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {evidenceList.length === 0 ? (
        <div className="card" style={{ textAlign: "center", color: "#64748b", padding: 30 }}>
          No evidence artifacts uploaded yet. Upload files or link evidence to clauses and controls.
        </div>
      ) : (
        evidenceList.map((ev) => (
          <div className="card" key={ev.id}>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <strong style={{ fontSize: 16 }}>{ev.title}</strong>
                  <span className="badge badge-info">{ev.version_count} version(s)</span>
                  <span className={`badge badge-${ev.review_status === "approved" ? "compliant" : ev.review_status === "needs_update" ? "non_compliant" : "partially_compliant"}`}>
                    {ev.review_status.replace("_", " ")}
                  </span>
                </div>
                <div style={{ fontSize: 13, color: "#475569", marginTop: 4 }}>{ev.description}</div>
                <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>
                  Collected: {ev.collection_date || "N/A"} | Reviewer: {ev.reviewer_name || "Unreviewed"}
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 8 }}>
                  {ev.mapped_items.map((m) => (
                    <span key={m.assessment_id} className="badge badge-excluded">
                      {m.code} — {m.title}
                    </span>
                  ))}
                </div>
              </div>

              <div style={{ display: "flex", gap: 8, alignItems: "flex-start", flexWrap: "wrap" }}>
                {canReview && (
                  <select
                    aria-label="Review status"
                    value={ev.review_status}
                    onChange={(e) => handleReview(ev.id, e.target.value)}
                    style={{ width: 155 }}
                  >
                    <option value="pending_review">Pending Review</option>
                    <option value="approved">Approved</option>
                    <option value="needs_update">Needs Update</option>
                  </select>
                )}
                {canWrite && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setVersionTarget(ev)}
                  >
                    <FileUp size={14} /> Upload New Version
                  </button>
                )}
              </div>
            </div>

            <div className="table-wrap" style={{ marginTop: 14 }}>
              <table>
                <thead>
                  <tr>
                    <th>Version</th>
                    <th>File / Link</th>
                    <th>Notes</th>
                    <th>SHA-256 / Storage</th>
                    <th>Uploaded By & Time</th>
                    <th>Download</th>
                  </tr>
                </thead>
                <tbody>
                  {ev.versions.map((v) => (
                    <tr key={v.id}>
                      <td>
                        <span className="badge badge-info">
                          <History size={12} /> v{v.version_number}
                        </span>
                      </td>
                      <td>
                        {v.original_filename && <div>{v.original_filename} ({v.file_size} B)</div>}
                        {v.external_link && (
                          <div style={{ fontSize: 12 }}>
                            <Link2 size={12} /> {v.external_link}
                          </div>
                        )}
                      </td>
                      <td>{v.version_notes}</td>
                      <td style={{ fontSize: 11.5, color: "#475569" }}>
                        {v.is_encrypted ? <span className="badge badge-compliant">AES-Encrypted</span> : "Link"}{" "}
                        {v.sha256_hash ? `sha256:${v.sha256_hash.slice(0, 12)}...` : ""}
                      </td>
                      <td style={{ fontSize: 12 }}>
                        {v.uploaded_by_name}
                        <div style={{ color: "#64748b" }}>{new Date(v.uploaded_at).toLocaleString()}</div>
                      </td>
                      <td>
                        {v.original_filename ? (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() =>
                              apiDownload(
                                `/api/evidence/${ev.id}/versions/${v.id}/download`,
                                `v${v.version_number}_${v.original_filename}`
                              ).catch((err) => setError(err.message))
                            }
                          >
                            <Download size={13} /> Download
                          </button>
                        ) : (
                          <span style={{ color: "#94a3b8", fontSize: 12 }}>External Link</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ))
      )}

      {showUpload && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Upload or Link Evidence</h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowUpload(false)}>
                <X size={15} />
              </button>
            </div>
            <p style={{ fontSize: 12.5, color: "#475569" }}>
              Uploading with an existing title automatically appends a new version without overwriting older versions.
            </p>
            <form onSubmit={handleUpload}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Evidence Title</label>
                  <input
                    type="text"
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Collection Date</label>
                  <input
                    type="date"
                    value={form.collection_date}
                    onChange={(e) => setForm({ ...form, collection_date: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Description</label>
                  <textarea
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Attach File (Encrypted at Rest)</label>
                  <input
                    type="file"
                    onChange={(e) => setForm({ ...form, file: e.target.files?.[0] || null })}
                  />
                </div>
                <div className="form-group">
                  <label>Or External Reference URL</label>
                  <input
                    type="text"
                    placeholder="https://..."
                    value={form.external_link}
                    onChange={(e) => setForm({ ...form, external_link: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Version Notes</label>
                  <input
                    type="text"
                    value={form.version_notes}
                    onChange={(e) => setForm({ ...form, version_notes: e.target.value })}
                    placeholder="e.g., Q4 audit evidence export"
                  />
                </div>
                <div className="form-group full">
                  <label>Map to Clauses / Annex A Controls</label>
                  <div
                    style={{
                      maxHeight: 160,
                      overflowY: "auto",
                      border: "1px solid #cbd5e1",
                      borderRadius: 8,
                      padding: 8,
                    }}
                  >
                    {checklistItems.map((c) => (
                      <label
                        key={c.assessment_id}
                        style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 400, marginBottom: 4 }}
                      >
                        <input
                          type="checkbox"
                          checked={form.selectedIds.includes(c.assessment_id)}
                          onChange={() => toggleMappingId(c.assessment_id)}
                        />
                        <span>
                          <strong>{c.code}</strong> — {c.title}
                        </span>
                      </label>
                    ))}
                  </div>
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowUpload(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Evidence
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {versionTarget && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>
                Upload New Version — {versionTarget.title}
              </h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setVersionTarget(null)}>
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleNewVersion} style={{ marginTop: 14 }}>
              <div className="form-group">
                <label>New File</label>
                <input
                  type="file"
                  onChange={(e) => setVerForm({ ...verForm, file: e.target.files?.[0] || null })}
                />
              </div>
              <div className="form-group">
                <label>Or External Reference URL</label>
                <input
                  type="text"
                  value={verForm.external_link}
                  onChange={(e) => setVerForm({ ...verForm, external_link: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label>Version Change Notes</label>
                <input
                  type="text"
                  value={verForm.version_notes}
                  onChange={(e) => setVerForm({ ...verForm, version_notes: e.target.value })}
                  required
                />
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setVersionTarget(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Add Version v{versionTarget.version_count + 1}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
