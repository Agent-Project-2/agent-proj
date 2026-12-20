// v7 연리마을 화면의 실제 데이터 연결.
//
// v7 화면(index.html의 고전 스크립트)은 bridge.js의 전역 `live` 객체로 상태를 읽고 행동을 요청한다.
// 이 모듈은 그 객체에 서버 상태와 요청 함수를 채우고, 상태가 바뀌면 문서에 이벤트를 보낸다.
// - live:state   공개 세션(PublicSession)이 바뀜
// - live:records 수첩 기록·인물 관계를 새로 받음
// - live:report  최종 보고 양식·판정·마지막 대사가 바뀜
// 서버 통신 규칙(요청 ID 재사용, 콜드 스타트 대기, 주민 행동 반영)은 이전 화면(casebook.js)과 같은 모듈을 쓴다.

/* global live, $ */
import {
  CONFIRM_AWAKE_AFTER_MS,
  IDLE_WAKE_AFTER_MS,
  SEND_TIMEOUT_MS,
  SLOW_SEND_AFTER_MS,
  isGatewayFailure,
  requestAwake,
  sendOnce,
  waitUntilAwake,
} from "../features/investigation/wake.js";
import {
  createPendingRequests,
  outcomeOf,
  replyDisplayOf,
} from "../features/investigation/requests.js";
import {
  createLiveSync,
  createRecordsLoader,
  newResidentActions,
  shouldApply,
} from "../features/npc/live-sync.js";
import {
  ENDING_LABELS,
  RECORD_KINDS,
  STATUS_LABELS,
  basisItems,
  basisSummary,
  deductionClaims,
  reportSummary,
  parseRef,
  refLabel,
  unprovenNotes,
} from "../features/investigation/report.js";
import {
  CASE_BACKGROUND,
  CASE_METHOD,
  CASE_PURPOSE,
  detailParts,
  investigationGoal,
} from "../features/investigation/view.js";
import { officialForTurn, officialStatements } from "../features/investigation/statements.js";

const UNKNOWN_TEXT =
  "요청이 반영됐는지 확인하지 못했습니다. 다시 시도하면 같은 요청 번호로 보내므로 두 번 반영되지 않습니다.";
const WAKE_TEXT =
  "서버를 깨우는 중입니다. 한동안 쉬고 있던 서버라면 1분 정도 걸릴 수 있습니다. 화면을 닫지 말고 잠시만 기다려 주세요.";
const emit = (name) => document.dispatchEvent(new CustomEvent(`live:${name}`));
const emptyReport = () => ({
  options: null,
  verdict: null,
  ending: null,
  reactions: null,
});

// ---------- 알림(수사 연락) ----------
const box = document.querySelector("#liveNote");
let noteTimer = null;
let waking = null;
let restarted = false;
let arrived = false;
/** v7 톤의 작은 알림 카드. retry가 있으면 "다시 시도", more가 있으면 추가 버튼을 보인다. */
function notice(title, text, { retry = null, more = null, stay = false } = {}) {
  clearTimeout(noteTimer);
  box.querySelector("strong").textContent = title;
  box.querySelector("p").textContent = text;
  const retryButton = box.querySelector("#noteRetry");
  const moreButton = box.querySelector("#noteMore");
  retryButton.hidden = !retry;
  retryButton.onclick = () => {
    hideNotice();
    retry?.();
  };
  moreButton.hidden = !more;
  moreButton.textContent = more?.label ?? "";
  moreButton.onclick = () => {
    hideNotice();
    more?.run();
  };
  // 열린 대화창(최상위 레이어) 위에 다시 띄운다.
  if (box.matches(":popover-open")) box.hidePopover();
  box.showPopover();
  if (!retry && !more && !stay) noteTimer = setTimeout(hideNotice, 7000);
}
function hideNotice() {
  clearTimeout(noteTimer);
  if (box.matches(":popover-open")) box.hidePopover();
}
box.querySelector("#noteClose").onclick = hideNotice;

// ---------- 서버 통신(콜드 스타트 대응, #182) ----------
let lastContact = 0;
function contacted(response) {
  if (!isGatewayFailure(response)) lastContact = Date.now();
  return response;
}
function showWake(active) {
  if (active) {
    restarted = true;
    notice("서버를 깨우는 중", WAKE_TEXT, { stay: true });
  } else if (box.querySelector("strong").textContent === "서버를 깨우는 중") hideNotice();
}
function wakeServer() {
  waking ??= waitUntilAwake({ onSlow: () => showWake(true) })
    .then((awake) => {
      if (awake) lastContact = Date.now();
      return awake;
    })
    .finally(() => {
      waking = null;
      showWake(false);
    });
  return waking;
}
function fetchAwake(path, options = {}, timeout = 10000) {
  return requestAwake(
    () => fetch(path, { ...options, signal: AbortSignal.timeout(timeout) }).then(contacted),
    { wait: wakeServer },
  );
}
async function sendAwake(path, options) {
  const slow = setTimeout(() => showWake(true), SLOW_SEND_AFTER_MS);
  try {
    return await sendOnce(
      () =>
        fetch(path, {
          ...options,
          signal: AbortSignal.timeout(SEND_TIMEOUT_MS),
        }).then(contacted),
      {
        wait: wakeServer,
        stale: () => Date.now() - lastContact > CONFIRM_AWAKE_AFTER_MS,
      },
    );
  } finally {
    clearTimeout(slow);
    if (!waking) showWake(false);
  }
}
async function getJson(path, { wake = true } = {}) {
  const response = wake
    ? await fetchAwake(path)
    : await fetch(path, { signal: AbortSignal.timeout(10000) }).then(contacted);
  if (!response.ok) throw new Error(path);
  return response.json();
}
function newRequestId() {
  const parts = crypto.getRandomValues(new Uint32Array(4));
  return [...parts].map((n) => n.toString(16).padStart(8, "0")).join("");
}
const json = (body) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// ---------- 상태 ----------
function setState(next) {
  live.state = next;
  emit("state");
}
function forgetRecords() {
  live.records = null;
  live.relations = null;
}
/** 상태가 바뀌면 수첩·인물 관계 기록도 낡으므로 비우고, 기록을 보여 주는 창이 열려 있으면 바로 다시 읽는다. */
function refreshRecords() {
  forgetRecords();
  if (["book", "report", "interview"].some((id) => $(id)?.open)) loadRecords();
  else emit("records");
}
async function start(fresh = false) {
  live.busy = true;
  try {
    const response = await fetchAwake("/api/session", fresh ? json({}) : {});
    if (!response.ok) throw new Error("session");
    const state = await response.json();
    restarted = false;
    forgetRecords();
    live.report = emptyReport();
    live.resetReport?.();
    setState(state);
    emit("records");
    emit("report");
    loadRecords();
    if (!arrived) {
      // 도착 안내는 시작 화면에서 "조사 시작"을 누른 뒤에 보인다.
      arrived = true;
      (live.entered ?? Promise.resolve()).then(arrive);
    }
    return true;
  } catch {
    notice(
      "조사 서버에 연결할 수 없습니다",
      "쉬고 있던 서버가 깨어나는 데 1분 정도 걸릴 수 있습니다. 잠시 뒤 다시 연결해 주세요.",
      { retry: () => start(fresh) },
    );
    return false;
  } finally {
    live.busy = false;
  }
}

// 결과를 모르는 요청은 같은 내용을 다시 보낼 때 처음 요청 ID를 쓴다.
const pendingActions = createPendingRequests();
const pendingRecords = createPendingRequests();

/**
 * 조사관 행동 하나를 보낸다. 승인되면 {ok: true, result}, 아니면 알림을 띄우고 {ok: false}.
 * 응답기 장애 안내(displayKind notice)는 상태를 바꾸지 않았으므로 실패로 돌려준다.
 */
async function send(action, requestId = pendingActions.reuse(action, newRequestId())) {
  if (live.busy || !live.state) return { ok: false };
  live.busy = true;
  const before = live.state;
  let body = null;
  try {
    const response = await sendAwake(
      "/api/actions",
      json({ sessionId: live.state.sessionId, requestId, action }),
    );
    body = await response.json().catch(() => null);
  } catch {
    // 연결 끊김·시간 초과: 적용 여부를 모르는 것으로 처리한다.
  } finally {
    live.busy = false;
  }
  const outcome = outcomeOf(body);
  const again = () => send(action, requestId);
  if (outcome === "unknown") {
    pendingActions.remember(action, requestId);
    notice("적용 여부를 확인하지 못했습니다", UNKNOWN_TEXT, { retry: again });
    return { ok: false };
  }
  pendingActions.settle(action, requestId);
  const { state: updated, result } = body;
  const meanwhile = newResidentActions(before, updated ?? before);
  const also = meanwhile.length
    ? ` 다만 그사이 다음 일이 먼저 반영되어 수첩에 기록되었습니다: ${meanwhile.join(" / ")}`
    : "";
  if (updated) setState(updated);
  // 증거 확보·면담·주민 행동으로 상태가 바뀌면 수첩과 인물 관계도 새로 읽는다.
  if (
    updated &&
    (updated.sessionId !== before.sessionId || updated.stateVersion !== before.stateVersion)
  )
    refreshRecords();
  if (result.status === "accepted" && replyDisplayOf(result) === "notice") {
    notice("주민이 대답하지 못했습니다", result.message + also);
    return { ok: false, result };
  }
  if (result.status === "accepted") {
    if (meanwhile.length) notice("마을 소식", meanwhile.join(" / "));
    return { ok: true, result };
  }
  if (outcome === "not_applied") {
    notice(
      meanwhile.length ? "답변을 받지 못했습니다" : "요청이 반영되지 않았습니다",
      meanwhile.length
        ? `그사이 마을 상황이 바뀌어 이번 요청은 반영되지 않았습니다. 다시 시도할 수 있습니다.${also}`
        : `${result.error.message} 이 요청은 반영되지 않았습니다.`,
      { retry: again },
    );
    return { ok: false, result };
  }
  if (result.error.code === "SESSION_MISMATCH") {
    notice(
      "세션을 다시 연결해 주세요",
      restarted
        ? "서버가 쉬었다가 다시 시작되어 이전 진행 기록이 초기화되었습니다. 다시 연결하면 광장에서 새로 시작합니다."
        : result.error.message,
      { retry: () => start() },
    );
    return { ok: false, result };
  }
  notice("요청이 거절되었습니다", result.error.message);
  return { ok: false, result };
}

// ---------- 수첩 기록 ----------
const recordsLoader = createRecordsLoader({
  fetchRecords: async () => {
    const [notebook, related] = await Promise.all([
      getJson("/api/notebook"),
      getJson("/api/relationships"),
    ]);
    return { records: notebook.records, relations: related.relationships };
  },
  versionOf: () => (live.state ? `${live.state.sessionId}:${live.state.stateVersion}` : null),
  onLoaded(loaded) {
    live.records = loaded.records;
    live.relations = loaded.relations;
    emit("records");
  },
  onFailed() {
    live.records = [];
    live.relations = [];
    emit("records");
    notice("수첩 기록을 불러오지 못했습니다", "연결을 확인하고 수첩을 다시 열어 주세요.");
  },
});
function loadRecords() {
  if (live.state && live.records === null) recordsLoader.load();
}
async function saveRecord(draft) {
  if (live.busy) return false;
  const record = {
    kind: draft.kind,
    summary: draft.summary.trim(),
    basisRefs: draft.refs.map(parseRef),
  };
  const body = pendingRecords.reuse(record, {
    sessionId: live.state.sessionId,
    requestId: newRequestId(),
    causationEventId: live.state.events.at(-1).eventId,
    record,
  });
  live.busy = true;
  let data = null;
  try {
    const response = await sendAwake("/api/notebook", json(body));
    data = await response.json().catch(() => null);
  } catch {
    // 적용 여부를 모르는 것으로 처리한다.
  } finally {
    live.busy = false;
  }
  if (outcomeOf(data) === "unknown") {
    pendingRecords.remember(body.record, body);
    notice("적용 여부를 확인하지 못했습니다", UNKNOWN_TEXT, {
      retry: () => saveRecord(draft),
    });
    return false;
  }
  pendingRecords.settle(body.record, body.requestId);
  if (data.records) live.records = data.records;
  if (data.stateVersion !== undefined) live.state.stateVersion = data.stateVersion;
  emit("records");
  if (data.result.status === "accepted") {
    notice(
      "수첩에 기록했습니다",
      data.result.replayed ? "이미 수첩에 기록된 내용입니다." : record.summary,
    );
    return true;
  }
  notice("기록하지 못했습니다", data.result.error.message);
  return false;
}

// ---------- 최종 보고 ----------
async function loadReport() {
  try {
    const data = await getJson("/api/deduction");
    Object.assign(live.report, {
      options: data.claims,
      verdict: data.verdict,
      ending: data.ending,
    });
    if (data.reactions) live.report.reactions = { phase: "ready", items: data.reactions };
    emit("report");
    if (data.verdict && !data.reactions && live.report.reactions?.phase !== "loading")
      loadReactions();
  } catch {
    notice("최종 보고 양식을 불러오지 못했습니다", "연결을 확인하고 다시 시도해 주세요.", {
      retry: loadReport,
    });
  }
}
async function loadReactions() {
  const target = live.report;
  if (!target.verdict) return;
  target.reactions = { phase: "loading" };
  emit("report");
  try {
    const response = await sendAwake("/api/deduction/reactions", {
      ...json({ sessionId: live.state.sessionId }),
    });
    if (!response.ok) throw new Error("reactions");
    const data = await response.json();
    if (data.verdictId !== target.verdict.verdictId) throw new Error("verdict");
    target.verdict = { ...target.verdict, reactionStatus: data.reactionStatus };
    target.reactions = { phase: "ready", items: data.reactions };
  } catch {
    target.reactions = { phase: "failed" };
  }
  if (live.report === target) emit("report");
}
async function submitReport(claims) {
  const { ok, result } = await send({ type: "submit_deduction", claims });
  if (!ok) return false;
  live.report.verdict = result.verdict;
  live.report.ending = { title: result.title, text: result.message };
  emit("report");
  loadReactions();
  return true;
}

// ---------- 조사관 행동 ----------
async function travel(locationId) {
  if (live.state?.locationId === locationId) return true;
  return (await send({ type: "travel", locationId })).ok;
}
/** 조사 대상 확인. 이미 조사한 대상은 서버가 시간을 쓰지 않고 같은 결과를 돌려준다. */
async function inspect(objectId) {
  const before = live.state;
  const known = new Set(before.evidence.map((e) => e.id));
  const opened = new Set(
    before.places.find((p) => p.id === before.locationId).objects.map((o) => o.id),
  );
  const { ok, result } = await send({ type: "inspect", objectId });
  if (!ok) return null;
  const place = live.state.places.find((p) => p.id === live.state.locationId);
  const evidence = result.evidenceId
    ? live.state.evidence.find((e) => e.id === result.evidenceId)
    : null;
  return {
    title: result.title,
    message: result.message,
    evidence,
    isNew: Boolean(evidence) && !known.has(evidence.id),
    unlocked: place.objects.filter((o) => !opened.has(o.id)).map((o) => o.label),
  };
}
/** 면담. 주민이 다른 장소에 있으면 먼저 그 장소로 이동한다(이전 화면과 같은 규칙). */
async function talk(npcId, intent, data) {
  const npc = live.state.residents.find((n) => n.id === npcId);
  if (npc && npc.locationId !== live.state.locationId && !(await travel(npc.locationId)))
    return false;
  const { ok, result } = await send({ type: intent, npcId, ...data });
  if (!ok) return false;
  if (replyDisplayOf(result) === "testimony") {
    notice("공식 진술로 기록됨", result.title ?? result.message);
  }
  if (result.evidenceId) {
    const e = live.state.evidence.find((item) => item.id === result.evidenceId);
    notice(
      "자발적으로 제공된 자료",
      `${npc?.name ?? "주민"}이 건넨 「${e?.title}」를 수첩에 보관했습니다.`,
      {
        more: { label: "수첩에서 보기", run: () => live.openBook?.(0) },
      },
    );
  }
  return true;
}
async function endInterview(npcId) {
  // 면담 창을 닫을 때 보낸다. 다른 요청이 진행 중이면 잠시 기다린다.
  for (let i = 0; live.busy && i < 100; i += 1) await new Promise((r) => setTimeout(r, 100));
  await send({ type: "end_interview", npcId });
}
async function restart() {
  for (const id of ["interview", "report", "atlas"]) {
    const dialog = $(id);
    if (dialog?.open) dialog.close();
  }
  return start(true);
}

// ---------- 화면용 도우미 ----------
function timeline() {
  const records = live.records ?? [];
  const evidence = new Map(live.state.evidence.map((e) => [e.id, e]));
  const covered = new Set(
    officialStatements(records)
      .map((s) => s.turnEventId)
      .filter(Boolean),
  );
  const kinds = {
    evidence: "증거",
    ...Object.fromEntries(Object.entries(RECORD_KINDS).map(([id, k]) => [id, k.label])),
  };
  return records
    .filter((r) => !(r.id.startsWith("statement.") && covered.has(r.basisRefs[0].id)))
    .map((r) => ({
      gameMinute: r.gameMinute,
      label: r.id.startsWith("official.")
        ? "공식 진술"
        : r.kind === "statement"
          ? "면담 답변"
          : (kinds[r.kind] ?? r.kind),
      summary: r.summary,
      eventTime: r.kind === "evidence" ? evidence.get(r.basisRefs[0].id)?.eventTime : null,
    }));
}

Object.assign(live, {
  report: emptyReport(),
  travel,
  inspect,
  talk,
  endInterview,
  restart,
  loadRecords,
  saveRecord,
  loadReport,
  loadReactions,
  submitReport,
  notice,
  timeline,
  detailParts,
  basisSummary,
  unprovenNotes,
  recordKinds: RECORD_KINDS,
  statusLabels: STATUS_LABELS,
  endingLabels: ENDING_LABELS,
  caseText: {
    background: CASE_BACKGROUND,
    purpose: CASE_PURPOSE,
    method: CASE_METHOD,
  },
  goal: () => investigationGoal(live.state, live.records),
  official: (eventId) => officialForTurn(live.records, eventId),
  officialCount: () => officialStatements(live.records).length,
  basisItems: () => basisItems(live.state, live.records),
  refLabel: (ref) => refLabel(live.state, ref, live.records),
  deductionClaims: (draft) => deductionClaims(live.report.options, draft),
  reportSummary: (draft) =>
    reportSummary(live.state, { options: live.report.options, draft }, live.records),
});

// 주민 행동(#82)은 조사관 요청 없이 서버에 반영되므로, 쉬는 동안 공개 상태를 다시 읽어 화면에 보인다.
const liveSync = createLiveSync({
  readState: () => getJson("/api/session", { wake: false }),
  canRead: () => Boolean(live.state) && !live.busy && document.visibilityState === "visible",
  apply(incoming) {
    if (!shouldApply(live.state, incoming, { busy: live.busy })) return;
    const actions = newResidentActions(live.state, incoming);
    setState(incoming);
    refreshRecords();
    if (actions.length) notice("마을 소식", actions.join(" / "));
  },
});
let hiddenAt = null;
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") {
    hiddenAt = Date.now();
    return;
  }
  const idle = hiddenAt !== null && Date.now() - hiddenAt > IDLE_WAKE_AFTER_MS;
  hiddenAt = null;
  if (idle) wakeServer().then(() => liveSync.tick());
});

// 처음 연결에 실패해도 주민 행동 동기화는 켜 둔다(상태가 없으면 읽지 않는다). 다시 연결에 성공하면 그때부터 반영된다.
liveSync.start();
start();

function arrive() {
  const fresh = live.state.events.length <= 1 && live.state.stateVersion <= 1;
  const arrival = live.state.events[0]?.text ?? "";
  notice(
    fresh ? "무연리에 도착했습니다" : "조사를 이어갑니다",
    `${fresh ? arrival : `지금까지 확보한 증거 ${live.state.evidence.length}개가 수첩에 있습니다.`} 수첩의 사건 개요에서 사건 배경과 수사 목적을 확인할 수 있습니다.`,
    { more: { label: "사건 개요", run: () => live.openBook?.(0, "brief") } },
  );
}
