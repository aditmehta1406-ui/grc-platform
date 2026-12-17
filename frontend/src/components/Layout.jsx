import React from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  BarChart3,
  Building2,
  CheckSquare,
  ClipboardCheck,
  FileCheck2,
  FileSpreadsheet,
  FolderLock,
  History,
  LogOut,
  ShieldAlert,
  ShieldCheck,
  BookOpen,
  Users,
  AlertTriangle,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function Layout({ extraNavItems = [] }) {
  const { user, logout, hasPermission } = useAuth();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">
            <ShieldCheck size={20} color="#60a5fa" />
            <span>ISO 27001 GRC</span>
          </div>
          <div className="brand-sub">ISO/IEC 27001:2022 ISMS Workspace</div>
        </div>

        <nav>
          <div className="nav-section-label">Core Workspace</div>
          <NavLink to="/dashboard" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <BarChart3 size={16} />
            <span>Readiness Dashboard</span>
          </NavLink>
          <NavLink to="/onboarding" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <Building2 size={16} />
            <span>
              {hasPermission("org:write") ? "Organisation Onboarding" : "Organisation & Scope"}
            </span>
          </NavLink>

          <NavLink to="/checklist" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <CheckSquare size={16} />
            <span>
              {hasPermission("checklist:write")
                ? "Assess Clauses & Controls"
                : hasPermission("checklist:comment")
                  ? "Review Clauses & Controls"
                  : "Readiness Checklist"}
            </span>
          </NavLink>

          {extraNavItems}

          <div className="nav-section-label">ISMS Modules</div>
          <NavLink to="/evidence" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <FolderLock size={16} />
            <span>Evidence Repository</span>
          </NavLink>
          <NavLink to="/risks" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <ShieldAlert size={16} />
            <span>Risk Register & Treatment</span>
          </NavLink>
          <NavLink to="/soa" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <FileCheck2 size={16} />
            <span>Statement of Applicability</span>
          </NavLink>
          <NavLink to="/policies" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <BookOpen size={16} />
            <span>Policies & Procedures</span>
          </NavLink>
          <NavLink to="/audits" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <ClipboardCheck size={16} />
            <span>Audits & CAPA</span>
          </NavLink>
          {hasPermission("reports:export") && (
            <NavLink to="/reports" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <FileSpreadsheet size={16} />
              <span>Reports & Exports</span>
            </NavLink>
          )}
          {hasPermission("audit_logs:read") && (
            <NavLink to="/audit-logs" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <History size={16} />
              <span>Audit Log</span>
            </NavLink>
          )}

          {hasPermission("users:manage") && (
            <>
              <div className="nav-section-label">Administration</div>
              <NavLink to="/users" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
                <Users size={16} />
                <span>Users & Roles</span>
              </NavLink>
            </>
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="user-card">
            <div className="user-name">{user?.full_name}</div>
            <span className="user-role">{user?.role_label}</span>
            <div className="user-org">{user?.organization_name}</div>
          </div>
          <button type="button" className="btn btn-secondary" style={{ width: "100%" }} onClick={logout}>
            <LogOut size={15} />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="main-area">
        <div className="disclaimer-bar">
          <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <AlertTriangle size={15} />
            <strong>Readiness Assessment Only:</strong> This platform helps prepare and manage your ISMS. Scores and
            statuses indicate readiness progress and do not confer formal ISO/IEC 27001 certification.
          </span>
          <span className="badge badge-info">ISO/IEC 27001:2022</span>
        </div>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
