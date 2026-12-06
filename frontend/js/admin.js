/**
 * Admin Dashboard Controller
 * Verifies admin role, loads registered users, and supports activate/deactivate.
 */

import {
  fetchAdminUsers,
  fetchCurrentUser,
  fetchSystemHealth,
  logoutUser,
  updateUserStatus,
} from "./api.js";

const ROLE_DASHBOARDS = {
  student: "/student/dashboard.html",
  teacher: "/teacher/dashboard.html",
  admin: "/admin/dashboard.html",
};

let currentAdminId = null;

function renderUsersTable(users) {
  const tbody = document.getElementById("users-table-body");
  tbody.textContent = "";

  if (!users || users.length === 0) {
    const emptyRow = document.createElement("tr");
    const emptyCell = document.createElement("td");
    emptyCell.colSpan = 6;
    emptyCell.textContent = "No registered users found.";
    emptyRow.appendChild(emptyCell);
    tbody.appendChild(emptyRow);
    return;
  }

  users.forEach((user) => {
    const row = document.createElement("tr");

    const idCell = document.createElement("td");
    idCell.textContent = String(user.id);

    const nameCell = document.createElement("td");
    nameCell.textContent = user.full_name;

    const emailCell = document.createElement("td");
    emailCell.textContent = user.email;

    const roleCell = document.createElement("td");
    roleCell.textContent = user.role;

    const statusCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = user.is_active ? "badge badge-success" : "badge badge-error";
    badge.textContent = user.is_active ? "Active" : "Inactive";
    statusCell.appendChild(badge);

    const actionCell = document.createElement("td");
    if (user.id === currentAdminId) {
      actionCell.textContent = "Current Admin";
    } else {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-sm";
      btn.textContent = user.is_active ? "Deactivate" : "Activate";
      btn.addEventListener("click", async () => {
        btn.disabled = true;
        const feedback = document.getElementById("admin-feedback");
        try {
          await updateUserStatus(user.id, !user.is_active);
          feedback.textContent = `Updated ${user.email} to ${!user.is_active ? "Active" : "Inactive"}.`;
          await loadAdminUsers();
        } catch (error) {
          feedback.textContent = `Error: ${error.message}`;
          btn.disabled = false;
        }
      });
      actionCell.appendChild(btn);
    }

    row.append(idCell, nameCell, emailCell, roleCell, statusCell, actionCell);
    tbody.appendChild(row);
  });
}

async function loadAdminUsers() {
  const feedback = document.getElementById("admin-feedback");
  try {
    const [summary, health] = await Promise.all([
      fetchAdminUsers(),
      fetchSystemHealth(),
    ]);
    document.getElementById("stat-total-users").textContent = String(summary.total_users);
    document.getElementById("stat-student-count").textContent = String(summary.student_count);
    document.getElementById("stat-teacher-count").textContent = String(summary.teacher_count);
    document.getElementById("stat-total-courses").textContent = String(summary.total_courses ?? 0);
    document.getElementById("stat-total-questions").textContent = String(summary.total_questions ?? 0);

    const healthEl = document.getElementById("stat-system-health");
    const dbDetailEl = document.getElementById("stat-db-detail");
    if (healthEl) {
      healthEl.textContent = health.status === "healthy" ? "Healthy" : "Degraded";
    }
    if (dbDetailEl) {
      dbDetailEl.textContent = health.database?.detail || "SQLite connected";
    }

    renderUsersTable(summary.users);
  } catch (error) {
    feedback.textContent = `Failed to load users: ${error.message}`;
  }
}

async function initAdminDashboard() {
  try {
    const user = await fetchCurrentUser();
    if (user.role !== "admin") {
      window.location.href = ROLE_DASHBOARDS[user.role] || "/login.html";
      return;
    }

    currentAdminId = user.id;
    document.getElementById("welcome-heading").textContent = `Welcome, ${user.full_name}`;
    document.getElementById("user-meta").textContent = `${user.email} • Role: ${user.role}`;
    await loadAdminUsers();
  } catch (_err) {
    window.location.href = "/login.html";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    window.lucide.createIcons();
  }
  initAdminDashboard();

  const refreshBtn = document.getElementById("refresh-users-btn");
  if (refreshBtn) {
    refreshBtn.addEventListener("click", loadAdminUsers);
  }

  const logoutBtn = document.getElementById("logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      try {
        await logoutUser();
      } finally {
        window.location.href = "/login.html";
      }
    });
  }
});

