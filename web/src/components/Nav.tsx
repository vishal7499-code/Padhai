import Link from "next/link";

type Page = "ask" | "quiz" | "progress";

// Top links shared by all pages
export default function Nav({ active }: { active: Page }) {
  const item = (href: string, label: string, key: Page) => (
    <Link
      href={href}
      className={`rounded-full px-3 py-1.5 text-sm font-semibold ${
        active === key ? "bg-teal-700 text-white" : "text-slate-600 hover:bg-slate-100"
      }`}
    >
      {label}
    </Link>
  );
  return (
    <nav className="flex flex-wrap items-center justify-between gap-2 py-4">
      <Link href="/" className="text-2xl font-bold text-slate-900">
        PadhAI 📚
      </Link>
      <div className="flex gap-1">
        {item("/", "💬 Ask", "ask")}
        {item("/quiz", "📝 Quiz", "quiz")}
        {item("/progress", "📈 Progress", "progress")}
      </div>
    </nav>
  );
}
