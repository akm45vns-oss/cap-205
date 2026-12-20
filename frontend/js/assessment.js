import { fetchSubmission, submitQuestionSet } from "./api.js";
import { $, esc, icon, param, workspace, showError } from "./ui.js";
import { question, setTitle, shortcuts } from "./runner.js";

function results(res) {
  $("stage").innerHTML = `<section class="score-card">
    <span class="badge badge-success">${icon("check")} Submitted</span>
    <h1>${res.marks_obtained} / ${res.total_marks_possible} marks</h1>
    <p>${res.percentage}% · ${res.answers.filter((a) => a.is_correct).length} of ${res.answers.length} correct</p>
    <div class="actions centered"><a class="btn" href="profile.html">View marks</a><a class="btn primary" href="course.html?id=${res.classroom_id ?? res.course_id}">Back to ${res.classroom_id ? "class" : "course"}</a></div>
    </section><h2>Your answers</h2>
    ${res.answers
      .map(
        (
          a,
          i,
        ) => `<article class="review"><div class="between"><b>Question ${i + 1}</b><span class="badge ${a.is_correct ? "badge-success" : "badge-error"}">${a.marks_awarded} / ${a.marks_possible} marks</span></div>
    <h3>${esc(a.question_text)}</h3><p>Your answer: ${esc(a.selected_option_text)}</p>
    ${a.is_correct ? "" : `<p>Correct answer: ${esc(a.correct_option_text)}</p>`}
    <p>${esc(a.explanation)}</p></article>`,
      )
      .join("")}`;
  window.scrollTo(0, 0);
}

function attempt(sub) {
  const questions = sub.questions,
    total = questions.length,
    choices = new Map(),
    flagged = new Set();
  let current = 0,
    sending = false;
  function warn(event) {
    if (choices.size) {
      event.preventDefault();
      event.returnValue = "";
    }
  }
  window.addEventListener("beforeunload", warn);
  const dialog = document.createElement("dialog");
  dialog.setAttribute("aria-labelledby", "confirm-heading");
  dialog.innerHTML = `<h2 id="confirm-heading">Submit your answers?</h2><p>All ${total} questions answered. You can’t change your choices after submitting.</p>
   <div class="actions"><button class="btn" id="cancel-submit">Keep reviewing</button><button class="btn primary" id="confirm-submit">Submit answers</button></div>`;
  document.body.append(dialog);
  const review = document.createElement("div");
  review.className = "review-queue";
  dialog.querySelector("p").after(review);
  review.onclick = (e) => {
    const target = e.target.closest("[data-review]");
    if (!target) return;
    dialog.close();
    show(Number(target.dataset.review));
  };
  $("cancel-submit").onclick = () => dialog.close();
  $("confirm-submit").onclick = async () => {
    if (sending || choices.size !== total) return;
    sending = true;
    dialog.close();
    $("options").disabled = true;
    $("forward").textContent = "Submitting…";
    $("stage")
      .querySelectorAll("button")
      .forEach((b) => (b.disabled = true));
    const answers = questions.map(({ question_id }) => ({
      question_id,
      selected_option_id: choices.get(question_id),
    }));
    try {
      const result = await submitQuestionSet(sub.submission_id, answers);
      window.removeEventListener("beforeunload", warn);
      results(result);
    } catch (err) {
      sending = false;
      // A dropped response may still have reached the grader.
      const saved = await fetchSubmission(sub.submission_id).catch(() => null);
      if (saved?.status === "submitted") {
        window.removeEventListener("beforeunload", warn);
        results(saved);
      } else {
        show(current);
        showError(err);
      }
    }
  };
  function update() {
    $("answered").value = choices.size;
    $("count").textContent = `${choices.size} of ${total} answered`;
    const step = $("step-" + current);
    const marked = flagged.has(current);
    $("mark-review").setAttribute("aria-pressed", String(marked));
    $("mark-review").innerHTML = icon("bookmark") + (marked ? "Marked for review" : "Mark for review");
    step.classList.toggle("flagged", marked);
    if (choices.has(questions[current].question_id)) {
      step.classList.add("done");
    }
    step.setAttribute(
      "aria-label",
      `Question ${current + 1}${step.classList.contains("done") ? ", answered" : ""}${marked ? ", marked for review" : ""}`,
    );
    $("forward").innerHTML =
      (current < total - 1
        ? "Next question"
        : choices.size === total
          ? "Submit set"
          : "Find unanswered") + icon("arrow-right");
  }
  function show(index) {
    if (index < 0 || index >= total || sending) return;
    current = index;
    const q = questions[index];
    question({
      q,
      index,
      total,
      completed: choices.size,
      meta: `${q.marks} ${q.marks === 1 ? "mark" : "marks"} · ${sub.total_marks_possible} total`,
      answer: choices.get(q.question_id),
      choose(value) {
        choices.set(q.question_id, value);
        update();
      },
      controls: `<button id="back" class="btn" ${index ? "" : "disabled"}>${icon("arrow-left")} Previous</button><button class="btn primary" id="forward"></button>`,
      steps: `<aside class="steps-nav"><div><strong>Questions</strong><span id="count"></span></div><nav aria-label="Jump to question">${questions
        .map((item, i) => {
          const done = choices.has(item.question_id);
          return `<button id="step-${i}" class="${done ? "done" : ""} ${flagged.has(i) ? "flagged" : ""}" aria-label="Question ${i + 1}${done ? ", answered" : ""}${flagged.has(i) ? ", marked for review" : ""}" ${i === index ? 'aria-current="step"' : ""}>${i + 1}</button>`;
        })
        .join("")}</nav><button class="btn" type="button" id="mark-review"></button></aside>`,
    });
    update();
    $("mark-review").onclick = () => {
      if (flagged.has(current)) flagged.delete(current);
      else flagged.add(current);
      update();
    };
    $("back").onclick = () => show(index - 1);
    $("forward").onclick = forward;
    questions.forEach((_, i) => ($("step-" + i).onclick = () => show(i)));
  }
  function forward() {
    if (current < total - 1) return show(current + 1);
    const missed = questions.findIndex((q) => !choices.has(q.question_id));
    if (missed < 0) {
      review.hidden = !flagged.size;
      review.innerHTML = flagged.size
        ? `<p>Marked for review</p><div class="actions">${[...flagged]
            .sort((a, b) => a - b)
            .map((i) => `<button class="btn btn-sm" data-review="${i}">Question ${i + 1}</button>`)
            .join("")}</div>`
        : "";
      dialog.showModal();
    } else {
      show(missed);
      $("feedback").hidden = false;
      $("feedback").textContent = "Choose an answer here before submitting.";
    }
  }
  shortcuts({ forward, previous: () => show(current - 1), next: () => show(current + 1) });
  show(0);
}
workspace("student", async () => {
  const id = Number(param("submission_id"));
  if (!id) return location.replace("courses.html");
  const sub = await fetchSubmission(id);
  setTitle(
    sub.question_set_title,
    sub.classroom_id ? "Classroom assessment" : sub.course_title,
    sub.classroom_id ?? sub.course_id,
  );
  if (sub.status === "submitted") results(sub);
  else attempt(sub);
});
