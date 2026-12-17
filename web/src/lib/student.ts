// Anonymous student ID, kept in this browser (until real login is added).
const KEY = "padhai-student-key";

export function getStudentKey(): string {
  try {
    let key = localStorage.getItem(KEY);
    if (!key) {
      key = crypto.randomUUID();
      localStorage.setItem(KEY, key);
    }
    return key;
  } catch {
    // Private mode or storage blocked: use a temporary ID for this visit
    return `temp-${Math.random().toString(36).slice(2, 12)}`;
  }
}
