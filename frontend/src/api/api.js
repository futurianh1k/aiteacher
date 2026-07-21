import client from "./client";

// Auth
export const login = (email, password) => client.post("/auth/login", { email, password });
export const register = (payload) => client.post("/auth/register", payload);
export const me = () => client.get("/auth/me");

// Projects
export const listProjects = () => client.get("/projects");
export const createProject = (payload) => client.post("/projects", payload);
export const getProject = (id) => client.get(`/projects/${id}`);

// Materials / Jobs
export const listMaterials = (projectId) => client.get(`/projects/${projectId}/materials`);
export const uploadMaterial = (projectId, file, onProgress) => {
  const form = new FormData();
  form.append("file", file);
  return client.post(`/projects/${projectId}/materials`, form, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: onProgress,
  });
};
export const getJob = (jobId) => client.get(`/jobs/${jobId}`);

// RAG
export const ragSearch = (payload) => client.post("/rag/search", payload);

// Questions
export const listQuestions = (projectId) => client.get(`/projects/${projectId}/questions`);
export const generateQuestions = (payload) => client.post("/questions/generate", payload);
export const generatePracticeScenario = (payload) => client.post("/practice-scenarios/generate", payload);
export const generateEvaluationSet = (payload) => client.post("/evaluation-sets/generate", payload);
export const verifyQuestion = (id) => client.post(`/questions/${id}/verify`);
export const patchQuestion = (id, payload) => client.patch(`/questions/${id}`, payload);

// Export
export const exportDocx = (payload) => client.post("/exports/docx", payload);

// Students
export const enrollStudent = (projectId) => client.post("/students/enroll", { project_id: projectId });
export const submitAnswer = (payload) => client.post("/answers", payload);
export const errorAnalysis = (answerId) => client.post(`/answers/${answerId}/error-analysis`);
export const myHistory = (projectId) => client.get("/students/me/history", { params: { project_id: projectId } });
export const getCoaching = (answerId) => client.post(`/feedback/${answerId}/coaching`);
export const getRecommendation = (payload) => client.post("/recommendations/adaptive", payload);

// Admin
export const listAgentRuns = (params) => client.get("/admin/agent-runs", { params });
export const retryJob = (jobId, reason) => client.post(`/admin/jobs/${jobId}/retry`, { reason });
