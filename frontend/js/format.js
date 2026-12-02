// Display formats shared by several pages.

/** "2026-03-15" -> "15.03.2026" without time-zone shifts (date-only values have no zone). */
export function day(value) {
  return value ? value.slice(0, 10).split("-").reverse().join(".") : "—";
}

/** "15.03.2026 14:05" in the viewer's time — the same day.month.year order as day(), never the ambiguous "03/15/26". */
export function dateTime(value) {
  if (!value) return "—";
  const d = new Date(value);
  const two = (n) => String(n).padStart(2, "0");
  return `${two(d.getDate())}.${two(d.getMonth() + 1)}.${d.getFullYear()} ${two(d.getHours())}:${two(d.getMinutes())}`;
}

export function number(value, suffix = "") {
  return Number(value).toLocaleString("ru-RU") + suffix;   // "1 250 000" — space-grouped as in Uzbekistan
}
