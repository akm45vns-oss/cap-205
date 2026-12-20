/**
 * Adaptive Learning System — Public Pages Controller
 * Handles landing page health strip, about page live model metrics, and mobile navigation.
 */

import { fetchModelSummary, fetchSystemHealth } from "./api.js";

function setBadge(element, text, variant) {
  element.textContent = text;
  element.className = `badge badge-${variant}`;
}

async function refreshHealthStatus() {
  const overallBadge = document.getElementById("health-overall-badge");
  const apiStatusEl = document.getElementById("health-api-status");
  const dbStatusEl = document.getElementById("health-db-status");
  const envEl = document.getElementById("health-env");
  const timestampEl = document.getElementById("health-timestamp");
  const refreshBtn = document.getElementById("refresh-health-btn");

  if (!overallBadge) return;

  if (refreshBtn) refreshBtn.disabled = true;
  setBadge(overallBadge, "Checking...", "info");

  try {
    const health = await fetchSystemHealth();
    if (apiStatusEl) apiStatusEl.textContent = health.api_status || "unknown";
    if (envEl) envEl.textContent = health.environment || "unknown";
    if (timestampEl) {
      timestampEl.textContent = health.timestamp ? new Date(health.timestamp).toLocaleTimeString() : "—";
    }

    const dbConnected = health.database?.connected === true;
    if (dbStatusEl) {
      dbStatusEl.textContent = dbConnected
        ? "connected"
        : `disconnected (${health.database?.detail || "unavailable"})`;
    }

    if (health.status === "healthy" && dbConnected) {
      setBadge(overallBadge, "Operational", "success");
    } else {
      setBadge(overallBadge, "Degraded", "warning");
    }
  } catch (_error) {
    setBadge(overallBadge, "Offline", "error");
    if (apiStatusEl) apiStatusEl.textContent = "unreachable";
    if (dbStatusEl) dbStatusEl.textContent = "unknown";
  } finally {
    if (refreshBtn) refreshBtn.disabled = false;
  }
}

async function loadAboutModelSummary() {
  const ouladBox = document.getElementById("about-oulad-summary");
  const bktBox = document.getElementById("about-bkt-summary");
  if (!ouladBox || !bktBox) return;

  try {
    const summary = await fetchModelSummary();
    const oulad = summary.oulad_evaluation;
    const bkt = summary.bkt_evaluation;

    if (oulad) {
      const sel = oulad.selected_model;
      const m =
        sel === "Random Forest"
          ? oulad.test_metrics.random_forest
          : oulad.test_metrics.logistic_regression;
      ouladBox.textContent =
        `Selected Model: ${sel} (Day-${oulad.prediction_cutoff_days} OULAD cutoff, ${oulad.test_samples} held-out test rows). ` +
        `Accuracy: ${(m.accuracy * 100).toFixed(2)}% | Precision: ${(m.precision * 100).toFixed(2)}% | ` +
        `Recall: ${(m.recall * 100).toFixed(2)}% | F1-score: ${(m.f1_score * 100).toFixed(2)}% | ROC-AUC: ${m.roc_auc}.`;
    } else {
      ouladBox.textContent = "OULAD evaluation report not generated yet.";
    }

    if (bkt) {
      bktBox.textContent =
        `Dataset: ${bkt.dataset} (${bkt.total_interactions_evaluated.toLocaleString()} interactions across ${bkt.unique_students} students and ${bkt.unique_skills} skills). ` +
        `Fixed prototype parameters achieved ROC-AUC = ${bkt.roc_auc} and Brier score = ${bkt.brier_score}.`;
    } else {
      bktBox.textContent = "Offline BKT dataset evaluation report not generated yet.";
    }
  } catch (err) {
    ouladBox.textContent = `Could not load model summary: ${err.message}`;
    bktBox.textContent = "Unavailable.";
  } finally {
    ouladBox.classList.remove("loading-line");
  }
}

function initMobileMenu() {
  const menuBtn = document.getElementById("mobile-menu-btn");
  const navLinks = document.getElementById("nav-links");
  if (!menuBtn || !navLinks) return;

  const close = () => {
    navLinks.classList.remove("open");
    menuBtn.setAttribute("aria-expanded", "false");
  };
  navLinks.addEventListener("click", close);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close();
  });
  menuBtn.addEventListener("click", () => {
    const isOpen = navLinks.classList.toggle("open");
    menuBtn.setAttribute("aria-expanded", String(isOpen));
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const tabs = document.querySelectorAll("[data-audience]");
  tabs.forEach(
    (tab) =>
      (tab.onclick = () =>
        tabs.forEach((item) => {
          item.setAttribute("aria-pressed", item === tab);
          document.getElementById(item.dataset.audience + "-steps").hidden = item !== tab;
        })),
  );
  initMobileMenu();
  refreshHealthStatus();
  loadAboutModelSummary();

  const refreshBtn = document.getElementById("refresh-health-btn");
  if (refreshBtn) {
    refreshBtn.addEventListener("click", refreshHealthStatus);
  }
});
