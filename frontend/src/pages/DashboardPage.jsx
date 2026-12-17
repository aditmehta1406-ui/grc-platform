import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Clock, ShieldCheck } from "lucide-react";
import { apiFetch } from "../api";

export default function DashboardPage() {
  const [dash, setDash] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/api/dashboard")
      .then((d) => setDash(d))
      .catch((err) => setError(err.message));
  }, []);

  if (error) return <div className="alert alert-error">{error}</div>;
  if (!dash) return <div className="card">Loading live dashboard metrics...</div>;

  const sc = dash.status_counts || {};
  const rd = dash.risk_summary?.distribution || {};

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">ISMS Readiness & Management Dashboard</h1>
          <p className="page-subtitle">
            Live metrics for <strong>{dash.organization_name}</strong> ({dash.edition})
          </p>
        </div>
      </div>

      <div className="alert alert-info" style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <ShieldCheck size={18} />
        <span>{dash.disclaimer}</span>
      </div>

      <div className="grid-4" style={{ marginBottom: 16 }}>
        <div className="stat-card">
          <div className="stat-label">Overall Readiness Score</div>
          <div className="stat-value" style={{ color: "#1d4ed8" }}>{dash.readiness_pct}%</div>
          <div className="stat-sub">Readiness indicator across {dash.applicable_total} applicable items</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Clauses 4–10 Readiness</div>
          <div className="stat-value">{dash.clauses_readiness_pct}%</div>
          <div className="stat-sub">Governance & management system clauses</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Annex A Controls Readiness</div>
          <div className="stat-value">{dash.controls_readiness_pct}%</div>
          <div className="stat-sub">Organisational, People, Physical, Technological</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Overdue Actions</div>
          <div className="stat-value" style={{ color: dash.overdue_count > 0 ? "#b91c1c" : "#15803d" }}>
            {dash.overdue_count}
          </div>
          <div className="stat-sub">Past-due CAPAs, treatments, NCs & reviews</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-title">Checklist Status Distribution</div>
          <table>
            <tbody>
              <tr>
                <td>Compliant</td>
                <td><strong>{sc.compliant || 0}</strong></td>
                <td><span className="badge badge-compliant">Implemented</span></td>
              </tr>
              <tr>
                <td>Partially Compliant</td>
                <td><strong>{sc.partially_compliant || 0}</strong></td>
                <td><span className="badge badge-partially_compliant">In Progress</span></td>
              </tr>
              <tr>
                <td>Non-Compliant</td>
                <td><strong>{sc.non_compliant || 0}</strong></td>
                <td><span className="badge badge-non_compliant">Gap</span></td>
              </tr>
              <tr>
                <td>Not Applicable (Excluded)</td>
                <td><strong>{sc.not_applicable || 0}</strong></td>
                <td><span className="badge badge-not_applicable">Excluded</span></td>
              </tr>
              <tr>
                <td>Not Yet Assessed</td>
                <td><strong>{sc.not_yet_assessed || 0}</strong></td>
                <td><span className="badge badge-not_yet_assessed">Pending</span></td>
              </tr>
            </tbody>
          </table>

          <div style={{ marginTop: 14 }}>
            <div style={{ fontWeight: 700, fontSize: 13.5, marginBottom: 8 }}>Annex A Theme Readiness</div>
            {Object.entries(dash.theme_breakdown || {}).map(([theme, info]) => (
              <div key={theme} style={{ marginBottom: 8 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5 }}>
                  <span>{theme} ({info.compliant}/{info.applicable} compliant)</span>
                  <strong>{info.readiness_pct}%</strong>
                </div>
                <div style={{ height: 7, background: "#e2e8f0", borderRadius: 999, marginTop: 3 }}>
                  <div
                    style={{
                      width: `${info.readiness_pct}%`,
                      height: "100%",
                      background: "#1d4ed8",
                      borderRadius: 999,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <div className="card-title">Risk Distribution & Audit Posture</div>
          <div className="grid-2" style={{ marginBottom: 14 }}>
            <div className="stat-card">
              <div className="stat-label">Total Risks</div>
              <div className="stat-value">{dash.risk_summary.total}</div>
              <div className="stat-sub">{dash.risk_summary.accepted_residual} residual accepted</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Open Nonconformities</div>
              <div className="stat-value">{dash.audit_summary.nonconformities_open}</div>
              <div className="stat-sub">{dash.audit_summary.nonconformities_closed} verified & closed</div>
            </div>
          </div>

          <table>
            <thead>
              <tr>
                <th>Risk Rating</th>
                <th>Count</th>
              </tr>
            </thead>
            <tbody>
              {["Critical", "High", "Medium", "Low"].map((lvl) => (
                <tr key={lvl}>
                  <td><span className={`badge badge-${lvl.toLowerCase()}`}>{lvl}</span></td>
                  <td><strong>{rd[lvl] || 0}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>

          <div style={{ marginTop: 14, fontSize: 13, color: "#475569" }}>
            Evidence Records: <strong>{dash.evidence_count}</strong> | Policies: <strong>{dash.policy_count}</strong> |
            Internal Audits: <strong>{dash.audit_summary.audits_total}</strong>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <div className="card-title">
          <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Clock size={16} /> Overdue Action Tracker
          </span>
          <span className={`badge ${dash.overdue_count > 0 ? "badge-overdue" : "badge-compliant"}`}>
            {dash.overdue_count} overdue
          </span>
        </div>

        {dash.overdue_items.length === 0 ? (
          <div style={{ display: "flex", alignItems: "center", gap: 8, color: "#15803d", fontSize: 13.5 }}>
            <CheckCircle2 size={16} /> No overdue corrective actions, risk treatments, or policy reviews.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Type</th>
                  <th>Item</th>
                  <th>Owner</th>
                  <th>Due Date</th>
                  <th>Overdue By</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {dash.overdue_items.map((o, idx) => (
                  <tr key={idx}>
                    <td><span className="badge badge-info">{o.type}</span></td>
                    <td><strong>{o.title}</strong></td>
                    <td>{o.owner}</td>
                    <td>{o.due_date}</td>
                    <td>
                      <span className="badge badge-overdue">
                        <AlertCircle size={12} /> {o.days_overdue} day(s)
                      </span>
                    </td>
                    <td>{o.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
