import React, { useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { apiDownload } from "../api";

const REPORTS = [
  {
    id: "gap_assessment",
    title: "ISO/IEC 27001 Gap Assessment Report",
    desc: "All Clauses 4–10 and 93 Annex A controls with applicability, statuses, owners, and rationale.",
  },
  {
    id: "soa",
    title: "Statement of Applicability (SoA)",
    desc: "Included and excluded Annex A controls with justifications, implementation status, and evidence counts.",
  },
  {
    id: "risk_register",
    title: "Risk Register & Residual-Risk Decisions",
    desc: "Assets, threats, vulnerabilities, L × I scores, ratings, treatment decisions, and residual-risk sign-offs.",
  },
  {
    id: "evidence_index",
    title: "Evidence Index & Version History",
    desc: "Mapped clauses/controls, version counts, latest file/link references, collection dates, and review statuses.",
  },
  {
    id: "audit_report",
    title: "Internal Audit, Nonconformity & CAPA Report",
    desc: "Nonconformities, severity, root causes, corrective actions, and effectiveness verification status.",
  },
  {
    id: "management_review",
    title: "Management Review Readiness Summary",
    desc: "Executive summary of readiness percentages, risk distribution, audit status, and overdue actions.",
  },
];

export default function ReportsPage() {
  const [downloading, setDownloading] = useState("");
  const [error, setError] = useState("");

  async function handleExport(reportId, format) {
    setError("");
    setDownloading(`${reportId}-${format}`);
    try {
      await apiDownload(
        `/api/reports/export?report_type=${reportId}&format=${format}`,
        `${reportId}.${format}`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloading("");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Reports & Audit-Supporting Exports</h1>
          <p className="page-subtitle">
            Generate live PDF and Excel (.xlsx) reports directly from your ISMS database. All exports carry the readiness-only notice.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2">
        {REPORTS.map((r) => (
          <div className="card" key={r.id}>
            <div style={{ fontWeight: 700, fontSize: 15.5 }}>{r.title}</div>
            <p style={{ fontSize: 13, color: "#475569", margin: "8px 0 14px" }}>{r.desc}</p>
            <div style={{ display: "flex", gap: 10 }}>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={downloading === `${r.id}-pdf`}
                onClick={() => handleExport(r.id, "pdf")}
              >
                <FileText size={14} />
                {downloading === `${r.id}-pdf` ? "Generating..." : "Export PDF"}
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={downloading === `${r.id}-xlsx`}
                onClick={() => handleExport(r.id, "xlsx")}
              >
                <FileSpreadsheet size={14} />
                {downloading === `${r.id}-xlsx` ? "Generating..." : "Export Excel (.xlsx)"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
