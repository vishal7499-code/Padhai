"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { askQuestion, type Source } from "@/lib/api";

type Message =
  | { role: "student"; text: string }
  | { role: "padhai"; text: string; found: boolean; sources: Source[] }
  | { role: "error"; text: string };

const SUGGESTIONS = ["Copilot kya hai?", "Word 365 me naya kya hai?", "Office 2013 ki features batao"];

// Shows [1] or [1, 2] in the answer as small coloured badges
function AnswerText({ text }: { text: string }) {
  const parts = text.split(/(\[\d+(?:,\s*\d+)*\])/g);
  return (
    <p className="whitespace-pre-wrap leading-relaxed">
      {parts.map((part, i) =>
        /^\[\d/.test(part) ? (
          <span key={i} className="mx-0.5 rounded bg-amber-100 px-1 text-xs font-semibold text-amber-800">
            {part}
          </span>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </p>
  );
}

function SourceList({ sources }: { sources: Source[] }) {
  if (sources.length === 0) return null;
  return (
    <div className="mt-3 space-y-2">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">From your notes</p>
      {sources.map((s) => (
        <details key={s.number} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
          <summary className="cursor-pointer">
            <span className="mr-2 rounded bg-amber-100 px-1 text-xs font-semibold text-amber-800">[{s.number}]</span>
            📄 Page {s.page} · {s.document}
          </summary>
          <p className="mt-2 text-slate-600">{s.text}…</p>
        </details>
      ))}
    </div>
  );
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function ask(question: string) {
    const q = question.trim();
    if (q.length < 2 || loading) return;
    setInput("");
    setMessages((m) => [...m, { role: "student", text: q }]);
    setLoading(true);
    try {
      const res = await askQuestion(q);
      setMessages((m) => [...m, { role: "padhai", text: res.answer, found: res.found, sources: res.sources }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "error", text: (err as Error).message || "Something went wrong" }]);
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    ask(input);
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col px-4">
      <header className="py-6">
        <h1 className="text-3xl font-bold text-slate-900">PadhAI 📚</h1>
        <p className="text-slate-600">Ask anything from your ACME notes, in Hindi or English.</p>
      </header>

      <section className="flex-1 space-y-4 pb-4">
        {messages.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center">
            <p className="mb-3 text-slate-600">Try a question:</p>
            <div className="flex flex-wrap justify-center gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => ask(s)}
                  className="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm hover:bg-slate-50"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) =>
          m.role === "student" ? (
            <div key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-teal-700 px-4 py-2 text-white">
              {m.text}
            </div>
          ) : m.role === "padhai" ? (
            <div key={i} className="max-w-[95%] rounded-2xl rounded-bl-sm bg-slate-100 px-4 py-3 text-slate-900">
              <AnswerText text={m.text} />
              <SourceList sources={m.sources} />
            </div>
          ) : (
            <div key={i} className="rounded-xl bg-red-50 px-4 py-2 text-red-700">
              ❌ {m.text}
            </div>
          )
        )}

        {loading && <div className="w-fit rounded-2xl bg-slate-100 px-4 py-2 text-slate-500">Searching your notes…</div>}
        <div ref={bottomRef} />
      </section>

      <form onSubmit={onSubmit} className="sticky bottom-0 flex gap-2 border-t border-slate-200 bg-white py-4">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={300}
          placeholder="Type your question…"
          className="flex-1 rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-teal-600"
        />
        <button
          disabled={loading || input.trim().length < 2}
          className="rounded-xl bg-teal-700 px-5 font-semibold text-white disabled:opacity-50"
        >
          Ask
        </button>
      </form>
    </main>
  );
}