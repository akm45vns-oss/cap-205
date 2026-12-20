/**
 * Adaptive Learning System — API Client Module
 * Handles Fetch API communication with the same-origin FastAPI backend,
 * including HTTP-only cookie credentials and CSRF double-submit headers.
 */

const API_BASE_URL = "/api";

function getCookie(name) {
  const prefix = `${name}=`;
  const parts = document.cookie ? document.cookie.split("; ") : [];
  for (const part of parts) {
    if (part.startsWith(prefix)) {
      return decodeURIComponent(part.slice(prefix.length));
    }
  }
  return null;
}

// Scope short-lived read caches to a freshly verified account. Never cache
// authentication, teacher rosters, question data or grading responses.
const cacheable = new Set([
  "/student/courses",
  "/student/classrooms",
  "/student/profile",
  "/student/progress",
  "/student/history",
  "/teacher/courses",
]);
const cacheKey = "als:reads:v2";
let account = null;
let generation = 0;
const pending = new Map();
const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("als:invalidate") : null;

function invalidate() {
  generation++;
  pending.clear();
  try {
    sessionStorage.removeItem(cacheKey);
  } catch {
    /* Storage may be disabled. */
  }
}
if (channel)
  channel.onmessage = (event) => {
    invalidate();
    if (account && event.data === "auth") location.reload();
  };
if (performance.getEntriesByType("navigation")[0]?.type === "reload") invalidate();

function snapshot() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(cacheKey));
    if (saved?.account === account && saved?.entries) return saved;
  } catch {
    /* Fall through to a fresh read. */
  }
  return { account, entries: {} };
}

function apiRequest(endpoint, options = {}) {
  if (options.method && options.method !== "GET") {
    invalidate();
    return request(endpoint, options).finally(() => {
      invalidate();
      channel?.postMessage(endpoint.startsWith("/auth/") ? "auth" : "changed");
    });
  }
  if (pending.has(endpoint)) return pending.get(endpoint);
  const cache = account && cacheable.has(endpoint);
  if (cache) {
    const hit = snapshot().entries[endpoint];
    if (hit && hit.until > Date.now()) return Promise.resolve(hit.data);
  }
  const version = generation;
  const work = request(endpoint, options)
    .then((data) => {
      if (endpoint === "/auth/me") account = data.role + ":" + data.id;
      if (cache && generation === version) {
        const state = snapshot();
        state.entries[endpoint] = { data, until: Date.now() + 20000 };
        try {
          sessionStorage.setItem(cacheKey, JSON.stringify(state));
        } catch {
          /* Quota */
        }
      }
      return data;
    })
    .finally(() => {
      if (pending.get(endpoint) === work) pending.delete(endpoint);
    });
  pending.set(endpoint, work);
  return work;
}

async function request(endpoint, options) {
  const url = `${API_BASE_URL}${endpoint}`;
  const method = (options.method || "GET").toUpperCase();
  const defaultHeaders = {
    Accept: "application/json",
  };

  if (options.body && !(options.body instanceof FormData)) {
    defaultHeaders["Content-Type"] = "application/json";
  }

  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrfToken = getCookie("csrf_token");
    if (csrfToken) {
      defaultHeaders["X-CSRF-Token"] = csrfToken;
    }
  }

  const response = await fetch(url, {
    credentials: "include",
    ...options,
    headers: {
      ...defaultHeaders,
      ...(options.headers || {}),
    },
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await response.json() : await response.text();

  if (!response.ok) {
    if (response.status === 401 || response.status === 403) invalidate();
    const message =
      typeof data === "object" && data !== null && data.detail
        ? Array.isArray(data.detail)
          ? data.detail.map((item) => item.msg || String(item)).join(", ")
          : data.detail
        : `Request failed with status ${response.status}`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return data;
}

/* System & Auth */
export const fetchSystemHealth = () => apiRequest("/health");
export const fetchModelSummary = () => apiRequest("/model-summary");
export const registerStudent = (payload) =>
  apiRequest("/auth/register/student", { method: "POST", body: JSON.stringify(payload) });
export const registerTeacher = (payload) =>
  apiRequest("/auth/register/teacher", { method: "POST", body: JSON.stringify(payload) });
export const loginUser = (payload) =>
  apiRequest("/auth/login", { method: "POST", body: JSON.stringify(payload) });
export const logoutUser = () => apiRequest("/auth/logout", { method: "POST" });
export const fetchCurrentUser = () => apiRequest("/auth/me");

/* Admin */
export const fetchAdminUsers = () => apiRequest("/admin/users");
export const updateUserStatus = (userId, isActive) =>
  apiRequest(`/admin/users/${userId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  });

/* Student */
export const fetchStudentCourses = (query = "") => {
  const q = query ? `?q=${encodeURIComponent(query)}` : "";
  return apiRequest(`/student/courses${q}`);
};
export const fetchStudentClassrooms = () => apiRequest("/student/classrooms");
export const enrollInCourse = (courseId) =>
  apiRequest(`/student/courses/${courseId}/request-enrollment`, { method: "POST" });
export const joinClassroomByCode = (classCode) =>
  apiRequest("/student/classrooms/join-by-code", {
    method: "POST",
    body: JSON.stringify({ class_code: classCode }),
  });
export const fetchStudentCourseDetail = (courseId) => apiRequest(`/student/courses/${courseId}`);
export const fetchStudentQuestionSets = (courseId) =>
  apiRequest(`/student/courses/${courseId}/question-sets`);
export const startQuestionSet = (setId, classroomId = null) =>
  apiRequest(
    `/student/question-sets/${setId}/start${classroomId ? "?classroom_id=" + classroomId : ""}`,
    { method: "POST" },
  );
export const fetchSubmission = (submissionId) => apiRequest(`/student/submissions/${submissionId}`);
export const submitQuestionSet = (submissionId, answers) =>
  apiRequest(`/student/submissions/${submissionId}/submit`, {
    method: "POST",
    body: JSON.stringify({ answers }),
  });
export const fetchStudentProfile = () => apiRequest("/student/profile");
export const fetchStudentHistory = () => apiRequest("/student/history");
export const fetchStudentProgress = () => apiRequest("/student/progress");

/* Quiz Engine */
export const startQuizSession = (topicId, classroomId = null) =>
  apiRequest("/quizzes/start", {
    method: "POST",
    body: JSON.stringify({ topic_id: topicId, classroom_id: classroomId }),
  });
export const fetchQuizSession = (sessionId) => apiRequest(`/quizzes/${sessionId}`);
export const submitQuizAnswer = (sessionId, payload) =>
  apiRequest(`/quizzes/${sessionId}/answer`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const fetchQuizResults = (sessionId) => apiRequest(`/quizzes/${sessionId}/results`);

/* Teacher */
export const fetchTeacherCourses = () => apiRequest("/teacher/courses");
export const createTeacherCourse = (payload) =>
  apiRequest("/teacher/courses", { method: "POST", body: JSON.stringify(payload) });
export const fetchTeacherCourseDetail = (courseId) => apiRequest(`/teacher/courses/${courseId}`);
export const updateTeacherCourse = (courseId, payload) =>
  apiRequest(`/teacher/courses/${courseId}`, { method: "PUT", body: JSON.stringify(payload) });
export const createTopic = (courseId, payload) =>
  apiRequest(`/teacher/courses/${courseId}/topics`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const updateTopic = (topicId, payload) =>
  apiRequest(`/teacher/topics/${topicId}`, { method: "PUT", body: JSON.stringify(payload) });
export const fetchTeacherQuestions = (courseId = null, topicId = null) => {
  const params = new URLSearchParams();
  if (courseId) params.set("course_id", courseId);
  if (topicId) params.set("topic_id", topicId);
  const qs = params.toString();
  return apiRequest(`/teacher/questions${qs ? `?${qs}` : ""}`);
};
export const createQuestion = (payload) =>
  apiRequest("/teacher/questions", { method: "POST", body: JSON.stringify(payload) });
export const updateQuestion = (questionId, payload) =>
  apiRequest(`/teacher/questions/${questionId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
export const deleteQuestion = (questionId) =>
  apiRequest(`/teacher/questions/${questionId}`, { method: "DELETE" });
export const fetchTeacherStudents = () => apiRequest("/teacher/students");
export const fetchAuthorTopics = () => apiRequest("/teacher/topics");
export const fetchAssignments = (id) => apiRequest(`/teacher/classrooms/${id}/assignments`);
export const setAssignment = (id, kind, item, assigned) =>
  apiRequest(`/teacher/classrooms/${id}/assignments/${kind}/${item}`, {
    method: assigned ? "PUT" : "DELETE",
  });
export const fetchTeacherAnalytics = () => apiRequest("/teacher/analytics");
export const fetchTeacherRiskOverview = () => apiRequest("/teacher/risk-overview");
export const predictOuladRisk = (features) =>
  apiRequest("/teacher/oulad-predict", {
    method: "POST",
    body: JSON.stringify(features),
  });
export const regenerateClassCode = (courseId) =>
  apiRequest(`/teacher/courses/${courseId}/regenerate-code`, { method: "POST" });
export const fetchClassroomEnrollments = (courseId, statusFilter = "") => {
  const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  return apiRequest(`/teacher/courses/${courseId}/enrollments${qs}`);
};
export const reviewEnrollment = (enrollmentId, status) =>
  apiRequest(`/teacher/enrollments/${enrollmentId}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
export const fetchTeacherQuestionSets = (courseId) =>
  apiRequest(`/teacher/courses/${courseId}/question-sets`);
export const createQuestionSet = (courseId, payload) =>
  apiRequest(`/teacher/courses/${courseId}/question-sets`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const fetchTeacherQuestionSetDetail = (setId) => apiRequest(`/teacher/question-sets/${setId}`);
export const updateQuestionSet = (setId, payload) =>
  apiRequest(`/teacher/question-sets/${setId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
export const publishQuestionSet = (setId, isPublished) =>
  apiRequest(`/teacher/question-sets/${setId}/publish`, {
    method: "PATCH",
    body: JSON.stringify({ is_published: isPublished }),
  });
export const addQuestionToSet = (setId, payload) =>
  apiRequest(`/teacher/question-sets/${setId}/questions`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const updateQuestionSetItem = (setId, itemId, payload) =>
  apiRequest(`/teacher/question-sets/${setId}/questions/${itemId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
export const removeQuestionSetItem = (setId, itemId) =>
  apiRequest(`/teacher/question-sets/${setId}/questions/${itemId}`, {
    method: "DELETE",
  });
export const fetchClassroomAnalytics = (courseId) =>
  apiRequest(`/teacher/courses/${courseId}/analytics`);
