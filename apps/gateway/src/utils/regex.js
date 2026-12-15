/** Escape user search text before passing it to `new RegExp(..., "i")`. */
export function escapeRegex(value) {
  return String(value || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
