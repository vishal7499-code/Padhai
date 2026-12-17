import Link from "next/link";

// Top links shared by all pages
export default function Nav({ active }: { active: "ask" | "quiz" }) {
  const item = (href: string, label: string, key: "ask" | "quiz") => (
    <Link
      href={href}
      className={`rounded-full px-4 py-1.5 text-sm font-semibold ${
        active === key ? "bg-teal-700 text-white" : "text-slate-600 hover:bg-slate-100"
      }`}
    >
      {label}
    </Link>
  );
  return (
    <nav className="flex items-center justify-between py-4">
      <Link href="/" className="text-2xl font-bold text-slate-900">
        PadhAI 📚
      </Link>
      <div className="flex gap-1">
        {item("/", "💬 Ask", "ask")}
        {item("/quiz", "📝 Quiz", "quiz")}
      </div>
    </nav>
  );
}