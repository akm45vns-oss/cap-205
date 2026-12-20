import {
  fetchTeacherQuestions,
  fetchTeacherAnalytics,
  createQuestion,
  updateQuestion,
  deleteQuestion,
} from "./api.js";
import { $, param as getQueryParam, toast, showError, editDialog } from "./ui.js";
function showMsg(id, message) {
  toast(message, message.startsWith("Error:"));
}
export async function bank() {
  const [{ topics: allTopics }, initialQuestions] = await Promise.all([
    fetchTeacherAnalytics(),
    fetchTeacherQuestions(null, getQueryParam("topic_id")),
  ]);
  const topicSelect = document.getElementById("q-topic-select");
  const filterSelect = document.getElementById("filter-topic-select");
  topicSelect.textContent = "";
  allTopics.forEach((t) => {
    const opt1 = document.createElement("option");
    opt1.value = String(t.id);
    opt1.textContent = `${t.course_title} — ${t.title}`;
    topicSelect.appendChild(opt1);

    const opt2 = document.createElement("option");
    opt2.value = String(t.id);
    opt2.textContent = `${t.course_title} — ${t.title}`;
    filterSelect.appendChild(opt2);
  });

  const initialTopicId = getQueryParam("topic_id");
  if (initialTopicId) {
    topicSelect.value = initialTopicId;
    filterSelect.value = initialTopicId;
  }

  const resetForm = () => {
    $("question-editor").hidden = true;
    document.getElementById("question-form").reset();
    document.getElementById("editing-question-id").value = "";
    document.getElementById("question-form-title").textContent = "New question";
    document.getElementById("question-submit-btn").textContent = "Add question";
    document.getElementById("cancel-edit-btn").classList.remove("hidden");
    topicSelect.disabled = false;
  };

  $("new-question").onclick = () => {
    if (!allTopics.length) return toast("Add a topic to a classroom first.");
    resetForm();
    topicSelect.value = filterSelect.value || allTopics[0].id;
    $("question-editor").hidden = false;
    $("q-text-input").focus();
  };
  document.getElementById("cancel-edit-btn").addEventListener("click", resetForm);

  let page = 0,
    serial = 0;
  const size = 20;
  async function loadQuestions(initial) {
    const index = ++serial;
    const list = initial ?? (await fetchTeacherQuestions(null, filterSelect.value || null));
    if (index !== serial) return;
    function render() {
      const pager = $("bank-pager");
      page = Math.max(0, Math.min(page, Math.ceil(list.length / size) - 1));
      pager.hidden = list.length <= size;
      $("question-count").textContent = list.length;
      pager.innerHTML = `<button class="btn" id="previous-page" ${page ? "" : "disabled"}>Previous</button><span>Page ${page + 1} of ${Math.ceil(list.length / size)}</span><button class="btn" id="next-page" ${(page + 1) * size >= list.length ? "disabled" : ""}>Next</button>`;
      const change = (step) => {
        page += step;
        render();
        filterSelect.scrollIntoView({ block: "center" });
      };
      $("previous-page").onclick = () => change(-1);
      $("next-page").onclick = () => change(1);
      const questions = list.slice(page * size, (page + 1) * size);
      const tbody = document.getElementById("questions-table-body");
      tbody.textContent = "";

      if (questions.length === 0) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");
        cell.colSpan = 4;
        cell.textContent = "No questions found for this selection.";
        row.appendChild(cell);
        tbody.appendChild(row);
        return;
      }

      questions.forEach((q) => {
        const row = document.createElement("tr");
        const c1 = document.createElement("td");
        c1.textContent = q.topic_title;
        const c2 = document.createElement("td");
        const badge = document.createElement("span");
        badge.className = `badge badge-${q.difficulty}`;
        badge.textContent = q.difficulty;
        c2.appendChild(badge);
        const c3 = document.createElement("td");
        c3.textContent = q.question_text;

        const c4 = document.createElement("td");
        c4.className = "card-actions";

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "btn btn-secondary btn-sm";
        editBtn.textContent = "Edit";
        editBtn.addEventListener("click", () => {
          document.getElementById("editing-question-id").value = String(q.id);
          document.getElementById("q-topic-select").value = String(q.topic_id);
          document.getElementById("q-topic-select").disabled = true;
          document.getElementById("q-difficulty-select").value = q.difficulty;
          document.getElementById("q-text-input").value = q.question_text;
          document.getElementById("q-explanation-input").value = q.explanation;

          q.options.forEach((opt, idx) => {
            const inp = document.getElementById(`opt-${idx}`);
            if (inp) inp.value = opt.option_text;
            if (opt.is_correct) {
              const radio = document.querySelector(`input[name="correct_opt"][value="${idx}"]`);
              if (radio) radio.checked = true;
            }
          });

          document.getElementById("question-form-title").textContent = "Edit question";
          document.getElementById("question-submit-btn").textContent = "Save changes";
          document.getElementById("cancel-edit-btn").classList.remove("hidden");
          $("question-editor").hidden = false;
          $("q-text-input").focus();
        });

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn btn-secondary btn-sm";
        delBtn.textContent = "Delete";
        delBtn.addEventListener("click", async () => {
          if (
            !(await editDialog(
              "Delete question?",
              [],
              "Delete",
              "This permanently deletes this unused question.",
              true,
            ))
          )
            return;
          try {
            await deleteQuestion(q.id);
            showMsg("question-feedback", "Question deleted.");
            await loadQuestions();
          } catch (err) {
            showMsg("question-feedback", `Error: ${err.message}`);
          }
        });

        c4.append(editBtn, delBtn);
        row.append(c1, c2, c3, c4);
        tbody.appendChild(row);
      });
    }
    render();
  }
  filterSelect.onchange = () => {
    page = 0;
    loadQuestions().catch(showError);
  };
  await loadQuestions(initialQuestions);

  document.getElementById("question-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const editingId = document.getElementById("editing-question-id").value;
    const correctIndex = Number(document.querySelector('input[name="correct_opt"]:checked')?.value ?? 0);
    const options = [0, 1, 2, 3].map((idx) => ({
      option_text: document.getElementById(`opt-${idx}`).value.trim(),
      is_correct: idx === correctIndex,
    }));

    const basePayload = {
      question_text: document.getElementById("q-text-input").value.trim(),
      difficulty: document.getElementById("q-difficulty-select").value,
      explanation: document.getElementById("q-explanation-input").value.trim(),
      options,
    };

    try {
      if (editingId) {
        await updateQuestion(editingId, basePayload);
        showMsg("question-feedback", "Question updated.");
      } else {
        await createQuestion({
          topic_id: Number(topicSelect.value),
          ...basePayload,
        });
        showMsg("question-feedback", "Question added to bank.");
      }
      resetForm();
      await loadQuestions();
    } catch (err) {
      showMsg("question-feedback", `Error: ${err.message}`);
    }
  });
}
