/**
 * Student Assessment & Profile Controller
 * Handles classroom question-set attempts (server-side grading) and profile marks history.
 */

import {
  fetchCurrentUser,
  fetchStudentProfile,
  fetchSubmission,
  logoutUser,
  submitQuestionSet,
} from "./api.js";

const ROLE_DASHBOARDS = {
  student: "/student/dashboard.html",
  teacher: "/teacher/dashboard.html",
  admin: "/admin/dashboard.html",
};

function getQueryParam(name) {
  return new URLSearchParams(window.location.search).get(name);
}

function renderGradedResult(res) {
  document.getElementById("assessment-title").textContent = res.question_set_title;
  document.getElementById("assessment-subtitle").textContent = `${res.course_title} • Graded Submission #${res.submission_id}`;
  document.getElementById("assessment-marks-badge").textContent =
    `Marks: ${res.marks_obtained} / ${res.total_marks_possible}`;

  document.getElementById("assessment-form").classList.add("hidden");
  document.getElementById("result-summary-card").classList.remove("hidden");
  document.getElementById("res-marks-obtained").textContent = String(res.marks_obtained);
  document.getElementById("res-total-marks").textContent = String(res.total_marks_possible);
  document.getElementById("res-percentage").textContent = `${res.percentage}%`;
  document.getElementById("res-status").textContent = res.status;
  document.getElementById("back-to-class-link").href = `/student/course.html?id=${res.course_id}`;

  const list = document.getElementById("assessment-results-list");
  list.classList.remove("hidden");
  list.textContent = "";

  res.answers.forEach((ans, idx) => {
    const card = document.createElement("article");
    card.className = "card";

    const head = document.createElement("div");
    head.className = "card-header";
    const title = document.createElement("h3");
    title.className = "feature-title";
    title.textContent = `Q${idx + 1}. ${ans.question_text}`;
    const badge = document.createElement("span");
    badge.className = ans.is_correct ? "badge badge-success" : "badge badge-error";
    badge.textContent = `${ans.marks_awarded} / ${ans.marks_possible} marks`;
    head.append(title, badge);

    const detail = document.createElement("p");
    detail.className = "feature-text";
    detail.textContent = `Your answer: ${ans.selected_option_text} | Correct answer: ${ans.correct_option_text}`;

    const exp = document.createElement("p");
    exp.className = "topbar-subtitle";
    exp.style.marginTop = "0.35rem";
    exp.textContent = ans.explanation ? `Explanation: ${ans.explanation}` : "";

    card.append(head, detail, exp);
    list.appendChild(card);
  });
}

function renderActiveAttempt(sub) {
  document.getElementById("assessment-title").textContent = sub.question_set_title;
  document.getElementById("assessment-subtitle").textContent =
    `${sub.course_title} • Answer all questions and submit to calculate your marks.`;
  document.getElementById("assessment-marks-badge").textContent =
    `Total Marks: ${sub.total_marks_possible}`;

  const form = document.getElementById("assessment-form");
  form.classList.remove("hidden");
  document.getElementById("result-summary-card").classList.add("hidden");
  document.getElementById("assessment-results-list").classList.add("hidden");
  form.textContent = "";

  sub.questions.forEach((q, idx) => {
    const card = document.createElement("article");
    card.className = "card";

    const head = document.createElement("div");
    head.className = "card-header";
    const title = document.createElement("h3");
    title.className = "feature-title";
    title.textContent = `Q${idx + 1}. ${q.question_text}`;
    const marksBadge = document.createElement("span");
    marksBadge.className = "badge badge-info";
    marksBadge.textContent = `${q.marks} mark${q.marks === 1 ? "" : "s"}`;
    head.append(title, marksBadge);

    const optWrap = document.createElement("div");
    optWrap.className = "quiz-options-list";
    q.options.forEach((opt) => {
      const label = document.createElement("label");
      label.className = "quiz-option-item";
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = `question_${q.question_id}`;
      radio.value = String(opt.id);
      radio.required = true;
      const span = document.createElement("span");
      span.textContent = opt.option_text;
      label.append(radio, span);
      optWrap.appendChild(label);
    });

    card.append(head, optWrap);
    form.appendChild(card);
  });

  const submitWrap = document.createElement("div");
  submitWrap.className = "card-actions";
  const submitBtn = document.createElement("button");
  submitBtn.type = "submit";
  submitBtn.className = "btn btn-primary";
  submitBtn.textContent = "Submit Assessment";
  submitWrap.appendChild(submitBtn);
  form.appendChild(submitWrap);

  form.onsubmit = async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("assessment-error");
    errBox.classList.add("hidden");

    const answers = [];
    for (const q of sub.questions) {
      const chosen = form.querySelector(`input[name="question_${q.question_id}"]:checked`);
      if (!chosen) {
        errBox.textContent = "Please answer every question before submitting.";
        errBox.classList.remove("hidden");
        return;
      }
      answers.push({
        question_id: q.question_id,
        selected_option_id: Number(chosen.value),
      });
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Grading...";
    try {
      const graded = await submitQuestionSet(sub.submission_id, answers);
      renderGradedResult(graded);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
      submitBtn.disabled = false;
      submitBtn.textContent = "Submit Assessment";
    }
  };
}

async function initAttemptPage() {
  const submissionId = getQueryParam("submission_id");
  if (!submissionId) {
    window.location.href = "/student/courses.html";
    return;
  }
  const data = await fetchSubmission(submissionId);
  if (data.status === "submitted") {
    renderGradedResult(data);
  } else {
    renderActiveAttempt(data);
  }
}

async function initProfilePage() {
  const prof = await fetchStudentProfile();
  document.getElementById("profile-name").textContent = prof.full_name;
  const joined = new Date(prof.created_at).toLocaleDateString();
  document.getElementById("profile-meta").textContent = `${prof.email} • Joined ${joined}`;

  document.getElementById("prof-approved").textContent = String(prof.approved_classrooms_count);
  document.getElementById("prof-pending").textContent = String(prof.pending_requests_count);
  document.getElementById("prof-sets").textContent = String(prof.total_sets_attempted);
  document.getElementById("prof-marks").textContent =
    prof.total_marks_possible > 0
      ? `${prof.total_marks_earned} / ${prof.total_marks_possible}`
      : "—";
  document.getElementById("prof-avg").textContent =
    prof.average_percentage !== null ? `${prof.average_percentage}%` : "—";

  const tbody = document.getElementById("profile-history-body");
  tbody.textContent = "";
  if (prof.history.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 8;
    td.textContent = "No attempts recorded yet.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  prof.history.forEach((item) => {
    const tr = document.createElement("tr");
    const cType = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = item.kind === "question_set" ? "badge badge-info" : "badge badge-easy";
    badge.textContent = item.kind === "question_set" ? "Question Set" : "Adaptive Quiz";
    cType.appendChild(badge);

    const cCourse = document.createElement("td");
    cCourse.textContent = item.course_title;
    const cTitle = document.createElement("td");
    cTitle.textContent = item.title;
    const cMarks = document.createElement("td");
    cMarks.textContent = `${item.marks_obtained} / ${item.total_marks_possible}`;
    const cPct = document.createElement("td");
    cPct.textContent = `${item.percentage}%`;
    const cStatus = document.createElement("td");
    cStatus.textContent = item.status;
    const cDate = document.createElement("td");
    cDate.textContent = new Date(item.date).toLocaleDateString();
    const cAct = document.createElement("td");
    const link = document.createElement("a");
    link.href = item.result_url;
    link.className = "btn btn-secondary btn-sm";
    link.textContent = item.status === "submitted" || item.status === "completed" ? "View" : "Resume";
    cAct.appendChild(link);

    tr.append(cType, cCourse, cTitle, cMarks, cPct, cStatus, cDate, cAct);
    tbody.appendChild(tr);
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  if (window.lucide) window.lucide.createIcons();

  try {
    const user = await fetchCurrentUser();
    if (user.role !== "student") {
      window.location.href = ROLE_DASHBOARDS[user.role] || "/login.html";
      return;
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

    const page = document.body.dataset.assessmentPage;
    if (page === "attempt") await initAttemptPage();
    if (page === "profile") await initProfilePage();
  } catch (err) {
    if (err.status === 401) {
      window.location.href = "/login.html";
      return;
    }
    const errBox = document.getElementById("assessment-error");
    if (errBox) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  }
});
