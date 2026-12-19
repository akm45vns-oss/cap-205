/**
 * Teacher Portal Controller
 * Handles dashboard, course management, topic management, question bank CRUD,
 * and enrolled student / quiz attempt views.
 */

import {
  addQuestionToSet,
  createQuestion,
  createQuestionSet,
  createTeacherCourse,
  createTopic,
  deleteQuestion,
  fetchClassroomAnalytics,
  fetchClassroomEnrollments,
  fetchCurrentUser,
  fetchTeacherAnalytics,
  fetchTeacherCourseDetail,
  fetchTeacherCourses,
  fetchTeacherQuestionSetDetail,
  fetchTeacherQuestionSets,
  fetchTeacherQuestions,
  fetchTeacherRiskOverview,
  fetchTeacherStudents,
  logoutUser,
  predictOuladRisk,
  publishQuestionSet,
  regenerateClassCode,
  removeQuestionSetItem,
  reviewEnrollment,
  updateQuestion,
  updateQuestionSetItem,
  updateTeacherCourse,
  updateTopic,
} from "./api.js";

const ROLE_DASHBOARDS = {
  student: "/student/dashboard.html",
  teacher: "/teacher/dashboard.html",
  admin: "/admin/dashboard.html",
};

function getQueryParam(name) {
  return new URLSearchParams(window.location.search).get(name);
}

function showMsg(elementId, text) {
  const el = document.getElementById(elementId);
  if (!el) return;
  el.textContent = text;
  el.classList.remove("hidden");
}

function createTeacherCourseCard(course) {
  const card = document.createElement("article");
  card.className = "card course-card";

  const top = document.createElement("div");
  const title = document.createElement("h3");
  title.className = "feature-title";
  title.textContent = course.title;

  const meta = document.createElement("p");
  meta.className = "topbar-subtitle";
  meta.style.marginBottom = "0.5rem";
  const codeText = course.class_code ? `Code: ${course.class_code} • ` : "";
  meta.textContent = `${codeText}${course.approved_count ?? 0} approved • ${course.pending_count ?? 0} pending • ${course.topic_count} topics`;

  const desc = document.createElement("p");
  desc.className = "feature-text";
  desc.textContent = course.description || "No description provided.";
  top.append(title, meta, desc);

  const actions = document.createElement("div");
  actions.className = "card-actions";
  const manageLink = document.createElement("a");
  manageLink.href = `/teacher/course.html?id=${course.id}`;
  manageLink.className = "btn btn-primary btn-sm";
  manageLink.textContent = "Manage Classroom";
  actions.appendChild(manageLink);

  if ((course.pending_count ?? 0) > 0) {
    const pBadge = document.createElement("span");
    pBadge.className = "badge badge-warning";
    pBadge.textContent = `${course.pending_count} Pending`;
    actions.appendChild(pBadge);
  }

  card.append(top, actions);
  return card;
}

async function renderDashboard() {
  const [courses, questions, analytics] = await Promise.all([
    fetchTeacherCourses(),
    fetchTeacherQuestions(),
    fetchTeacherAnalytics(),
  ]);

  document.getElementById("stat-enrolled-students").textContent = String(
    analytics.enrolled_students_count ?? 0
  );
  document.getElementById("stat-my-courses").textContent = String(courses.length);
  document.getElementById("stat-my-questions").textContent = String(questions.length);
  document.getElementById("stat-total-attempts").textContent = String(analytics.total_attempts);
  document.getElementById("stat-cohort-accuracy").textContent =
    analytics.accuracy_percentage !== null ? `${analytics.accuracy_percentage}%` : "—";

  // Render Student-Topic Mastery Heatmap
  const heatmapContainer = document.getElementById("heatmap-container");
  heatmapContainer.textContent = "";
  if (analytics.heatmap.length === 0 || analytics.topics.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.style.padding = "var(--space-4)";
    p.textContent = "No enrolled students or topics available yet for heatmap display.";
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
      accTd.textContent =
        rowInfo.accuracy_percentage !== null ? `${rowInfo.accuracy_percentage}%` : "—";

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
    p.textContent = "No students currently have estimated topic mastery below 40%.";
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

  const preview = document.getElementById("teacher-courses-preview");
  preview.textContent = "";
  if (courses.length === 0) {
    const p = document.createElement("p");
    p.className = "status-note";
    p.textContent = "No courses created yet.";
    preview.appendChild(p);
  } else {
    courses.forEach((c) => preview.appendChild(createTeacherCourseCard(c)));
  }
}

async function renderCoursesPage() {
  const grid = document.getElementById("teacher-courses-grid");
  const loadCourses = async () => {
    const courses = await fetchTeacherCourses();
    grid.textContent = "";
    if (courses.length === 0) {
      const p = document.createElement("p");
      p.className = "status-note";
      p.textContent = "You have not created any courses yet.";
      grid.appendChild(p);
      return;
    }
    courses.forEach((c) => grid.appendChild(createTeacherCourseCard(c)));
  };

  await loadCourses();

  const form = document.getElementById("create-course-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = document.getElementById("course-title-input").value.trim();
    const description = document.getElementById("course-desc-input").value.trim();
    try {
      await createTeacherCourse({ title, description });
      form.reset();
      showMsg("course-feedback", "Course created successfully.");
      await loadCourses();
    } catch (err) {
      showMsg("course-feedback", `Error: ${err.message}`);
    }
  });
}

async function renderCourseDetailPage() {
  const courseId = getQueryParam("id");
  if (!courseId) {
    window.location.href = "/teacher/courses.html";
    return;
  }

  let currentClassCode = "";
  let activeSetId = null;

  const loadDetail = async () => {
    const detail = await fetchTeacherCourseDetail(courseId);
    currentClassCode = detail.class_code || "";
    document.getElementById("course-heading").textContent = detail.title;
    document.getElementById("edit-course-title").value = detail.title;
    document.getElementById("edit-course-desc").value = detail.description || "";
    const codeBadge = document.getElementById("teacher-class-code-badge");
    if (codeBadge) codeBadge.textContent = `Code: ${currentClassCode || "—"}`;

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
      c4.className = "card-actions";

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn btn-secondary btn-sm";
      editBtn.textContent = "Edit";
      editBtn.addEventListener("click", async () => {
        const newTitle = window.prompt("Topic title:", topic.title);
        if (!newTitle || !newTitle.trim()) return;
        const newDesc = window.prompt("Topic description:", topic.description || "");
        try {
          await updateTopic(topic.id, {
            title: newTitle.trim(),
            description: newDesc !== null ? newDesc.trim() : topic.description,
          });
          showMsg("course-detail-feedback", "Topic updated.");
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

  await loadDetail();

  const loadAnalytics = async () => {
    const body = document.getElementById("cls-analytics-body");
    if (!body) return;
    const data = await fetchClassroomAnalytics(courseId);
    document.getElementById("cls-stat-approved").textContent = String(data.approved_students_count);
    document.getElementById("cls-stat-pending").textContent = String(data.pending_requests_count);
    document.getElementById("cls-stat-sets").textContent = `${data.published_sets_count}/${data.question_sets_count}`;
    document.getElementById("cls-stat-subs").textContent = String(data.total_submissions);
    document.getElementById("cls-stat-avg").textContent =
      data.class_average_percentage !== null ? `${data.class_average_percentage}%` : "—";

    body.textContent = "";
    if (data.students.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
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
      c4.textContent = st.total_marks_possible > 0 ? `${st.total_marks_earned} / ${st.total_marks_possible}` : "—";
      const c5 = document.createElement("td");
      c5.textContent = st.average_percentage !== null ? `${st.average_percentage}%` : "—";
      const c6 = document.createElement("td");
      if (st.submissions.length > 0) {
        const latest = st.submissions[0];
        c6.textContent = `${latest.question_set_title}: ${latest.marks_obtained}/${latest.total_marks_possible} (${latest.percentage}%)`;
      } else {
        c6.textContent = "No attempts";
      }
      tr.append(c1, c2, c3, c4, c5, c6);
      body.appendChild(tr);
    });
  };

  const loadEnrollments = async () => {
    const body = document.getElementById("enrollment-requests-body");
    const filterSel = document.getElementById("enrollment-filter-select");
    if (!body) return;
    const statusFilter = filterSel ? filterSel.value : "";
    const rows = await fetchClassroomEnrollments(courseId, statusFilter);
    body.textContent = "";
    if (rows.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 5;
      td.textContent = "No enrollment requests match this filter.";
      tr.appendChild(td);
      body.appendChild(tr);
      return;
    }
    rows.forEach((enr) => {
      const tr = document.createElement("tr");
      const c1 = document.createElement("td");
      c1.textContent = enr.student_name;
      const c2 = document.createElement("td");
      c2.textContent = enr.student_email;
      const c3 = document.createElement("td");
      const badge = document.createElement("span");
      badge.className =
        enr.status === "approved"
          ? "badge badge-success"
          : enr.status === "rejected"
          ? "badge badge-error"
          : "badge badge-warning";
      badge.textContent = enr.status;
      c3.appendChild(badge);
      const c4 = document.createElement("td");
      c4.textContent = new Date(enr.enrolled_at).toLocaleDateString();
      const c5 = document.createElement("td");
      c5.className = "card-actions";

      if (enr.status !== "approved") {
        const approveBtn = document.createElement("button");
        approveBtn.type = "button";
        approveBtn.className = "btn btn-primary btn-sm";
        approveBtn.textContent = "Approve";
        approveBtn.onclick = async () => {
          try {
            await reviewEnrollment(enr.id, "approved");
            showMsg("course-detail-feedback", `Approved ${enr.student_name}.`);
            await Promise.all([loadEnrollments(), loadAnalytics()]);
          } catch (err) {
            showMsg("course-detail-feedback", `Error: ${err.message}`);
          }
        };
        c5.appendChild(approveBtn);
      }
      if (enr.status !== "rejected") {
        const rejectBtn = document.createElement("button");
        rejectBtn.type = "button";
        rejectBtn.className = "btn btn-secondary btn-sm";
        rejectBtn.textContent = "Reject";
        rejectBtn.onclick = async () => {
          try {
            await reviewEnrollment(enr.id, "rejected");
            showMsg("course-detail-feedback", `Rejected ${enr.student_name}.`);
            await Promise.all([loadEnrollments(), loadAnalytics()]);
          } catch (err) {
            showMsg("course-detail-feedback", `Error: ${err.message}`);
          }
        };
        c5.appendChild(rejectBtn);
      }
      tr.append(c1, c2, c3, c4, c5);
      body.appendChild(tr);
    });
  };

  const openSetBuilder = async (setId) => {
    activeSetId = setId;
    const card = document.getElementById("qset-builder-card");
    const detail = await fetchTeacherQuestionSetDetail(setId);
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
          detail.is_published ? "Question set moved to Draft." : "Question set published to students."
        );
        await Promise.all([openSetBuilder(detail.id), loadQuestionSets(), loadAnalytics()]);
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
          const val = window.prompt("Marks for this question:", String(item.marks));
          const num = Number(val);
          if (!val || Number.isNaN(num) || num <= 0) return;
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

  const loadQuestionSets = async () => {
    const list = document.getElementById("question-sets-list");
    if (!list) return;
    const sets = await fetchTeacherQuestionSets(courseId);
    list.textContent = "";
    if (sets.length === 0) {
      const p = document.createElement("p");
      p.className = "status-note";
      p.textContent = "No question sets created yet.";
      list.appendChild(p);
      return;
    }
    sets.forEach((qs) => {
      const row = document.createElement("div");
      row.className = "status-row";
      const left = document.createElement("span");
      left.textContent = `${qs.title} — ${qs.question_count} Qs • ${qs.total_marks} marks • ${qs.submission_count} submissions`;
      const right = document.createElement("div");
      right.className = "card-actions";
      const badge = document.createElement("span");
      badge.className = qs.is_published ? "badge badge-success" : "badge badge-warning";
      badge.textContent = qs.is_published ? "Published" : "Draft";
      const openBtn = document.createElement("button");
      openBtn.type = "button";
      openBtn.className = "btn btn-primary btn-sm";
      openBtn.textContent = "Manage Questions";
      openBtn.onclick = () => openSetBuilder(qs.id);
      right.append(badge, openBtn);
      row.append(left, right);
      list.appendChild(row);
    });
  };

  await Promise.all([loadAnalytics(), loadEnrollments(), loadQuestionSets()]);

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
        const res = await regenerateClassCode(courseId);
        currentClassCode = res.class_code;
        document.getElementById("teacher-class-code-badge").textContent = `Code: ${currentClassCode}`;
        showMsg("course-detail-feedback", `Generated new class code: ${currentClassCode}`);
      } catch (err) {
        showMsg("course-detail-feedback", `Error: ${err.message}`);
      }
    });
  }

  const enrFilter = document.getElementById("enrollment-filter-select");
  if (enrFilter) {
    enrFilter.addEventListener("change", loadEnrollments);
  }

  const createSetForm = document.getElementById("create-qset-form");
  if (createSetForm) {
    createSetForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const created = await createQuestionSet(courseId, {
          title: document.getElementById("qset-title-input").value.trim(),
          description: document.getElementById("qset-desc-input").value.trim(),
        });
        createSetForm.reset();
        showMsg("course-detail-feedback", `Created draft question set "${created.title}".`);
        await Promise.all([loadQuestionSets(), loadAnalytics(), openSetBuilder(created.id)]);
      } catch (err) {
        showMsg("course-detail-feedback", `Error: ${err.message}`);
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
      if (!activeSetId) return;
      const correctIdx = Number(document.getElementById("qset-correct-idx").value);
      const options = [0, 1, 2, 3].map((idx) => ({
        option_text: document.getElementById(`qset-opt-${idx}`).value.trim(),
        is_correct: idx === correctIdx,
      }));
      try {
        await addQuestionToSet(activeSetId, {
          marks: Number(document.getElementById("qset-new-marks").value),
          new_question: {
            question_text: document.getElementById("qset-new-text").value.trim(),
            difficulty: "medium",
            explanation: document.getElementById("qset-new-exp").value.trim(),
            options,
          },
        });
        addSetQForm.reset();
        document.getElementById("qset-new-marks").value = "2";
        showMsg("course-detail-feedback", "Question added to question set.");
        await Promise.all([openSetBuilder(activeSetId), loadQuestionSets()]);
      } catch (err) {
        showMsg("course-detail-feedback", `Error: ${err.message}`);
      }
    });
  }

  document.getElementById("edit-course-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await updateTeacherCourse(courseId, {
        title: document.getElementById("edit-course-title").value.trim(),
        description: document.getElementById("edit-course-desc").value.trim(),
      });
      showMsg("course-detail-feedback", "Course updated.");
      await loadDetail();
    } catch (err) {
      showMsg("course-detail-feedback", `Error: ${err.message}`);
    }
  });

  document.getElementById("add-topic-form").addEventListener("submit", async (e) => {
    e.preventDefault();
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
    }
  });
}

async function renderQuestionsPage() {
  const courses = await fetchTeacherCourses();
  const topicSelect = document.getElementById("q-topic-select");
  const filterSelect = document.getElementById("filter-topic-select");
  topicSelect.textContent = "";

  const allTopics = [];
  for (const c of courses) {
    const detail = await fetchTeacherCourseDetail(c.id);
    detail.topics.forEach((t) => {
      allTopics.push({ ...t, course_title: c.title });
    });
  }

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
    document.getElementById("question-form").reset();
    document.getElementById("editing-question-id").value = "";
    document.getElementById("question-form-title").textContent = "Add New MCQ";
    document.getElementById("question-submit-btn").textContent = "Add Question";
    document.getElementById("cancel-edit-btn").classList.add("hidden");
    topicSelect.disabled = false;
  };

  document.getElementById("cancel-edit-btn").addEventListener("click", resetForm);

  const loadQuestions = async () => {
    const topicFilter = filterSelect.value || null;
    const questions = await fetchTeacherQuestions(null, topicFilter);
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

        document.getElementById("question-form-title").textContent = `Edit Question #${q.id}`;
        document.getElementById("question-submit-btn").textContent = "Save Changes";
        document.getElementById("cancel-edit-btn").classList.remove("hidden");
        window.scrollTo({ top: 0, behavior: "smooth" });
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-secondary btn-sm";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", async () => {
        if (!window.confirm("Delete this unused question?")) return;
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
  };

  filterSelect.addEventListener("change", loadQuestions);
  await loadQuestions();

  document.getElementById("question-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const editingId = document.getElementById("editing-question-id").value;
    const correctIndex = Number(
      document.querySelector('input[name="correct_opt"]:checked')?.value ?? 0
    );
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

async function renderStudentsPage() {
  const data = await fetchTeacherStudents();

  const enrBody = document.getElementById("enrollments-table-body");
  enrBody.textContent = "";
  if (data.enrollments.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 4;
    cell.textContent = "No students enrolled in your courses yet.";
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

async function initTeacherPage() {
  try {
    const user = await fetchCurrentUser();
    if (user.role !== "teacher") {
      window.location.href = ROLE_DASHBOARDS[user.role] || "/login.html";
      return;
    }

    const welcomeEl = document.getElementById("welcome-heading");
    if (welcomeEl) welcomeEl.textContent = `Welcome, ${user.full_name}`;
    const metaEl = document.getElementById("user-meta");
    if (metaEl) metaEl.textContent = `${user.email} • Role: ${user.role}`;

    const page = document.body.getAttribute("data-page");
    if (page === "dashboard") await renderDashboard();
    else if (page === "courses") await renderCoursesPage();
    else if (page === "course") await renderCourseDetailPage();
    else if (page === "questions") await renderQuestionsPage();
    else if (page === "students") await renderStudentsPage();
    else if (page === "risk-alerts") await renderRiskAlertsPage();
  } catch (_err) {
    window.location.href = "/login.html";
  }
}

function populateOuladInputs(features) {
  document.getElementById("feat-clicks").value = features.total_vle_clicks_60d ?? 0;
  document.getElementById("feat-days").value = features.active_vle_days_60d ?? 0;
  document.getElementById("feat-avg-clicks").value = features.avg_daily_clicks_60d ?? 0;
  document.getElementById("feat-since-last").value =
    features.days_since_last_activity_60d !== null &&
    features.days_since_last_activity_60d !== undefined
      ? features.days_since_last_activity_60d
      : "";
  document.getElementById("feat-submitted").value = features.assessments_submitted_60d ?? 0;
  document.getElementById("feat-avg-score").value =
    features.avg_assessment_score_60d !== null &&
    features.avg_assessment_score_60d !== undefined
      ? features.avg_assessment_score_60d
      : "";
  document.getElementById("feat-missed").value = features.assessments_missed_due_60d ?? 0;
}

function readOuladInputs() {
  const sinceVal = document.getElementById("feat-since-last").value.trim();
  const scoreVal = document.getElementById("feat-avg-score").value.trim();
  return {
    total_vle_clicks_60d: Number(document.getElementById("feat-clicks").value || 0),
    active_vle_days_60d: Number(document.getElementById("feat-days").value || 0),
    avg_daily_clicks_60d: Number(document.getElementById("feat-avg-clicks").value || 0),
    days_since_last_activity_60d: sinceVal === "" ? null : Number(sinceVal),
    assessments_submitted_60d: Number(document.getElementById("feat-submitted").value || 0),
    avg_assessment_score_60d: scoreVal === "" ? null : Number(scoreVal),
    assessments_missed_due_60d: Number(document.getElementById("feat-missed").value || 0),
  };
}

function renderModelComparisonChart(lrMetrics, rfMetrics) {
  const canvas = document.getElementById("model-comparison-chart");
  if (!canvas || !window.Chart) return;

  const labels = ["Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC"];
  const lrVals = [
    lrMetrics.accuracy,
    lrMetrics.precision,
    lrMetrics.recall,
    lrMetrics.f1_score,
    lrMetrics.roc_auc,
  ];
  const rfVals = [
    rfMetrics.accuracy,
    rfMetrics.precision,
    rfMetrics.recall,
    rfMetrics.f1_score,
    rfMetrics.roc_auc,
  ];

  new window.Chart(canvas, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Logistic Regression",
          data: lrVals,
          backgroundColor: "rgba(37, 84, 150, 0.75)",
        },
        {
          label: "Random Forest",
          data: rfVals,
          backgroundColor: "rgba(11, 31, 58, 0.9)",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { min: 0, max: 1 },
      },
    },
  });
}

async function renderRiskAlertsPage() {
  const data = await fetchTeacherRiskOverview();

  // 1. Live Student Learning Support Table
  const supportBody = document.getElementById("live-support-body");
  supportBody.textContent = "";
  if (!data.live_support || data.live_support.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.textContent = "No students enrolled in your courses yet.";
    row.appendChild(cell);
    supportBody.appendChild(row);
  } else {
    data.live_support.forEach((stu) => {
      const tr = document.createElement("tr");

      const cName = document.createElement("td");
      cName.textContent = `${stu.student_name} (${stu.student_email})`;

      const cAtt = document.createElement("td");
      cAtt.textContent = String(stu.total_attempts);

      const cAcc = document.createElement("td");
      cAcc.textContent = stu.accuracy_percentage !== null ? `${stu.accuracy_percentage}%` : "—";

      const cMast = document.createElement("td");
      cMast.textContent =
        stu.average_mastery !== null ? `${Math.round(stu.average_mastery * 100)}%` : "—";

      const cStatus = document.createElement("td");
      const badge = document.createElement("span");
      if (stu.support_status === "Needs Support") badge.className = "badge badge-error";
      else if (stu.support_status === "Developing") badge.className = "badge badge-warning";
      else if (stu.support_status === "On Track") badge.className = "badge badge-success";
      else badge.className = "badge badge-info";
      badge.textContent = stu.support_status;
      cStatus.appendChild(badge);

      const cInd = document.createElement("td");
      const indText = (stu.indicators || []).join(" ");
      const remText =
        stu.recommended_remedial_topics && stu.recommended_remedial_topics.length > 0
          ? ` | Remedial: ${stu.recommended_remedial_topics.join(", ")}`
          : "";
      cInd.textContent = `${indText}${remText}`;

      tr.append(cName, cAtt, cAcc, cMast, cStatus, cInd);
      supportBody.appendChild(tr);
    });
  }

  // 2. OULAD Model Status & Examples
  const modelBadge = document.getElementById("oulad-model-badge");
  modelBadge.textContent = data.model_available ? "Model Loaded (Joblib)" : "Model Artifact Missing";
  modelBadge.className = data.model_available ? "badge badge-success" : "badge badge-error";

  const selectEl = document.getElementById("oulad-example-select");
  selectEl.textContent = "";
  const examples = data.oulad_demo_examples || [];
  if (examples.length === 0) {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = "No OULAD held-out examples available";
    selectEl.appendChild(opt);
  } else {
    examples.forEach((ex, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      opt.textContent = `${ex.label} — ${ex.module_presentation} (Actual: ${ex.actual_final_result})`;
      selectEl.appendChild(opt);
    });

    let currentOriginalOutcome = "";
    const modNote = document.getElementById("oulad-input-modified-note");

    const applyExample = (idx) => {
      const ex = examples[idx];
      if (!ex) return;
      populateOuladInputs(ex.features);
      currentOriginalOutcome = `${ex.actual_final_result} (At-Risk=${ex.actual_at_risk_label})`;
      document.getElementById("pred-actual-outcome").textContent = currentOriginalOutcome;
      if (modNote) {
        modNote.textContent = "";
        modNote.classList.add("hidden");
      }
    };

    document.querySelectorAll(".oulad-feat-input").forEach((inp) => {
      inp.addEventListener("input", () => {
        document.getElementById("pred-actual-outcome").textContent = "N/A (Inputs Modified)";
        if (modNote) {
          modNote.textContent =
            `Inputs modified — the original observed dataset outcome (${currentOriginalOutcome}) belongs only to the unmodified record and is not a validated outcome for these modified inputs.`;
          modNote.classList.remove("hidden");
        }
      });
    });

    applyExample(0);
    selectEl.addEventListener("change", () => {
      applyExample(Number(selectEl.value));
    });
  }

  const runPredict = async () => {
    const btn = document.getElementById("run-oulad-predict-btn");
    btn.disabled = true;
    btn.textContent = "Predicting...";
    try {
      const result = await predictOuladRisk(readOuladInputs());
      document.getElementById("pred-risk-score").textContent =
        `${Math.round(result.risk_probability * 1000) / 10}%`;
      const catEl = document.getElementById("pred-risk-category");
      catEl.textContent = result.risk_category;
      document.getElementById("oulad-pred-disclaimer").textContent =
        `${result.model_name}: ${result.disclaimer}`;
    } catch (err) {
      document.getElementById("oulad-pred-disclaimer").textContent = `Error: ${err.message}`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Predict Academic Risk";
    }
  };

  document.getElementById("run-oulad-predict-btn").addEventListener("click", runPredict);
  if (data.model_available && examples.length > 0) {
    await runPredict();
  }

  // 3. OULAD Evaluation Metrics Table, Confusion Matrix, & Chart
  const evalData = data.oulad_evaluation;
  const compBody = document.getElementById("model-comparison-body");
  compBody.textContent = "";

  if (!evalData) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.textContent = "OULAD evaluation metrics not generated yet.";
    row.appendChild(cell);
    compBody.appendChild(row);
    return;
  }

  const ds = evalData.dataset_summary;
  document.getElementById("eval-meta-badge").textContent =
    `Selected: ${evalData.selected_model}`;
  document.getElementById("eval-dataset-summary").textContent =
    `OULAD Day-${evalData.prediction_cutoff_days} cohort: ${ds.final_usable_rows} usable rows (${ds.unique_students} unique students) after excluding ${ds.excluded_withdrew_by_cutoff} early withdrawals. Train=${evalData.train_samples} | Held-out Test=${evalData.test_samples}.`;

  const lr = evalData.test_metrics.logistic_regression;
  const rf = evalData.test_metrics.random_forest;

  [
    ["Logistic Regression", lr],
    ["Random Forest", rf],
  ].forEach(([name, m]) => {
    const tr = document.createElement("tr");
    const labelCell = document.createElement("td");
    labelCell.textContent =
      name === evalData.selected_model ? `${name} (Selected)` : name;
    labelCell.style.fontWeight = name === evalData.selected_model ? "700" : "500";

    const cells = [
      labelCell,
      ...[m.accuracy, m.precision, m.recall, m.f1_score, m.roc_auc].map((val) => {
        const td = document.createElement("td");
        td.textContent = String(val);
        return td;
      }),
    ];
    tr.append(...cells);
    compBody.appendChild(tr);
  });

  renderModelComparisonChart(lr, rf);

  const selectedMetrics =
    evalData.selected_model === "Random Forest" ? rf : lr;
  const cm = selectedMetrics.confusion_matrix;
  const cmWrap = document.getElementById("confusion-matrix-table-wrap");
  cmWrap.textContent = "";
  const cmTable = document.createElement("table");
  const cmHead = document.createElement("thead");
  const hRow = document.createElement("tr");
  ["Actual \\ Predicted", "Not At-Risk (0)", "At-Risk (1)"].forEach((txt) => {
    const th = document.createElement("th");
    th.textContent = txt;
    hRow.appendChild(th);
  });
  cmHead.appendChild(hRow);

  const cmBody = document.createElement("tbody");
  [
    ["Not At-Risk (0)", `${cm[0][0]} (TN)`, `${cm[0][1]} (FP)`],
    ["At-Risk (1)", `${cm[1][0]} (FN)`, `${cm[1][1]} (TP)`],
  ].forEach((vals) => {
    const tr = document.createElement("tr");
    vals.forEach((v, idx) => {
      const td = document.createElement("td");
      td.textContent = v;
      if (idx === 0) td.style.fontWeight = "600";
      tr.appendChild(td);
    });
    cmBody.appendChild(tr);
  });
  cmTable.append(cmHead, cmBody);
  cmTable.append(cmHead, cmBody);
  cmWrap.appendChild(cmTable);

  // 4. Offline BKT ASSISTments Evaluation (Saved JSON)
  const bktEl = document.getElementById("bkt-eval-summary");
  if (bktEl) {
    const bkt = data.bkt_evaluation;
    if (!bkt) {
      bktEl.textContent = "Offline BKT dataset evaluation report not found.";
    } else {
      bktEl.textContent =
        `Dataset: ${bkt.dataset} | Interactions evaluated: ${bkt.total_interactions_evaluated.toLocaleString()} ` +
        `(${bkt.unique_students} students, ${bkt.unique_skills} skills) | ` +
        `ROC-AUC: ${bkt.roc_auc} | Brier score: ${bkt.brier_score}. ` +
        `Note: BKT ROC-AUC (${bkt.roc_auc}) is below the original 0.75 synopsis target; empirical parameter fitting is a planned future improvement.`;
    }
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    window.lucide.createIcons();
  }
  initTeacherPage();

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
