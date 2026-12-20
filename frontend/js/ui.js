import { fetchCurrentUser, logoutUser } from "./api.js";
export const $ = (id) => document.getElementById(id);
export const param = (name) => new URLSearchParams(location.search).get(name);
export const icon = (id) =>
  `<svg class="ico" aria-hidden="true"><use href="/assets/icons.svg#${id}"/></svg>`;
export const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
export const initials = (s) =>
  s
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((n) => n[0])
    .join("")
    .toUpperCase();
export const date = (s) =>
  new Date(s).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
export const empty = (title, desc = "", symbol = "inbox") =>
  `<div class="empty">${icon(symbol)}<strong>${esc(title)}</strong><p>${esc(desc)}</p></div>`;
export function courseIcon(title) {
  const icons = [
    [/java|python|program|front end|code/i, "code-xml"],
    [/data|sql/i, "database"],
    [/machine|ai |optimiz/i, "brain-circuit"],
    [/design|art/i, "shapes"],
    [/math|stat/i, "ruler"],
    [/world|language/i, "globe"],
  ];
  return `<span class="tile">${icon(icons.find(([re]) => re.test(title))?.[1] || "book-open")}</span>`;
}
let toastTimer;
export function toast(message, error = false) {
  let host = $("notification");
  if (!host) {
    host = document.createElement("div");
    host.id = "notification";
    document.body.append(host);
  }
  clearTimeout(toastTimer);
  host.setAttribute("role", error ? "alert" : "status");
  host.className = "toast enter";
  host.innerHTML = icon(error ? "circle-alert" : "check") + esc(message);
  host.hidden = false;
  toastTimer = setTimeout(() => (host.hidden = true), error ? 6500 : 3600);
}
export function showError(err) {
  if (err.status === 401) return location.replace("/login.html");
  toast(err.message || "Couldn’t connect. Try again.", true);
}
export function tabs(id, select) {
  const nav = $(id);
  const buttons = [...nav.querySelectorAll("[data-tab]")];
  function activate(button) {
    for (const item of buttons) {
      item.setAttribute("aria-pressed", item === button);
      $(item.dataset.tab).hidden = item !== button;
    }
    if (nav.scrollWidth > nav.clientWidth)
      button.scrollIntoView({ block: "nearest", inline: "nearest" });
    history.replaceState(null, "", "#" + button.dataset.tab);
    select?.(button.dataset.tab);
  }
  buttons.forEach((btn) => (btn.onclick = () => activate(btn)));
  const first = buttons.find((b) => "#" + b.dataset.tab === location.hash) || buttons[0];
  for (const btn of buttons) {
    btn.setAttribute("aria-pressed", btn === first);
    $(btn.dataset.tab).hidden = btn !== first;
  }
  select?.(first.dataset.tab);
  window.addEventListener("hashchange", () => {
    const active = buttons.find((b) => "#" + b.dataset.tab === location.hash);
    if (active) activate(active);
  });
}

const routes = {
  student: [
    ["dashboard", "Dashboard", "layout-dashboard"],
    ["courses", "Courses", "book-open"],
    ["classrooms", "Classrooms", "graduation-cap"],
    ["history", "Quiz history", "history"],
    ["profile", "Profile & marks", "award"],
  ],
  teacher: [
    ["dashboard", "Dashboard", "layout-dashboard"],
    ["courses", "Courses", "book-open"],
    ["classrooms", "Classrooms", "graduation-cap"],
    ["questions", "Question bank", "clipboard-list"],
    ["students", "Students & results", "users-round"],
    ["risk-alerts", "Learning support", "activity"],
  ],
  admin: [
    ["dashboard", "User accounts", "users-round"],
    ["courses", "Courses", "book-open"],
    ["questions", "Question bank", "clipboard-list"],
  ],
};
export function detailNav(course) {
  const key = course.is_public ? "courses" : "classrooms";
  const label = course.is_public ? "Course" : "Classroom";
  document.title = course.title + " · Adaptive Learning System";
  document.querySelector(".crumb > span").textContent = label;
  const back = document.querySelector(".page-heading .back");
  back.href = key + ".html";
  back.innerHTML = icon("arrow-left") + label + "s";
  document.querySelectorAll("#nav-items a").forEach((a) => {
    if (a.pathname.endsWith("/" + key + ".html")) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
}
function setupNav(role, page) {
  const nav = $("sidebar");
  const active = page === "course" ? "courses" : page === "results" ? "history" : page;
  $("nav-items").innerHTML = routes[role]
    .map(
      ([key, label, glyph]) =>
        `<a href="/${role === "admin" && key !== "dashboard" ? "teacher" : role}/${key}.html" ${key === active ? 'aria-current="page"' : ""}>${icon(glyph)}${label}</a>`,
    )
    .join("");
  $("today").textContent = new Date().toLocaleDateString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
  const toggle = $("toggle-nav");
  const mobile = matchMedia("(max-width: 850px)");
  function setOpen(open) {
    document.body.classList.toggle("nav-open", mobile.matches && open);
    document.body.classList.toggle("nav-closed", !mobile.matches && !open);
    nav.inert = !open;
    $("shade").hidden = !mobile.matches || !open;
    toggle.setAttribute("aria-expanded", open);
    document.querySelector(".dashboard-main").inert = mobile.matches && open;
  }
  function close() {
    setOpen(false);
    toggle.focus();
  }
  toggle.onclick = () => {
    setOpen(nav.inert);
    if (mobile.matches) $("close-nav").focus();
  };
  $("close-nav").onclick = $("shade").onclick = close;
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && document.body.classList.contains("nav-open")) close();
  });
  mobile.onchange = () => setOpen(!mobile.matches);
  setOpen(!mobile.matches);
  $("logout-btn").onclick = async () => {
    try {
      await logoutUser();
      location.replace("/login.html");
    } catch (err) {
      showError(err);
    }
  };
}
export function sidebarCourses(courses, role) {
  const box = $("nav-classes");
  if (!box || !courses.length) return;
  box.innerHTML =
    `<h3>My classrooms</h3>` +
    courses
      .slice(0, 6)
      .map(
        (c) =>
          `<a href="/${role}/course.html?id=${c.id}" title="${esc(c.title)}">${icon("folder-open")}<span>${esc(c.title)}</span></a>`,
      )
      .join("");
}
// Keep native table headers on desktop. Mirror their labels into each
// mobile row, including rows appended by filters and inline edits.
function labelRows() {
  function annotate(row) {
    if (!row.closest(".table-wrap") || row.closest("#heatmap-container")) return;
    const headers = row.closest("table")?.tHead?.rows[0]?.cells;
    if (!headers) return;
    [...row.cells].forEach((cell, i) => {
      const label = headers[i]?.textContent.trim();
      if (label && label !== "Actions" && label !== "Action" && cell.colSpan === 1)
        cell.dataset.label = label;
    });
  }
  const observer = new MutationObserver((changes) => {
    for (const change of changes) {
      if (change.target.matches?.("tbody tr")) annotate(change.target);
      for (const node of change.addedNodes) {
        if (node.nodeType !== 1) continue;
        if (node.matches("tbody tr")) annotate(node);
        else node.querySelectorAll("tbody tr").forEach(annotate);
      }
    }
  });
  observer.observe(document.querySelector("main"), { childList: true, subtree: true });
}
export async function workspace(role, load) {
  const page = document.body.dataset.page;
  const sharedAuthorPage = role === "teacher" && ["courses", "course", "questions"].includes(page);
  if ($("sidebar")) {
    if (!sharedAuthorPage) setupNav(role, page);
    labelRows();
  }
  document.addEventListener("click", (e) => {
    const open = e.target.closest("[data-dialog]");
    if (open) $(open.dataset.dialog).showModal();
    if (e.target.closest("[data-close]")) e.target.closest("dialog").close();
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });
  try {
    const user = await fetchCurrentUser();
    if (sharedAuthorPage && user.role === "admin") {
      role = "admin";
      document.querySelector("#sidebar h3").textContent = "Admin workspace";
      document.querySelector(".account p").textContent = "Admin";
      const home = document.querySelector(".crumb > a");
      home.href = "/admin/dashboard.html";
      home.textContent = "Admin";
      document.title = document.title.replace("Teacher", "Admin");
    }
    if (sharedAuthorPage) setupNav(role, page);
    if (user.role !== role) return location.replace("/" + user.role + "/dashboard.html");
    if ($("account-name")) {
      $("account-name").textContent = user.full_name;
      $("avatar").textContent = initials(user.full_name);
    }
    if ($("greeting")) $("greeting").textContent = "Welcome back, " + user.full_name.split(" ")[0];
    await load(page, user);
  } catch (err) {
    if (err.status === 401) return location.replace("/login.html");
    const panel = document.querySelector("main");
    panel.innerHTML =
      empty("We couldn’t load this page", err.message, "circle-alert") +
      '<div class="actions centered"><button class="btn" id="retry-page">Try again</button><a class="btn" href="/' +
      role +
      '/dashboard.html">Dashboard</a></div>';
    $("retry-page").onclick = () => location.reload();
  }
}
export function lazyChart(canvas, render) {
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      observer.disconnect();
      const script = document.createElement("script");
      script.src = "/assets/vendor/chart.umd.min.js";
      script.onload = render;
      script.onerror = () => toast("Chart unavailable. The numbers are still listed.", true);
      document.head.append(script);
    },
    { rootMargin: "200px" },
  );
  observer.observe(canvas);
}

// Native dialogs provide a focus trap, Escape handling and focus restoration.
export function editDialog(title, fields, submitLabel, description = "", destructive = false) {
  return new Promise((resolve) => {
    const dialog = document.createElement("dialog");
    dialog.setAttribute("aria-labelledby", "edit-dialog-heading");
    dialog.innerHTML = `<form method="dialog" class="form-grid">
      <h2 id="edit-dialog-heading">${esc(title)}</h2>
      ${description ? `<p>${esc(description)}</p>` : ""}
      ${fields
        .map(
          (field) => `<label>${field.label}
        <input type="${field.type || "text"}" class="field" name="${field.name}" value="${esc(field.value)}" ${field.constraints || ""}>
        </label>`,
        )
        .join("")}
      <div class="actions"><button class="btn" value="cancel" formnovalidate type="button" data-close>Cancel</button>
        <button class="btn ${destructive ? "danger" : "primary"}" value="save">${esc(submitLabel)}</button>
      </div>
    </form>`;
    dialog.onclose = () => {
      const answer =
        dialog.returnValue === "save"
          ? Object.fromEntries(new FormData(dialog.querySelector("form")))
          : null;
      dialog.remove();
      resolve(answer);
    };
    document.body.append(dialog);
    dialog.showModal();
  });
}
