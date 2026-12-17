"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Nav from "@/components/Nav";
import { getProgress, makePlan, type PlanLanguage, type PlanResponse, type ProgressItem } from "@/lib/api";
import { getStudentKey } from "@/lib/student";

const percent = (score: number, total: number) => (total ? Math.round((score / total) * 100) : 0);

export default function ProgressPage() {
  const [items, setItems] = useState<ProgressItem[] | null>(null);
  const [error, setError] = useState("");
  const [language, setLanguage] = useState<PlanLanguage>("Hinglish");
  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [planning, setPlanning] = useState(false);
  const [planError, setPlanError] = useState("");

  async function createPlan() {
    setPlanning(true);
    setPlanError("");
    setPlan(null);
    try {
      setPlan(await makePlan(getStudentKey(), language));
    } catch (err) {
      setPlanError((err as Error).message);
    } finally {
      setPlanning(false);
    }
  }

  useEffect(() => {
    getProgress(getStudentKey())
      .then(setItems)
      .catch((err: Error) => setError(err.message));
  }, []);

  const totalScore = items?.reduce((s, a) => s + a.score, 0) ?? 0;
  const totalQuestions = items?.reduce((s, a) => s + a.total, 0) ?? 0;

  // Topics where the student scored below 60% at least once
  const weakTopics = [...new Set((items ?? []).filter((a) => percent(a.score, a.total) < 60).map((a) => a.topic))];

  return (
    <main className="mx-auto max-w-2xl px-4 pb-16">
      <Nav active="progress" />

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-red-700">❌ {error}</p>}
      {!items && !error && <p className="text-slate-500">Loading your progress…</p>}

      {items && items.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center">
          <p className="mb-3 text-slate-600">No quizzes yet. Take your first quiz to see your progress here.</p>
          <Link href="/quiz" className="rounded-xl bg-teal-700 px-5 py-2 font-semibold text-white">
            📝 Take a quiz
          </Link>
        </div>
      )}

      {items && items.length > 0 && (
        <>
          <div className="grid grid-cols-3 gap-3">
            <div className="rounded-2xl bg-white p-4 text-center shadow-sm">
              <p className="text-3xl font-bold text-slate-900">{items.length}</p>
              <p className="text-sm text-slate-500">Quizzes</p>
            </div>
            <div className="rounded-2xl bg-white p-4 text-center shadow-sm">
              <p className="text-3xl font-bold text-slate-900">{percent(totalScore, totalQuestions)}%</p>
              <p className="text-sm text-slate-500">Average</p>
            </div>
            <div className="rounded-2xl bg-white p-4 text-center shadow-sm">
              <p className="text-3xl font-bold text-slate-900">{weakTopics.length}</p>
              <p className="text-sm text-slate-500">Weak topics</p>
            </div>
          </div>

          {weakTopics.length > 0 && (
            <div className="mt-4 rounded-2xl bg-amber-50 p-4">
              <p className="font-semibold text-amber-900">Revise these topics:</p>
              <p className="text-amber-800">{weakTopics.join(", ")}</p>
            </div>
          )}

          <div className="mt-6 rounded-2xl border border-teal-200 bg-teal-50 p-4">
            <p className="font-semibold text-teal-900">✨ AI study planner</p>
            <p className="mb-3 text-sm text-teal-800">PadhAI checks your quiz results, finds the right pages in your notes and plans your week.</p>
            <div className="flex flex-wrap gap-2">
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as PlanLanguage)}
                className="rounded-xl border border-teal-300 bg-white px-3 py-2"
                aria-label="Plan language"
              >
                <option>Hinglish</option>
                <option>English</option>
                <option>Hindi</option>
              </select>
              <button
                onClick={createPlan}
                disabled={planning}
                className="rounded-xl bg-teal-700 px-5 py-2 font-semibold text-white disabled:opacity-50"
              >
                {planning ? "Planning… (10–30 s)" : "Make my study plan"}
              </button>
            </div>
            {planError && <p className="mt-3 text-red-700">❌ {planError}</p>}
          </div>

          {plan && (
            <section className="mt-4 space-y-3">
              <ul className="space-y-1 text-sm text-slate-500">
                {plan.steps.map((s, i) => (
                  <li key={i}>✔ {s}</li>
                ))}
              </ul>
              {plan.message && <p className="rounded-xl bg-amber-50 p-3 text-amber-900">{plan.message}</p>}
              {plan.plan && (
                <>
                  <p className="rounded-xl bg-white p-4 text-slate-800 shadow-sm">{plan.plan.summary}</p>
                  {plan.plan.days.map((d) => (
                    <div key={d.day} className="rounded-xl border border-slate-200 bg-white p-4">
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <p className="font-semibold text-slate-900">
                          {d.day}: {d.focus}
                        </p>
                        {d.pages.length > 0 && <span className="text-sm text-slate-500">📄 Page {d.pages.join(", ")}</span>}
                      </div>
                      <ul className="mt-2 list-disc space-y-1 pl-5 text-slate-700">
                        {d.tasks.map((t, i) => (
                          <li key={i}>{t}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </>
              )}
            </section>
          )}

          <h2 className="mb-2 mt-6 font-semibold text-slate-800">Recent quizzes</h2>
          <div className="space-y-2">
            {items.map((a, i) => {
              const p = percent(a.score, a.total);
              return (
                <div key={i} className="rounded-xl border border-slate-200 bg-white p-3">
                  <div className="flex items-center justify-between">
                    <p className="font-semibold text-slate-900">{a.topic}</p>
                    <span
                      className={`rounded-full px-2 py-0.5 text-sm font-semibold ${
                        p >= 80 ? "bg-green-100 text-green-800" : p >= 60 ? "bg-amber-100 text-amber-800" : "bg-red-100 text-red-800"
                      }`}
                    >
                      {a.score}/{a.total}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-slate-500">
                    {new Date(a.date).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
                    {a.wrong_pages.length > 0 && <> · Revise page {a.wrong_pages.join(", ")}</>}
                  </p>
                </div>
              );
            })}
          </div>
        </>
      )}
    </main>
  );
}
