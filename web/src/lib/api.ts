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