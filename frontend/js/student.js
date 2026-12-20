import {
  enrollInCourse,
  fetchStudentCourseDetail,
  fetchStudentCourses,
  fetchStudentClassrooms,
  fetchStudentProgress,
  fetchStudentProfile,
  fetchStudentQuestionSets,
  joinClassroomByCode,
  startQuestionSet,
  startQuizSession,
} from "./api.js";
import {
  $,
  esc,
  icon,
  param,
  showError,
  workspace,
  tabs,
  courseIcon,
  detailNav,
  initials,
  date,
  empty,
  toast,
  sidebarCourses,
} from "./ui.js";

const pct = (val) => (val == null ? "—" : val + "%");
const mastery = (val) => (val == null ? "—" : pct(Math.round(val * 100)));
const classUrl = (id) => `course.html?id=${id}`;
let classroomId = null;
const scopeLabel = (item) => (item.classroom_id ? "Classroom" : "Self-study");

function joinButton(course) {
  if (course.is_enrolled || course.enrollment_status === "approved")
    return `<a class="btn btn-sm plain" href="${classUrl(course.id)}#topics">${icon("play")} Practice</a><a class="btn btn-sm" href="${classUrl(course.id)}">Open class ${icon("arrow-right")}</a>`;
  if (course.enrollment_status === "pending")
    return `<span class="badge badge-warning">${icon("clock-3")}Pending approval</span>`;
  const rejected = course.enrollment_status === "rejected";
  return `${rejected ? '<span class="badge badge-error">Declined</span>' : ""}<button class="btn btn-sm primary" data-enroll="${course.id}">${rejected ? "Request again" : "Request to join"}</button>`;
}
function courseCard(c) {
  if (c.is_public)
    return `<article class="card course-card open-course">
    <div class="between">${courseIcon(c.title)}<span class="small muted">${c.topic_count} topics · ${c.published_sets_count} sets</span></div>
    <h3><a href="${classUrl(c.id)}">${esc(c.title)}</a></h3>
    ${c.description ? `<p class="clamp">${esc(c.description)}</p>` : ""}
    <div class="actions">
      <button class="btn btn-sm primary" data-start="${c.id}" ${c.topic_count || c.published_sets_count ? "" : "disabled"}>${icon("play")} Start practicing</button>
      <a class="btn btn-sm plain" href="${classUrl(c.id)}#topics">View topics ${icon("arrow-right")}</a>
    </div></article>`;
  return `<article class="card course-card" data-course="${c.id}">
   <div class="between">${courseIcon(c.title)}<span class="small muted">${c.is_enrolled ? "Enrolled" : "Classroom"}</span></div>
   <h3>${c.is_enrolled ? `<a href="${classUrl(c.id)}">${esc(c.title)}</a>` : esc(c.title)}</h3>
   <p class="clamp">${esc(c.description)}</p>
   <div class="between"><small class="muted">${esc(c.teacher_name)}</small><div class="actions" data-join>${joinButton(c)}</div></div></article>`;
}
function enrollmentActions(courses) {
  const pending = new Set();
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-enroll]");
    if (!btn) return;
    const course = courses.find((c) => c.id === Number(btn.dataset.enroll));
    if (pending.has(course.id)) return;
    const old = course.enrollment_status;
    const refresh = () =>
      document
        .querySelectorAll(`[data-course="${course.id}"] [data-join]`)
        .forEach((el) => (el.innerHTML = joinButton(course)));
    pending.add(course.id);
    course.enrollment_status = "pending";
    refresh();
    try {
      const result = await enrollInCourse(course.id);
      course.enrollment_status = result.status;
      toast("Request sent to your teacher.");
    } catch (err) {
      course.enrollment_status = old;
      showError(err);
    } finally {
      pending.delete(course.id);
      refresh();
    }
  });
}

async function dashboard() {
  const classrooms = Promise.all([fetchStudentClassrooms(), fetchStudentCourses()]).then(
    ([courses, publicCourses]) => {
      const enrolled = courses.filter((c) => c.is_enrolled);
      $("stat-enrolled-courses").textContent = enrolled.length;
      sidebarCourses(enrolled, "student");
      const open = !enrolled.length && publicCourses.length;
      $("my-classes").textContent = open
        ? "Open courses"
        : enrolled.length
          ? "My classrooms"
          : "Explore classrooms";
      $("browse-all").href = open ? "courses.html" : "classrooms.html";
      $("enrolled-courses-list").innerHTML =
        (open ? publicCourses : enrolled.length ? enrolled : courses)
          .slice(0, 3)
          .map(courseCard)
          .join("") || empty("No classrooms yet", "Join with a code from your teacher.");
      enrollmentActions(courses);
      return courses;
    },
  );
  const recent = fetchStudentProfile().then(({ history: items }) => {
    $("recent-practice").innerHTML =
      items
        .slice(0, 5)
        .map(
          (
            item,
          ) => `<a class="status-row" href="${item.result_url}"><div><strong>${esc(item.title)}</strong><p>${esc(item.course_title)} · ${date(item.date)}</p></div>
     <b>${item.status !== "in_progress" ? pct(item.percentage) : "Resume"}</b>${icon("chevron-right")}</a>`,
        )
        .join("") || empty("No quizzes yet", "Your recent scores will appear here.", "history");
    return items.find((i) => i.status === "in_progress");
  });
  const [courses, resume, progress] = await Promise.all([classrooms, recent, fetchStudentProgress()]);
  $("stat-overall-mastery").textContent = mastery(progress.overall_mastery);
  $("stat-total-attempts").textContent = progress.total_attempts;
  $("stat-accuracy").textContent = pct(progress.accuracy_percentage);
  const rec = progress.top_recommendation;
  const waiting = courses.some((c) => c.enrollment_status === "pending");
  const next = resume || rec;
  const title =
    next?.topic_title ||
    next?.title ||
    (waiting
      ? "Request sent"
      : courses.some((c) => c.is_enrolled)
        ? "Explore your classrooms"
        : "Join your first classroom");
  const detail = next
    ? next.course_title
    : waiting
      ? "Your teacher needs to approve your request before you start."
      : "Choose a classroom to find practice topics and question sets.";
  const action = resume
    ? `<a href="${resume.result_url}" class="btn primary">${icon("play")} Resume quiz</a>`
    : rec
      ? practice(rec.topic_id, "Start practice", true)
      : `<a href="classrooms.html" class="btn primary">Browse classrooms ${icon("arrow-right")}</a>`;
  $("recommendation-box").innerHTML =
    `<div class="next-copy"><span class="kicker">${icon("target")}${resume ? "Continue practice" : rec ? "Suggested practice" : "Get started"}</span>
   <h2>${esc(title)}</h2><p>${esc(detail)}${!resume && rec ? " · " + esc(rec.recommended_difficulty) : ""}</p>${action}</div>
   <img src="/assets/study.webp" width="1536" height="1024" alt="">`;
  const all = progress.all_topics;
  $("topic-mastery-list").innerHTML =
    all
      .map(
        (
          t,
        ) => `<div class="mastery"><div class="between"><strong>${esc(t.topic_title)}</strong><span>${t.total_attempts ? mastery(t.mastery_probability) : "New"}</span></div>
     <p>${esc(t.course_title)} ${t.total_attempts ? `· ${t.correct_attempts}/${t.total_attempts} correct` : ""}</p>
     <progress max="1" value="${t.total_attempts ? t.mastery_probability : 0}" aria-label="Estimated mastery"></progress></div>`,
      )
      .join("") || empty("No topics to track yet", "Choose a course to start practicing.", "target");
  if (all.length > 6) {
    const toggle = document.createElement("button");
    toggle.className = "btn plain btn-sm";
    toggle.setAttribute("aria-controls", "topic-mastery-list");
    const display = (expanded) => {
      [...$("topic-mastery-list").children].slice(6).forEach((row) => (row.hidden = !expanded));
      toggle.textContent = expanded ? "Show fewer topics" : `Show all ${all.length} topics`;
      toggle.setAttribute("aria-expanded", String(expanded));
    };
    display(false);
    toggle.onclick = () => display(toggle.getAttribute("aria-expanded") !== "true");
    $("weak-strong-summary").after(toggle);
  }
  if (all.length)
    $("weak-strong-summary").textContent =
      `${progress.weak_topics.length} to revisit · ${progress.strong_topics.length} strong · ${progress.unattempted_topics.length} new`;
}
async function browse() {
  const open = document.body.dataset.page === "courses";
  const courses = await (open ? fetchStudentCourses() : fetchStudentClassrooms());
  if (!open) enrollmentActions(courses);
  sidebarCourses(
    courses.filter((c) => c.is_enrolled),
    "student",
  );
  const grid = $("all-courses-grid"),
    input = $("search-courses-input"),
    status = $("course-filter");
  const cards = new Map();
  function display() {
    const query = input.value.trim().toLowerCase();
    for (const c of courses) {
      if (!cards.has(c.id)) {
        grid.insertAdjacentHTML("beforeend", courseCard(c));
        cards.set(c.id, grid.lastElementChild);
      }
      const available = status?.value === "none" && c.enrollment_status === "rejected";
      cards.get(c.id).hidden =
        (!available && status?.value && status.value !== c.enrollment_status) ||
        ![c.title, c.teacher_name, c.description, c.class_code].join(" ").toLowerCase().includes(query);
    }
    $("no-courses").hidden = [...cards.values()].some((c) => !c.hidden);
  }
  const message = courses.length ? "No matches" : open ? "No open courses yet" : "No classrooms yet";
  grid.innerHTML = `<div id="no-courses">${empty(message, courses.length ? "Try another search." : open ? "Published courses will appear here." : "Have a code? Join a classroom above.", "search")}</div>`;
  input.oninput = display;
  if (status) status.onchange = display;
  display();
  if (open) return;
  $("join-code-form").onsubmit = async (e) => {
    e.preventDefault();
    const code = $("join-code-input").value.trim().toUpperCase();
    if (!code) return;
    const btn = e.target.querySelector("button");
    btn.disabled = true;
    btn.textContent = "Sending request…";
    $("join-error").hidden = true;
    try {
      const r = await joinClassroomByCode(code);
      const course = courses.find((c) => c.id === r.course_id);
      if (course) {
        course.enrollment_status = r.status;
        cards.get(course.id).querySelector("[data-join]").innerHTML = joinButton(course);
        status.value = "";
        input.value = "";
        display();
      } else location.reload();
      $("join").close();
      e.target.reset();
      toast("Request sent to your teacher.");
    } catch (err) {
      $("join-error").hidden = false;
      $("join-error").textContent = err.message;
    } finally {
      btn.disabled = false;
      btn.textContent = "Send request";
    }
  };
}

function practice(id, label = "Practice", primary = false, disabled = false) {
  return `<button data-topic="${id}" class="btn ${primary ? "primary" : "btn-sm"}" ${disabled ? "disabled" : ""}>${icon("play")}${label}</button>`;
}

async function classroom() {
  const id = Number(param("id"));
  if (!id) return location.replace("courses.html");
  const course = await fetchStudentCourseDetail(id);
  $("course-title").textContent = course.title;
  $("course-code-badge").textContent = course.class_code;
  $("course-code-badge").hidden = !course.class_code;
  detailNav(course);
  classroomId = course.is_public ? null : id;
  const approved = course.is_public || course.is_enrolled;
  const label = course.is_public ? "Self-study" : "Enrolled";
  const source = (item) =>
    course.assigned_courses[item.course_id] ? esc(course.assigned_courses[item.course_id]) + " · " : "";
  $("course-info").innerHTML = `<div class="status-row" data-course="${id}">${courseIcon(course.title)}
  <div><strong>${esc(course.teacher_name)}</strong><p>${esc(course.description)}</p>
  ${course.is_public ? "" : approved ? "<p>Work started here is shared with your teacher.</p>" : "<p>Your teacher must approve your request before you can start.</p>"}</div>
  <div data-join>${approved ? `<span class="badge">${label}</span>` : joinButton(course)}</div></div>`;
  if (!approved) {
    enrollmentActions([course]);
    return;
  }
  $("course-content").hidden = false;
  const loaders = {
    sets: async () => {
      const sets = await fetchStudentQuestionSets(id);
      $("sets").innerHTML =
        sets
          .map((s) => {
            const resume = s.latest_status === "in_progress";
            return `<article class="status-row"><span class="tile">${icon("clipboard-list")}</span><div>
          <h3>${esc(s.title)}</h3><p>${s.course_id !== id ? esc(s.course_title) + " · " : ""}${s.question_count} questions · ${s.total_marks} marks${s.best_marks != null ? ` · Best ${s.best_marks}/${s.total_marks} (${s.best_percentage}%)` : ""}</p>
          ${s.description ? `<p>${esc(s.description)}</p>` : ""}</div><div class="actions">
          ${s.latest_submission_id ? `<a href="assessment.html?submission_id=${s.latest_submission_id}" class="btn btn-sm">${resume ? "Resume" : "View result"}</a>` : ""}
          ${resume ? "" : `<button class="btn btn-sm" data-set="${s.id}">${s.attempts_count ? "Try again" : "Start set"} ${icon("arrow-right")}</button>`}</div></article>`;
          })
          .join("") ||
        empty(
          "No question sets yet",
          "Your teacher’s published sets will appear here.",
          "clipboard-list",
        );
    },
    topics: async () => {
      const progress = await fetchStudentProgress();
      const byTopic = new Map(progress.all_topics.map((t) => [t.topic_id, t]));
      $("topics").innerHTML =
        course.topics
          .map((t) => {
            const p = byTopic.get(t.id);
            return `<article class="status-row"><span class="tile">${icon("book-open")}</span><div><h3>${esc(t.title)}</h3>
        <p>${source(t)}${t.question_count} questions · ${p?.total_attempts ? mastery(p.mastery_probability) + " mastery · " + esc(p.recommended_difficulty) : "Starts easy"}</p>
        ${t.description ? `<p>${esc(t.description)}</p>` : ""}</div>${practice(t.id, "Practice", false, !t.question_count)}</article>`;
          })
          .join("") || empty("No practice topics yet");
    },
  };
  const loaded = new Set();
  tabs("tabs", (tab) => {
    if (loaded.has(tab)) return;
    loaded.add(tab);
    loaders[tab]().catch((err) => {
      loaded.delete(tab);
      $(tab).innerHTML = empty("Couldn’t load this section", "Select the tab to retry.");
      showError(err);
    });
  });
}
async function profile() {
  const prof = await fetchStudentProfile();
  $("profile-name").textContent = prof.full_name;
  $("profile-avatar").textContent = initials(prof.full_name);
  $("profile-meta").textContent = prof.email + " · Joined " + date(prof.created_at);
  $("prof-approved").textContent = prof.approved_classrooms_count;
  $("prof-pending").textContent = prof.pending_requests_count;
  $("prof-sets").textContent = prof.total_sets_attempted;
  $("prof-marks").textContent = prof.total_marks_possible
    ? prof.total_marks_earned + " / " + prof.total_marks_possible
    : "—";
  $("prof-avg").textContent = pct(prof.average_percentage);
  const filter = $("marks-filter");
  function render() {
    $("profile-history-body").innerHTML =
      prof.history
        .filter((i) => !filter.value || (i.kind === "question_set" ? "sets" : "quiz") === filter.value)
        .map((i) => {
          const set = i.kind === "question_set";
          const complete = ["submitted", "completed"].includes(i.status);
          const href = set
            ? "assessment.html?submission_id=" + i.record_id
            : (complete ? "results" : "quiz") + ".html?session_id=" + i.record_id;
          return `<tr><td><strong>${esc(i.title)}</strong><p>${scopeLabel(i)} · ${esc(i.course_title)}</p></td><td>${set ? "Question set" : "Practice"}</td><td>${complete ? i.marks_obtained + " / " + i.total_marks_possible : "—"}</td><td>${complete ? pct(i.percentage) : "In progress"}</td><td>${date(i.date)}</td><td><a class="btn btn-sm" href="${href}">${complete ? "View" : "Resume"}</a></td></tr>`;
        })
        .join("") ||
      `<tr><td colspan="6">${empty("No attempts yet", "Completed work and scores will appear here.", "award")}</td></tr>`;
  }
  filter.onchange = render;
  render();
}
async function historyPage() {
  const { history: items } = await fetchStudentProfile();
  $("history-table-body").innerHTML =
    items
      .map((i) => {
        const done = i.status !== "in_progress";
        return `<tr><td><strong>${esc(i.title)}</strong><p>${scopeLabel(i)} · ${esc(i.course_title)}</p></td>
      <td>${done ? i.marks_obtained + "/" + i.total_marks_possible + " · " + pct(i.percentage) : "—"}</td><td>${date(i.date)}</td>
      <td><span class="badge ${done ? "badge-success" : "badge-warning"}">${done ? "Completed" : "In progress"}</span></td>
      <td><a class="btn btn-sm" href="${i.result_url}">${done ? "Results" : "Resume"}</a></td></tr>`;
      })
      .join("") ||
    `<tr><td colspan="5">${empty("No attempts yet", "Start with an open course.", "history")}</td></tr>`;
}

// Resume an unfinished set first, then offer the next unattempted unit.
// Courses without published sets can still offer adaptive topic practice.
async function startCourse(id) {
  const sets = await fetchStudentQuestionSets(id);
  const resume = sets.find((s) => s.latest_status === "in_progress");
  if (resume) return { submission_id: resume.latest_submission_id };
  const next =
    sets.find((s) => !s.attempts_count && s.question_count) || sets.find((s) => s.question_count);
  if (next) return startQuestionSet(next.id);
  const course = await fetchStudentCourseDetail(id);
  const topic = course.topics.find((t) => t.question_count);
  if (topic) return startQuizSession(topic.id);
  throw new Error("There are no practice questions in this course yet.");
}

workspace("student", (page) => {
  document.addEventListener("click", async (e) => {
    const button = e.target.closest("[data-topic],[data-set],[data-start]");
    if (!button || button.disabled) return;
    const topic = button.dataset.topic;
    const original = button.innerHTML;
    button.disabled = true;
    button.textContent = "Opening…";
    try {
      const data = button.dataset.start
        ? await startCourse(button.dataset.start)
        : topic
          ? await startQuizSession(Number(topic), classroomId)
          : await startQuestionSet(button.dataset.set, classroomId);
      location.href = data.session_id
        ? `quiz.html?session_id=${data.session_id}`
        : `assessment.html?submission_id=${data.submission_id}`;
    } catch (err) {
      button.disabled = false;
      button.innerHTML = original;
      showError(err);
    }
  });
  return {
    dashboard,
    courses: browse,
    classrooms: browse,
    course: classroom,
    profile,
    history: historyPage,
  }[page]();
});
