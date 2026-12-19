import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { panSpeed } from "../src/features/investigation/edge-pan.js";
import {
  clock,
  esc,
  exteriorArt,
  caseBrief,
  detailParts,
  fieldView,
  interview,
  investigationGoal,
  newlyOpened,
  notebook,
  person,
  sceneArt,
  startView,
  when,
} from "../src/features/investigation/view.js";

// 서버 회귀 테스트가 실제 GameSession과 대조하는 계약 예시를 화면 입력으로 쓴다.
const example = JSON.parse(
  readFileSync(
    new globalThis.URL("../../../shared/contracts/game/examples/session-new.json", import.meta.url),
    "utf8",
  ),
);
const fresh = () => structuredClone(example.response);
const ui = (overrides = {}) => ({
  page: "map",
  tab: "evidence",
  selected: null,
  npcId: null,
  intent: "question",
  draft: "",
  ...overrides,
});

test("시각은 일차와 24시간 표기로 바꾼다", () => {
  assert.equal(clock(540), "09:00");
  assert.equal(clock(1440 + 75), "01:15");
  assert.equal(when(1440 + 75), "2일차 · 01:15");
});

test("화면 문자열은 HTML 특수문자를 이스케이프한다", () => {
  assert.equal(esc(`<a href="x">'&'</a>`), "&lt;a href=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/a&gt;");
  assert.equal(esc(undefined), "");
});

test("가장자리 이동 속도는 가운데에서 0이고 양끝으로 갈수록 빨라진다", () => {
  assert.equal(panSpeed(400, 800), 0);
  assert.equal(panSpeed(-1, 800), 0);
  assert.equal(panSpeed(0, 800), -460);
  assert.equal(panSpeed(800, 800), 460);
  assert.ok(panSpeed(10, 800) < panSpeed(40, 800));
  assert.ok(panSpeed(5, 30) < 0 && panSpeed(25, 30) > 0, "좁은 화면은 절반 폭을 가장자리로 쓴다");
});

test("시작 화면은 새 세션과 이어하기를 구분한다", () => {
  const state = fresh();
  const html = startView(state);
  assert.match(html, new RegExp(state.caseTitle));
  assert.match(html, /수사 시작/);
  assert.doesNotMatch(html, /새 조사/);
  state.events.push({ ...state.events[0], id: "extra" });
  assert.match(startView(state), /조사 이어가기/);
});

test("판정이나 수첩 기록만 남은 세션도 이어하기와 새 조사를 보여 준다", () => {
  const state = fresh();
  assert.equal(state.events.length, 1);
  state.stateVersion += 1;
  const html = startView(state);
  assert.match(html, /조사 이어가기/);
  assert.match(html, /새 조사/);
});

test("마을 지도는 계약 예시의 장소와 주민을 모두 표시한다", () => {
  const state = fresh();
  const html = fieldView(state, ui({ selected: state.locationId }));
  for (const place of state.places) assert.match(html, new RegExp(`data-id="${place.id}"`));
  for (const npc of state.residents) assert.match(html, new RegExp(`${npc.name} 면담`));
  assert.match(html, /현장 조사/);
});

test("현장 화면은 현재 장소의 조사 대상을 버튼으로 낸다", () => {
  const state = fresh();
  const place = state.places.find((p) => p.id === state.locationId);
  const html = fieldView(state, ui({ page: "scene" }));
  assert.ok(place.objects.length > 0);
  for (const object of place.objects)
    assert.match(html, new RegExp(`data-cmd="inspect" data-id="${object.id}"`));
});

test("수첩은 증거·면담·활동 기록 탭을 낸다", () => {
  const state = fresh();
  const html = notebook(state, "evidence");
  assert.match(html, new RegExp(`확보한 증거 ${state.evidence.length}`));
  assert.match(html, /면담 기록 0/);
  for (const e of state.evidence) assert.match(html, new RegExp(`data-id="${e.id}"`));
  assert.match(notebook(state, "statements"), /아직 면담 기록이 없습니다/);
});

test("면담 창은 약속 의도에서 약속할 증거를 고를 수 있다(#17)", () => {
  const state = fresh();
  const npc = state.residents.find((n) => n.locationId === state.locationId) ?? state.residents[0];
  state.locationId = npc.locationId;
  assert.doesNotMatch(interview(state, ui({ npcId: npc.id })), /id="promised-select"/);
  const first = state.evidence[0];
  const html = interview(
    state,
    ui({ npcId: npc.id, intent: "promise", promisedEvidenceId: first.id }),
  );
  assert.match(html, /id="speech-input"/);
  assert.match(html, /id="promised-select"/);
  assert.match(html, /<option value="">고르지 않음<\/option>/);
  assert.ok(html.includes(`value="${first.id}" selected`));
});

test("면담 창은 증거 제시 의도에서 확보 증거 목록을 보인다", () => {
  const state = fresh();
  const npc = state.residents.find((n) => n.locationId === state.locationId) ?? state.residents[0];
  state.locationId = npc.locationId;
  assert.match(interview(state, ui({ npcId: npc.id })), /id="speech-input"/);
  const html = interview(state, ui({ npcId: npc.id, intent: "present_evidence" }));
  assert.match(html, /id="evidence-select"/);
  for (const e of state.evidence) assert.match(html, new RegExp(`value="${e.id}"`));
  const first = state.evidence[0];
  assert.match(html, /id="evidence-hint"/);
  assert.ok(html.includes(`출처 · ${first.source} · 사건 시각 · ${first.eventTime}`));
});

test("면담 기록의 진술은 수첩 근거로 고를 수 있고 수첩 칸을 함께 그린다", () => {
  const state = fresh();
  const npc = state.residents[0];
  state.locationId = npc.locationId;
  state.interviews[npc.id] = [
    {
      eventId: "ev-5",
      sourceId: npc.id,
      gameMinute: 860,
      intent: "question",
      question: "어디 있었나요?",
      presentedEvidenceId: null,
      text: "집에 있었습니다.",
    },
    {
      eventId: "ev-6",
      sourceId: npc.id,
      gameMinute: 862,
      intent: "question",
      question: "응답 없음",
      presentedEvidenceId: null,
      text: "",
    },
  ];
  const html = interview(
    state,
    ui({ npcId: npc.id }),
    null,
    '<details class="interview-notes"></details>',
  );
  assert.match(
    html,
    /data-cmd="note-ref" data-id="statement:ev-5" aria-pressed="false">수첩 근거로 고르기/,
  );
  assert.doesNotMatch(html, /statement:ev-6/, "응답 문구가 없는 기록은 근거로 고를 수 없다");
  assert.match(html, /<\/section><details class="interview-notes">/);
  const chosen = interview(state, ui({ npcId: npc.id }), null, "", ["statement:ev-5"]);
  assert.match(chosen, /aria-pressed="true">수첩 근거에서 빼기/);
});

test("sceneArt layers PR #50 reveals only for opened objects", () => {
  const place = { id: "office", objects: [{ id: "scene-report" }, { id: "tape" }] };
  const html = sceneArt(place);
  assert.match(html, /assets\/case-01\/locations\/office\.png/u);
  assert.match(html, /reveals\/tape\.png/u);
  assert.doesNotMatch(html, /envelope/u);
  assert.doesNotMatch(sceneArt({ id: "office", objects: [] }), /reveals/u);
});

test("every location image removes itself when it fails to load", () => {
  const place = { id: "archive", name: "기록관", objects: [{ id: "envelope" }, { id: "tape" }] };
  const html = sceneArt(place) + exteriorArt(place);
  const images = html.match(/<img\b[^>]*>/gu);
  assert.equal(images.length, 4);
  for (const image of images) assert.match(image, /onerror="this\.remove\(\)"/u);
});

test("exteriorArt uses the square scene for the outdoor square", () => {
  assert.match(exteriorArt({ id: "square", name: "광장" }), /locations\/square\.png/u);
  assert.match(exteriorArt({ id: "cafe", name: "카페" }), /exteriors\/cafe\.png/u);
});

test("조사 뒤 현재 장소에서 새로 열린 대상만 알린다", () => {
  const state = fresh();
  const place = state.places.find((p) => p.id === state.locationId);
  const before = place.objects.map((o) => o.id);
  assert.deepEqual(newlyOpened(before, state), []);
  place.objects.push({ id: "envelope", label: "접힌 봉투", x: 1, y: 1, inspected: false });
  assert.deepEqual(newlyOpened(before, state), ["접힌 봉투"]);
});

test("수사 목표는 서버 면담 기록의 제시 증거로 진행한다", () => {
  const state = fresh();
  assert.match(fieldView(state, ui()), /기록관에서 전날의 통화 자료/);
  state.evidence.push({
    ...state.evidence[0],
    id: "E04",
    title: "19시 통화 기록",
    eventTime: "전날 19:00",
  });
  assert.match(fieldView(state, ui()), /강태석에게 통화 기록을 제시하세요/);
  state.interviews.taeseok = [
    {
      eventId: "ev-9",
      sourceId: "taeseok",
      gameMinute: 900,
      kind: "testimony",
      intent: "present_evidence",
      question: null,
      presentedEvidenceId: "E04",
      text: "그 시각은…",
    },
  ];
  assert.match(fieldView(state, ui()), /연결·모순 탭에서 대조해 기록하세요/);
  // 자백서와 통화 기록을 함께 근거로 쓴 수첩 기록을 남기면 다음 목표로 넘어간다.
  const contradiction = {
    id: "rec-1",
    kind: "contradiction",
    summary: "자백 시각 뒤에도 살아 있었다",
    basisRefs: [
      { type: "evidence", id: "E01" },
      { type: "evidence", id: "E04" },
    ],
    gameMinute: 910,
  };
  const next = fieldView(state, ui(), [contradiction]);
  assert.match(next, /그날 밤의 진실/);
  assert.doesNotMatch(next, /연결·모순 탭에서 대조해/);
  assert.equal(investigationGoal(state, [contradiction]).title, "그날 밤의 진실");
  assert.equal(
    investigationGoal(state, [{ ...contradiction, basisRefs: [contradiction.basisRefs[0]] }]).title,
    "자백의 시각",
  );
  const npc = state.residents.find((n) => n.id === "taeseok");
  state.locationId = npc.locationId;
  assert.match(interview(state, ui({ npcId: "taeseok" })), /제시한 증거의 사건 시각 · 전날 19:00/);
});

test("주민 그림은 화면별로 초상화·서 있는 그림을 쓰고, 실패하면 도형으로 돌아간다", () => {
  const npc = { id: "haewon", portrait: "haewon", name: "윤해원" };
  assert.match(person(npc), /characters\/portraits\/haewon\.png/u);
  assert.match(person(npc, "large"), /class="person art large"/u);
  assert.match(person(npc, "sprite"), /characters\/sprites\/haewon\/south\.png/u);
  // 그림을 못 불러오면 art 표시를 지워 기존 도형(::before·::after·i)을 다시 보인다.
  assert.match(
    person(npc),
    /onerror="this\.parentElement\.classList\.remove\('art'\);this\.remove\(\)"/u,
  );
  // 장식 그림이라 보조 기술에는 이름을 따로 읽힌다.
  assert.match(person(npc), /aria-hidden="true"/u);
  assert.match(person(npc), /alt=""/u);
  // 그림 파일 이름은 공개 상태의 portrait 값을 이스케이프해 쓴다.
  assert.doesNotMatch(person({ id: "x", portrait: '"><script>' }), /<script>/u);
});

test("현장·지도·면담 화면이 계약 예시의 주민 그림을 연결한다", () => {
  const state = fresh();
  const map = fieldView(state, ui({ selected: state.locationId }));
  const scene = fieldView(state, ui({ page: "scene", selected: state.locationId }));
  for (const npc of state.residents) {
    assert.match(map, new RegExp(`sprites/${npc.portrait}/south\\.png`, "u"));
    assert.match(map, new RegExp(`portraits/${npc.portrait}\\.png`, "u"));
  }
  assert.match(scene, /class="resident-pin standing"/u);
  // 같은 층에서는 나중에 그린 것이 위에 온다. 조사 대상이 서 있는 주민 그림 뒤에 가려지지 않아야 한다.
  assert.ok(
    scene.lastIndexOf('class="resident-pin standing"') < scene.indexOf('class="hotspot'),
    "현장 조사 대상은 주민 그림보다 나중에 그린다",
  );
  const npc = state.residents[0];
  const sheet = interview(state, ui({ npcId: npc.id }));
  assert.match(sheet, new RegExp(`portraits/${npc.portrait}\\.png`, "u"));
});

test("사건 개요는 배경·수사 목적·현재 목표를 시작 화면과 수사 중 모두 보인다", () => {
  const state = fresh();
  const start = startView(state);
  assert.match(start, /사건 배경/);
  assert.match(start, /수사 목적/);
  const brief = caseBrief(state, []);
  assert.match(brief, /사건 배경/);
  assert.match(brief, /지금 할 일 · 자백의 시각/);
  assert.match(brief, /공식 진술 0개/);
  assert.match(fieldView(state, ui()), /data-cmd="brief"/);
});

test("증거 본문은 확인된 사실과 이 자료만으로 알 수 없는 점으로 나뉜다", () => {
  const caseData = JSON.parse(
    readFileSync(
      new globalThis.URL("../../server/app/game/data/case-01.json", import.meta.url),
      "utf8",
    ),
  );
  for (const [id, evidence] of Object.entries(caseData.evidence)) {
    const { facts, limits } = detailParts(evidence.detail);
    assert.ok(facts.length > 0, `${id}: 확인된 사실이 있어야 한다`);
    assert.equal([...facts, ...limits].join(" "), evidence.detail, `${id}: 문장을 잃지 않는다`);
    // 조사 방향(해야 한다)은 증거 사실 문장에 섞지 않는다.
    assert.doesNotMatch(evidence.detail, /해야 한다/, id);
  }
  assert.deepEqual(detailParts(caseData.evidence.E01.detail).limits, [
    "적힌 시각과 경위가 실제와 맞는지는 자백서만으로 알 수 없다.",
  ]);
});
