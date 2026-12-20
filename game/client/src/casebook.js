import {
  art,
  button,
  caseBrief,
  clock,
  detailParts,
  dialogHead,
  esc,
  fieldView,
  interview,
  newlyOpened,
  notebook,
  startView,
  when,
} from "./features/investigation/view.js";

import { attachPan } from "./features/investigation/edge-pan.js";
import {
  createPendingRequests,
  outcomeOf,
  replyDisplayOf,
} from "./features/investigation/requests.js";
import { drawLayout } from "./features/investigation/layout.js";
import {
  CONFIRM_AWAKE_AFTER_MS,
  IDLE_WAKE_AFTER_MS,
  SEND_TIMEOUT_MS,
  SLOW_SEND_AFTER_MS,
  isGatewayFailure,
  requestAwake,
  sendOnce,
  waitUntilAwake,
} from "./features/investigation/wake.js";
import {
  createLiveSync,
  createRecordsLoader,
  newResidentActions,
  shouldApply,
} from "./features/npc/live-sync.js";
import {
  RECORD_KINDS,
  basisSummary,
  deductionClaims,
  interviewNotes,
  parseRef,
  recordsTab,
  relationsTab,
  reportSummary,
  reportView,
  timelineTab,
} from "./features/investigation/report.js";

// 계약 EvidenceAcquisition.method의 화면 문구. 자발적 제공은 제공한 주민 이름으로 표시한다.
const ACQUISITION_LABELS = {
  dispatch: "파견 서류 인계",
  inspection: "현장 자료 확인",
  official_record: "공식 기록 조회",
};
const workspace = document.querySelector("#workspace");
const sheet = document.querySelector("#sheet");
const ui = {
  page: "map",
  tab: "evidence",
  selected: null,
  selectedEvidenceId: null,
  promisedEvidenceId: "",
  npcId: null,
  intent: "question",
  draft: "",
  modal: null,
};
// 수첩 기록(#6 /api/notebook)과 최종 보고(#15 /api/deduction). null은 아직 불러오지 않음.
// report.reactions는 판정 뒤 주민 마지막 대사(#84): null(요청 전), {phase: "loading"|"failed"|"ready"}.
let records = null;
// 인물 관계(#13 3-14 /api/relationships). 수첩 기록과 같은 공개 상태 버전으로 함께 불러온다.
let relations = null;
let recordDraft = { kind: "contradiction", refs: [], summary: "" };
const emptyReport = () => ({
  options: null,
  verdict: null,
  ending: null,
  reactions: null,
  draft: {},
});
let report = emptyReport();
let state;
let busy = false;
let repeat = null;
let message = null;
let detachPan;

function say(text) {
  document.querySelector("#announce").textContent = text;
}
// 콜드 스타트 대응(#182, wake.js). 동시에 실패한 요청들은 같은 기다림 하나를 함께 쓴다.
// restarted는 이번 기다림 중 서버가 다시 기동했을 수 있음을 뜻한다. 기동하면 임시 디스크의 세션이 초기화된다.
const wakeBanner = document.querySelector("#wake");
let waking = null;
let restarted = false;
function showWake(active) {
  if (active) {
    restarted = true;
    wakeBanner.hidden = false;
    // 최상위 레이어의 마지막 요소가 맨 위에 그려지므로, 열린 대화창 위로 다시 띄운다.
    if (wakeBanner.matches?.(":popover-open")) wakeBanner.hidePopover();
    wakeBanner.showPopover?.();
    say(wakeBanner.textContent);
  } else {
    if (wakeBanner.matches?.(":popover-open")) wakeBanner.hidePopover();
    wakeBanner.hidden = true;
  }
}
// 서버가 마지막으로 응답한 시각. 오래됐으면 행동·기록을 보내기 전에 기동을 확인한다.
let lastContact = 0;
function contacted(response) {
  if (!isGatewayFailure(response)) lastContact = Date.now();
  return response;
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
/** 조회가 콜드 스타트로 실패하면 서버가 깨어난 뒤 같은 조회를 한 번 다시 보낸다. */
function fetchAwake(path, options = {}, timeout = 10000) {
  return requestAwake(
    () => fetch(path, { ...options, signal: AbortSignal.timeout(timeout) }).then(contacted),
    { wait: wakeServer },
  );
}
/**
 * 행동·기록(POST)을 한 번만 보낸다(#205 A 리뷰). 서버와 한동안 연락이 없었으면 먼저 기동을 확인하고, 앞단이
 * 잠든 서버의 기동을 기다리는 동안 원 요청을 끊지 않는다. 실패해도 자동으로 다시 보내지 않는다. 처리 여부가
 * 불분명하면 호출한 쪽이 "적용 여부를 확인하지 못했다"고 알리고, 사용자가 같은 요청 ID로 다시 시도한다.
 */
async function sendAwake(path, options) {
  const slow = setTimeout(() => showWake(true), SLOW_SEND_AFTER_MS);
  try {
    return await sendOnce(
      () =>
        fetch(path, { ...options, signal: AbortSignal.timeout(SEND_TIMEOUT_MS) }).then(contacted),
      { wait: wakeServer, stale: () => Date.now() - lastContact > CONFIRM_AWAKE_AFTER_MS },
    );
  } finally {
    clearTimeout(slow);
    if (!waking) showWake(false);
  }
}
function waiting(active, label = "확인 중…") {
  busy = active;
  document.body.classList.toggle("working", active);
  const form = sheet.querySelector("form");
  if (form) {
    form.setAttribute("aria-busy", String(active));
    for (const control of form.elements) control.disabled = active;
    const submit = form.querySelector('[type="submit"]');
    if (active) submit.textContent = "응답 대기…";
  }
  if (active) say(label);
}
function render() {
  // 면담 기록의 공식 진술 표시, 최종 보고의 근거 선택, 수사 목표(수첩의 대조 기록)에는 수첩 기록이 필요하다.
  if (
    records === null &&
    state &&
    (ui.modal === "interview" || ["report", "map", "scene"].includes(ui.page))
  )
    loadRecords();
  if (!state) return;
  document.querySelector("#clock").textContent = clock(state.gameMinute);
  document.querySelector("#day").textContent =
    "수사 " + (Math.floor(state.gameMinute / 1440) + 1) + "일차";
  for (const b of document.querySelectorAll(".main-nav button")) {
    const section = ui.page === "notes" ? "notes" : ui.page === "report" ? null : "map";
    if (b.dataset.cmd === section) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  }
  const oldStage = workspace.querySelector(".pan");
  const previousPlace = oldStage?.firstElementChild.dataset.place;
  const scroll = oldStage?.scrollLeft ?? 0;
  detachPan?.();
  detachPan = undefined;
  document.querySelector(".main-nav").hidden = ui.page === "start";
  if (ui.page === "start") workspace.innerHTML = startView(state);
  else if (ui.page === "notes")
    workspace.innerHTML = notebook(
      state,
      ui.tab,
      [
        [
          "records",
          "연결·모순",
          records && records.filter((r) => r.kind in RECORD_KINDS).length,
          recordsTab(state, records, recordDraft),
        ],
        ["timeline", "타임라인", null, timelineTab(state, records)],
        ["relations", "인물 관계", null, relationsTab(state, relations, records)],
      ],
      records,
    );
  else if (ui.page === "report") workspace.innerHTML = reportView(state, report, records);
  else workspace.innerHTML = fieldView(state, ui, records);
  drawLayout(workspace.querySelector(".layout"), state);
  const stage = workspace.querySelector(".pan");
  if (stage) {
    stage.scrollLeft = previousPlace === state.locationId ? scroll : 0;
    if (!ui.modal) detachPan = attachPan(stage, () => busy || Boolean(ui.modal));
  }
  if (!ui.modal) {
    if (sheet.open) sheet.close();
    return;
  }
  // 면담 창은 대화 기록만 스크롤하도록 CSS가 창 종류를 본다.
  sheet.dataset.kind = ui.modal;
  if (ui.modal === "interview") {
    sheet.innerHTML = interview(
      state,
      ui,
      records,
      interviewNotes(state, records, ui.npcId, recordDraft.refs),
      recordDraft.refs,
    );
  } else if (ui.modal === "brief") {
    sheet.innerHTML = caseBrief(state, records);
  } else if (ui.modal === "confirm-report") {
    const count = deductionClaims(report.options, report.draft).length;
    sheet.innerHTML =
      dialogHead("최종 보고서를 제출할까요?") +
      `<div class="detail-body"><p>주장 ${count}개를 제출합니다. 제출한 뒤에는 수정하거나 다시 제출할 수 없습니다.</p>${reportSummary(state, report, records)}</div><div class="dialog-actions">` +
      button("close", "더 검토하기") +
      button("confirm-report", "제출", "", "gold") +
      "</div>";
  } else if (ui.modal === "restart") {
    sheet.innerHTML =
      dialogHead("새 조사를 시작할까요?") +
      '<div class="detail-body"><p>이 브라우저의 수첩과 면담 기록을 비우고 무연리 광장에 다시 도착합니다.</p></div><div class="dialog-actions">' +
      button("close", "계속 수사") +
      button("confirm-restart", "새 조사 시작", "", "gold") +
      "</div>";
  } else {
    sheet.innerHTML =
      dialogHead(message.title, message.kicker) +
      '<div class="detail-body">' +
      (message.image ? art(message.image, "exhibit") : "") +
      detailText(message) +
      (message.unlocked?.length
        ? '<p class="unlocked">새로 살펴볼 대상 · ' + message.unlocked.map(esc).join(", ") + "</p>"
        : "") +
      (message.source
        ? "<dl><dt>출처</dt><dd>" +
          esc(message.source) +
          "</dd><dt>사건 시각</dt><dd>" +
          esc(message.eventTime) +
          "</dd><dt>확보</dt><dd>" +
          esc(message.acquisition) +
          "</dd></dl>"
        : "") +
      '</div><div class="dialog-actions">' +
      (repeat ? button("retry", "다시 시도", "", "gold") : "") +
      button("close", "돌아가기") +
      "</div>";
  }
  if (!sheet.open) sheet.showModal();
  const log = sheet.querySelector("#transcript");
  if (log) log.scrollTop = log.scrollHeight;
}
// 증거 본문은 확인된 사실과 이 자료만으로 알 수 없는 점을 나눠 보인다(플레이 테스트 피드백).
function detailText(entry) {
  if (!entry.evidence) return "<p>" + esc(entry.text) + "</p>";
  const { facts, limits } = detailParts(entry.text);
  return (
    '<div class="evidence-facts"><strong>확인된 사실</strong><p>' +
    esc(facts.join(" ")) +
    "</p></div>" +
    (limits.length
      ? '<div class="evidence-limits"><strong>이 자료만으로 알 수 없는 점</strong><p>' +
        esc(limits.join(" ")) +
        "</p></div>"
      : "")
  );
}
function notice(title, text, options = {}) {
  message = { title, text, ...options };
  ui.modal = "detail";
}
async function start(fresh = false, page = "map") {
  waiting(true);
  try {
    const options = fresh
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }
      : {};
    const response = await fetchAwake("/api/session", options);
    if (!response.ok) throw new Error("load");
    state = await response.json();
    restarted = false;
    records = null;
    relations = null;
    report = emptyReport();
    recordDraft = { kind: "contradiction", refs: [], summary: "" };
    Object.assign(ui, {
      page,
      selected: state.locationId,
      modal: null,
      npcId: null,
      draft: "",
    });
    repeat = null;
    render();
  } catch {
    if (state) {
      notice("수사 기록을 불러오지 못했습니다.", "연결을 확인하고 수첩을 다시 열어 주세요.");
      render();
    } else
      workspace.innerHTML =
        '<section class="panel failure"><p>조사 서버에 연결할 수 없습니다. 쉬고 있던 서버가 깨어나는 데 1분 정도 걸릴 수 있으니 잠시 뒤 다시 연결해 주세요.</p>' +
        button("reload", "다시 연결", "", "gold") +
        "</section>";
  } finally {
    waiting(false);
  }
}
function newRequestId() {
  const parts = crypto.getRandomValues(new Uint32Array(4));
  return [...parts].map((n) => n.toString(16).padStart(8, "0")).join("");
}
// 결과를 모르는 요청. 같은 행동·기록을 다시 보내면(다시 시도 버튼이든 양식 재제출이든) 처음 요청 ID를 쓴다.
// 그 요청 ID의 결과를 확인했을 때만 잊는다(다른 요청의 성공으로는 지우지 않는다).
const pendingActions = createPendingRequests();
const pendingRecords = createPendingRequests();
const UNKNOWN_TEXT =
  "요청이 반영됐는지 확인하지 못했습니다. 다시 시도하면 같은 요청 번호로 보내므로 두 번 반영되지 않습니다.";
async function send(action, onSuccess, requestId = pendingActions.reuse(action, newRequestId())) {
  if (busy) return;
  waiting(true);
  repeat = null;
  const before = state;
  let body = null;
  try {
    const response = await sendAwake("/api/actions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sessionId: state.sessionId, requestId, action }),
    });
    // 응답기 장애(503)도 {result, state}를 돌려준다. 본문이 없으면 적용 여부를 모른다.
    body = await response.json().catch(() => null);
  } catch {
    // 연결 끊김·시간 초과: body는 null로 남아 적용 여부를 모르는 것으로 처리한다.
  }
  try {
    const outcome = outcomeOf(body);
    if (outcome === "unknown") {
      pendingActions.remember(action, requestId);
      repeat = () => send(action, onSuccess, requestId);
      notice("적용 여부를 확인하지 못했습니다", UNKNOWN_TEXT);
      return;
    }
    pendingActions.settle(action, requestId);
    const { state: updated, result } = body;
    if (updated) state = updated;
    // 응답을 기다리는 사이 서버에 먼저 반영된 주민 행동(자료 제공 등). 면담이 실패해도 이 행동은 반영되어
    // 있으므로 실패 안내와 함께 알린다(플레이 테스트: 실패 안내 뒤 편지가 수첩에 기록됨).
    const meanwhile = newResidentActions(before, state);
    if (meanwhile.length) {
      records = null;
      relations = null;
    }
    const alsoText = meanwhile.length
      ? ` 다만 그사이 다음 일이 먼저 반영되어 수첩에 기록되었습니다: ${meanwhile.join(" / ")}`
      : "";
    if (result.status === "accepted" && replyDisplayOf(result) === "notice") {
      // 장애 안내는 면담 기록이 아니다. 상태가 바뀌지 않았으므로 성공 처리를 하지 않는다.
      notice("주민이 대답하지 못했습니다", result.message + alsoText);
    } else if (result.status === "accepted") {
      onSuccess(result);
      // 승인된 공식 진술은 기준 문구와 함께 알리고, 수첩 기록(공식 진술)을 다시 불러온다.
      if (replyDisplayOf(result) === "testimony") {
        say(`${result.message} 공식 진술로 기록됨: ${result.title ?? ""}`);
        loadRecords();
      } else say([result.message, ...meanwhile].join(" "));
    } else if (outcome === "not_applied") {
      // 적용 전 실패라 이 요청은 반영되지 않았다. 같은 요청 ID로 다시 보낼 수 있다.
      repeat = () => send(action, onSuccess, requestId);
      notice(
        meanwhile.length ? "면담 답변을 받지 못했습니다" : "주민이 대답하지 못했습니다",
        meanwhile.length
          ? `면담하는 사이 마을 상황이 바뀌어 이번 ${action.type === "present_evidence" ? "증거 제시" : "말"}에 대한 답변은 반영되지 않았습니다. 다시 시도할 수 있습니다.${alsoText}`
          : `${result.error.message} 이 요청은 반영되지 않았습니다.`,
      );
    } else {
      const expired = result.error.code === "SESSION_MISMATCH";
      const speaker = state.residents.find((npc) => npc.id === ui.npcId);
      if (expired || (speaker && speaker.locationId !== state.locationId)) ui.npcId = null;
      if (expired) repeat = () => start();
      const text =
        expired && restarted
          ? "서버가 쉬었다가 다시 시작되어 이전 진행 기록이 초기화되었습니다. 다시 시도하면 광장에서 새로 시작합니다."
          : result.error.message;
      notice(expired ? "세션을 다시 연결해 주세요" : "요청이 거절되었습니다", text);
    }
  } finally {
    waiting(false);
    render();
    if (ui.modal === "interview") sheet.querySelector("input, select")?.focus();
    if (ui.modal === "detail" && repeat) sheet.querySelector('[data-cmd="retry"]')?.focus();
  }
}
async function getJson(path, { wake = true } = {}) {
  const response = wake
    ? await fetchAwake(path)
    : await fetch(path, { signal: AbortSignal.timeout(10000) }).then(contacted);
  if (!response.ok) throw new Error(path);
  return response.json();
}
// 수첩 응답은 요청할 때의 공개 상태 버전과 같을 때만 반영한다. 주민 행동으로 버전이 오른 뒤 늦게 온
// 이전 조회 응답이 새 기록을 덮지 않는다(#146 리뷰).
const recordsLoader = createRecordsLoader({
  fetchRecords: async () => {
    const [notebook, related] = await Promise.all([
      getJson("/api/notebook"),
      getJson("/api/relationships"),
    ]);
    return { records: notebook.records, relations: related.relationships };
  },
  versionOf: () => (state ? `${state.sessionId}:${state.stateVersion}` : null),
  onLoaded(loaded) {
    records = loaded.records;
    relations = loaded.relations;
    render();
  },
  onFailed() {
    records = [];
    relations = [];
    notice("수첩 기록을 불러오지 못했습니다.", "연결을 확인하고 수첩을 다시 열어 주세요.");
    render();
  },
});
function loadRecords() {
  recordsLoader.load();
}
async function loadReport() {
  try {
    const data = await getJson("/api/deduction");
    Object.assign(report, { options: data.claims, verdict: data.verdict, ending: data.ending });
    if (data.reactions) report.reactions = { phase: "ready", items: data.reactions };
    else if (data.verdict && report.reactions?.phase !== "loading") loadReactions();
  } catch {
    ui.page = "notes";
    notice("최종 보고 양식을 불러오지 못했습니다.", "연결을 확인하고 다시 시도해 주세요.");
  }
  render();
}
// 확정 판정 뒤 마지막 대사를 받는다. 서버가 판정마다 한 번 정해 저장하므로 다시 요청해도 같은 대사다.
// 실패해도 판정·종료 흐름은 그대로 쓸 수 있다. 응답 전에 새 조사를 시작했으면 결과를 버린다.
async function loadReactions() {
  const target = report;
  if (!target.verdict) return;
  target.reactions = { phase: "loading" };
  try {
    const response = await sendAwake("/api/deduction/reactions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sessionId: state.sessionId }),
    });
    if (!response.ok) throw new Error("reactions");
    const data = await response.json();
    if (data.verdictId !== target.verdict.verdictId) throw new Error("verdict");
    target.verdict = { ...target.verdict, reactionStatus: data.reactionStatus };
    target.reactions = { phase: "ready", items: data.reactions };
    say("주민들의 마지막 한마디가 도착했습니다.");
  } catch {
    target.reactions = { phase: "failed" };
  }
  if (report === target) render();
}
async function saveRecord(draft) {
  if (busy) return;
  // 결과를 모르는 같은 기록을 다시 저장하면 처음 본문(요청 ID·원인 이벤트)을 그대로 보낸다.
  const body = pendingRecords.reuse(draft.record, draft);
  waiting(true, "수첩에 기록하는 중…");
  repeat = null;
  let data = null;
  try {
    const response = await sendAwake("/api/notebook", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    data = await response.json().catch(() => null);
  } catch {
    // 연결 끊김·시간 초과: data는 null로 남아 적용 여부를 모르는 것으로 처리한다.
  }
  try {
    if (outcomeOf(data) === "unknown") {
      pendingRecords.remember(body.record, body);
      repeat = () => saveRecord(body);
      notice("적용 여부를 확인하지 못했습니다", UNKNOWN_TEXT);
      return;
    }
    pendingRecords.settle(body.record, body.requestId);
    if (data.records) records = data.records;
    if (data.stateVersion !== undefined) state.stateVersion = data.stateVersion;
    if (data.result.status === "accepted") {
      recordDraft = { kind: recordDraft.kind, refs: [], summary: "" };
      say(data.result.replayed ? "이미 수첩에 기록된 내용입니다." : "수첩에 기록했습니다.");
    } else {
      notice("기록하지 못했습니다", data.result.error.message);
    }
  } finally {
    waiting(false);
    render();
  }
}
function showItem(evidenceId, kicker, unlocked = []) {
  const e = state.evidence.find((entry) => entry.id === evidenceId);
  const at = state.places.find((p) => p.id === e.acquired.locationId);
  const person = state.residents.find((n) => n.id === e.acquired.sourceId);
  const method = person
    ? person.name + "의 자발적 제공"
    : (ACQUISITION_LABELS[e.acquired.method] ?? "현장 자료 확인");
  const acquisition = at.name + " · " + when(e.acquired.gameMinute) + " · " + method;

  notice(e.title, e.detail, {
    evidence: true,
    kicker,
    source: e.source,
    eventTime: e.eventTime,
    acquisition,
    image: e.id,
    unlocked,
  });
}
function visit(id, next) {
  ui.selected = id;
  if (state.locationId === id) {
    next();
    render();
  } else send({ type: "travel", locationId: id }, next);
}
function closeSheet() {
  if (ui.modal === "interview") {
    endInterview();
    return;
  }
  repeat = null;
  ui.modal = ui.npcId ? "interview" : null;
  render();
}
function endInterview() {
  send({ type: "end_interview", npcId: ui.npcId }, () => {
    ui.npcId = null;
    ui.modal = null;
    ui.draft = "";
  });
}
const handlers = {
  reload: () => start(false, "start"),
  map: () => {
    ui.page = "map";
    ui.selected = state.locationId;
    render();
  },
  notes: () => {
    ui.page = "notes";
    ui.tab = "evidence";
    ui.modal = null;
    render();
    loadRecords();
  },
  report: () => {
    ui.page = "report";
    ui.modal = null;
    render();
    loadReport();
  },
  "confirm-report": () => {
    ui.modal = null;
    send(
      { type: "submit_deduction", claims: deductionClaims(report.options, report.draft) },
      (r) => {
        report.verdict = r.verdict;
        report.ending = { title: r.title, text: r.message };
        ui.page = "report";
        loadReactions();
      },
    );
  },
  log: () => {
    ui.page = "notes";
    ui.tab = "events";
    render();
  },
  tab: (id) => {
    ui.tab = id;
    render();
    if (records === null && ["records", "timeline", "relations"].includes(id)) loadRecords();
  },
  select: (id) => {
    ui.selected = id;
    render();
    document.querySelector(".pin.selected")?.focus({ preventScroll: true });
  },
  enter: (id) =>
    visit(id, () => {
      ui.page = "scene";
    }),
  inspect: (id) => {
    const before = state.places.find((p) => p.id === state.locationId).objects.map((o) => o.id);
    send({ type: "inspect", objectId: id }, (r) => {
      const unlocked = newlyOpened(before, state);
      if (r.evidenceId) showItem(r.evidenceId, "현장 조사", unlocked);
      else notice(r.title, r.message, { kicker: "현장 관찰", unlocked });
    });
  },
  evidence: (id) => {
    showItem(id, "수첩에 보관한 증거");
    render();
  },
  interview: (id) => {
    const npc = state.residents.find((n) => n.id === id);
    visit(npc.locationId, () => {
      Object.assign(ui, {
        page: "scene",
        npcId: id,
        modal: "interview",
        selectedEvidenceId: null,
        promisedEvidenceId: "",
        intent: "question",
        draft: "",
      });
      if (records === null) loadRecords();
    });
  },
  "note-ref": (key) => {
    // 면담에서 고른 진술을 다음 수첩 기록(연결·모순·추론)의 근거로 담는다. 저장은 수첩에서 한다.
    const refs = recordDraft.refs.includes(key)
      ? recordDraft.refs.filter((ref) => ref !== key)
      : [...recordDraft.refs, key];
    recordDraft = { ...recordDraft, refs };
    say(
      refs.includes(key)
        ? "수첩 기록 근거로 골랐습니다. 수첩의 연결·모순 탭에서 저장하세요."
        : "수첩 기록 근거에서 뺐습니다.",
    );
    render();
  },
  intent: (id) => {
    ui.intent = id;
    render();
    sheet.querySelector("input, select")?.focus();
  },
  brief: () => {
    ui.modal = "brief";
    render();
  },
  close: closeSheet,
  end: endInterview,
  retry: () => {
    const retry = repeat;
    repeat = null;
    retry?.();
  },
  reactions: () => {
    loadReactions();
    render();
  },
  restart: () => {
    ui.modal = "restart";
    render();
  },
  "confirm-restart": () => start(true),
};
document.addEventListener("click", (event) => {
  const target = event.target.closest("[data-cmd]");
  if (target && !busy && (state || target.dataset.cmd === "reload"))
    handlers[target.dataset.cmd]?.(target.dataset.id);
});
sheet.addEventListener("cancel", (event) => {
  event.preventDefault();
  if (!busy) closeSheet();
});
sheet.addEventListener("input", (event) => {
  if (event.target.name === "text") ui.draft = event.target.value;
  if (event.target.name === "promised") ui.promisedEvidenceId = event.target.value;
  if (event.target.name === "evidence") {
    ui.selectedEvidenceId = event.target.value;
    const e = state.evidence.find((item) => item.id === event.target.value);
    const hint = sheet.querySelector("#evidence-hint");
    if (e && hint) hint.textContent = `출처 · ${e.source} · 사건 시각 · ${e.eventTime}`;
  }
});
function readChecked(form, name) {
  return [...form.querySelectorAll(`input[name="${name}"]:checked`)].map((input) => input.value);
}
workspace.addEventListener("input", (event) => {
  const form = event.target.form;
  if (!form) return;
  if (form.id === "record-form") {
    const before = recordDraft.kind;
    recordDraft = {
      kind: form.querySelector('[name="kind"]:checked')?.value ?? before,
      refs: readChecked(form, "basis"),
      summary: form.elements.summary.value,
    };
    if (recordDraft.kind !== before) render();
  } else if (form.id === "report-form") {
    const claim = event.target.closest("[data-claim]")?.dataset.claim;
    if (!claim) return;
    report.draft[claim] = {
      valueId: form.elements["value-" + claim].value,
      refs: readChecked(form, "basis-" + claim),
    };
    const summary = event.target.closest("fieldset").querySelector("summary");
    if (summary) summary.textContent = basisSummary(report.draft[claim].refs.length);
  }
});
workspace.addEventListener("submit", (event) => {
  event.preventDefault();
  if (busy) return;
  if (event.target.id === "record-form") {
    const need = RECORD_KINDS[recordDraft.kind].min;
    if (recordDraft.refs.length < need) {
      notice(
        "근거를 더 골라 주세요",
        `${RECORD_KINDS[recordDraft.kind].label} 기록에는 근거가 ${need}개 이상 필요합니다.`,
      );
      render();
      return;
    }
    if (!recordDraft.summary.trim()) {
      event.target.elements.summary.focus();
      return;
    }
    saveRecord({
      sessionId: state.sessionId,
      requestId: newRequestId(),
      causationEventId: state.events.at(-1).eventId,
      record: {
        kind: recordDraft.kind,
        summary: recordDraft.summary.trim(),
        basisRefs: recordDraft.refs.map(parseRef),
      },
    });
  } else if (event.target.id === "report-form") {
    ui.modal = "confirm-report";
    render();
  }
});
sheet.addEventListener("submit", (event) => {
  event.preventDefault();
  if (busy || event.target.id !== "interview-form") return;
  const form = new FormData(event.target);
  const isEvidence = ui.intent === "present_evidence";
  if (!isEvidence && !ui.draft.trim()) {
    sheet.querySelector("input")?.focus();
    return;
  }
  const data = isEvidence ? { evidenceId: form.get("evidence") } : { text: ui.draft.trim() };
  // 약속에 증거를 고르면 그 증거를 이 주민에게 제시했을 때 서버가 약속 이행으로 기록한다(#17).
  const promised = ui.intent === "promise" ? form.get("promised") : "";
  if (promised) data.promisedEvidenceId = promised;
  send({ type: ui.intent, npcId: ui.npcId, ...data }, (r) => {
    ui.draft = "";
    ui.promisedEvidenceId = "";
    ui.modal = "interview";
    if (r.evidenceId) showItem(r.evidenceId, "자발적으로 제공된 자료");
  });
});
// 주민 행동(#82)은 조사관 요청 없이 서버에 반영되므로, 쉬는 동안 공개 상태를 다시 읽어 지도·기록에 보인다.
const liveSync = createLiveSync({
  // 폴링은 조용히 실패하고 다음 차례에 다시 읽는다. 서버 깨우기 안내는 조사관의 요청과 탭 복귀에만 띄운다.
  readState: () => getJson("/api/session", { wake: false }),
  canRead: () => Boolean(state) && !busy && document.visibilityState === "visible",
  apply(incoming) {
    if (!shouldApply(state, incoming, { busy, modal: ui.modal })) return;
    const actions = newResidentActions(state, incoming);
    state = incoming;
    // 주민의 공식 진술·자료 제공은 수첩 기록도 바꾼다. 수첩을 보고 있으면 바로, 아니면 다음에 열 때 읽는다.
    records = null;
    relations = null;
    if (ui.page === "notes") loadRecords();
    render();
    if (actions.length) say(actions.join(" "));
  },
});
liveSync.start();
// 탭을 오래 숨겨 두면 폴링이 멈춰 서버가 잠든다. 돌아왔을 때 먼저 깨워 첫 행동이 기다리지 않게 한다.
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
start(false, "start");
