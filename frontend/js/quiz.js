/**
 * Student Adaptive Quiz & Results Controller (Phase 4)
 */

import {
  fetchCurrentUser,
  fetchQuizResults,
  fetchQuizSession,
  logoutUser,
  startQuizSession,
  submitQuizAnswer,
} from "./api.js";

function getSessionId() {
  return new URLSearchParams(window.location.search).get("session_id");
}

let questionStartMs = Date.now();
let selectedOptionId = null;

async function loadActiveQuiz(sessionId) {
  const state = await fetchQuizSession(sessionId);

  if (state.status === "completed" || !state.current_question) {
    window.location.href = `/student/results.html?session_id=${sessionId}`;
    return;
  }

  document.getElementById("quiz-topic-title").textContent = state.topic_title;
  document.getElementById("quiz-course-title").textContent = state.course_title;
  document.getElementById("quiz-progress-label").textContent =
    `Question ${state.current_question_number} of ${state.total_questions}`;

  const masteryBadge = document.getElementById("quiz-mastery-badge");
  if (masteryBadge) {
    masteryBadge.textContent = `Mastery: ${Math.round((state.current_mastery ?? 0.2) * 100)}%`;
  }

  const pct =
    state.total_questions > 0
      ? Math.round((state.answered_count / state.total_questions) * 100)
      : 0;
  document.getElementById("quiz-progress-fill").style.width = `${pct}%`;

  const q = state.current_question;
  const diffBadge = document.getElementById("quiz-difficulty-badge");
  diffBadge.textContent = q.difficulty.toUpperCase();
  diffBadge.className = `badge badge-${q.difficulty}`;

  document.getElementById("question-text").textContent = q.question_text;

  const optionsContainer = document.getElementById("quiz-options");
  optionsContainer.textContent = "";
  selectedOptionId = null;

  const submitBtn = document.getElementById("submit-answer-btn");
  const nextBtn = document.getElementById("next-question-btn");
  const feedbackBox = document.getElementById("answer-feedback");
  const errorBox = document.getElementById("quiz-error");

  submitBtn.disabled = true;
  submitBtn.classList.remove("hidden");
  nextBtn.classList.add("hidden");
  feedbackBox.classList.add("hidden");
  errorBox.classList.add("hidden");

  q.options.forEach((opt) => {
    const label = document.createElement("label");
    label.className = "quiz-option-label";

    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "quiz-option";
    radio.value = String(opt.id);

    const text = document.createElement("span");
    text.textContent = opt.option_text;

    radio.addEventListener("change", () => {
      selectedOptionId = opt.id;
      submitBtn.disabled = false;
      optionsContainer
        .querySelectorAll(".quiz-option-label")
        .forEach((el) => el.classList.remove("selected"));
      label.classList.add("selected");
    });

    label.append(radio, text);
    optionsContainer.appendChild(label);
  });

  questionStartMs = Date.now();

  submitBtn.onclick = async () => {
    if (!selectedOptionId) return;
    submitBtn.disabled = true;
    submitBtn.textContent = "Checking...";

    const elapsedSeconds = Math.max(0, Math.round((Date.now() - questionStartMs) / 1000));

    try {
      const fb = await submitQuizAnswer(sessionId, {
        question_id: q.id,
        selected_option_id: selectedOptionId,
        response_time_seconds: elapsedSeconds,
      });

      optionsContainer.querySelectorAll("input").forEach((inp) => {
        inp.disabled = true;
      });

      if (masteryBadge) {
        masteryBadge.textContent = `Mastery: ${Math.round(fb.mastery_after * 100)}%`;
      }

      feedbackBox.classList.remove("hidden", "feedback-correct", "feedback-incorrect");
      feedbackBox.classList.add(fb.is_correct ? "feedback-correct" : "feedback-incorrect");
      feedbackBox.textContent = "";

      const statusLine = document.createElement("p");
      statusLine.style.fontWeight = "700";
      statusLine.style.marginBottom = "0.35rem";
      statusLine.textContent = fb.is_correct
        ? "Correct!"
        : `Incorrect. Correct answer: ${fb.correct_option_text}`;

      const expLine = document.createElement("p");
      expLine.style.marginBottom = "0.45rem";
      expLine.textContent = fb.explanation;

      const deltaPct = Math.round(fb.mastery_change * 100);
      const sign = deltaPct >= 0 ? "+" : "";
      const bktLine = document.createElement("p");
      bktLine.style.fontWeight = "600";
      bktLine.textContent =
        `BKT Mastery: ${Math.round(fb.mastery_before * 100)}% → ${Math.round(fb.mastery_after * 100)}% (${sign}${deltaPct}%). ${fb.recommendation_reason}`;

      feedbackBox.append(statusLine, expLine, bktLine);

      const newPct =
        fb.total_questions > 0
          ? Math.round((fb.answered_count / fb.total_questions) * 100)
          : 100;
      document.getElementById("quiz-progress-fill").style.width = `${newPct}%`;

      submitBtn.classList.add("hidden");
      submitBtn.textContent = "Submit Answer";
      nextBtn.classList.remove("hidden");
      nextBtn.textContent = fb.session_completed ? "View Final Results" : "Next Question";
      nextBtn.onclick = () => {
        if (fb.session_completed) {
          window.location.href = `/student/results.html?session_id=${sessionId}`;
        } else {
          loadActiveQuiz(sessionId);
        }
      };
    } catch (err) {
      errorBox.textContent = err.message;
      errorBox.classList.remove("hidden");
      submitBtn.disabled = false;
      submitBtn.textContent = "Submit Answer";
    }
  };
}

function renderMasteryChart(res) {
  const canvas = document.getElementById("mastery-progression-chart");
  if (!canvas || !window.Chart || !res.attempts.length) return;

  const labels = ["Start"];
  const values = [
    res.mastery_before_quiz !== null ? Math.round(res.mastery_before_quiz * 100) : 20,
  ];
  res.attempts.forEach((att, idx) => {
    labels.push(`Q${idx + 1} (${att.difficulty})`);
    values.push(att.mastery_after !== null ? Math.round(att.mastery_after * 100) : values[values.length - 1]);
  });

  new window.Chart(canvas, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Estimated Mastery (%)",
          data: values,
          borderColor: "#0b1f3a",
          backgroundColor: "rgba(37, 84, 150, 0.12)",
          fill: true,
          tension: 0.2,
          pointRadius: 5,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          min: 0,
          max: 100,
          ticks: { callback: (val) => `${val}%` },
        },
      },
    },
  });
}

async function loadQuizResults(sessionId) {
  const res = await fetchQuizResults(sessionId);

  document.getElementById("result-heading").textContent = `${res.topic_title} — Results`;
  document.getElementById("result-subheading").textContent = res.course_title;
  document.getElementById("result-score").textContent = `${res.score_percentage}%`;
  const incorrectCount = Math.max(0, res.total_questions - res.correct_answers);
  document.getElementById("result-correct").textContent =
    `${res.correct_answers} / ${res.total_questions} (${incorrectCount} incorrect)`;

  const masteryEl = document.getElementById("result-mastery-summary");
  if (res.mastery_before_quiz !== null && res.mastery_after_quiz !== null) {
    const beforePct = Math.round(res.mastery_before_quiz * 100);
    const afterPct = Math.round(res.mastery_after_quiz * 100);
    const delta = afterPct - beforePct;
    const sign = delta >= 0 ? "+" : "";
    masteryEl.textContent = `${beforePct}% → ${afterPct}% (${sign}${delta}%)`;
  } else {
    masteryEl.textContent = "N/A";
  }

  const nextDiffBadge = document.getElementById("result-next-diff");
  if (nextDiffBadge) {
    nextDiffBadge.textContent = `Recommended: ${res.recommended_next_difficulty.toUpperCase()}`;
    nextDiffBadge.className = `badge badge-${res.recommended_next_difficulty}`;
  }

  const diffTrail = res.attempts.map((a) => a.difficulty).join(" → ");
  const recText = document.getElementById("result-recommendation");
  if (recText) {
    recText.textContent = diffTrail
      ? `${res.recommended_next_activity} (Difficulty progression: ${diffTrail})`
      : res.recommended_next_activity;
  }

  const practiceAgainBtn = document.getElementById("practice-again-btn");
  if (practiceAgainBtn) {
    practiceAgainBtn.classList.remove("hidden");
    practiceAgainBtn.onclick = async () => {
      practiceAgainBtn.disabled = true;
      practiceAgainBtn.textContent = "Starting...";
      try {
        const nextSess = await startQuizSession(res.topic_id);
        window.location.href = `/student/quiz.html?session_id=${nextSess.session_id}`;
      } catch (err) {
        practiceAgainBtn.disabled = false;
        practiceAgainBtn.textContent = "Practice Topic Again";
        window.alert(err.message);
      }
    };
  }

  renderMasteryChart(res);

  const list = document.getElementById("results-breakdown");
  list.textContent = "";

  if (res.attempts.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "No answers were submitted in this session.";
    list.appendChild(p);
    return;
  }

  res.attempts.forEach((item, idx) => {
    const card = document.createElement("div");
    card.className = "card";
    card.style.padding = "var(--space-4)";

    const header = document.createElement("div");
    header.style.display = "flex";
    header.style.justifyContent = "space-between";
    header.style.gap = "0.5rem";
    header.style.marginBottom = "0.5rem";

    const qNum = document.createElement("strong");
    qNum.textContent = `Q${idx + 1} [${item.difficulty}]: ${item.question_text}`;

    const badge = document.createElement("span");
    badge.className = item.is_correct ? "badge badge-success" : "badge badge-error";
    badge.textContent = item.is_correct ? "Correct" : "Incorrect";

    header.append(qNum, badge);

    const masteryLine =
      item.mastery_before !== null && item.mastery_after !== null
        ? ` | Mastery: ${Math.round(item.mastery_before * 100)}% → ${Math.round(item.mastery_after * 100)}%`
        : "";

    const details = document.createElement("p");
    details.className = "feature-text";
    details.textContent =
      `Your answer: ${item.selected_option_text} | Correct: ${item.correct_option_text} | Time: ${item.response_time_seconds}s${masteryLine}`;

    const exp = document.createElement("p");
    exp.className = "status-note";
    exp.style.marginTop = "0.35rem";
    exp.textContent = `Explanation: ${item.explanation}`;

    card.append(header, details, exp);
    list.appendChild(card);
  });
}

async function initQuizPages() {
  try {
    const user = await fetchCurrentUser();
    if (user.role !== "student") {
      window.location.href = "/login.html";
      return;
    }

    const sessionId = getSessionId();
    if (!sessionId) {
      window.location.href = "/student/courses.html";
      return;
    }

    const page = document.body.getAttribute("data-quiz-page");
    if (page === "quiz") {
      await loadActiveQuiz(sessionId);
    } else if (page === "results") {
      await loadQuizResults(sessionId);
    }
  } catch (_err) {
    window.location.href = "/login.html";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    window.lucide.createIcons();
  }
  initQuizPages();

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
