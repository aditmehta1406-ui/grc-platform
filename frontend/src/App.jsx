import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import OnboardingPage from "./pages/OnboardingPage";
import ChecklistPage from "./pages/ChecklistPage";
import EvidencePage from "./pages/EvidencePage";
import RisksPage from "./pages/RisksPage";
import SoAPage from "./pages/SoAPage";
import PoliciesPage from "./pages/PoliciesPage";
import AuditsPage from "./pages/AuditsPage";
import AuditLogPage from "./pages/AuditLogPage";
import ReportsPage from "./pages/ReportsPage";
import UsersPage from "./pages/UsersPage";

function ProtectedApp() {
  const { user, loading, hasPermission } = useAuth();

  if (loading) {
    return <div style={{ padding: 40, textAlign: "center" }}>Loading ISMS workspace...</div>;
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/onboarding" element={<OnboardingPage />} />
        <Route path="/checklist" element={<ChecklistPage />} />
        <Route path="/evidence" element={<EvidencePage />} />
        <Route path="/risks" element={<RisksPage />} />
        <Route path="/soa" element={<SoAPage />} />
        <Route path="/policies" element={<PoliciesPage />} />
        <Route path="/audits" element={<AuditsPage />} />
        {hasPermission("reports:export") && <Route path="/reports" element={<ReportsPage />} />}
        {hasPermission("audit_logs:read") && <Route path="/audit-logs" element={<AuditLogPage />} />}
        {hasPermission("users:manage") && <Route path="/users" element={<UsersPage />} />}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ProtectedApp />
      </AuthProvider>
    </BrowserRouter>
  );
}
