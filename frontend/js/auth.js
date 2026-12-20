/**
 * Adaptive Learning System — Login & Registration Page Controller
 */

import { loginUser, registerStudent, registerTeacher } from "./api.js";

function showError(message) {
  const box = document.getElementById("auth-error");
  if (!box) return;
  box.textContent = message;
  box.classList.remove("hidden");
}

function clearError() {
  const box = document.getElementById("auth-error");
  if (!box) return;
  box.textContent = "";
  box.classList.add("hidden");
}

function initPasswordToggles() {
  const buttons = document.querySelectorAll(".toggle-password-btn");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-target");
      const input = document.getElementById(targetId);
      if (!input) return;

      const isPassword = input.type === "password";
      input.type = isPassword ? "text" : "password";
      btn.textContent = isPassword ? "Hide" : "Show";
    });
  });
}

function initLoginForm() {
  const form = document.getElementById("login-form");
  if (!form) return;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const submitBtn = document.getElementById("login-submit-btn");
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in...";

    try {
      const data = await loginUser({ email, password });
      window.location.href = data.redirect_url || "/";
    } catch (error) {
      showError(error.message || "Login failed. Please check your credentials.");
      submitBtn.disabled = false;
      submitBtn.textContent = "Sign in";
    }
  });
}

function initRegisterForm() {
  const form = document.getElementById("register-form");
  if (!form) return;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const roleSelect = document.getElementById("account_role");
    const role = roleSelect ? roleSelect.value : "student";
    const fullName = document.getElementById("full_name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirm_password").value;
    const submitBtn = document.getElementById("register-submit-btn");

    if (password !== confirmPassword) {
      showError("Passwords do not match.");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Creating account...";

    try {
      const registerFn = role === "teacher" ? registerTeacher : registerStudent;
      const data = await registerFn({
        full_name: fullName,
        email,
        password,
      });
      window.location.href =
        data.redirect_url ||
        (role === "teacher" ? "/teacher/dashboard.html" : "/student/dashboard.html");
    } catch (error) {
      showError(error.message || "Registration failed.");
      submitBtn.disabled = false;
      submitBtn.textContent = "Create account";
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  if (
    new URLSearchParams(location.search).get("role") === "teacher" &&
    document.getElementById("account_role")
  )
    document.getElementById("account_role").value = "teacher";
  initPasswordToggles();
  initLoginForm();
  initRegisterForm();
});
