/** Clamp a ?limit= query value; non-numbers fall back to the default instead of NaN. */
export function parseLimit(value, fallback, max) {
  const n = Number.parseInt(value, 10);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(1, Math.min(max, n));
}
