/**
 * Student Portal Controller
 * Handles dashboard, courses listing, course detail (topics), and quiz history.
 */

import {
  enrollInCourse,
  fetchCurrentUser,
  fetchStudentCourseDetail,
  fetchStudentCourses,
  fetchStudentHistory,
  fetchStudentProgress,
  logoutUser,
  startQuizSession,
} from "./api.js";

const ROLE_DASHBOARDS = {
  student: "/student/dashboard.html",
  teacher: "/teacher/dashboard.html",
  admin: "/admin/dashboard.html",
};

function getQueryParam(name) {
  return new URLSearchParams(window.location.search).get(name);
}

function createCourseCard(course, onEnrollSuccess) {
  const card = document.createElement("article");
  card.className = "card course-card";

  const top = document.createElement("div");
  const title = document.createElement("h3");
  title.className = "feature-title";
  title.textContent = course.title;

  const meta = document.createElement("p");
  meta.className = "topbar-subtitle";
  meta.style.marginBottom = "0.5rem";
  meta.textContent = `Instructor: ${course.teacher_name} • ${course.topic_count} topics`;

  const desc = document.createElement("p");
  desc.className = "feature-text";
  desc.textContent = course.description || "No description provided.";
  top.append(title, meta, desc);

  const actions = document.createElement("div");
  actions.className = "card-actions";

  if (course.is_enrolled) {
    const badge = document.createElement("span");
    badge.className = "badge badge-success";
    badge.textContent = "Enrolled";

    const openLink = document.createElement("a");
    openLink.href = `/student/course.html?id=${course.id}`;
    openLink.className = "btn btn-primary btn-sm";
    openLink.textContent = "Open Course";
    actions.append(badge, openLink);
  } else {
    const enrollBtn = document.createElement("button");
    enrollBtn.type = "button";
    enrollBtn.className = "btn btn-primary btn-sm";
    enrollBtn.textContent = "Enroll Now";
    enrollBtn.addEventListener("click", async () => {
      enrollBtn.disabled = true;
      enrollBtn.textContent = "Enrolling...";
      try {
        await enrollInCourse(course.id);
        await onEnrollSuccess();
      } catch (err) {
        enrollBtn.disabled = false;
        enrollBtn.textContent = "Enroll Now";
        const fb = document.getElementById("page-feedback");
        if (fb) {
          fb.textContent = err.message;
          fb.classList.remove("hidden");
        }
      }
    });
    actions.appendChild(enrollBtn);
  }

  card.append(top, actions);
  return card;
}

async function renderDashboard() {
  const [courses, history, progress] = await Promise.all([
    fetchStudentCourses(),
    fetchStudentHistory(),
    fetchStudentProgress(),
  ]);

  const enrolled = courses.filter((c) => c.is_enrolled);
  document.getElementById("stat-enrolled-courses").textContent = String(enrolled.length);
  document.getElementById("stat-overall-mastery").textContent =
    progress.overall_mastery !== null ? `${Math.round(progress.overall_mastery * 100)}%` : "Not assessed";
  document.getElementById("stat-total-attempts").textContent = String(progress.total_attempts);
  document.getElementById("stat-accuracy").textContent =
    progress.accuracy_percentage !== null ? `${progress.accuracy_percentage}%` : "—";

  // Personalised Recommendation Card
  const recBox = document.getElementById("recommendation-box");
  const recBadge = document.getElementById("rec-difficulty-badge");
  recBox.textContent = "";
  const topRec = progress.top_recommendation;
  if (!topRec) {
    recBadge.textContent = "—";
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "Enroll in a course with questions to receive personalised recommendations.";
    recBox.appendChild(p);
  } else {
    recBadge.textContent = `${topRec.recommended_difficulty.toUpperCase()} DIFFICULTY`;
    recBadge.className = `badge badge-${topRec.recommended_difficulty}`;

    const title = document.createElement("p");
    title.style.fontWeight = "700";
    title.style.color = "var(--color-navy-900)";
    title.style.marginBottom = "0.35rem";
    const masteryText =
      topRec.mastery_probability !== null
        ? `${Math.round(topRec.mastery_probability * 100)}% estimated mastery`
        : "Not attempted yet";
    title.textContent = `${topRec.course_title} — ${topRec.topic_title} (${masteryText})`;

    const reason = document.createElement("p");
    reason.className = "feature-text";
    reason.style.marginBottom = "0.75rem";
    reason.textContent = topRec.reason;

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-primary btn-sm";
    btn.textContent = "Start Adaptive Practice";
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "Starting...";
      try {
        const sess = await startQuizSession(topRec.topic_id);
        window.location.href = `/student/quiz.html?session_id=${sess.session_id}`;
      } catch (err) {
        btn.disabled = false;
        btn.textContent = "Start Adaptive Practice";
        window.alert(err.message);
      }
    });

    recBox.append(title, reason, btn);
  }

  // Weak vs Strong summary & Topic-wise Mastery Progress Bars
  const summaryEl = document.getElementById("weak-strong-summary");
  summaryEl.textContent =
    `Weak: ${progress.weak_topics.length} • Strong: ${progress.strong_topics.length} • Unattempted: ${progress.unattempted_topics.length}`;

  const masteryList = document.getElementById("topic-mastery-list");
  masteryList.textContent = "";
  if (progress.all_topics.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "No enrolled topics found.";
    masteryList.appendChild(p);
  } else {
    progress.all_topics.forEach((item) => {
      const row = document.createElement("div");
      row.className = "mastery-row";

      const head = document.createElement("div");
      head.className = "mastery-row-head";
      const label = document.createElement("span");
      label.textContent = `${item.course_title}: ${item.topic_title}`;
      label.style.fontWeight = "600";

      const right = document.createElement("span");
      let fillClass = "mastery-fill-unattempted";
      let widthPct = 0;

      if (item.total_attempts === 0 || item.mastery_probability === null) {
        right.textContent = "Unattempted (Needs initial assessment)";
        right.style.color = "var(--color-text-muted)";
      } else {
        const pct = Math.round(item.mastery_probability * 100);
        widthPct = pct;
        right.textContent = `${pct}% mastery (${item.correct_attempts}/${item.total_attempts} correct)`;
        if (pct < 40) fillClass = "mastery-fill-low";
        else if (pct < 75) fillClass = "mastery-fill-medium";
        else fillClass = "mastery-fill-high";
      }

      head.append(label, right);

      const track = document.createElement("div");
      track.className = "mastery-track";
      const fill = document.createElement("div");
      fill.className = `mastery-fill ${fillClass}`;
      fill.style.width = `${widthPct}%`;
      track.appendChild(fill);

      row.append(head, track);
      masteryList.appendChild(row);
    });
  }

  const coursesContainer = document.getElementById("enrolled-courses-list");
  coursesContainer.textContent = "";
  if (enrolled.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "You are not enrolled in any courses yet. Browse courses to get started.";
    coursesContainer.appendChild(p);
  } else {
    enrolled.forEach((c) => {
      coursesContainer.appendChild(createCourseCard(c, renderDashboard));
    });
  }

  const tbody = document.getElementById("recent-history-body");
  tbody.textContent = "";
  const recent = history.slice(0, 5);
  if (recent.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.textContent = "No quiz attempts yet. Open an enrolled course to start a quiz.";
    row.appendChild(cell);
    tbody.appendChild(row);
  } else {
    recent.forEach((item) => {
      const row = document.createElement("tr");
      const c1 = document.createElement("td");
      c1.textContent = item.course_title;
      const c2 = document.createElement("td");
      c2.textContent = item.topic_title;
      const c3 = document.createElement("td");
      c3.textContent = `${item.correct_answers}/${item.total_questions} (${item.score_percentage}%)`;
      const c4 = document.createElement("td");
      c4.textContent = item.status;
      const c5 = document.createElement("td");
      const link = document.createElement("a");
      link.className = "btn btn-secondary btn-sm";
      if (item.status === "completed") {
        link.href = `/student/results.html?session_id=${item.session_id}`;
        link.textContent = "Results";
      } else {
        link.href = `/student/quiz.html?session_id=${item.session_id}`;
        link.textContent = "Resume";
      }
      c5.appendChild(link);
      row.append(c1, c2, c3, c4, c5);
      tbody.appendChild(row);
    });
  }
}

async function renderAllCourses() {
  const courses = await fetchStudentCourses();
  const grid = document.getElementById("all-courses-grid");
  grid.textContent = "";
  if (courses.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "No courses are available yet.";
    grid.appendChild(p);
    return;
  }
  courses.forEach((course) => {
    grid.appendChild(createCourseCard(course, renderAllCourses));
  });
}

async function renderCourseDetail() {
  const courseId = getQueryParam("id");
  if (!courseId) {
    window.location.href = "/student/courses.html";
    return;
  }
  const [detail, progress] = await Promise.all([
    fetchStudentCourseDetail(courseId),
    fetchStudentProgress(),
  ]);
  const progressByTopic = new Map(
    (progress.all_topics || []).map((t) => [t.topic_id, t])
  );

  document.getElementById("course-title").textContent = detail.title;
  document.getElementById("course-subtitle").textContent =
    detail.description || `Instructor: ${detail.teacher_name}`;

  const badge = document.getElementById("enroll-status-badge");
  badge.textContent = detail.is_enrolled ? "Enrolled" : "Not Enrolled";
  badge.className = detail.is_enrolled ? "badge badge-success" : "badge badge-warning";

  const grid = document.getElementById("topics-grid");
  grid.textContent = "";
  if (detail.topics.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "No topics have been added to this course yet.";
    grid.appendChild(p);
    return;
  }

  detail.topics.forEach((topic) => {
    const card = document.createElement("article");
    card.className = "card course-card";
    const topicProg = progressByTopic.get(topic.id);

    const top = document.createElement("div");
    const tTitle = document.createElement("h3");
    tTitle.className = "feature-title";
    tTitle.textContent = topic.title;

    const badgesRow = document.createElement("div");
    badgesRow.className = "card-actions";
    badgesRow.style.marginBottom = "0.5rem";

    const masteryBadge = document.createElement("span");
    const diffBadge = document.createElement("span");
    if (topicProg && topicProg.total_attempts > 0 && topicProg.mastery_probability !== null) {
      const pct = Math.round(topicProg.mastery_probability * 100);
      masteryBadge.className = pct < 40 ? "badge badge-error" : pct < 75 ? "badge badge-warning" : "badge badge-success";
      masteryBadge.textContent = `Mastery: ${pct}%`;
      diffBadge.className = `badge badge-${topicProg.recommended_difficulty}`;
      diffBadge.textContent = `Next: ${topicProg.recommended_difficulty}`;
    } else {
      masteryBadge.className = "badge badge-info";
      masteryBadge.textContent = "Unattempted";
      diffBadge.className = "badge badge-easy";
      diffBadge.textContent = "Starts: easy";
    }
    badgesRow.append(masteryBadge, diffBadge);

    const tMeta = document.createElement("p");
    tMeta.className = "topbar-subtitle";
    tMeta.style.marginBottom = "0.5rem";
    tMeta.textContent = `${topic.question_count} questions available`;
    const tDesc = document.createElement("p");
    tDesc.className = "feature-text";
    tDesc.textContent = topic.description || "Practice questions for this topic.";
    top.append(tTitle, badgesRow, tMeta, tDesc);

    const actions = document.createElement("div");
    actions.className = "card-actions";
    const startBtn = document.createElement("button");
    startBtn.type = "button";
    startBtn.className = "btn btn-primary btn-sm";
    startBtn.textContent = "Start Adaptive Practice";
    startBtn.disabled = !detail.is_enrolled || topic.question_count === 0;
    if (!detail.is_enrolled) {
      startBtn.title = "Enroll in this course first";
    } else if (topic.question_count === 0) {
      startBtn.title = "No questions available yet";
    }

    startBtn.addEventListener("click", async () => {
      startBtn.disabled = true;
      startBtn.textContent = "Starting...";
      try {
        const session = await startQuizSession(topic.id);
        window.location.href = `/student/quiz.html?session_id=${session.session_id}`;
      } catch (err) {
        startBtn.disabled = false;
        startBtn.textContent = "Start Practice Quiz";
        const fb = document.getElementById("page-feedback");
        if (fb) {
          fb.textContent = err.message;
          fb.classList.remove("hidden");
        }
      }
    });

    actions.appendChild(startBtn);
    card.append(top, actions);
    grid.appendChild(card);
  });
}

async function renderHistoryPage() {
  const history = await fetchStudentHistory();
  const tbody = document.getElementById("history-table-body");
  tbody.textContent = "";
  if (history.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 7;
    cell.textContent = "You have not taken any quizzes yet.";
    row.appendChild(cell);
    tbody.appendChild(row);
    return;
  }

  history.forEach((item) => {
    const row = document.createElement("tr");
    const c1 = document.createElement("td");
    c1.textContent = `#${item.session_id}`;
    const c2 = document.createElement("td");
    c2.textContent = item.course_title;
    const c3 = document.createElement("td");
    c3.textContent = item.topic_title;
    const c4 = document.createElement("td");
    c4.textContent = `${item.correct_answers}/${item.total_questions} (${item.score_percentage}%)`;
    const c5 = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = item.status === "completed" ? "badge badge-success" : "badge badge-warning";
    badge.textContent = item.status;
    c5.appendChild(badge);
    const c6 = document.createElement("td");
    c6.textContent = new Date(item.started_at).toLocaleString();
    const c7 = document.createElement("td");
    const link = document.createElement("a");
    link.className = "btn btn-secondary btn-sm";
    if (item.status === "completed") {
      link.href = `/student/results.html?session_id=${item.session_id}`;
      link.textContent = "View Results";
    } else {
      link.href = `/student/quiz.html?session_id=${item.session_id}`;
      link.textContent = "Resume Quiz";
    }
    c7.appendChild(link);
    row.append(c1, c2, c3, c4, c5, c6, c7);
    tbody.appendChild(row);
  });
}

async function initStudentPage() {
  try {
    const user = await fetchCurrentUser();
    if (user.role !== "student") {
      window.location.href = ROLE_DASHBOARDS[user.role] || "/login.html";
      return;
    }

    const welcomeEl = document.getElementById("welcome-heading");
    if (welcomeEl) welcomeEl.textContent = `Welcome, ${user.full_name}`;
    const metaEl = document.getElementById("user-meta");
    if (metaEl) metaEl.textContent = `${user.email} • Role: ${user.role}`;

    const page = document.body.getAttribute("data-page");
    if (page === "dashboard") await renderDashboard();
    else if (page === "courses") await renderAllCourses();
    else if (page === "course") await renderCourseDetail();
    else if (page === "history") await renderHistoryPage();
  } catch (_err) {
    window.location.href = "/login.html";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    window.lucide.createIcons();
  }
  initStudentPage();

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
