"use client";

import { useEffect, useState } from "react";

type DbHealth = { database: string; postgres: string; pgvector: string | null };

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export default function Home() {
  const [health, setHealth] = useState<DbHealth | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${API}/api/health/db`)
      .then((res) => {
        if (!res.ok) throw new Error(`Server error ${res.status}`);
        return res.json() as Promise<DbHealth>;
      })
      .then(setHealth)
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="text-4xl font-bold">PadhAI 📚</h1>
      <p className="mt-2 text-gray-600">AI study buddy for ACME Computer Institute students</p>

      <div className="mt-8 rounded-xl border p-4">
        {error && <p className="text-red-600">❌ Cannot reach the server: {error}</p>}
        {!error && !health && <p>Checking server…</p>}
        {health && (
          <ul className="space-y-1">
            <li>✅ API: connected</li>
            <li>✅ PostgreSQL: {health.postgres}</li>
            <li>✅ pgvector: {health.pgvector}</li>
          </ul>
        )}
      </div>
    </main>
  );
}