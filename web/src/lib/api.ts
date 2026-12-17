// Talks to the FastAPI backend.
export type Source = {
  number: number;
  document: string;
  page: number;
  score: number;
  text: string;
};

export type AskResponse = {
  answer: string;
  found: boolean;
  sources: Source[];
};

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function askQuestion(question: string, course?: string): Promise<AskResponse> {
  const res = await fetch(`${API}/api/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, course: course || null }),
  });
  if (!res.ok) {
    let message = `Server error ${res.status}`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      // keep the simple message
    }
    throw new Error(message);
  }
  return res.json() as Promise<AskResponse>;
}

// ---------- Quiz ----------
export type QuizQuestion = {
  question: string;
  options: string[];
};

export type QuizResponse = {
  quiz_id: number | null;
  topic: string;
  questions: QuizQuestion[];
  message: string;
};

export type QuestionResult = {
  question: string;
  picked: number | null;
  correct: number;
  is_correct: boolean;
  explanation: string;
  page: number;
};

export type SubmitResponse = {
  score: number;
  total: number;
  results: QuestionResult[];
};

export type ProgressItem = {
  topic: string;
  score: number;
  total: number;
  date: string;
  wrong_pages: number[];
};

// Shared fetch helper: JSON in, JSON out, readable error messages
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let message = `Server error ${res.status}`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      // keep the simple message
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export function makeQuiz(topic: string, count: number) {
  return request<QuizResponse>("/api/quiz", { method: "POST", body: JSON.stringify({ topic, count }) });
}

export function submitQuiz(quizId: number, studentKey: string, answers: (number | null)[]) {
  return request<SubmitResponse>(`/api/quiz/${quizId}/submit`, {
    method: "POST",
    body: JSON.stringify({ student_key: studentKey, answers }),
  });
}

export function getProgress(studentKey: string) {
  return request<ProgressItem[]>(`/api/progress/${encodeURIComponent(studentKey)}`);
}

// ---------- Study plan ----------
export type PlanDay = { day: string; focus: string; pages: number[]; tasks: string[] };
export type StudyPlan = { summary: string; weak_topics: string[]; days: PlanDay[] };
export type PlanResponse = { plan: StudyPlan | null; steps: string[]; message: string };
export type PlanLanguage = "English" | "Hinglish" | "Hindi";

export function makePlan(studentKey: string, language: PlanLanguage) {
  return request<PlanResponse>("/api/plan", {
    method: "POST",
    body: JSON.stringify({ student_key: studentKey, language }),
  });
}
