"use client";

import { FormEvent, useState } from "react";
import Nav from "@/components/Nav";
import { makeQuiz, type QuizQuestion } from "@/lib/api";

const TOPICS = ["Word 365 new features", "Copilot", "Office 2013", "Excel naye functions"];
const LETTERS = ["A", "B", "C", "D"];

export default function QuizPage() {
  const [topic, setTopic] = useState("");
  const [count, setCount] = useState(5);
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function start(t: string) {
    const chosen = t.trim();
    if (chosen.length < 2 || loading) return;
    setTopic(chosen);
    setLoading(true);
    setError("");
    setQuestions([]);
    setSubmitted(false);
    try {
      const res = await makeQuiz(chosen, count);
      if (res.questions.length === 0) setError(res.message || "Could not make a quiz on this topic.");
      setQuestions(res.questions);
      setAnswers(res.questions.map(() => null));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    start(topic);
  }

  function choose(q: number, option: number) {
    if (submitted) return;
    setAnswers((a) => a.map((v, i) => (i === q ? option : v)));
  }

  const answered = answers.filter((a) => a !== null).length;
  const score = questions.reduce((s, q, i) => s + (answers[i] === q.correct ? 1 : 0), 0);

  return (
    <main className="mx-auto max-w-2xl px-4 pb-16">
      <Nav active="quiz" />

      <form onSubmit={onSubmit} className="rounded-2xl border border-slate-200 bg-white p-4">
        <label className="mb-2 block font-semibold text-slate-800">Quiz topic</label>
        <div className="flex flex-wrap gap-2">
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            maxLength={100}
            placeholder="e.g. Word 365 new features"
            className="min-w-0 flex-1 rounded-xl border border-slate-300 px-4 py-2 outline-none focus:border-teal-600"
          />
          <select
            value={count}
            onChange={(e) => setCount(Number(e.target.value))}
            className="rounded-xl border border-slate-300 px-3 py-2"
            aria-label="Number of questions"
          >
            {[3, 5, 10].map((n) => (
              <option key={n} value={n}>
                {n} questions
              </option>
            ))}
          </select>
          <button
            disabled={loading || topic.trim().length < 2}
            className="rounded-xl bg-teal-700 px-5 py-2 font-semibold text-white disabled:opacity-50"
          >
            {loading ? "Making…" : "Start"}
          </button>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {TOPICS.map((t) => (
            <button
              type="button"
              key={t}
              onClick={() => start(t)}
              className="rounded-full border border-slate-300 px-3 py-1 text-sm hover:bg-slate-50"
            >
              {t}
            </button>
          ))}
        </div>
      </form>

      {loading && <p className="mt-6 text-slate-500">Making questions from your notes… (5–15 seconds)</p>}
      {error && <p className="mt-6 rounded-xl bg-red-50 px-4 py-3 text-red-700">❌ {error}</p>}

      {questions.length > 0 && (
        <section className="mt-6 space-y-4">
          {submitted && (
            <div className="rounded-2xl bg-teal-700 p-5 text-center text-white">
              <p className="text-sm uppercase tracking-wide">Your score</p>
              <p className="text-4xl font-bold">
                {score} / {questions.length}
              </p>
              <p className="mt-1">
                {score === questions.length ? "Excellent! 🎉" : score >= questions.length / 2 ? "Good work! Revise the red ones. 👍" : "Keep practising. Read the pages shown below. 📖"}
              </p>
            </div>
          )}

          {questions.map((q, qi) => (
            <div key={qi} className="rounded-2xl border border-slate-200 bg-white p-4">
              <p className="mb-3 font-semibold text-slate-900">
                {qi + 1}. {q.question}
              </p>
              <div className="space-y-2">
                {q.options.map((opt, oi) => {
                  const picked = answers[qi] === oi;
                  let style = picked ? "border-teal-600 bg-teal-50" : "border-slate-200 hover:bg-slate-50";
                  if (submitted && oi === q.correct) style = "border-green-600 bg-green-50";
                  else if (submitted && picked) style = "border-red-500 bg-red-50";
                  return (
                    <button
                      type="button"
                      key={oi}
                      onClick={() => choose(qi, oi)}
                      disabled={submitted}
                      className={`flex w-full items-center gap-3 rounded-xl border px-3 py-2 text-left ${style}`}
                    >
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-200 text-xs font-bold">
                        {LETTERS[oi]}
                      </span>
                      {opt}
                    </button>
                  );
                })}
              </div>
              {submitted && (
                <p className="mt-3 text-sm text-slate-600">
                  {answers[qi] === q.correct ? "✅ " : "❌ "}
                  {q.explanation} <span className="text-slate-400">(📄 Page {q.page})</span>
                </p>
              )}
            </div>
          ))}

          {!submitted ? (
            <button
              onClick={() => setSubmitted(true)}
              disabled={answered < questions.length}
              className="w-full rounded-xl bg-teal-700 py-3 font-semibold text-white disabled:opacity-50"
            >
              {answered < questions.length ? `Answer all questions (${answered}/${questions.length})` : "Submit"}
            </button>
          ) : (
            <button onClick={() => start(topic)} className="w-full rounded-xl border border-teal-700 py-3 font-semibold text-teal-700">
              New quiz on the same topic
            </button>
          )}
        </section>
      )}
    </main>
  );
}