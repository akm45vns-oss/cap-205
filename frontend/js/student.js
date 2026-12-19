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
  fetchStudentQuestionSets,
  joinClassroomByCode,
  logoutUser,
  startQuestionSet,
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

  if (course.enrollment_status === "approved" || course.is_enrolled) {
    const badge = document.createElement("span");
    badge.className = "badge badge-success";
    badge.textContent = "Approved";

    const openLink = document.createElement("a");
    openLink.href = `/student/course.html?id=${course.id}`;
    openLink.className = "btn btn-primary btn-sm";
    openLink.textContent = "Open Classroom";
    actions.append(badge, openLink);
  } else if (course.enrollment_status === "pending") {
    const badge = document.createElement("span");
    badge.className = "badge badge-warning";
    badge.textContent = "Pending Approval";
    actions.appendChild(badge);
  } else {
    if (course.enrollment_status === "rejected") {
      const badge = document.createElement("span");
      badge.className = "badge badge-error";
      badge.textContent = "Rejected";
      actions.appendChild(badge);
    }
    const enrollBtn = document.createElement("button");
    enrollBtn.type = "button";
    enrollBtn.className = "btn btn-primary btn-sm";
    enrollBtn.textContent =
      course.enrollment_status === "rejected" ? "Request Again" : "Request Enrollment";
    enrollBtn.addEventListener("click", async () => {
      enrollBtn.disabled = true;
      enrollBtn.textContent = "Sending...";
      try {
        await enrollInCourse(course.id);
        const fb = document.getElementById("page-feedback");
        if (fb) {
          fb.textContent = "Enrollment request sent. Waiting for teacher approval.";
          fb.classList.remove("hidden");
        }
        await onEnrollSuccess();
      } catch (err) {
        enrollBtn.disabled = false;
        enrollBtn.textContent = "Request Enrollment";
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
  let currentQuery = "";
  const grid = document.getElementById("all-courses-grid");
  const fb = document.getElementById("page-feedback");

  const loadList = async () => {
    const courses = await fetchStudentCourses(currentQuery);
    grid.textContent = "";
    if (courses.length === 0) {
      const p = document.createElement("p");
      p.className = "status-note";
      p.textContent = currentQuery
        ? "No classrooms match your search."
        : "No classrooms are available yet.";
      grid.appendChild(p);
      return;
    }
    courses.forEach((course) => {
      grid.appendChild(createCourseCard(course, loadList));
    });
  };

  await loadList();

  const joinForm = document.getElementById("join-code-form");
  if (joinForm) {
    joinForm.onsubmit = async (e) => {
      e.preventDefault();
      const input = document.getElementById("join-code-input");
      const code = input.value.trim();
      if (!code) return;
      try {
        await joinClassroomByCode(code);
        input.value = "";
        if (fb) {
          fb.textContent = `Join request sent for code ${code.toUpperCase()}. Waiting for teacher approval.`;
          fb.classList.remove("hidden");
        }
        await loadList();
      } catch (err) {
        if (fb) {
          fb.textContent = err.message;
          fb.classList.remove("hidden");
        }
      }
    };
  }

  const searchForm = document.getElementById("search-courses-form");
  if (searchForm) {
    searchForm.onsubmit = async (e) => {
      e.preventDefault();
      currentQuery = document.getElementById("search-courses-input").value.trim();
      await loadList();
    };
  }
}

async function renderCourseDetail() {
  const courseId = getQueryParam("id");
  if (!courseId) {
    window.location.href = "/student/courses.html";
    return;
  }
  const detail = await fetchStudentCourseDetail(courseId);

  document.getElementById("course-title").textContent = detail.title;
  document.getElementById("course-subtitle").textContent =
    detail.description || `Instructor: ${detail.teacher_name}`;

  const codeBadge = document.getElementById("course-code-badge");
  if (codeBadge && detail.class_code) {
    codeBadge.textContent = `Code: ${detail.class_code}`;
    codeBadge.classList.remove("hidden");
  }

  const lockCard = document.getElementById("approval-lock-card");
  const setsSection = document.getElementById("question-sets-section");
  const topicsSection = document.getElementById("topics-section");

  if (detail.enrollment_status !== "approved") {
    if (lockCard) lockCard.classList.remove("hidden");
    if (setsSection) setsSection.classList.add("hidden");
    if (topicsSection) topicsSection.classList.add("hidden");

    const lockBadge = document.getElementById("lock-status-badge");
    const lockMsg = document.getElementById("approval-lock-msg");
    const lockBtn = document.getElementById("lock-request-btn");
    if (detail.enrollment_status === "pending") {
      lockBadge.textContent = "Pending Approval";
      lockBadge.className = "badge badge-warning";
      lockMsg.textContent =
        "Your enrollment request is awaiting teacher approval. Classroom topics and graded question sets will unlock once approved.";
      lockBtn.classList.add("hidden");
    } else if (detail.enrollment_status === "rejected") {
      lockBadge.textContent = "Rejected";
      lockBadge.className = "badge badge-error";
      lockMsg.textContent =
        "Your previous enrollment request was rejected. You may submit a new request if needed.";
      lockBtn.textContent = "Request Enrollment Again";
      lockBtn.classList.remove("hidden");
    } else {
      lockBadge.textContent = "Not Enrolled";
      lockBadge.className = "badge badge-info";
      lockMsg.textContent =
        "Request enrollment in this classroom to access its topics and question sets after teacher approval.";
      lockBtn.classList.remove("hidden");
    }
    lockBtn.onclick = async () => {
      lockBtn.disabled = true;
      try {
        await enrollInCourse(detail.id);
        await renderCourseDetail();
      } catch (err) {
        lockBtn.disabled = false;
        const fb = document.getElementById("page-feedback");
        if (fb) {
          fb.textContent = err.message;
          fb.classList.remove("hidden");
        }
      }
    };
    return;
  }

  if (lockCard) lockCard.classList.add("hidden");
  if (setsSection) setsSection.classList.remove("hidden");
  if (topicsSection) topicsSection.classList.remove("hidden");

  const [progress, questionSets] = await Promise.all([
    fetchStudentProgress(),
    fetchStudentQuestionSets(courseId),
  ]);
  const progressByTopic = new Map(
    (progress.all_topics || []).map((t) => [t.topic_id, t])
  );

  // Render Published Question Sets
  const setsGrid = document.getElementById("question-sets-grid");
  if (setsGrid) {
    setsGrid.textContent = "";
    if (questionSets.length === 0) {
      const p = document.createElement("p");
      p.className = "status-note";
      p.textContent = "No graded question sets have been published for this classroom yet.";
      setsGrid.appendChild(p);
    } else {
      questionSets.forEach((qs) => {
        const card = document.createElement("article");
        card.className = "card course-card";

        const top = document.createElement("div");
        const t = document.createElement("h3");
        t.className = "feature-title";
        t.textContent = qs.title;

        const meta = document.createElement("p");
        meta.className = "topbar-subtitle";
        meta.style.marginBottom = "0.5rem";
        const bestText =
          qs.best_marks !== null
            ? ` • Best: ${qs.best_marks}/${qs.total_marks} (${qs.best_percentage}%)`
            : "";
        meta.textContent = `${qs.question_count} questions • ${qs.total_marks} marks${bestText}`;

        const desc = document.createElement("p");
        desc.className = "feature-text";
        desc.textContent = qs.description || "Published classroom assessment.";
        top.append(t, meta, desc);

        const actions = document.createElement("div");
        actions.className = "card-actions";
        const attemptBtn = document.createElement("button");
        attemptBtn.type = "button";
        attemptBtn.className = "btn btn-primary btn-sm";
        attemptBtn.textContent = qs.attempts_count > 0 ? "Attempt Again" : "Attempt Question Set";
        attemptBtn.onclick = async () => {
          attemptBtn.disabled = true;
          attemptBtn.textContent = "Opening...";
          try {
            const started = await startQuestionSet(qs.id);
            window.location.href = `/student/assessment.html?submission_id=${started.submission_id}`;
          } catch (err) {
            attemptBtn.disabled = false;
            attemptBtn.textContent = "Attempt Question Set";
            const fb = document.getElementById("page-feedback");
            if (fb) {
              fb.textContent = err.message;
              fb.classList.remove("hidden");
            }
          }
        };
        actions.appendChild(attemptBtn);

        if (qs.latest_submission_id) {
          const viewLink = document.createElement("a");
          viewLink.href = `/student/assessment.html?submission_id=${qs.latest_submission_id}`;
          viewLink.className = "btn btn-secondary btn-sm";
          viewLink.textContent = qs.latest_status === "submitted" ? "Latest Result" : "Resume";
          actions.appendChild(viewLink);
        }

        card.append(top, actions);
        setsGrid.appendChild(card);
      });
    }
  }

  const badge = document.getElementById("enroll-status-badge");
  badge.textContent = "Approved";
  badge.className = "badge badge-success";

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
