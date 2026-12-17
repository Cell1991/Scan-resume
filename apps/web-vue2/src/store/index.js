import Vue from "vue";
import Vuex from "vuex";
import {
  checkDuplicateCandidates,
  fetchCompanyCriteria,
  reevaluateScanReport,
  scanResume,
} from "@/services/api";
import { compareIdentities, toIdentity } from "@/utils/duplicates";
import { candidateDisplayName, MAX_BATCH_FILES } from "@/utils/scanner";

Vue.use(Vuex);

// Remember the default position between visits, like the Next version did
const ACTIVE_PROFILE_KEY = "iscan.activeProfileId";

function readActiveProfileId() {
  try {
    return window.localStorage.getItem(ACTIVE_PROFILE_KEY) || "";
  } catch {
    return "";
  }
}

const fileStore = new Map();
const reportCache = new Map();
// One blob URL per file: creating a new one on every render reloaded the preview
// iframe each time the store changed and leaked memory.
const fileUrls = new Map();

function releaseFile(id) {
  fileStore.delete(id);
  const url = fileUrls.get(id);
  if (url) {
    URL.revokeObjectURL(url);
    fileUrls.delete(id);
  }
}

// OCR is heavy: scanning 30 files at once bogs down the Python worker and can hit
// the gateway's 120 s timeout, so files wait as "pending" and run a few at a time.
const MAX_PARALLEL_SCANS = 3;

async function runLimited(ids, worker, limit = MAX_PARALLEL_SCANS) {
  const queue = [...ids];
  const runners = Array.from({ length: Math.min(limit, queue.length) }, async () => {
    while (queue.length > 0) {
      await worker(queue.shift());
    }
  });
  await Promise.all(runners);
}

function entryContact(entry) {
  const value = (label) => entry.report.info?.find((r) => r.label === label)?.value || "";
  return { name: value("ชื่อผู้สมัคร"), email: value("อีเมล"), phone: value("เบอร์โทรศัพท์") };
}

const certainFirst = (a, b) => (a.level === b.level ? 0 : a.level === "certain" ? -1 : 1);

/** Repeats inside the current batch: same email or phone, or the same full name. */
function findBatchDuplicates(done) {
  const ids = done.map((e) => ({ key: e.id, identity: toIdentity(entryContact(e)) }));
  const result = {};
  for (const a of ids) {
    result[a.key] = ids
      .filter((b) => b.key !== a.key)
      .map((b) => ({ key: b.key, ...compareIdentities(a.identity, b.identity) }))
      .filter((m) => m.level)
      .sort(certainFirst);
  }
  return result;
}

/** Saved records matching an entry's exact email (certain) or exact name (possible). */
function historyFor(entry, matches) {
  const { name, email } = entryContact(entry);
  const lowerEmail = email.trim().toLowerCase();
  const ownId = entry.saveStatus === "shortlisted" ? entry.savedId : "";
  const byId = new Map();
  for (const m of matches) {
    const hit =
      (m.matched_by === "email" && m.value === lowerEmail) ||
      (m.matched_by === "name" && m.value === name.trim());
    if (!hit || m.id === ownId) continue;
    const found = byId.get(m.id) || { ...m, reasons: [] };
    found.reasons.push(m.matched_by);
    found.level = found.reasons.includes("email") ? "certain" : "possible";
    byId.set(m.id, found);
  }
  return [...byId.values()].sort(certainFirst);
}

let duplicateCheckRunning = false;
let duplicateCheckQueued = false;

const SESSION_KEY = "iscan:scannerSession:v1";

function loadSession() {
  try {
    const raw = window.sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return null;
    const entries = Array.isArray(parsed.entries)
      ? parsed.entries.filter((e) => e && e.status === "done" && e.report)
      : [];
    return {
      defaultProfileId: typeof parsed.defaultProfileId === "string" ? parsed.defaultProfileId : "",
      selectedId: typeof parsed.selectedId === "string" ? parsed.selectedId : null,
      entries,
    };
  } catch {
    return null;
  }
}

function saveSession(state) {
  try {
    const persistEntries = (state.entries || []).filter((e) => e.status === "done" && e.report);
    const payload = {
      defaultProfileId: state.defaultProfileId || "",
      selectedId: state.selectedId || null,
      entries: persistEntries,
    };
    try {
      window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(payload));
    } catch {
      // Fallback if photo data-URLs exceed 5MB sessionStorage quota
      const slim = {
        ...payload,
        entries: persistEntries.map((e) => ({
          ...e,
          report: e.report && e.report.applicationForm
            ? { ...e.report, applicationForm: { ...e.report.applicationForm, photo: null } }
            : e.report,
        })),
      };
      window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(slim));
    }
  } catch {
    // Ignore storage unavailability
  }
}

const initialSession = typeof window !== "undefined" ? loadSession() : null;

const VERDICT_RANK = {
  strong_match: 3,
  consider: 2,
  not_recommended: 1,
};

function entrySortKey(entry) {
  const r = entry.report;
  if (!r) return [0, 0, 0];
  const d = r.hrDecision;
  const v = d ? VERDICT_RANK[d.verdict] || 0 : 0;
  const m = d ? d.must_have_matched?.length || 0 : 0;
  const t = d ? m + (d.must_have_missing?.length || 0) : 0;
  return [v, t > 0 ? m / t : 1, r.score || 0];
}

const store = new Vuex.Store({
  state: {
    profiles: [],
    defaultProfileId: initialSession ? initialSession.defaultProfileId : "",
    entries: initialSession ? initialSession.entries : [],
    selectedId: initialSession ? initialSession.selectedId : null,
    fileError: null,
    loadingProfiles: false,
    duplicates: {},
    duplicateCheckFailed: false,
  },
  getters: {
    /** entryId -> { level, batch, history, historyTotal }, only for repeated candidates. */
    duplicateInfo(state) {
      const live = new Map(state.entries.map((e) => [e.id, e]));
      const info = {};
      for (const entry of state.entries) {
        const found = state.duplicates[entry.id];
        if (!found || !entry.report) continue;
        const batch = found.batch
          .filter((m) => live.get(m.key)?.report)
          .map((m) => {
            const other = live.get(m.key);
            return { ...m, name: candidateDisplayName(other), filename: other.name };
          });
        const matches = [...batch, ...found.history];
        if (!matches.length) continue;
        info[entry.id] = {
          level: matches.some((m) => m.level === "certain") ? "certain" : "possible",
          batch,
          history: found.history,
          historyTotal: found.history.length,
        };
      }
      return info;
    },
    defaultProfile(state) {
      return (
        state.profiles.find((p) => p.id === state.defaultProfileId) ||
        state.profiles[0] ||
        null
      );
    },
    selectedEntry(state) {
      return state.entries.find((e) => e.id === state.selectedId) || state.entries[0] || null;
    },
    isScanningAny(state) {
      return state.entries.some((e) => e.status === "scanning" || e.status === "pending");
    },
    getFileUrl: () => (entryId) => {
      if (fileUrls.has(entryId)) return fileUrls.get(entryId);
      const f = fileStore.get(entryId);
      if (!f) return null;
      const url = URL.createObjectURL(f);
      fileUrls.set(entryId, url);
      return url;
    },
  },
  mutations: {
    SET_PROFILES(state, profiles) {
      state.profiles = profiles;
      const saved = readActiveProfileId();
      if (!state.defaultProfileId && saved && profiles.some((p) => p.id === saved)) {
        state.defaultProfileId = saved;
      }
      if (!state.defaultProfileId && profiles.length > 0) {
        const preferred =
          profiles.find((p) => p.jobTitle === "Software Engineer") || profiles[0];
        state.defaultProfileId = preferred.id;
      }
    },
    SET_DEFAULT_PROFILE_ID(state, id) {
      state.defaultProfileId = id;
      try {
        window.localStorage.setItem(ACTIVE_PROFILE_KEY, id);
      } catch {
        // storage unavailable (private mode): keep it in memory only
      }
    },
    SET_LOADING_PROFILES(state, val) {
      state.loadingProfiles = val;
    },
    SET_SELECTED_ID(state, id) {
      state.selectedId = id;
    },
    SET_DUPLICATES(state, results) {
      state.duplicates = Object.fromEntries(results.map((r) => [r.key, r]));
      state.duplicateCheckFailed = false;
    },
    SET_DUPLICATE_CHECK_FAILED(state) {
      state.duplicateCheckFailed = true;
    },
    SET_FILE_ERROR(state, err) {
      state.fileError = err;
    },
    ADD_ENTRIES(state, newEntries) {
      state.entries = [...state.entries, ...newEntries];
      if (!state.selectedId && newEntries.length > 0) {
        state.selectedId = newEntries[0].id;
      }
    },
    UPDATE_ENTRY(state, { id, patch }) {
      state.entries = state.entries.map((e) => (e.id === id ? { ...e, ...patch } : e));
    },
    REMOVE_ENTRY(state, id) {
      releaseFile(id);
      state.entries = state.entries.filter((e) => e.id !== id);
      if (state.selectedId === id) {
        state.selectedId = state.entries[0]?.id || null;
      }
    },
    CLEAR_ALL(state) {
      for (const id of [...fileStore.keys()]) releaseFile(id);
      reportCache.clear();
      state.entries = [];
      state.selectedId = null;
      state.fileError = null;
    },
    SORT_BY_SCORE(state) {
      const done = state.entries.filter((e) => e.status === "done" && e.report);
      const others = state.entries.filter((e) => !(e.status === "done" && e.report));
      done.sort((a, b) => {
        const [va, ma, sa] = entrySortKey(a);
        const [vb, mb, sb] = entrySortKey(b);
        if (vb !== va) return vb - va;
        if (mb !== ma) return mb - ma;
        return sb - sa;
      });
      state.entries = [...done, ...others];
    },
  },
  actions: {
    async loadProfiles({ commit, state }, force = false) {
      if (state.profiles.length > 0 && !force) return;
      commit("SET_LOADING_PROFILES", true);
      try {
        const data = await fetchCompanyCriteria("", 1000);
        commit("SET_PROFILES", data.profiles || []);
      } finally {
        commit("SET_LOADING_PROFILES", false);
      }
    },
    async addAndScanFiles({ commit, dispatch, getters }, files) {
      commit("SET_FILE_ERROR", null);
      const profile = getters.defaultProfile;
      if (!profile) {
        commit("SET_FILE_ERROR", "ยังไม่มีตำแหน่งงานในระบบ กรุณาซิงก์เกณฑ์ก่อน");
        return;
      }
      const list = Array.from(files || []).slice(0, MAX_BATCH_FILES);
      const newEntries = [];
      for (const f of list) {
        const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
        fileStore.set(id, f);
        newEntries.push({
          id,
          name: f.name,
          size: f.size,
          criteriaId: profile.id,
          jobTitle: profile.jobTitle,
          status: "pending",
          report: null,
          error: null,
          saveStatus: "idle",
        });
      }
      commit("ADD_ENTRIES", newEntries);
      await runLimited(
        newEntries.map((e) => e.id),
        (id) => dispatch("scanOne", id)
      );
    },
    async scanOne({ commit, state }, entryId) {
      const entry = state.entries.find((e) => e.id === entryId);
      const file = fileStore.get(entryId);
      if (!entry || !file) return;
      const profile =
        state.profiles.find((p) => p.id === entry.criteriaId) || state.profiles[0];
      commit("UPDATE_ENTRY", { id: entryId, patch: { status: "scanning", error: null } });
      try {
        const report = await scanResume(file, profile);
        reportCache.set(`${entryId}:${profile.id}`, report);
        commit("UPDATE_ENTRY", {
          id: entryId,
          patch: { status: "done", report, error: null },
        });
      } catch (err) {
        commit("UPDATE_ENTRY", {
          id: entryId,
          patch: { status: "error", error: err.message || "สแกนไม่สำเร็จ" },
        });
      }
    },
    /** One request at a time; changes made meanwhile trigger one more round. */
    async checkDuplicates({ commit, state }) {
      if (duplicateCheckRunning) {
        duplicateCheckQueued = true;
        return;
      }
      duplicateCheckRunning = true;
      try {
        do {
          duplicateCheckQueued = false;
          const done = state.entries.filter((e) => e.status === "done" && e.report);
          try {
            const contacts = done.map(entryContact);
            const matches = done.length
              ? await checkDuplicateCandidates({
                  emails: contacts.map((c) => c.email.trim().toLowerCase()),
                  names: contacts.map((c) => c.name.trim()),
                })
              : [];
            const batch = findBatchDuplicates(done);
            commit(
              "SET_DUPLICATES",
              done.map((e) => ({ key: e.id, batch: batch[e.id], history: historyFor(e, matches) }))
            );
          } catch {
            commit("SET_DUPLICATE_CHECK_FAILED");
          }
        } while (duplicateCheckQueued);
      } finally {
        duplicateCheckRunning = false;
      }
    },
    async rescanAll({ dispatch, state }) {
      await runLimited(
        state.entries.map((e) => e.id),
        (id) => dispatch("scanOne", id)
      );
    },
    /** Apply one position to several selected entries (multi-select in the list). */
    async setMultipleEntriesCriteria({ dispatch }, { entryIds, profile }) {
      await Promise.all(entryIds.map((entryId) => dispatch("setEntryCriteria", { entryId, profile })));
    },
    async setEntryCriteria({ commit, state }, { entryId, profile }) {
      const entry = state.entries.find((e) => e.id === entryId);
      if (!entry || !profile) return;

      const cacheKey = `${entryId}:${profile.id}`;
      const cached = reportCache.get(cacheKey);
      if (cached) {
        commit("UPDATE_ENTRY", {
          id: entryId,
          patch: {
            criteriaId: profile.id,
            jobTitle: profile.jobTitle,
            status: "done",
            report: cached,
            saveStatus: "idle",
          },
        });
        return;
      }

      commit("UPDATE_ENTRY", {
        id: entryId,
        patch: { criteriaId: profile.id, jobTitle: profile.jobTitle, saveStatus: "idle" },
      });

      if (entry.report?.extractedText) {
        // The user may switch criteria again before this reply arrives:
        // only apply it if this profile is still the entry's current one.
        const isCurrent = () =>
          state.entries.find((e) => e.id === entryId)?.criteriaId === profile.id;
        commit("UPDATE_ENTRY", { id: entryId, patch: { status: "scanning", error: null } });
        try {
          const updated = await reevaluateScanReport(entry.report, profile);
          reportCache.set(cacheKey, updated);
          if (!isCurrent()) return;
          commit("UPDATE_ENTRY", {
            id: entryId,
            patch: { status: "done", report: updated, error: null },
          });
        } catch (err) {
          if (!isCurrent()) return;
          commit("UPDATE_ENTRY", {
            id: entryId,
            patch: { status: "error", error: err.message || "ประเมินตำแหน่งใหม่ไม่สำเร็จ" },
          });
        }
      }
    },
  },
});

const PERSIST_MUTATIONS = new Set([
  "SET_DEFAULT_PROFILE_ID",
  "SET_SELECTED_ID",
  "ADD_ENTRIES",
  "UPDATE_ENTRY",
  "REMOVE_ENTRY",
  "CLEAR_ALL",
  "SORT_BY_SCORE",
]);

store.subscribe((mutation, state) => {
  if (PERSIST_MUTATIONS.has(mutation.type)) {
    saveSession(state);
  }
  // A finished scan or a save can change who counts as a repeat
  const patch = mutation.type === "UPDATE_ENTRY" ? mutation.payload.patch : null;
  if (patch && (patch.report || patch.saveStatus)) store.dispatch("checkDuplicates");
});

export default store;
