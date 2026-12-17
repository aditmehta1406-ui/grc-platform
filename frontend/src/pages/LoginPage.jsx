import React, { useEffect, useState } from "react";
import { ShieldCheck, LogIn } from "lucide-react";
import { apiFetch } from "../api";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login, bootstrapAdmin } = useAuth();
  const [adminExists, setAdminExists] = useState(null);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("ISMS Administrator");
  const [organizationName, setOrganizationName] = useState("My Organisation");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiFetch("/api/auth/bootstrap-status")
      .then((res) => setAdminExists(Boolean(res.admin_exists)))
      .catch(() => setAdminExists(true));
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (adminExists === false) {
        await bootstrapAdmin({
          email,
          full_name: fullName,
          organization_name: organizationName,
          password,
        });
      } else {
        await login(email, password);
      }
      setPassword("");
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  const isBootstrap = adminExists === false;

  return (
    <div className="login-shell">
      <div className="login-container">
        <div className="card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 14 }}>
              <ShieldCheck size={30} color="#1d4ed8" />
              <div>
                <h1 style={{ fontSize: 20, margin: 0 }}>ISO/IEC 27001:2022 GRC</h1>
                <div style={{ fontSize: 12.5, color: "#475569" }}>
                  Compliance Checklist & ISMS Management Platform
                </div>
              </div>
            </div>

            {error && <div className="alert alert-error">{error}</div>}

            <form onSubmit={handleSubmit}>
              <div className="form-group">
                <label htmlFor="login-email">{isBootstrap ? "Administrator Email / Username" : "Email / Username"}</label>
                <input
                  id="login-email"
                  type="text"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  minLength={3}
                  required
                />
              </div>

              {isBootstrap && (
                <>
                  <div className="form-group">
                    <label htmlFor="bootstrap-name">Administrator Full Name</label>
                    <input
                      id="bootstrap-name"
                      type="text"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      minLength={2}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label htmlFor="bootstrap-org">Organisation Name</label>
                    <input
                      id="bootstrap-org"
                      type="text"
                      value={organizationName}
                      onChange={(e) => setOrganizationName(e.target.value)}
                      minLength={2}
                      required
                    />
                  </div>
                </>
              )}

              <div className="form-group">
                <label htmlFor="login-password">
                  {isBootstrap ? "Administrator Password (min 10 chars)" : "Password"}
                </label>
                <input
                  id="login-password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  minLength={isBootstrap ? 10 : 1}
                  required
                />
              </div>

              <button className="btn btn-primary" style={{ width: "100%", marginTop: 6 }} disabled={submitting}>
                <LogIn size={16} />
                {submitting
                  ? "Working..."
                  : isBootstrap
                    ? "Create Initial Administrator"
                    : "Sign In"}
              </button>
            </form>
          </div>

          <div className="alert alert-info" style={{ marginTop: 18, marginBottom: 0, fontSize: 12 }}>
            <strong>Readiness Notice:</strong> This platform supports ISMS readiness assessment and audit
            preparation only. A readiness score or checklist status does not constitute formal ISO/IEC 27001 certification.
          </div>
        </div>

        <div className="card">
          <div className="card-title">
            {isBootstrap ? "First-Time Administrator Bootstrap" : "ISMS Role-Based Access"}
          </div>
          <p style={{ fontSize: 13, color: "#475569", marginTop: 0 }}>
            {isBootstrap
              ? "No administrator account exists yet. Create your initial Administrator account to unlock Organisation Onboarding, Users & RBAC management, Checklist Assessments, Evidence Vault, Risk Register, SoA, Audits, and Reports."
              : "Sign in with the account provisioned by your Organisation Administrator. Additional users across all 5 ISMS roles (Administrator, Compliance Manager, Control Owner, Auditor, Management) can be created in Users & RBAC."}
          </p>
        </div>
      </div>
    </div>
  );
}
