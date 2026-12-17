import React, { useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import { apiFetch } from "../api";

export default function UsersPage() {
  const [users, setUsers] = useState([]);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    role: "control_owner",
    password: "",
  });
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function loadUsers() {
    const list = await apiFetch("/api/auth/users");
    setUsers(list);
  }

  useEffect(() => {
    loadUsers().catch((err) => setError(err.message));
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      await apiFetch("/api/auth/users", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setForm({ full_name: "", email: "", role: "control_owner", password: "" });
      setSuccess("User account created with hashed password and role permissions.");
      await loadUsers();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggleActive(u) {
    setError("");
    setSuccess("");
    try {
      await apiFetch(`/api/auth/users/${u.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !u.is_active }),
      });
      setSuccess(`Updated active status for ${u.email}.`);
      await loadUsers();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Users & Role-Based Access Control</h1>
          <p className="page-subtitle">Manage organisation users across the 5 ISMS roles (Administrator only).</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="grid-2">
        <div className="card">
          <div className="card-title">Organisation Users</div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.full_name}</td>
                    <td>{u.email}</td>
                    <td>
                      <span className="badge badge-info">{u.role_label}</span>
                    </td>
                    <td>
                      <span className="badge badge-compliant">{u.is_active ? "Active" : "Inactive"}</span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ padding: "4px 8px", fontSize: 12 }}
                        onClick={() => handleToggleActive(u)}
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-title">Create New User</div>
          <form onSubmit={handleCreate}>
            <div className="form-group">
              <label>Full Name</label>
              <input
                type="text"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                required
              />
            </div>
            <div className="form-group">
              <label>Email</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                required
              />
            </div>
            <div className="form-group">
              <label>Role</label>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="administrator">Administrator</option>
                <option value="compliance_manager">Compliance Manager</option>
                <option value="control_owner">Control Owner</option>
                <option value="auditor">Auditor</option>
                <option value="management">Management (Read-Only)</option>
              </select>
            </div>
            <div className="form-group">
              <label>Temporary Password (min 8 chars)</label>
              <input
                type="password"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                minLength={8}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary">
              <UserPlus size={15} /> Create User
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
