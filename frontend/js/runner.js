import { $, esc, icon } from "./ui.js";

export function setTitle(title, course, id) {
  $("session-title").textContent = title;
  $("class-title").textContent = course;
  $("exit-link").href =
    "course.html?id=" + id + (document.body.dataset.page === "quiz" ? "#topics" : "#sets");
}

export function question({ q, index, total, completed, meta, answer, choose, controls, steps = "" }) {
  $("stage").innerHTML =
    `<div class="question-panel"><div class="between small"><strong>Question ${index + 1} of ${total}</strong><span class="muted" id="question-meta">${esc(meta)}</span></div>
    <progress aria-label="Answered" id="answered" value="${completed}" max="${total}"></progress>
    <section class="question enter"><h1 id="prompt" tabindex="-1">${esc(q.question_text)}</h1>
    <fieldset aria-labelledby="prompt" id="options">${q.options
      .map(
        (
          opt,
          i,
        ) => `<label class="answer"><input type="radio" name="answer" value="${opt.id}" ${answer === opt.id ? "checked" : ""}>
      <span class="key">${String.fromCharCode(65 + i)}</span><span>${esc(opt.option_text)}</span><span class="dot"></span></label>`,
      )
      .join("")}</fieldset>
    <div id="feedback" role="status" hidden></div>
    <div class="runner-controls">${controls}</div></section></div>${steps}
    <p class="hint">${icon("keyboard")} 1–${q.options.length} or A–${String.fromCharCode(64 + q.options.length)} to select · Enter to continue${steps ? " · ← → to navigate" : ""}</p>`;
  const radios = [...$("options").querySelectorAll("input")];
  for (const item of radios) item.onchange = () => choose(Number(item.value));
  $("prompt").focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

export function shortcuts({ forward, previous, next }) {
  document.addEventListener("keydown", (e) => {
    if (
      e.altKey ||
      e.metaKey ||
      e.ctrlKey ||
      e.repeat ||
      document.querySelector("dialog[open]") ||
      !$("options") ||
      $("options").disabled
    )
      return;
    if (e.target.closest("a,button") && (e.key === "Enter" || e.key === " ")) return;
    const code = e.key.toLowerCase();
    if (/^[a-z1-9]$/.test(code)) {
      const index = /[1-9]/.test(code) ? Number(code) - 1 : code.charCodeAt(0) - 97;
      const radio = $("options").querySelectorAll("input")[index];
      if (radio) {
        e.preventDefault();
        radio.click();
        radio.focus({ preventScroll: true });
      }
    }
    if (e.key === "Enter") {
      e.preventDefault();
      forward();
    }
    if (previous && e.key === "ArrowLeft") {
      e.preventDefault();
      previous();
    }
    if (next && e.key === "ArrowRight") {
      e.preventDefault();
      next();
    }
  });
}
