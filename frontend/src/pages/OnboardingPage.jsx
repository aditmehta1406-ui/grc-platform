import React, { useEffect, useState } from "react";
import { Plus, Save, Trash2 } from "lucide-react";
import { apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

export default function OnboardingPage() {
  const { hasPermission } = useAuth();
  const canEdit = hasPermission("org:write");

  const [org, setOrg] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/api/organization")
      .then((data) => setOrg(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleSave(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    setSaving(true);
    try {
      const updated = await apiFetch("/api/organization", {
        method: "PUT",
        body: JSON.stringify(org),
      });
      setOrg(updated);
      setMessage("Organisation profile and ISMS scope saved to database.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  function addItem(key, template) {
    setOrg((prev) => ({ ...prev, [key]: [...(prev[key] || []), template] }));
  }

  function updateItem(key, index, field, value) {
    setOrg((prev) => {
      const next = [...prev[key]];
      next[index] = { ...next[index], [field]: value };
      return { ...prev, [key]: next };
    });
  }

  function removeItem(key, index) {
    setOrg((prev) => ({
      ...prev,
      [key]: prev[key].filter((_, i) => i !== index),
    }));
  }

  if (loading) return <div className="card">Loading organisation workspace...</div>;
  if (!org) return <div className="alert alert-error">{error || "Unable to load organisation."}</div>;

  return (
    <form onSubmit={handleSave}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Organisation Onboarding & ISMS Scope</h1>
          <p className="page-subtitle">
            Define company profile, ISMS scope boundaries, business units, locations, interested parties, and contacts.
          </p>
        </div>
        {canEdit ? (
          <button type="submit" className="btn btn-primary" disabled={saving}>
            <Save size={16} />
            {saving ? "Saving..." : "Save Organisation & Scope"}
          </button>
        ) : (
          <span className="badge badge-info">Read-only view for your role</span>
        )}
      </div>

      {message && <div className="alert alert-success">{message}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="card-title">Company Profile & Standard Edition</div>
        <div className="form-grid">
          <div className="form-group">
            <label htmlFor="org-name">Organisation Name</label>
            <input
              id="org-name"
              type="text"
              value={org.name || ""}
              onChange={(e) => setOrg({ ...org, name: e.target.value })}
              disabled={!canEdit}
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="org-edition">Applicable Standard Edition</label>
            <input
              id="org-edition"
              type="text"
              value={org.standard_edition || "ISO/IEC 27001:2022"}
              onChange={(e) => setOrg({ ...org, standard_edition: e.target.value })}
              disabled={!canEdit}
            />
          </div>
          <div className="form-group">
            <label htmlFor="org-industry">Industry Sector</label>
            <input
              id="org-industry"
              type="text"
              value={org.industry || ""}
              onChange={(e) => setOrg({ ...org, industry: e.target.value })}
              disabled={!canEdit}
            />
          </div>
          <div className="form-group">
            <label htmlFor="org-size">Organisation Size</label>
            <input
              id="org-size"
              type="text"
              value={org.size || ""}
              onChange={(e) => setOrg({ ...org, size: e.target.value })}
              disabled={!canEdit}
            />
          </div>
          <div className="form-group">
            <label htmlFor="org-country">Country / Region</label>
            <input
              id="org-country"
              type="text"
              value={org.country || ""}
              onChange={(e) => setOrg({ ...org, country: e.target.value })}
              disabled={!canEdit}
            />
          </div>
          <div className="form-group">
            <label htmlFor="org-website">Website</label>
            <input
              id="org-website"
              type="text"
              value={org.website || ""}
              onChange={(e) => setOrg({ ...org, website: e.target.value })}
              disabled={!canEdit}
            />
          </div>
          <div className="form-group full">
            <label htmlFor="org-scope">ISMS Scope Statement (Clause 4.3)</label>
            <textarea
              id="org-scope"
              value={org.scope_statement || ""}
              onChange={(e) => setOrg({ ...org, scope_statement: e.target.value })}
              disabled={!canEdit}
              required
            />
          </div>
          <div className="form-group full">
            <label htmlFor="org-boundaries">Scope Boundaries & Exclusions</label>
            <textarea
              id="org-boundaries"
              value={org.scope_boundaries || ""}
              onChange={(e) => setOrg({ ...org, scope_boundaries: e.target.value })}
              disabled={!canEdit}
            />
          </div>
        </div>
      </div>

      <div className="grid-2" style={{ marginTop: 16 }}>
        <div className="card">
          <div className="card-title">
            <span>Business Units</span>
            {canEdit && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => addItem("business_units", { name: "", lead: "", description: "" })}
              >
                <Plus size={14} /> Add Unit
              </button>
            )}
          </div>
          {(org.business_units || []).map((bu, idx) => (
            <div key={idx} style={{ borderBottom: "1px solid #e2e8f0", paddingBottom: 10, marginBottom: 10 }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Unit Name</label>
                  <input
                    type="text"
                    value={bu.name || ""}
                    onChange={(e) => updateItem("business_units", idx, "name", e.target.value)}
                    disabled={!canEdit}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Unit Lead</label>
                  <input
                    type="text"
                    value={bu.lead || ""}
                    onChange={(e) => updateItem("business_units", idx, "lead", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
                <div className="form-group full">
                  <label>Description</label>
                  <input
                    type="text"
                    value={bu.description || ""}
                    onChange={(e) => updateItem("business_units", idx, "description", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
              </div>
              {canEdit && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => removeItem("business_units", idx)}
                >
                  <Trash2 size={13} /> Remove
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="card">
          <div className="card-title">
            <span>Locations & Infrastructure Sites</span>
            {canEdit && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => addItem("locations", { name: "", address: "", type: "Office" })}
              >
                <Plus size={14} /> Add Location
              </button>
            )}
          </div>
          {(org.locations || []).map((loc, idx) => (
            <div key={idx} style={{ borderBottom: "1px solid #e2e8f0", paddingBottom: 10, marginBottom: 10 }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Location Name</label>
                  <input
                    type="text"
                    value={loc.name || ""}
                    onChange={(e) => updateItem("locations", idx, "name", e.target.value)}
                    disabled={!canEdit}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Type</label>
                  <input
                    type="text"
                    value={loc.type || ""}
                    onChange={(e) => updateItem("locations", idx, "type", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
                <div className="form-group full">
                  <label>Address / Region</label>
                  <input
                    type="text"
                    value={loc.address || ""}
                    onChange={(e) => updateItem("locations", idx, "address", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
              </div>
              {canEdit && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => removeItem("locations", idx)}
                >
                  <Trash2 size={13} /> Remove
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="card">
          <div className="card-title">
            <span>Interested Parties (Clause 4.2)</span>
            {canEdit && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => addItem("interested_parties", { party: "", category: "Customer", requirements: "" })}
              >
                <Plus size={14} /> Add Party
              </button>
            )}
          </div>
          {(org.interested_parties || []).map((ip, idx) => (
            <div key={idx} style={{ borderBottom: "1px solid #e2e8f0", paddingBottom: 10, marginBottom: 10 }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Stakeholder / Party</label>
                  <input
                    type="text"
                    value={ip.party || ""}
                    onChange={(e) => updateItem("interested_parties", idx, "party", e.target.value)}
                    disabled={!canEdit}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Category</label>
                  <input
                    type="text"
                    value={ip.category || ""}
                    onChange={(e) => updateItem("interested_parties", idx, "category", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
                <div className="form-group full">
                  <label>Security & Legal Requirements</label>
                  <input
                    type="text"
                    value={ip.requirements || ""}
                    onChange={(e) => updateItem("interested_parties", idx, "requirements", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
              </div>
              {canEdit && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => removeItem("interested_parties", idx)}
                >
                  <Trash2 size={13} /> Remove
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="card">
          <div className="card-title">
            <span>Key Contacts</span>
            {canEdit && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => addItem("key_contacts", { name: "", role: "", email: "", phone: "" })}
              >
                <Plus size={14} /> Add Contact
              </button>
            )}
          </div>
          {(org.key_contacts || []).map((kc, idx) => (
            <div key={idx} style={{ borderBottom: "1px solid #e2e8f0", paddingBottom: 10, marginBottom: 10 }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Name</label>
                  <input
                    type="text"
                    value={kc.name || ""}
                    onChange={(e) => updateItem("key_contacts", idx, "name", e.target.value)}
                    disabled={!canEdit}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Role</label>
                  <input
                    type="text"
                    value={kc.role || ""}
                    onChange={(e) => updateItem("key_contacts", idx, "role", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
                <div className="form-group">
                  <label>Email</label>
                  <input
                    type="text"
                    value={kc.email || ""}
                    onChange={(e) => updateItem("key_contacts", idx, "email", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
                <div className="form-group">
                  <label>Phone</label>
                  <input
                    type="text"
                    value={kc.phone || ""}
                    onChange={(e) => updateItem("key_contacts", idx, "phone", e.target.value)}
                    disabled={!canEdit}
                  />
                </div>
              </div>
              {canEdit && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => removeItem("key_contacts", idx)}
                >
                  <Trash2 size={13} /> Remove
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </form>
  );
}
