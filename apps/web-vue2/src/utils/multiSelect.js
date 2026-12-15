/** Pure helpers for list multi-selection (Ctrl/Cmd-click, Shift-range, Ctrl+A / Thai ฟ). */

export function isEditableTarget(target) {
  if (!target) return false;
  const tag = target.tagName || "";
  return Boolean(
    tag === "INPUT" ||
      tag === "TEXTAREA" ||
      tag === "SELECT" ||
      target.isContentEditable ||
      (target.closest && target.closest('[role="dialog"]'))
  );
}

export function isSelectAllShortcut(e) {
  return Boolean(
    (e.ctrlKey || e.metaKey) &&
      !e.shiftKey &&
      !e.altKey &&
      (e.code === "KeyA" || (e.key && e.key.toLowerCase() === "a") || e.key === "ฟ")
  );
}

export function computeRangeIds(ids, anchorId, targetId) {
  if (!anchorId) return null;
  const i1 = ids.indexOf(anchorId);
  const i2 = ids.indexOf(targetId);
  if (i1 === -1 || i2 === -1) return null;
  const start = Math.min(i1, i2);
  const end = Math.max(i1, i2);
  return ids.slice(start, end + 1);
}

export function computeToggleIds(currentIds, targetId, activeSingleId = null, seedWithActive = true) {
  if (currentIds.includes(targetId)) {
    return currentIds.filter((id) => id !== targetId);
  }
  if (seedWithActive && currentIds.length === 0 && activeSingleId && activeSingleId !== targetId) {
    return [activeSingleId, targetId];
  }
  return [...currentIds, targetId];
}
