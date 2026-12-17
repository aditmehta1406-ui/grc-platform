import React, { useEffect, useState } from "react";
import { BookOpen, Plus, X } from "lucide-react";
import { apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

const CATEGORIES = [
  "Information Security Policy",
  "Access Control",
  "Incident Response",
  "Asset Management",
  "Backup & Recovery",
  "Supplier Security",
  "Acceptable Use",
  "Cryptography & Data",
];

export default function PoliciesPage() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("policy:write");

  const [policies, setPolicies] = useState([]);
  const [selected, setSelected] = useState(null);
  const [showAdd, setShowAdd] = useState(false);
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    title: "",
    category: CATEGORIES[0],
    version: "1.0",
    status: "draft",
    effective_date: new Date().toISOString().slice(0, 10),
    next_review_date: "",
    summary: "",
    content: "",
    linked_controls: "",
  });

  async function loadPolicies() {
    const list = await apiFetch("/api/policies");
    setPolicies(list);
  }

  useEffect(() => {
    loadPolicies().catch((err) => setError(err.message));
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/policies", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          next_review_date: form.next_review_date || null,
          linked_controls: form.linked_controls
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      });
      setShowAdd(false);
      setForm({
        title: "",
        category: CATEGORIES[0],
        version: "1.0",
        status: "draft",
        effective_date: new Date().toISOString().slice(0, 10),
        next_review_date: "",
        summary: "",
        content: "",
        linked_controls: "",
      });
      await loadPolicies();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleApprove(policy) {
    try {
      await apiFetch(`/api/policies/${policy.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "approved" }),
      });
      await loadPolicies();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Policy & Procedure Repository</h1>
          <p className="page-subtitle">
            Centralized ISMS policies and procedures covering access control, incident response, asset management, backups, and supplier security.
          </p>
        </div>
        {canWrite && (
          <button type="button" className="btn btn-primary" onClick={() => setShowAdd(true)}>
            <Plus size={16} /> New Policy / Procedure
          </button>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2">
        {policies.map((p) => (
          <div className="card" key={p.id}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: 15.5 }}>{p.title}</div>
                <div style={{ fontSize: 12, color: "#475569", marginTop: 2 }}>
                  {p.category} | v{p.version} | Owner: {p.owner_name || "Unassigned"}
                </div>
              </div>
              <span className={`badge badge-${p.status === "approved" ? "approved" : p.status === "in_review" ? "review" : "draft"}`}>
                {p.status.replace("_", " ")}
              </span>
            </div>
            <p style={{ fontSize: 13, color: "#334155", margin: "10px 0" }}>{p.summary}</p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginBottom: 10 }}>
              {(p.linked_controls || []).map((c) => (
                <span key={c} className="badge badge-excluded">
                  {c}
                </span>
              ))}
            </div>
            <div style={{ fontSize: 12, color: "#64748b", marginBottom: 10 }}>
              Effective: {p.effective_date || "—"} | Next Review: {p.next_review_date || "—"}
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSelected(p)}>
                <BookOpen size={13} /> Read Document
              </button>
              {canWrite && p.status !== "approved" && (
                <button type="button" className="btn btn-primary btn-sm" onClick={() => handleApprove(p)}>
                  Approve Policy
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      {selected && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 18 }}>{selected.title}</h2>
                <div style={{ fontSize: 12.5, color: "#475569" }}>
                  {selected.category} | Version {selected.version} | Status: {selected.status}
                </div>
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSelected(null)}>
                <X size={15} />
              </button>
            </div>
            <pre
              style={{
                whiteSpace: "pre-wrap",
                fontFamily: "inherit",
                background: "#f8fafc",
                padding: 14,
                borderRadius: 8,
                border: "1px solid #e2e8f0",
                marginTop: 14,
                fontSize: 13.5,
              }}
            >
              {selected.content || selected.summary}
            </pre>
          </div>
        </div>
      )}

      {showAdd && (
        <div className="modal-backdrop">
          <div className="modal-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Create Policy / Procedure</h2>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowAdd(false)}>
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleCreate} style={{ marginTop: 12 }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Document Title</label>
                  <input
                    type="text"
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Category</label>
                  <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Version</label>
                  <input
                    type="text"
                    value={form.version}
                    onChange={(e) => setForm({ ...form, version: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Status</label>
                  <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                    <option value="draft">Draft</option>
                    <option value="in_review">In Review</option>
                    <option value="approved">Approved</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Effective Date</label>
                  <input
                    type="date"
                    value={form.effective_date}
                    onChange={(e) => setForm({ ...form, effective_date: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Next Review Date</label>
                  <input
                    type="date"
                    value={form.next_review_date}
                    onChange={(e) => setForm({ ...form, next_review_date: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Linked Controls (comma-separated, e.g., A.5.1, A.8.13)</label>
                  <input
                    type="text"
                    value={form.linked_controls}
                    onChange={(e) => setForm({ ...form, linked_controls: e.target.value })}
                  />
                </div>
                <div className="form-group full">
                  <label>Summary</label>
                  <textarea
                    value={form.summary}
                    onChange={(e) => setForm({ ...form, summary: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group full">
                  <label>Document Content</label>
                  <textarea
                    value={form.content}
                    onChange={(e) => setForm({ ...form, content: e.target.value })}
                    style={{ minHeight: 120 }}
                  />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowAdd(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Policy
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
