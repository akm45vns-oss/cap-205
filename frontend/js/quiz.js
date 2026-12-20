import { fetchQuizResults, fetchQuizSession, startQuizSession, submitQuizAnswer } from "./api.js";
import { $, esc, icon, param, workspace, lazyChart, showError } from "./ui.js";
import { question, setTitle, shortcuts } from "./runner.js";

async function active(sessionId) {
  const final = () => location.replace("results.html?session_id=" + sessionId);
  function display(state) {
    if (state.status === "completed" || !state.current_question) return final();
    const q = state.current_question;
    setTitle(
      state.topic_title,
      state.classroom_id ? "Classroom practice" : state.course_title,
      state.classroom_id ?? state.course_id,
    );
    let selected;
    question({
      q,
      index: state.current_question_number - 1,
      total: state.total_questions,
      completed: state.answered_count,
      meta: `${q.difficulty} · ${Math.round((state.current_mastery ?? 0.2) * 100)}% mastery`,
      choose(id) {
        selected = id;
        $("check-answer").disabled = false;
      },
      controls: `<a href="history.html">Quiz history</a><button id="check-answer" class="btn primary" disabled>Check answer ${icon("arrow-right")}</button>`,
    });
    const start = Date.now(),
      button = $("check-answer");
    button.onclick = async () => {
      if (!selected || button.disabled) return;
      button.disabled = true;
      button.textContent = "Checking…";
      $("options").disabled = true;
      try {
        const fb = await submitQuizAnswer(sessionId, {
          question_id: q.id,
          selected_option_id: selected,
          response_time_seconds: Math.min(3600, Math.max(0, Math.round((Date.now() - start) / 1000))),
        });
        const box = $("feedback");
        box.className = fb.is_correct ? "good" : "bad";
        box.innerHTML = `<strong>${fb.is_correct ? "Correct" : "Correct answer: " + esc(fb.correct_option_text)}</strong>
          <p>${esc(fb.explanation)}</p><small>Mastery ${Math.round(fb.mastery_before * 100)}% → ${Math.round(fb.mastery_after * 100)}% · ${esc(fb.recommendation_reason)}</small>`;
        box.hidden = false;
        $("answered").value = fb.answered_count;
        $("question-meta").textContent = Math.round(fb.mastery_after * 100) + "% mastery";
        for (const input of $("options").querySelectorAll("input")) {
          if (Number(input.value) === fb.correct_option_id) input.parentElement.classList.add("correct");
          else if (input.checked) input.parentElement.classList.add("incorrect");
        }
        const getNext = () => fetchQuizSession(sessionId).catch(() => null);
        let next = fb.session_completed ? null : getNext();
        button.textContent = fb.session_completed ? "View results" : "Next question";
        button.disabled = false;
        button.onclick = async () => {
          if (fb.session_completed) return final();
          button.disabled = true;
          const nextState = await next;
          if (nextState) display(nextState);
          else {
            next = getNext();
            button.disabled = false;
            showError(new Error("Couldn’t load the next question. Try again."));
          }
        };
        button.focus({ preventScroll: true });
        button.scrollIntoView({ block: "nearest" });
      } catch (err) {
        button.disabled = false;
        button.textContent = "Check answer";
        $("options").disabled = false;
        showError(err);
      }
    };
  }
  shortcuts({ forward: () => $("check-answer").click() });
  display(await fetchQuizSession(sessionId));
}
function renderMasteryChart(res) {
  const canvas = document.getElementById("mastery-progression-chart");
  if (!canvas || !window.Chart || !res.attempts.length) return;

  const labels = ["Start"];
  const values = [res.mastery_before_quiz !== null ? Math.round(res.mastery_before_quiz * 100) : 20];
  res.attempts.forEach((att, idx) => {
    labels.push(`Q${idx + 1} (${att.difficulty})`);
    values.push(
      att.mastery_after !== null ? Math.round(att.mastery_after * 100) : values[values.length - 1],
    );
  });

  new window.Chart(canvas, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Estimated Mastery (%)",
          data: values,
          borderColor: "#214fe3",
          backgroundColor: "rgba(33, 79, 227, 0.12)",
          fill: true,
          tension: 0.2,
          pointRadius: 5,
        },
      ],
    },
    options: {
      animation: false,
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
    practiceAgainBtn.hidden = false;
    practiceAgainBtn.onclick = async () => {
      practiceAgainBtn.disabled = true;
      practiceAgainBtn.textContent = "Starting...";
      try {
        const nextSess = await startQuizSession(res.topic_id, res.classroom_id);
        window.location.href = `/student/quiz.html?session_id=${nextSess.session_id}`;
      } catch (err) {
        practiceAgainBtn.disabled = false;
        practiceAgainBtn.textContent = "Practice Topic Again";
        showError(err);
      }
    };
  }

  lazyChart($("mastery-progression-chart"), () => renderMasteryChart(res));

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
    card.className = "review";

    const header = document.createElement("div");
    header.className = "between";
    header.style.justifyContent = "space-between";
    header.style.gap = "0.5rem";
    header.style.marginBottom = "0.5rem";

    const qNum = document.createElement("strong");
    qNum.textContent = `${idx + 1}. ${item.question_text}`;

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
    details.textContent = `Your answer: ${item.selected_option_text}`;

    const exp = document.createElement("p");
    exp.className = "status-note";
    exp.style.marginTop = "0.35rem";
    exp.textContent = `Explanation: ${item.explanation}`;

    card.append(header, details);
    if (!item.is_correct) {
      const correct = document.createElement("p");
      correct.textContent = "Correct answer: " + item.correct_option_text;
      card.append(correct);
    }
    const meta = document.createElement("small");
    meta.textContent = item.difficulty + " · " + item.response_time_seconds + "s" + masteryLine;
    card.append(exp, meta);
    list.appendChild(card);
  });
}

workspace("student", (page) => {
  const id = Number(param("session_id"));
  if (!id) return location.replace("courses.html");
  return page === "results" ? loadQuizResults(id) : active(id);
});
