import {
  fetchTeacherCourses,
  createTeacherCourse,
  fetchTeacherAnalytics,
  fetchTeacherStudents,
} from "./api.js";
import { $, workspace, toast, sidebarCourses, esc, icon, courseIcon, empty } from "./ui.js";

const open = document.body.dataset.page === "courses";
function displayClasses(all) {
  const courses = all.filter((c) => c.is_public === open);
  sidebarCourses(
    all.filter((c) => !c.is_public),
    "teacher",
  );
  const list = $("teacher-courses-grid");
  list.innerHTML =
    courses
      .map(
        (c) => `<article class="status-row">
    ${courseIcon(c.title)}
    <div><h3><a href="course.html?id=${c.id}">${esc(c.title)}</a></h3>
      <p>${c.topic_count} topics · ${open ? "Open practice" : `${c.approved_count} enrolled · ${esc(c.class_code)}`}</p>
    </div><div class="card-actions">
    ${open ? "" : `<a class="btn btn-sm plain" href="course.html?id=${c.id}#results">${icon("chart-no-axes-column")} Performance</a>`}
        ${c.pending_count ? `<a class="badge badge-warning" href="course.html?id=${c.id}#requests">${c.pending_count} pending</a>` : ""}
    <a class="btn btn-sm" href="course.html?id=${c.id}#new-set">${icon("plus")} New set</a>
    <a class="icon-btn" aria-label="Open ${esc(c.title)}" href="course.html?id=${c.id}">${icon("chevron-right")}</a></div></article>`,
      )
      .join("") ||
    (open
      ? empty("No courses yet", "Create a public course to share practice material.", "book-open")
      : empty("No classrooms yet", "Create a classroom to get a code for your students.", "book-open"));
  if ($("class-search")) {
    list.insertAdjacentHTML("beforeend", '<div id="no-match" hidden>' + empty("No matches") + "</div>");
    const cards = list.querySelectorAll("article");
    $("class-search").oninput = (e) => {
      const query = e.target.value.trim().toLowerCase();
      cards.forEach((card, i) => (card.hidden = !courses[i].title.toLowerCase().includes(query)));
      $("no-match").hidden = !courses.length || [...cards].some((c) => !c.hidden);
    };
  }
  if (!$("pending-links")) return;
  const materials = all.filter((c) => c.is_public);
  const links = $("public-materials");
  links.innerHTML =
    materials
      .slice(0, 6)
      .map(
        (c) => `<article class="status-row">
    ${courseIcon(c.title)}<div><h3><a href="course.html?id=${c.id}">${esc(c.title)}</a></h3><p>${c.topic_count} topics · Open practice</p></div>
    <div class="actions"><a class="btn btn-sm" href="course.html?id=${c.id}#new-set">${icon("plus")} New set</a><a class="icon-btn" aria-label="Manage ${esc(c.title)}" href="course.html?id=${c.id}">${icon("chevron-right")}</a></div>
  </article>`,
      )
      .join("") ||
    empty(
      "No courses yet",
      "Share practice questions with all students by creating a public course.",
      "book-open",
    );
  if (!courses.length) {
    $("teaching-start").hidden = false;
    $("teaching-metrics").hidden = true;
    $("class-overview").hidden = true;
    $("teaching-heatmap").hidden = true;
    $("assignment-links").innerHTML = `<div class="card-header"><h2>Teaching tools</h2></div>
    <a class="status-row" href="courses.html#new-course">${icon("book-open")}<div><strong>Create a course</strong><p>Open to all students</p></div>${icon("arrow-right")}</a>
    <a class="status-row" href="questions.html">${icon("clipboard-list")}<div><strong>Question bank</strong><p>Write or edit practice questions</p></div>${icon("arrow-right")}</a>`;
    document.querySelector(".page-heading [data-dialog=new-class]").hidden = true;
  } else {
    $("class-shortcuts").innerHTML = courses
      .slice(0, 5)
      .map(
        (c) =>
          `<a class="status-row" href="course.html?id=${c.id}#assignments"><div><strong>${esc(c.title)}</strong><p>Assign a course or set</p></div>${icon("arrow-right")}</a>`,
      )
      .join("");
  }
  const pending = courses.filter((c) => c.pending_count);
  $("stat-my-courses").textContent = courses.length;
  $("stat-pending").textContent = pending.reduce((n, c) => n + c.pending_count, 0);
  $("pending-links").innerHTML =
    pending
      .map(
        (c) =>
          `<a class="status-row" href="course.html?id=${c.id}#requests"><span>${esc(c.title)}</span><b class="badge badge-warning">${c.pending_count}</b>${icon("chevron-right")}</a>`,
      )
      .join("") || empty("All caught up", "New requests will appear here.", "inbox");
}
function createClass() {
  const form = $("create-course-form");
  form.insertAdjacentHTML("afterbegin", '<p role="alert" id="create-error" hidden></p>');
  form.onsubmit = async (e) => {
    e.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    try {
      const course = await createTeacherCourse({
        is_public: open,
        title: $("course-title-input").value.trim(),
        description: $("course-desc-input").value.trim(),
      });
      location.href = "course.html?id=" + course.id;
    } catch (err) {
      $("create-error").hidden = false;
      $("create-error").textContent = err.message;
      button.disabled = false;
    }
  };
}
async function displayAnalytics() {
  const analytics = await fetchTeacherAnalytics();
  $("stat-enrolled-students").textContent = analytics.enrolled_students_count;
  $("stat-total-attempts").textContent = analytics.total_attempts;
  $("stat-cohort-accuracy").textContent =
    analytics.accuracy_percentage == null ? "—" : analytics.accuracy_percentage + "%";
  // Render Student-Topic Mastery Heatmap
  const heatmapContainer = document.getElementById("heatmap-container");
  heatmapContainer.textContent = "";
  if (analytics.heatmap.length === 0 || analytics.topics.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.style.padding = "var(--space-4)";
    p.textContent = "Mastery will appear here when students start practicing.";
    heatmapContainer.appendChild(p);
  } else {
    const table = document.createElement("table");
    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");

    const studentTh = document.createElement("th");
    studentTh.textContent = "Student";
    const accTh = document.createElement("th");
    accTh.textContent = "Accuracy";
    headRow.append(studentTh, accTh);

    analytics.topics.forEach((t) => {
      const th = document.createElement("th");
      th.textContent = t.title;
      th.title = `${t.course_title} — ${t.title}`;
      headRow.appendChild(th);
    });
    thead.appendChild(headRow);

    const tbody = document.createElement("tbody");
    analytics.heatmap.forEach((rowInfo) => {
      const tr = document.createElement("tr");
      const nameTd = document.createElement("td");
      nameTd.textContent = rowInfo.student_name;
      nameTd.style.fontWeight = "600";

      const accTd = document.createElement("td");
      accTd.textContent = rowInfo.accuracy_percentage !== null ? `${rowInfo.accuracy_percentage}%` : "—";

      tr.append(nameTd, accTd);

      rowInfo.cells.forEach((cell) => {
        const td = document.createElement("td");
        const pill = document.createElement("div");
        if (cell.mastery_probability === null) {
          pill.className = "heatmap-cell heatmap-grey";
          pill.textContent = "—";
        } else {
          const pct = Math.round(cell.mastery_probability * 100);
          pill.textContent = `${pct}%`;
          if (pct < 40) pill.className = "heatmap-cell heatmap-red";
          else if (pct < 75) pill.className = "heatmap-cell heatmap-amber";
          else pill.className = "heatmap-cell heatmap-green";
        }
        td.appendChild(pill);
        tr.appendChild(td);
      });

      tbody.appendChild(tr);
    });

    table.append(thead, tbody);
    heatmapContainer.appendChild(table);
  }

  // Render Learning Support Indicators (< 40% estimated mastery)
  const lowList = document.getElementById("low-mastery-list");
  lowList.textContent = "";
  if (analytics.low_mastery_indicators.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "No topics below 40% mastery.";
    lowList.appendChild(p);
  } else {
    analytics.low_mastery_indicators.forEach((ind) => {
      const row = document.createElement("div");
      row.className = "status-row";
      const left = document.createElement("span");
      left.textContent = `${ind.student_name} (${ind.course_title} — ${ind.topic_title})`;
      const right = document.createElement("span");
      right.className = "badge badge-error";
      right.textContent = `${Math.round(ind.mastery_probability * 100)}% mastery (${ind.attempts} attempts)`;
      row.append(left, right);
      lowList.appendChild(row);
    });
  }
}
async function renderStudentsPage() {
  const data = await fetchTeacherStudents();

  const enrBody = document.getElementById("enrollments-table-body");
  enrBody.textContent = "";
  if (data.enrollments.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 4;
    cell.textContent = "No students enrolled in your classrooms yet.";
    row.appendChild(cell);
    enrBody.appendChild(row);
  } else {
    data.enrollments.forEach((enr) => {
      const row = document.createElement("tr");
      const c1 = document.createElement("td");
      c1.textContent = enr.student_name;
      const c2 = document.createElement("td");
      c2.textContent = enr.student_email;
      const c3 = document.createElement("td");
      c3.textContent = enr.course_title;
      const c4 = document.createElement("td");
      c4.textContent = new Date(enr.enrolled_at).toLocaleString();
      row.append(c1, c2, c3, c4);
      enrBody.appendChild(row);
    });
  }

  const resBody = document.getElementById("student-results-table-body");
  resBody.textContent = "";
  if (data.quiz_results.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.textContent = "No student quiz attempts recorded yet.";
    row.appendChild(cell);
    resBody.appendChild(row);
  } else {
    data.quiz_results.forEach((res) => {
      const row = document.createElement("tr");
      const c1 = document.createElement("td");
      c1.textContent = res.student_name;
      const c2 = document.createElement("td");
      c2.textContent = res.course_title;
      const c3 = document.createElement("td");
      c3.textContent = res.topic_title;
      const c4 = document.createElement("td");
      c4.textContent = `${res.correct_answers}/${res.total_answered} (${res.score_percentage}%)`;
      const c5 = document.createElement("td");
      c5.textContent = res.status;
      const c6 = document.createElement("td");
      c6.textContent = new Date(res.started_at).toLocaleString();
      row.append(c1, c2, c3, c4, c5, c6);
      resBody.appendChild(row);
    });
  }
}

workspace("teacher", async (page) => {
  if (page === "students") return renderStudentsPage();
  if (page === "course") return (await import("./classroom.js")).classroom();
  if (page === "questions") return (await import("./bank.js")).bank();
  if (page === "risk-alerts") return (await import("./support.js")).support();
  createClass();
  if (open && location.hash === "#new-course") $("new-class").showModal();
  await Promise.all([
    fetchTeacherCourses().then(displayClasses),
    page === "dashboard" ? displayAnalytics() : null,
  ]);
});
