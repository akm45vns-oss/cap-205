import {
  addQuestionToSet,
  createQuestionSet,
  createTopic,
  fetchClassroomAnalytics,
  fetchAssignments,
  setAssignment,
  fetchClassroomEnrollments,
  fetchTeacherCourseDetail,
  fetchTeacherQuestionSetDetail,
  fetchTeacherQuestionSets,
  publishQuestionSet,
  regenerateClassCode,
  removeQuestionSetItem,
  reviewEnrollment,
  updateQuestionSetItem,
  updateTeacherCourse,
  updateTopic,
} from "./api.js";
import {
  $,
  param,
  esc,
  date,
  toast,
  showError,
  tabs,
  icon,
  detailNav,
  empty,
  editDialog,
} from "./ui.js";
function showMsg(id, message) {
  toast(message, message.startsWith("Error:"));
}

export async function classroom() {
  const courseId = Number(param("id"));
  if (!courseId) return location.replace("courses.html");
  const cached = new Set();
  let open = false;

  let currentClassCode = "",
    activeSetId = null;
  const saveForm = $("edit-course-form");
  saveForm.inert = true;
  const loadDetail = async () => {
    const detail = await fetchTeacherCourseDetail(courseId);
    open = detail.is_public;
    detailNav(detail);
    currentClassCode = detail.class_code || "";
    if (open) {
      for (const key of ["assignments", "requests", "results"]) {
        document.querySelector(`[data-tab="${key}"]`)?.remove();
        $(key).hidden = true;
      }
      $("regen-class-code-btn").closest("section").hidden = true;
    }
    saveForm.inert = false;
    document.getElementById("course-heading").textContent = detail.title;
    document.getElementById("edit-course-title").value = detail.title;
    document.getElementById("edit-course-desc").value = detail.description || "";
    $("tabs").inert = false;
    $("copy-class-code-btn").hidden = open;
    const codeBadge = document.getElementById("teacher-class-code-badge");
    codeBadge.hidden = false;
    if (codeBadge) codeBadge.textContent = open ? "Open practice" : `Code: ${currentClassCode || "—"}`;

    const tbody = document.getElementById("topics-table-body");
    tbody.textContent = "";
    if (detail.topics.length === 0) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 4;
      cell.textContent = "No topics added yet.";
      row.appendChild(cell);
      tbody.appendChild(row);
      return;
    }

    detail.topics.forEach((topic) => {
      const row = document.createElement("tr");
      const c1 = document.createElement("td");
      c1.textContent = topic.title;
      const c2 = document.createElement("td");
      c2.textContent = topic.description || "—";
      const c3 = document.createElement("td");
      c3.textContent = String(topic.question_count);

      const c4 = document.createElement("td");

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn btn-secondary btn-sm";
      editBtn.textContent = "Edit";
      editBtn.addEventListener("click", async () => {
        const edits = await editDialog(
          "Edit topic",
          [
            {
              label: "Title",
              name: "title",
              value: topic.title,
              constraints: 'minlength="2" maxlength="150" required',
            },
            {
              label: "Description",
              name: "description",
              value: topic.description,
              constraints: 'maxlength="2000"',
            },
          ],
          "Save changes",
        );
        if (!edits) return;
        try {
          await updateTopic(topic.id, {
            title: edits.title.trim(),
            description: edits.description.trim(),
          });
          toast("Topic updated.");
          await loadDetail();
        } catch (err) {
          showMsg("course-detail-feedback", `Error: ${err.message}`);
        }
      });

      const qLink = document.createElement("a");
      qLink.href = `/teacher/questions.html?topic_id=${topic.id}`;
      qLink.className = "btn btn-primary btn-sm";
      qLink.textContent = "Questions";

      c4.append(editBtn, qLink);
      row.append(c1, c2, c3, c4);
      tbody.appendChild(row);
    });
  };
  const loadAnalytics = async () => {
    const body = document.getElementById("cls-analytics-body");
    if (!body) return;
    const data = await fetchClassroomAnalytics(courseId);
    document.getElementById("cls-stat-approved").textContent = String(data.approved_students_count);
    document.getElementById("cls-stat-pending").textContent = String(data.pending_requests_count);
    document.getElementById("cls-stat-sets").textContent =
      `${data.published_sets_count}/${data.question_sets_count}`;
    document.getElementById("cls-stat-subs").textContent = String(data.total_submissions);
    document.getElementById("cls-stat-avg").textContent =
      data.class_average_percentage !== null ? `${data.class_average_percentage}%` : "—";

    body.textContent = "";
    if (data.students.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 7;
      td.textContent = "No approved students yet.";
      tr.appendChild(td);
      body.appendChild(tr);
      return;
    }
    data.students.forEach((st) => {
      const tr = document.createElement("tr");
      const c1 = document.createElement("td");
      c1.textContent = `${st.student_name} (${st.student_email})`;
      const c2 = document.createElement("td");
      c2.textContent = String(st.sets_attempted);
      const c3 = document.createElement("td");
      c3.textContent = String(st.submissions_count);
      const c4 = document.createElement("td");
      c4.textContent =
        st.total_marks_possible > 0 ? `${st.total_marks_earned} / ${st.total_marks_possible}` : "—";
      const c5 = document.createElement("td");
      c5.textContent = st.average_percentage !== null ? `${st.average_percentage}%` : "—";
      const c6 = document.createElement("td");
      c6.textContent = String(st.quizzes.length);
      const log = document.createElement("td");
      const activity = [
        ...st.submissions.map((s) => ({
          title: s.question_set_title,
          score: `${s.marks_obtained}/${s.total_marks_possible} marks`,
          date: s.submitted_at,
        })),
        ...st.quizzes.map((q) => ({
          title: q.title,
          score: `${q.correct}/${q.answered} correct${q.status === "completed" ? "" : " · In progress"}`,
          date: q.date,
        })),
      ].sort((a, b) => new Date(b.date) - new Date(a.date));
      log.innerHTML = activity.length
        ? `<button class="btn btn-sm" type="button">View attempts</button>`
        : "No attempts";
      if (activity.length)
        log.querySelector("button").onclick = () => {
          const dialog = document.createElement("dialog");
          dialog.setAttribute("aria-label", "Student attempts");
          dialog.innerHTML = `<div class="between"><h2>${esc(st.student_name)}</h2><button type="button" class="icon-btn" data-close aria-label="Close">${icon("x")}</button></div>
        ${activity.map((item) => `<div class="status-row"><div><strong>${esc(item.title)}</strong><p>${date(item.date)} · ${esc(item.score)}</p></div></div>`).join("")}`;
          document.body.appendChild(dialog);
          dialog.onclose = () => dialog.remove();
          dialog.showModal();
        };
      tr.append(c1, c2, c3, c4, c5, c6, log);
      body.appendChild(tr);
    });
  };

  // One roster read serves all four filters. Only the affected row changes on review.
  let roster = [];
  const busy = new Set();
  const filter = $("enrollment-filter-select"),
    tbody = $("enrollment-requests-body");
  function refreshEmpty() {
    $("empty-roster").hidden = Boolean(tbody.querySelector("tr[data-id]:not([hidden])"));
  }
  function rowContent(row, enr) {
    const state = enr.status;
    const tone = { approved: "success", pending: "warning", rejected: "error" }[state];
    row.hidden = Boolean(filter.value && filter.value !== state && !busy.has(enr.id));
    row.innerHTML = `<td>${esc(enr.student_name)}</td><td>${esc(enr.student_email)}</td><td><span class="badge badge-${tone}">${esc(state)}</span></td><td>${date(enr.enrolled_at)}</td>
      <td><div class="card-actions">${busy.has(enr.id) ? "Saving…" : (state !== "approved" ? '<button class="btn primary btn-sm" data-status="approved">Approve</button>' : "") + (state !== "rejected" ? '<button class="btn btn-sm" data-status="rejected">Decline</button>' : "")}</div></td>`;
  }
  function renderRoster() {
    tbody.innerHTML = '<tr id="empty-roster"><td colspan="5">No students with this status.</td></tr>';
    for (const entry of roster) {
      const row = tbody.insertRow();
      row.dataset.id = entry.id;
      rowContent(row, entry);
    }
    refreshEmpty();
  }
  async function loadEnrollments() {
    roster = await fetchClassroomEnrollments(courseId);
    filter.onchange = renderRoster;
    renderRoster();
  }
  tbody.onclick = async (e) => {
    const btn = e.target.closest("[data-status]");
    if (!btn) return;
    const id = Number(btn.closest("tr").dataset.id);
    if (busy.has(id)) return;
    const entry = roster.find((item) => item.id === id);
    const previous = entry.status;
    const refresh = () => {
      rowContent(tbody.querySelector(`tr[data-id="${id}"]`), entry);
      refreshEmpty();
    };
    busy.add(id);
    entry.status = btn.dataset.status;
    refresh();
    try {
      await reviewEnrollment(id, entry.status);
      toast(entry.student_name + (entry.status === "approved" ? " approved." : " declined."));
      cached.delete("results");
      if (!$("results").hidden) loadAnalytics().catch(showError);
    } catch (err) {
      entry.status = previous;
      showError(err);
    } finally {
      busy.delete(id);
      refresh();
    }
  };
  const openSetBuilder = async (setId) => {
    if (activeSetId !== setId) $("add-qset-question-form").reset();
    activeSetId = setId;
    const card = document.getElementById("qset-builder-card");
    const detail = await fetchTeacherQuestionSetDetail(setId);
    if (activeSetId !== setId) return;
    card.classList.remove("hidden");
    document.getElementById("qset-builder-title").textContent =
      `${detail.title} (${detail.question_count} questions • ${detail.total_marks} marks)`;
    const statusBadge = document.getElementById("qset-builder-status");
    statusBadge.textContent = detail.is_published ? "Published" : "Draft";
    statusBadge.className = detail.is_published ? "badge badge-success" : "badge badge-warning";
    const pubBtn = document.getElementById("qset-publish-btn");
    pubBtn.textContent = detail.is_published ? "Unpublish" : "Publish";
    pubBtn.onclick = async () => {
      try {
        await publishQuestionSet(detail.id, !detail.is_published);
        showMsg(
          "course-detail-feedback",
          detail.is_published ? "Question set moved to Draft." : "Question set published to students.",
        );
        await Promise.all([openSetBuilder(detail.id), loadQuestionSets()]);
      } catch (err) {
        showMsg("course-detail-feedback", `Error: ${err.message}`);
      }
    };

    const itemsBody = document.getElementById("qset-items-body");
    itemsBody.textContent = "";
    if (detail.items.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 4;
      td.textContent = "No questions added yet. Use the form below to add one.";
      tr.appendChild(td);
      itemsBody.appendChild(tr);
    } else {
      detail.items.forEach((item, idx) => {
        const tr = document.createElement("tr");
        const c1 = document.createElement("td");
        c1.textContent = String(idx + 1);
        const c2 = document.createElement("td");
        c2.textContent = item.question_text;
        const c3 = document.createElement("td");
        c3.textContent = String(item.marks);
        const c4 = document.createElement("td");
        c4.className = "card-actions";

        const editMarksBtn = document.createElement("button");
        editMarksBtn.type = "button";
        editMarksBtn.className = "btn btn-secondary btn-sm";
        editMarksBtn.textContent = "Marks";
        editMarksBtn.onclick = async () => {
          const edits = await editDialog(
            "Edit marks",
            [
              {
                label: "Marks",
                name: "marks",
                type: "number",
                value: item.marks,
                constraints: 'min="0.5" max="100" step="0.5" required',
              },
            ],
            "Save marks",
          );
          if (!edits) return;
          const num = Number(edits.marks);
          try {
            await updateQuestionSetItem(detail.id, item.id, { marks: num });
            await Promise.all([openSetBuilder(detail.id), loadQuestionSets()]);
          } catch (err) {
            showMsg("course-detail-feedback", `Error: ${err.message}`);
          }
        };

        const rmBtn = document.createElement("button");
        rmBtn.type = "button";
        rmBtn.className = "btn btn-secondary btn-sm";
        rmBtn.textContent = "Remove";
        rmBtn.onclick = async () => {
          try {
            if (
              !(await editDialog(
                "Remove this question?",
                [],
                "Remove",
                "This removes it from the current question set.",
                true,
              ))
            )
              return;
            await removeQuestionSetItem(detail.id, item.id);
            await Promise.all([openSetBuilder(detail.id), loadQuestionSets()]);
          } catch (err) {
            showMsg("course-detail-feedback", `Error: ${err.message}`);
          }
        };

        c4.append(editMarksBtn, rmBtn);
        tr.append(c1, c2, c3, c4);
        itemsBody.appendChild(tr);
      });
    }
  };

  async function loadQuestionSets() {
    cached.delete("results");
    const sets = await fetchTeacherQuestionSets(courseId);
    const list = $("question-sets-list");
    list.innerHTML =
      sets
        .map(
          (q) => `<div class="status-row"><span class="tile">${icon("file-text")}</span>
     <div><strong>${esc(q.title)}</strong><p>${q.question_count} questions · ${q.total_marks} marks${open ? "" : ` · ${q.submission_count} submissions`}</p></div>
     <div class="card-actions"><span class="badge ${q.is_published ? "badge-success" : ""}">${q.is_published ? "Published" : "Draft"}</span>
     <button class="btn btn-sm" data-manage="${q.id}">Edit set</button></div></div>`,
        )
        .join("") ||
      empty("No question sets yet", "Open New question set to create your first draft.", "file-text");
    list.onclick = async (e) => {
      const btn = e.target.closest("[data-manage]");
      if (!btn) return;
      btn.disabled = true;
      try {
        await openSetBuilder(Number(btn.dataset.manage));
        $("qset-builder-card").scrollIntoView({ block: "start" });
      } catch (err) {
        showError(err);
      } finally {
        btn.disabled = false;
      }
    };
  }

  if (location.hash === "#new-set") {
    $("new-set").open = true;
    $("qset-title-input").focus({ preventScroll: true });
  }
  async function loadAssignments() {
    const list = $("assignment-list");
    const courses = await fetchAssignments(courseId);
    function toggle(item, kind) {
      const label = item.assigned ? "Remove" : kind === "courses" ? "Assign course" : "Assign set";
      return `<button class="btn btn-sm" data-kind="${kind}" data-item="${item.id}" aria-label="${label} · ${esc(item.title)}">${icon(item.assigned ? "x" : "plus")}${label}</button>`;
    }
    function render(c) {
      const linked = c.sets.filter((s) => s.assigned).length;
      return `<div class="status-row">
        <span class="tile">${icon("book-open")}</span>
        <div><h3>${esc(c.title)}</h3><p>${c.assigned ? "All topics and published sets assigned" : `${linked} of ${c.sets.length} sets assigned`}</p></div>
        <div class="actions">${toggle(c, "courses")}</div>
      </div>
      ${
        c.sets.length
          ? `<details><summary>Question sets (${c.sets.length})</summary>
      ${c.sets.map((s) => `<div class="status-row"><div>${esc(s.title)}</div>${c.assigned && !s.assigned ? '<span class="muted small">Included</span>' : toggle(s, "sets")}</div>`).join("")}
      </details>`
          : ""
      }`;
    }
    list.innerHTML =
      courses
        .map((c) => `<article class="assignment" data-source="${c.id}">${render(c)}</article>`)
        .join("") || empty("No public courses yet", "You can create a custom set in Question sets.");
    const find = $("find-material");
    const filter = $("assignment-filter");
    function filterLibrary() {
      const query = find.value.trim().toLowerCase();
      const entries = list.querySelectorAll("[data-source]");
      let matches = 0;
      entries.forEach((row, i) => {
        const c = courses[i];
        const assigned = c.assigned || c.sets.some((s) => s.assigned);
        const byName = c.title.toLowerCase().includes(query);
        const bySet = c.sets.some((s) => s.title.toLowerCase().includes(query));
        row.hidden = (!byName && !bySet) || (filter.value === "assigned" && !assigned);
        if (!row.hidden) matches++;
        const details = row.querySelector("details");
        if (details && query) details.open = !byName && bySet;
      });
      $("no-material").hidden = !courses.length || !!matches;
    }
    find.oninput = filterLibrary;
    filter.onchange = filterLibrary;
    filterLibrary();
    list.onclick = async (e) => {
      const btn = e.target.closest("[data-kind]");
      if (!btn) return;
      const row = btn.closest("article");
      const course = courses.find((c) => c.id === Number(row.dataset.source));
      const kind = btn.dataset.kind;
      const item =
        kind === "courses" ? course : course.sets.find((s) => s.id === Number(btn.dataset.item));
      const expanded = row.querySelector("details")?.open;
      row.querySelectorAll("button").forEach((b) => (b.disabled = true));
      try {
        const updated = await setAssignment(courseId, kind, item.id, !item.assigned);
        item.assigned = updated.assigned;
        cached.delete("results");
        row.innerHTML = render(course);
        filterLibrary();
        if (expanded) row.querySelector("details").open = true;
        row
          .querySelector(`[data-kind="${kind}"][data-item="${item.id}"]`)
          ?.focus({ preventScroll: true });
        toast(
          updated.assigned
            ? "Assigned to this classroom."
            : "Assignment removed. Previous results are saved.",
        );
      } catch (err) {
        row.querySelectorAll("button").forEach((b) => (b.disabled = false));
        showError(err);
      }
    };
  }
  await loadDetail();
  const loaders = {
    assignments: loadAssignments,
    sets: loadQuestionSets,
    requests: loadEnrollments,
    results: loadAnalytics,
  };
  tabs("tabs", (name) => {
    if (!loaders[name] || cached.has(name)) return;
    cached.add(name);
    loaders[name]().catch((err) => {
      cached.delete(name);
      showError(err);
    });
  });
  const copyBtn = document.getElementById("copy-class-code-btn");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      if (!currentClassCode) return;
      try {
        await navigator.clipboard.writeText(currentClassCode);
        showMsg("course-detail-feedback", `Copied class code ${currentClassCode}.`);
      } catch {
        showMsg("course-detail-feedback", `Class code: ${currentClassCode}`);
      }
    });
  }

  const regenBtn = document.getElementById("regen-class-code-btn");
  if (regenBtn) {
    regenBtn.addEventListener("click", async () => {
      try {
        if (
          !(await editDialog(
            "Replace class code?",
            [],
            "Replace code",
            "The old code will stop working.",
            true,
          ))
        )
          return;
        const res = await regenerateClassCode(courseId);
        currentClassCode = res.class_code;
        document.getElementById("teacher-class-code-badge").textContent = `Code: ${currentClassCode}`;
        showMsg("course-detail-feedback", `Generated new class code: ${currentClassCode}`);
      } catch (err) {
        showMsg("course-detail-feedback", `Error: ${err.message}`);
      }
    });
  }

  const createSetForm = document.getElementById("create-qset-form");
  if (createSetForm) {
    createSetForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submit = e.currentTarget.querySelector("button[type=submit]");
      if (submit.disabled) return;

      submit.disabled = true;
      try {
        const created = await createQuestionSet(courseId, {
          title: document.getElementById("qset-title-input").value.trim(),
          description: document.getElementById("qset-desc-input").value.trim(),
        });
        createSetForm.reset();
        showMsg("course-detail-feedback", `Created draft question set "${created.title}".`);
        $("new-set").open = false;
        await Promise.all([loadQuestionSets(), openSetBuilder(created.id)]);
      } catch (err) {
        showMsg("course-detail-feedback", `Error: ${err.message}`);
      } finally {
        submit.disabled = false;
      }
    });
  }

  const closeBuilderBtn = document.getElementById("qset-close-builder-btn");
  if (closeBuilderBtn) {
    closeBuilderBtn.addEventListener("click", () => {
      document.getElementById("qset-builder-card").classList.add("hidden");
      activeSetId = null;
    });
  }

  const addSetQForm = document.getElementById("add-qset-question-form");
  if (addSetQForm) {
    addSetQForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submit = e.currentTarget.querySelector("button[type=submit]");
      if (submit.disabled) return;
      if (!activeSetId) return;
      const correctIdx = Number(document.getElementById("qset-correct-idx").value);
      const options = [0, 1, 2, 3].map((idx) => ({
        option_text: document.getElementById(`qset-opt-${idx}`).value.trim(),
        is_correct: idx === correctIdx,
      }));
      submit.disabled = true;
      try {
        const target = activeSetId;
        await addQuestionToSet(target, {
          marks: Number(document.getElementById("qset-new-marks").value),
          new_question: {
            question_text: document.getElementById("qset-new-text").value.trim(),
            difficulty: "medium",
            explanation: document.getElementById("qset-new-exp").value.trim(),
            options,
          },
        });
        if (target !== activeSetId) {
          await loadQuestionSets();
          return;
        }
        addSetQForm.reset();
        document.getElementById("qset-new-marks").value = "2";
        showMsg("course-detail-feedback", "Question added to question set.");
        await Promise.all([openSetBuilder(activeSetId), loadQuestionSets()]);
      } catch (err) {
        showMsg("course-detail-feedback", `Error: ${err.message}`);
      } finally {
        submit.disabled = false;
      }
    });
  }

  document.getElementById("edit-course-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const submit = e.currentTarget.querySelector("button[type=submit]");
    if (submit.disabled) return;

    submit.disabled = true;
    try {
      await updateTeacherCourse(courseId, {
        title: document.getElementById("edit-course-title").value.trim(),
        description: document.getElementById("edit-course-desc").value.trim(),
      });
      showMsg("course-detail-feedback", open ? "Course updated." : "Classroom updated.");
      await loadDetail();
    } catch (err) {
      showMsg("course-detail-feedback", `Error: ${err.message}`);
    } finally {
      submit.disabled = false;
    }
  });

  document.getElementById("add-topic-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const submit = e.currentTarget.querySelector("button[type=submit]");
    if (submit.disabled) return;

    submit.disabled = true;
    try {
      await createTopic(courseId, {
        title: document.getElementById("topic-title-input").value.trim(),
        description: document.getElementById("topic-desc-input").value.trim(),
      });
      document.getElementById("add-topic-form").reset();
      showMsg("course-detail-feedback", "Topic added.");
      await loadDetail();
    } catch (err) {
      showMsg("course-detail-feedback", `Error: ${err.message}`);
    } finally {
      submit.disabled = false;
    }
  });
}
