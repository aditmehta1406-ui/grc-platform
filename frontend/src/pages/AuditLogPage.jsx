import React, { useEffect, useState } from "react";
import { History } from "lucide-react";
import { apiFetch } from "../api";

export default function AuditLogPage() {
  const [logs, setLogs] = useState([]);
  const [entityFilter, setEntityFilter] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const q = entityFilter ? `?entity_type=${entityFilter}` : "";
    apiFetch(`/api/audit-logs${q}`)
      .then((list) => setLogs(list))
      .catch((err) => setError(err.message));
  }, [entityFilter]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Traceability Audit Log</h1>
          <p className="page-subtitle">
            Immutable record of who changed what and when across statuses, exclusions, risk decisions, SoA, policies, and CAPAs.
          </p>
        </div>
        <div style={{ width: 220 }}>
          <select value={entityFilter} onChange={(e) => setEntityFilter(e.target.value)}>
            <option value="">All Entities</option>
            <option value="checklist_item">Checklist Items</option>
            <option value="risk">Risks</option>
            <option value="soa_entry">SoA Entries</option>
            <option value="evidence">Evidence</option>
            <option value="policy">Policies</option>
            <option value="nonconformity">Nonconformities</option>
            <option value="corrective_action">Corrective Actions</option>
            <option value="organization">Organisation</option>
            <option value="user">Users</option>
          </select>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Actor & Role</th>
                <th>Entity & Action</th>
                <th>Old Value</th>
                <th>New Value</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id}>
                  <td style={{ fontSize: 12, whiteSpace: "nowrap" }}>
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{log.actor_name}</div>
                    <div style={{ fontSize: 11.5, color: "#64748b" }}>
                      {log.actor_email} ({log.actor_role})
                    </div>
                  </td>
                  <td>
                    <span className="badge badge-info">
                      <History size={11} /> {log.entity_type} #{log.entity_id}
                    </span>
                    <div style={{ fontSize: 12, marginTop: 4 }}>{log.action}</div>
                  </td>
                  <td style={{ fontSize: 11.5, maxWidth: 220, wordBreak: "break-word" }}>
                    {log.old_value ? JSON.stringify(log.old_value) : "—"}
                  </td>
                  <td style={{ fontSize: 11.5, maxWidth: 220, wordBreak: "break-word" }}>
                    {log.new_value ? JSON.stringify(log.new_value) : "—"}
                  </td>
                  <td style={{ fontSize: 12.5 }}>{log.details}</td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={6} style={{ textAlign: "center", color: "#64748b", padding: 24 }}>
                    No audit log entries recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
