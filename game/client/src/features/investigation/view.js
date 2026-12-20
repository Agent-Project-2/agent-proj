import { officialForTurn, officialStatements } from "./statements.js";

export const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/gu,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );

export function clock(minute) {
  const dayMinute = minute % 1440;
  return [Math.floor(dayMinute / 60), dayMinute % 60]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
}

export function when(minute) {
  return `${Math.floor(minute / 1440) + 1}일차 · ${clock(minute)}`;
}

export function button(cmd, label, id = "", kind = "soft") {
  return `<button type="button" class="${esc(kind)}" data-cmd="${esc(cmd)}" data-id="${esc(id)}">${esc(label)}</button>`;
}

const motives = {
  question: "질문",
  persuade: "설득",
  promise: "약속",
  present_evidence: "증거 제시",
};
const evidenceShapes = {
  E01: "page",
  E02: "clipboard",
  E03: "badge",
  E04: "spiral",
  E05: "ledger",
  E06: "badge",
  E07: "file",
  E08: "letter",
  E09: "file",
  E10: "envelope",
  E11: "tape",
  E12: "clipboard",
  E13: "letter",
  E14: "envelope",
  E15: "page",
  E16: "badge",
};

export function art(name, className = "") {
  return `<span aria-hidden="true" class="specimen ${esc(className)} shape-${esc(evidenceShapes[name] ?? name)}"></span>`;
}

const CHARACTER_ROOT = "assets/case-01/characters";

// PR #66 주민 그림. 면담 창·주민 목록은 초상화(portraits), 현장·지도 표시는 정면 서 있는 모습(sprites/south).
// 그림을 불러오지 못하면 그림만 지우고 기존 도형(.person의 색·윤곽)을 그대로 보여 준다.
export function person(npc, look = "portrait") {
  const name = esc(npc.portrait ?? npc.id);
  const file = look === "sprite" ? `sprites/${name}/south` : `portraits/${name}`;
  const size = look === "large" ? "large" : look === "sprite" ? "sprite" : "";
  return `<span aria-hidden="true" class="person art ${size}" data-person="${esc(npc.id)}"><i></i><img src="${CHARACTER_ROOT}/${file}.png" alt="" onerror="this.parentElement.classList.remove('art');this.remove()"></span>`;
}

export function dialogHead(title, kicker = "") {
  return `<header class="dialog-head"><div>${kicker ? `<p class="eyeline">${esc(kicker)}</p>` : ""}<h2 id="sheet-title">${esc(title)}</h2></div><button data-cmd="close" class="close" aria-label="닫기">×</button></header>`;
}

const current = (state) => state.places.find((p) => p.id === state.locationId);

// 조사 뒤 현재 장소에서 새로 열린 조사 대상의 이름. 공개 상태는 현재 장소의 대상만 담으므로
// 다른 장소에서 열린 대상은 그 장소에 갔을 때 보인다.
export function newlyOpened(beforeIds, state) {
  return current(state)
    .objects.filter((o) => !beforeIds.includes(o.id))
    .map((o) => o.label);
}

// 사건 배경과 수사 목적(플레이 테스트 피드백). 시작 화면과 수사 중 "사건 개요" 창이 같은 문구를 쓴다.
// 도착 시점에 조사관이 아는 내용만 적는다(사건 01 시나리오 '도입과 세계관').
export const CASE_BACKGROUND = [
  "스무 해 전 무연리에서 여섯 살 한지우가 실종됐고, 마지막으로 아이와 함께 있던 강문식이 살해를 자백해 유죄 판결을 받았다.",
  "며칠 전 한지우라고 주장하는 남자가 마을에 돌아왔고, 이후 구 마을 사무소에서 숨진 채 발견됐다. 정확한 사망 시각과 신원은 아직 확인되지 않았다.",
  "오늘 아침 강문식의 아들 강태석이 전날 18시경 자신이 그를 숨지게 했다는 자백서를 냈다.",
];
export const CASE_PURPOSE = [
  "자백이 사실과 맞는지 확인하고, 그날 밤 실제로 무슨 일이 있었는지 밝힌다.",
  "범인·범행 방법·동기·피해자 신원을 증거와 공식 진술로 입증해 최종 보고서로 제출한다.",
  "20년 전 실종의 진실, 지금의 한지우, 태석이 자백한 이유는 추가로 밝힐 수 있는 진실이다.",
];
export const CASE_METHOD = [
  "마을 지도에서 장소를 골라 이동하고, 현장 조사로 자료를 확보한다.",
  "주민을 면담해 질문·설득·약속하거나 확보한 증거를 제시한다. 서버가 승인한 공식 진술만 최종 판정의 진술 근거가 된다.",
  "수첩의 연결·모순 탭에서 근거끼리 맞춰 보고, 근거가 모이면 수첩의 최종 보고로 제출한다. 제출은 한 번만 할 수 있다.",
];
const list = (items) => `<ul>${items.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>`;

export function startView(state) {
  // 새 세션은 도착 기록 하나와 상태 버전 1로 시작한다. 수첩 기록·최종 판정은 공개 이벤트를 남기지 않고
  // 상태 버전만 올리므로, 판정만 제출한 세션도 이어서 볼 수 있게 버전까지 본다.
  const resumed = state.events.length > 1 || state.stateVersion > 1;
  return `<section class="arrival"><div class="arrival-document"><p class="eyeline">파견 기록 · 사건 01</p><h1>${esc(state.caseTitle)}</h1><p class="brief">스무 해 전 실종된 아이의 이름으로 한 남자가 돌아왔다. 그가 숨진 다음 날, 무연리에 도착한 조사관에게 자백서 한 장이 건네졌다.</p>
    <div class="case-brief"><h2>사건 배경</h2>${list(CASE_BACKGROUND)}<h2>수사 목적</h2>${list(CASE_PURPOSE)}</div>
    <dl class="specs"><div><dt>파견지</dt><dd>무연리</dd></div><div><dt>첫 수사 목표</dt><dd>자백서의 시각을 다른 기록과 대조</dd></div></dl>
    <div class="actions">${button("map", resumed ? "조사 이어가기" : "수사 시작", "", "gold")}${resumed ? button("restart", "새 조사") : ""}</div></div>
    <div class="arrival-slip"><span class="eyeline">인계 자료</span>${art("E01", "exhibit")}<h2>${esc(state.evidence.find((e) => e.id === "E01")?.title)}</h2><p>자백서의 시각을 기록관에 보관된 통화 기록과 대조한다.</p></div></section>`;
}

/** 수사 중 다시 여는 사건 개요 창의 본문. 현재 수사 목표와 확보 현황을 함께 보인다. */
export function caseBrief(state, records = null) {
  const goal = investigationGoal(state, records);
  const official = officialStatements(records).length;
  return `${dialogHead("사건 개요", "무연리 · 사건 01")}<div class="detail-body case-brief">
    <section><h3>사건 배경</h3>${list(CASE_BACKGROUND)}</section>
    <section><h3>수사 목적</h3>${list(CASE_PURPOSE)}</section>
    <section><h3>지금 할 일 · ${esc(goal.title)}</h3><p>${esc(goal.text)}</p><p class="meta">확보한 증거 ${state.evidence.length}개${records === null ? "" : ` · 공식 진술 ${official}개`}</p></section>
    <section><h3>수사 방법</h3>${list(CASE_METHOD)}</section></div>
    <div class="dialog-actions">${button("close", "돌아가기")}</div>`;
}

// 플레이어 기록(연결·모순·추론) 중 두 증거를 함께 근거로 쓴 것이 있는지.
function linked(records, a, b) {
  return (records ?? []).some(
    (r) =>
      ["link", "contradiction", "inference"].includes(r.kind) &&
      r.basisRefs.some((ref) => ref.type === "evidence" && ref.id === a) &&
      r.basisRefs.some((ref) => ref.type === "evidence" && ref.id === b),
  );
}

/**
 * 현재 수사 목표. 서버 면담 기록(제시 증거)과 수첩 기록(records, 불러오기 전이면 null)으로 정한다.
 * 자백서(E01)와 통화 기록(E04)의 대조를 수첩에 남기면 다음 목표로 넘어간다(플레이 테스트 피드백).
 */
export function investigationGoal(state, records = null) {
  const hasCall = state.evidence.some((e) => e.id === "E04");
  const presented = state.interviews.taeseok?.some((t) => t.presentedEvidenceId === "E04");
  if (hasCall && linked(records, "E01", "E04")) {
    return {
      title: "그날 밤의 진실",
      text: "자백서의 시각이 통화 기록과 맞지 않습니다. 태석이 왜 자백했는지, 그날 밤 구 마을 사무소에서 실제로 무슨 일이 있었는지 현장과 주민을 조사하세요. 근거가 모이면 수첩에서 최종 보고서를 제출합니다.",
    };
  }
  if (presented) {
    return {
      title: "자백의 시각",
      text: "자백서와 통화 기록의 시각을 수첩의 연결·모순 탭에서 대조해 기록하세요.",
    };
  }
  return {
    title: "자백의 시각",
    text: hasCall
      ? "강태석에게 통화 기록을 제시하세요."
      : "기록관에서 전날의 통화 자료를 확인하세요.",
  };
}

// 증거 본문을 확인된 사실과 이 자료만으로 알 수 없는 점으로 나눈다(플레이 테스트 피드백).
// 사건 데이터의 증거 본문은 한계를 "~알 수 없다/확정할 수 없다/적혀 있지 않다." 문장으로 끝에 적는다.
const LIMIT_SENTENCE = /(알 수 없다|확정할 수 없다|적혀 있지 않다)\.$/u;
export function detailParts(detail) {
  const sentences = String(detail ?? "")
    .split(/(?<=다\.)\s+/u)
    .filter(Boolean);
  return {
    facts: sentences.filter((s) => !LIMIT_SENTENCE.test(s)),
    limits: sentences.filter((s) => LIMIT_SENTENCE.test(s)),
  };
}

function pin(place, state, selected) {
  return `<button class="pin ${selected ? "selected" : ""}" style="--x:${place.x}%;--y:${place.y}%" data-cmd="select" data-id="${esc(place.id)}" aria-pressed="${selected}">${place.id === state.locationId ? '<i aria-label="현재 위치"></i>' : ""}${esc(place.short)}</button>`;
}

const ART_ROOT = "assets/case-01/locations";
// PR #50 단서 레이어. 대상이 열렸을 때만 배경 위에 겹친다.
const REVEAL_LAYERS = new Set(["tape", "envelope", "letter-copy", "clinic-copy"]);

// 그림을 불러오지 못하면 그 그림만 지워 깨진 이미지 표시 없이 기존 화면(캔버스 배치·조사 버튼)을 유지한다.
function artImage(className, path, alt = "", extra = "") {
  return `<img class="${className}" src="${ART_ROOT}/${path}.png" alt="${alt}"${extra} onerror="this.remove()">`;
}

export function sceneArt(place) {
  const layers = place.objects
    .filter((object) => REVEAL_LAYERS.has(object.id))
    .map((object) =>
      artImage(
        "scene-art reveal",
        `reveals/${esc(object.id)}`,
        "",
        ` data-reveal="${esc(object.id)}"`,
      ),
    )
    .join("");
  return artImage("scene-art", esc(place.id)) + layers;
}

export function exteriorArt(place) {
  const file = place.id === "square" ? place.id : `exteriors/${place.id}`;
  return artImage("exterior", esc(file), `${esc(place.name)} 외관`);
}

function objectPin(object) {
  return `<button class="hotspot ${object.inspected ? "seen" : ""}" style="--x:${object.x}%;--y:${object.y}%" data-cmd="inspect" data-id="${esc(object.id)}"><span class="object-shape" aria-hidden="true"></span><span>${object.inspected ? "✓ " : ""}${esc(object.label)}</span></button>`;
}

// 현장(standing)에서는 서 있는 그림 아래에 이름을 두고, 지도에서는 작은 그림 옆에 이름을 둔다.
function residentPin(npc, x, y, standing = false) {
  return `<button class="resident-pin ${standing ? "standing" : ""}" data-cmd="interview" data-id="${esc(npc.id)}" style="--x:${x}%;--y:${y}%" aria-label="${esc(npc.name + " 면담")}">${person(npc, "sprite")}<span>${esc(npc.name)}</span></button>`;
}

function fieldPanel(state, ui) {
  const inside = ui.page === "scene";
  const place = inside
    ? current(state)
    : (state.places.find((p) => p.id === ui.selected) ?? current(state));
  const residents = state.residents.filter((n) => n.locationId === place.id);
  // 현장에서는 주민을 먼저 그려 조사 대상이 위에 오게 한다. 서 있는 그림이 대상을 가려 누를 수 없던 문제를 막는다.
  const pins = inside
    ? residents.map((npc, i) => residentPin(npc, 45 + i * 8, 78, true)).join("") +
      place.objects.map(objectPin).join("")
    : state.places.map((p) => pin(p, state, p.id === place.id)).join("") +
      state.residents
        .map((n) => {
          const p = state.places.find((p) => p.id === n.locationId);
          return residentPin(n, p.residentX ?? p.x + 5, p.residentY ?? p.y + 8);
        })
        .join("");
  const footer = inside
    ? `<div class="object-list">${place.objects.map((o) => button("inspect", (o.inspected ? "✓ " : "") + o.label, o.id, "small-btn")).join("")}${residents.map((n) => button("interview", n.name + " 면담", n.id, "small-btn")).join("")}</div>`
    : `${exteriorArt(place)}<div><p class="eyeline">${place.id === state.locationId ? "현재 위치" : "선택 장소"}</p><h3>${esc(place.name)}</h3><p>${esc(place.summary)}</p></div>${button("enter", place.id === state.locationId ? "현장 조사" : "이동하여 조사", place.id, "gold")}`;
  return `<section class="panel"><header class="panel-head"><div><p class="eyeline">${inside ? "현장 조사" : "무연리 · 사건 01"}</p><h1>${inside ? esc(place.name) : "마을 지도"}</h1></div>
     ${inside ? button("map", "마을 지도", "", "text-btn") : `<span class="meta">장소 ${state.places.length}곳</span>`}</header>
    <div class="viewport ${inside ? "pan" : ""}" id="stage" ${inside ? 'tabindex="0" role="region" aria-label="현장 좌우 탐색"' : ""}>
      <div class="world ${inside ? "wide" : ""}" data-place="${esc(inside ? place.id : "map")}">
        <canvas class="layout" aria-hidden="true" width="800" height="320"></canvas>${inside ? sceneArt(place) : ""}${pins}
      </div></div>
    ${inside ? '<p class="pan-hint">현장 그림을 좌우로 밀거나, 양끝에 포인터를 두거나 ← → 키로 현장을 살펴보세요.</p>' : ""}
    <div class="map-foot">${footer}</div></section>`;
}

export function fieldView(state, ui, records = null) {
  const latest = state.events.at(-1);
  const residents = state.residents
    .map((n) => {
      const place = state.places.find((p) => p.id === n.locationId);
      return `<button class="resident" data-cmd="interview" data-id="${esc(n.id)}">${person(n)}<span><strong>${esc(n.name)}</strong><small>${esc(place.short)} · ${esc(n.occupation)}</small><small>${esc(n.activity)}</small></span><span aria-hidden="true">›</span></button>`;
    })
    .join("");
  const goal = investigationGoal(state, records);
  return `<div class="field-grid"><div>${fieldPanel(state, ui)}
    <section class="recent"><strong>최근 활동</strong><time>${clock(latest.gameMinute)}</time><span>${esc(latest.text)}</span>${button("log", "기록 보기", "", "text-btn")}</section></div>
    <aside><section class="goal"><p class="eyeline">수사 목표</p><h2>${esc(goal.title)}</h2><p>${esc(goal.text)}</p>${button("brief", "사건 개요 다시 보기", "", "text-btn")}</section><section class="panel"><header class="panel-head"><h2>마을 주민</h2><span class="meta">${state.residents.length}명</span></header>${residents}</section></aside></div>`;
}

// records: 수첩 기록(공식 진술 표시, #76). pick: 진술을 다음 수첩 기록의 근거로 고르는 버튼(#8 2-14).
// selected는 고른 근거 키 목록이다.
function interviewRecord(state, npc, turn, records = null, pick = false, selected = []) {
  const evidence = state.evidence.find((e) => e.id === turn.presentedEvidenceId);
  const prompt = evidence ? evidence.title : turn.question;
  // 서버가 승인한 공식 진술이면 기준 문구를 함께 보인다(#76 합의). 일반 답변과 구분된다.
  const statement = officialForTurn(records, turn.eventId);
  // 답변이 기준 문구와 같으면 한 번만 보이고 공식 진술 표시만 붙인다(플레이 테스트: 중복 표시).
  const same = statement && statement.text.trim() === String(turn.text ?? "").trim();
  const official = statement
    ? `<p class="official"><strong>공식 진술로 기록됨</strong>${same ? "" : ` ${esc(statement.text)}`}</p>`
    : "";
  const finding = evidence
    ? `<p class="finding">제시한 증거의 사건 시각 · ${esc(evidence.eventTime)}</p>`
    : "";
  const key = `statement:${turn.eventId}`;
  const chosen = selected.includes(key);
  const action =
    pick && turn.text && turn.eventId
      ? `<button type="button" class="text-btn" data-cmd="note-ref" data-id="${esc(key)}" aria-pressed="${chosen}">${chosen ? "수첩 근거에서 빼기" : "수첩 근거로 고르기"}</button>`
      : "";
  return `<article class="record"><header><strong>${esc(npc.name)} · ${esc(motives[turn.intent])}</strong><time>${when(turn.gameMinute)}</time></header>
    <p class="prompt">${esc(prompt)}</p>${turn.text ? `<p class="answer">${esc(turn.text)}</p>` : "<small>면담 접수 · 응답 문구 미연결</small>"}${official}${finding}${action}</article>`;
}

// extraTabs: 화면 조립부가 넘기는 추가 탭 [id, 제목, 개수, 본문 HTML]. 수첩 기록·타임라인(#13)이 쓴다.
export function notebook(state, selectedTab, extraTabs = [], records = null) {
  const turns = Object.values(state.interviews)
    .flat()
    .sort((a, b) => b.gameMinute - a.gameMinute);
  const tabs = [
    ["evidence", "확보한 증거", state.evidence.length],
    ["statements", "면담 기록", turns.length],
    ["events", "활동 기록", state.events.length],
    ...extraTabs.map(([id, title, count]) => [id, title, count]),
  ];
  const extra = extraTabs.find(([id]) => id === selectedTab);
  let rows;
  if (extra) {
    rows = extra[3];
  } else if (selectedTab === "evidence") {
    rows = state.evidence
      .map(
        (e) =>
          `<button class="note-card" data-cmd="evidence" data-id="${esc(e.id)}">${art(e.id)}<span><small>${esc(e.id)} · ${esc(e.kind)}</small><strong>${esc(e.title)}</strong><small>${esc(e.source)}</small></span><span aria-hidden="true">›</span></button>`,
      )
      .join("");
  } else if (selectedTab === "statements") {
    rows =
      turns
        .map((t) =>
          interviewRecord(
            state,
            state.residents.find((n) => n.id === t.sourceId),
            t,
            records,
          ),
        )
        .join("") || '<p class="empty">아직 면담 기록이 없습니다.</p>';
  } else {
    rows = state.events
      .toReversed()
      .map(
        (e) =>
          `<article class="event"><time>${when(e.gameMinute)}</time><span>${esc(e.text)}</span></article>`,
      )
      .join("");
  }
  return `<section class="panel notebook"><header class="panel-head"><div><p class="eyeline">무연리 · 사건 01</p><h1>수사 수첩</h1></div><div class="head-actions">${button("brief", "사건 개요")}${button("report", "최종 보고", "", "gold")}${button("restart", "새 조사")}</div></header>
    <nav class="tabs" aria-label="수첩 분류">${tabs.map(([id, title, count]) => `<button data-cmd="tab" data-id="${id}" aria-pressed="${id === selectedTab}">${title}${count === null ? "" : " " + count}</button>`).join("")}</nav><div class="notes-body">${rows}</div></section>`;
}

// records: 수첩 기록(공식 진술 표시). notes: 화면 조립부가 넘기는 수첩 칸 HTML(report.js interviewNotes),
// noteRefs: 고른 수첩 근거 키.
export function interview(state, ui, records = null, notes = "", noteRefs = []) {
  const npc = state.residents.find((n) => n.id === ui.npcId);
  const turns = state.interviews[npc.id] ?? [];
  const tabs = Object.entries(motives)
    .map(
      ([id, title]) =>
        `<button type="button" data-cmd="intent" data-id="${id}" aria-pressed="${id === ui.intent}">${title}</button>`,
    )
    .join("");
  const evidenceMode = ui.intent === "present_evidence";
  const shown = state.evidence.find((e) => e.id === ui.selectedEvidenceId) ?? state.evidence[0];
  const field = evidenceMode
    ? `<label for="evidence-select">확보한 증거</label><select id="evidence-select" name="evidence" required>${state.evidence.map((e) => `<option value="${esc(e.id)}" ${e.id === ui.selectedEvidenceId ? "selected" : ""}>${esc(e.id)} · ${esc(e.title)}</option>`).join("")}</select>${shown ? `<p class="evidence-hint" id="evidence-hint">출처 · ${esc(shown.source)} · 사건 시각 · ${esc(shown.eventTime)}</p>` : ""}`
    : `<label for="speech-input">${esc(motives[ui.intent])} 내용</label><input id="speech-input" name="text" maxlength="240" required autocomplete="off" value="${esc(ui.draft)}">`;
  // 약속(#17): 이 주민에게 보여 주겠다고 약속할 증거를 고를 수 있다. 고르지 않으면 이행을 확인하지 않는다.
  const promise =
    ui.intent === "promise"
      ? `<div class="promise-pick"><label for="promised-select">보여 주기로 약속할 증거 (선택)</label><select id="promised-select" name="promised"><option value="">고르지 않음</option>${state.evidence.map((e) => `<option value="${esc(e.id)}" ${e.id === ui.promisedEvidenceId ? "selected" : ""}>${esc(e.id)} · ${esc(e.title)}</option>`).join("")}</select><p class="evidence-hint">고른 증거를 나중에 이 주민에게 제시하면 약속을 지킨 것으로 기록됩니다.</p></div>`
      : "";
  return `${dialogHead("주민 면담", current(state).name)}
    <div class="interview-profile">${person(npc, "large")}<div><small>${esc(npc.occupation)}</small><h3>${esc(npc.name)}</h3><p>${esc(npc.attitude)}</p></div></div>
    <section id="transcript" tabindex="0" aria-label="이전 대화">${turns.map((t) => interviewRecord(state, npc, t, records, true, noteRefs)).join("") || '<p class="empty">이 주민과의 첫 면담입니다.</p>'}</section>${notes}
    <form id="interview-form"><div class="tabs">${tabs}</div><div class="compose">${field}<button class="gold" type="submit">${evidenceMode ? "제시" : "전송"}</button>${promise}</div></form>
    <footer class="dialog-actions">${button("end", "면담 종료")}</footer>`;
}
