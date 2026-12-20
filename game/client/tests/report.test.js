import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  basisItems,
  basisSummary,
  deductionClaims,
  endingReactions,
  interviewNotes,
  parseRef,
  recordsTab,
  refKey,
  relationsTab,
  reportSummary,
  reportView,
  timelineTab,
  verdictView,
} from "../src/features/investigation/report.js";
import { officialForTurn, officialStatements } from "../src/features/investigation/statements.js";
import { interview, notebook } from "../src/features/investigation/view.js";

const read = (path) =>
  JSON.parse(
    readFileSync(new globalThis.URL(`../../../shared/contracts/${path}`, import.meta.url), "utf8"),
  );
// 화면 입력은 서버 회귀 테스트가 실제 서버와 대조하는 계약 예시를 쓴다.
const session = read("game/examples/session-new.json").response;
const deduction = read("npc/examples/deduction.json");
const fresh = () => structuredClone(session);

const OPTIONS = [
  {
    claimType: "culprit",
    label: "범인",
    question: "누구인가?",
    current: true,
    options: [
      { id: "haewon", label: "윤해원" },
      { id: "taeseok", label: "강태석" },
    ],
  },
  {
    claimType: "victim",
    label: "피해자 신원",
    question: "누가 숨졌나?",
    current: true,
    options: [{ id: "yoonjae", label: "박윤재" }],
  },
  {
    claimType: "actualIdentity",
    label: "실제 한지우",
    question: "지금은 누구인가?",
    current: false,
    options: [{ id: "seonwoo", label: "이선우" }],
  },
];

function withStatement(state) {
  state.interviews.taeseok = [
    {
      eventId: "ev-3",
      sourceId: "taeseok",
      gameMinute: 850,
      kind: "testimony",
      intent: "question",
      question: "어제 몇 시에 사무소에 있었나요?",
      presentedEvidenceId: null,
      text: "여섯 시쯤이었습니다.",
    },
  ];
  return state;
}

test("근거 키는 종류와 ID를 왕복한다", () => {
  const ref = { type: "statement", id: "ev-3" };
  assert.deepEqual(parseRef(refKey(ref)), ref);
});

test("근거 목록은 확보한 증거와 공개 진술만 낸다", () => {
  const items = basisItems(withStatement(fresh()));
  assert.deepEqual(
    items.map((item) => item.key),
    ["evidence:E01", "statement:ev-3"],
  );
  assert.match(items[1].label, /강태석 면담 답변/);
});

test("수첩 기록 탭은 플레이어 기록과 근거를 표시하고 양식을 낸다", () => {
  const state = withStatement(fresh());
  const records = [
    {
      id: "evidence.E01",
      kind: "evidence",
      summary: "태석의 자백서",
      basisRefs: [{ type: "evidence", id: "E01" }],
      gameMinute: 840,
    },
    {
      id: "note-1",
      kind: "contradiction",
      summary: "자백 시각과 진술이 다르다 <b>",
      basisRefs: [
        { type: "evidence", id: "E01" },
        { type: "statement", id: "ev-3" },
      ],
      gameMinute: 852,
    },
  ];
  const html = recordsTab(state, records, {
    kind: "contradiction",
    refs: ["evidence:E01"],
    summary: "",
  });
  assert.match(html, /id="record-form"/);
  assert.match(html, /모순/);
  assert.match(html, /&lt;b&gt;/);
  assert.match(html, /value="evidence:E01" checked/);
  assert.match(html, /최소 2개/);
  assert.doesNotMatch(html, /note-evidence/, "자동 증거 항목은 기록 목록에 중복 표시하지 않는다");
  assert.match(recordsTab(state, null, { kind: "link", refs: [], summary: "" }), /불러오는 중/);
});

test("타임라인은 확보 시각과 증거의 사건 시각을 함께 보인다", () => {
  const state = fresh();
  const html = timelineTab(state, [
    {
      id: "evidence.E01",
      kind: "evidence",
      summary: "태석의 자백서",
      basisRefs: [{ type: "evidence", id: "E01" }],
      gameMinute: 840,
    },
  ]);
  assert.match(html, /1일차 · 14:00/);
  assert.match(
    html,
    new RegExp(`사건 시각 · ${state.evidence[0].eventTime.replace(/[()]/gu, ".")}`),
  );
});

test("수첩은 추가 탭과 최종 보고 버튼을 낸다", () => {
  const html = notebook(fresh(), "records", [
    ["records", "연결·모순", 0, "<p>본문</p>"],
    ["timeline", "타임라인", null, ""],
  ]);
  assert.match(html, /data-cmd="report"/);
  assert.match(html, /연결·모순 0/);
  assert.match(html, />타임라인</);
  assert.match(html, /<p>본문<\/p>/);
});

test("보고서 양식은 주장마다 선택지와 근거를 내고 정답은 모른다", () => {
  const state = fresh();
  const html = reportView(state, {
    options: OPTIONS,
    verdict: null,
    draft: { culprit: { valueId: "haewon", refs: ["evidence:E01"] } },
  });
  assert.match(html, /id="report-form"/);
  assert.match(html, /<option value="haewon" selected>/);
  assert.match(html, /name="basis-culprit" value="evidence:E01" checked/);
  assert.match(html, /추가 진실/);
  assert.match(reportView(state, { options: null }), /불러오는 중/);
});

test("선택한 주장만 계약 Deduction.claims로 바꾼다", () => {
  const claims = deductionClaims(OPTIONS, {
    culprit: { valueId: "haewon", refs: ["evidence:E01", "statement:ev-3"] },
    victim: { valueId: "", refs: ["evidence:E01"] },
  });
  assert.deepEqual(claims, [
    {
      claimType: "culprit",
      valueId: "haewon",
      basisRefs: [
        { type: "evidence", id: "E01" },
        { type: "statement", id: "ev-3" },
      ],
    },
  ]);
});

test("판정 결과는 계약 예시의 엔딩과 주장별 입증 상태를 표시한다", () => {
  const example = deduction.find((item) => item.expected.ending === "incomplete").expected;
  const html = verdictView(fresh(), {
    options: OPTIONS,
    verdict: example,
    ending: { title: "증명하지 못한 진실", text: "유보" },
  });
  assert.match(html, /Incomplete 엔딩/);
  assert.match(html, /증명하지 못한 진실/);
  assert.match(html, /사건 미해결/);
  assert.match(html, /입증 부족/);
  assert.match(html, /근거 없음/);
  assert.match(html, /data-cmd="restart"/);
  const solved = deduction.find((item) => item.expected.ending === "true").expected;
  assert.match(
    verdictView(fresh(), { options: OPTIONS, verdict: solved, ending: { title: "t", text: "x" } }),
    /사건 해결/,
  );
});

test("면담 수첩 칸은 이 주민 진술·제시 증거를 쓴 기록과 고른 근거만 보인다", () => {
  const state = withStatement(fresh());
  const records = [
    {
      id: "evidence.E01",
      kind: "evidence",
      summary: "태석의 자백서",
      basisRefs: [{ type: "evidence", id: "E01" }],
      gameMinute: 840,
    },
    {
      id: "note-1",
      kind: "contradiction",
      summary: "자백 시각과 진술이 다르다",
      basisRefs: [
        { type: "evidence", id: "E01" },
        { type: "statement", id: "ev-3" },
      ],
      gameMinute: 852,
    },
    {
      id: "note-2",
      kind: "inference",
      summary: "다른 주민 관련 <i>",
      basisRefs: [{ type: "statement", id: "ev-99" }],
      gameMinute: 860,
    },
  ];
  const html = interviewNotes(state, records, "taeseok", []);
  assert.match(html, /자백 시각과 진술이 다르다/);
  assert.doesNotMatch(html, /다른 주민 관련/, "다른 주민의 근거만 쓴 기록은 보이지 않는다");
  assert.doesNotMatch(html, /note-evidence/, "자동 증거 항목은 표시하지 않는다");
  assert.doesNotMatch(html, /<details[^>]*open/);

  const chosen = interviewNotes(state, records, "taeseok", ["statement:ev-3"]);
  assert.match(chosen, /<details class="interview-notes" open>/);
  assert.match(chosen, /다음 수첩 기록 근거 1개 · 강태석 면담 답변/);

  assert.match(interviewNotes(state, null, "taeseok", []), /불러오는 중/);
  assert.match(interviewNotes(state, [], "yeojin", []), /남긴 연결·모순 기록이 없습니다/);
});

test("판정 화면은 마지막 대사를 불러오는 동안에도 종료 버튼을 보인다", () => {
  const example = deduction.find((item) => item.expected.ending === "true").expected;
  const html = verdictView(fresh(), {
    options: OPTIONS,
    verdict: example,
    ending: { title: "t", text: "x" },
    reactions: { phase: "loading" },
  });
  assert.match(html, /aria-busy="true"/);
  assert.match(html, /마지막으로 남길 말을 고르는 중/);
  assert.match(html, /data-cmd="restart"/);
  assert.match(html, /data-cmd="notes"/);
  // 요청 전(null)도 불러오는 중으로 보인다.
  assert.match(endingReactions(fresh(), null), /고르는 중/);
});

test("마지막 대사는 주민 그림·이름과 함께 표시하고 기본 대사를 구분한다", () => {
  const state = fresh();
  const [first, second] = state.residents;
  const html = endingReactions(state, {
    phase: "ready",
    items: [
      { npcId: first.id, status: "generated", text: "<b>끝까지 확인해 주셨군요.</b>" },
      { npcId: second.id, status: "fallback", text: "확인된 기록은 남겠지요." },
      { npcId: "unknown", status: "generated", text: "보이면 안 되는 대사" },
    ],
  });
  assert.equal((html.match(/class="record ending-line"/g) ?? []).length, 2);
  assert.ok(html.indexOf(first.name) < html.indexOf(second.name));
  assert.match(html, new RegExp(`data-person="${first.id}"`));
  assert.match(html, /&lt;b&gt;끝까지 확인해 주셨군요/);
  assert.equal((html.match(/기본 대사/g) ?? []).length, 1);
  assert.ok(html.indexOf("기본 대사") > html.indexOf(second.name));
  assert.doesNotMatch(html, /보이면 안 되는 대사/);
  assert.match(html, /조사를 마쳤습니다/);
});

test("면담한 주민이 없거나 불러오지 못하면 안내와 다시 불러오기를 보인다", () => {
  const none = endingReactions(fresh(), { phase: "ready", items: [] });
  assert.match(none, /면담한 주민이 없어/);
  assert.match(none, /조사를 마쳤습니다/);
  const failed = endingReactions(fresh(), { phase: "failed" });
  assert.match(failed, /role="alert"/);
  assert.match(failed, /판정 결과는 그대로/);
  assert.match(failed, /data-cmd="reactions"/);
});

// 서버 수첩의 공식 진술 기록(`official.<statementId>`) 형식. 첫 근거는 진술 ID, 다음은 면담 답변이다.
const OFFICIAL = {
  id: "official.st-taeseok-protection-motive",
  kind: "statement",
  summary: "강태석은 이선우를 보호하기 위해 자신이 상대를 숨지게 했다고 허위 자백했다.",
  basisRefs: [
    { type: "statement", id: "st-taeseok-protection-motive" },
    { type: "statement", id: "ev-3" },
    { type: "evidence", id: "E01" },
  ],
  gameMinute: 850,
};

test("근거 목록은 수첩의 승인된 공식 진술을 진술 ID로 더하고, 그 면담 답변은 한 번만 보인다", () => {
  const items = basisItems(withStatement(fresh()), [OFFICIAL]);
  // 공식 진술로 승인된 면담 답변(ev-3)은 같은 내용이 두 번 보이지 않게 목록에서 뺀다.
  assert.deepEqual(
    items.map((item) => item.key),
    ["evidence:E01", "statement:st-taeseok-protection-motive"],
  );
  assert.match(items[1].label, /^공식 진술 · .*강태석은 이선우를/);
  // 그 답변을 근거로 남긴 이전 기록은 여전히 이름으로 보인다.
  const html = recordsTab(
    withStatement(fresh()),
    [
      OFFICIAL,
      {
        id: "rec-1",
        kind: "inference",
        summary: "태석이 감싼다",
        basisRefs: [{ type: "statement", id: "ev-3" }],
        gameMinute: 860,
      },
    ],
    { kind: "inference", refs: [], summary: "" },
  );
  assert.match(html, /<li>강태석 면담 답변 · .*여섯 시쯤/);
});

test("면담 답변이 공식 진술 기준 문구와 같으면 한 번만 보이고 타임라인도 한 줄이다", () => {
  const state = withStatement(fresh());
  state.interviews.taeseok[0].text = OFFICIAL.summary;
  const html = interview(state, { npcId: "taeseok", intent: "question", draft: "" }, [OFFICIAL]);
  assert.equal(html.split("강태석은 이선우를").length - 1, 1);
  assert.match(html, /공식 진술로 기록됨<\/strong><\/p>/);
  const timeline = timelineTab(state, [
    {
      id: "statement.ev-3",
      kind: "statement",
      summary: `강태석: ${OFFICIAL.summary}`,
      basisRefs: [{ type: "statement", id: "ev-3" }],
      gameMinute: 850,
    },
    OFFICIAL,
  ]);
  assert.equal(timeline.split("강태석은 이선우를").length - 1, 1);
  assert.match(timeline, /<strong>공식 진술<\/strong>/);
});

test("공식 진술은 면담 답변과 이어지고 수첩 기록이 없으면 비어 있다", () => {
  assert.deepEqual(officialStatements(null), []);
  const [statement] = officialStatements([OFFICIAL, { ...OFFICIAL, id: "statement.ev-3" }]);
  assert.equal(statement.statementId, "st-taeseok-protection-motive");
  assert.equal(statement.turnEventId, "ev-3");
  assert.equal(officialForTurn([OFFICIAL], "ev-3").text, OFFICIAL.summary);
  assert.equal(officialForTurn([OFFICIAL], "ev-9"), null);
});

test("면담 기록은 승인된 공식 진술의 기준 문구를 함께 보인다", () => {
  const state = withStatement(fresh());
  const html = interview(state, { npcId: "taeseok", intent: "question", draft: "" }, [OFFICIAL]);
  assert.match(html, /공식 진술로 기록됨<\/strong> 강태석은 이선우를/);
  assert.doesNotMatch(
    interview(state, { npcId: "taeseok", intent: "question", draft: "" }),
    /공식 진술로 기록됨/,
  );
});

test("면담 수첩 칸은 이 주민 답변에서 승인된 공식 진술 ID를 쓴 기록도 보인다", () => {
  const state = withStatement(fresh());
  state.interviews.yeojin = [
    {
      eventId: "ev-7",
      sourceId: "yeojin",
      gameMinute: 870,
      kind: "testimony",
      intent: "question",
      question: "그날 밤 무엇을 봤나요?",
      presentedEvidenceId: null,
      text: "아무것도 못 봤어요.",
    },
  ];
  const note = {
    id: "note-3",
    kind: "inference",
    summary: "보호 동기와 자백이 이어진다",
    basisRefs: [{ type: "statement", id: "st-taeseok-protection-motive" }],
    gameMinute: 880,
  };
  const records = [OFFICIAL, note];
  const html = interviewNotes(state, records, "taeseok", []);
  assert.match(html, /보호 동기와 자백이 이어진다/);
  assert.match(html, /<li>공식 진술 · .*강태석은 이선우를/, "공식 진술 근거는 기준 문구로 보인다");
  assert.doesNotMatch(
    interviewNotes(state, records, "yeojin", []),
    /보호 동기와 자백이 이어진다/,
    "다른 주민 면담 화면에는 보이지 않는다",
  );
  assert.doesNotMatch(
    interviewNotes(state, [note], "taeseok", []),
    /보호 동기와 자백이 이어진다/,
    "공식 진술 기록을 불러오지 못하면 발화자를 알 수 없어 보이지 않는다",
  );

  const chosen = interviewNotes(state, records, "taeseok", [
    "statement:st-taeseok-protection-motive",
  ]);
  assert.match(chosen, /다음 수첩 기록 근거 1개 · 공식 진술 · /);
});

test("면담 기록은 공식 진술 표시와 수첩 근거 고르기·수첩 칸을 함께 보인다", () => {
  const state = withStatement(fresh());
  const ui = { npcId: "taeseok", intent: "question", draft: "" };
  const records = [OFFICIAL];
  const html = interview(
    state,
    ui,
    records,
    interviewNotes(state, records, "taeseok", ["statement:ev-3"]),
    ["statement:ev-3"],
  );
  assert.match(html, /공식 진술로 기록됨<\/strong> 강태석은 이선우를/);
  assert.match(html, /data-cmd="note-ref" data-id="statement:ev-3" aria-pressed="true"/);
  assert.match(html, /<details class="interview-notes" open>/);
});

test("인물 관계 탭은 알려진 관계와 서버가 공개한 사실·근거만 그린다", () => {
  const state = fresh();
  assert.match(relationsTab(state, null), /불러오는 중/);
  const relations = [
    {
      id: "taeseok-seonwoo",
      between: ["taeseok", "seonwoo"],
      label: "가까운 친구",
      facts: [
        {
          id: "taeseok-shields-seonwoo",
          title: "선우를 보호하려 함",
          text: "<태석의 요청>",
          basisRefs: [{ type: "evidence", id: "E01" }],
        },
      ],
    },
    { id: "yeojin-haewon", between: ["yeojin", "haewon"], label: "가까운 친구", facts: [] },
  ];
  const html = relationsTab(state, relations, []);
  assert.match(html, /강태석 · 이선우/);
  assert.match(html, /한여진 · 윤해원/);
  assert.match(html, /선우를 보호하려 함/);
  assert.match(html, /&lt;태석의 요청&gt;/, "사실 문구는 이스케이프한다");
  assert.match(html, /E01 · /, "근거는 수첩과 같은 이름으로 보인다");
  assert.match(html, /조사로 확인한 사실이 아직 없습니다/);
  assert.equal((html.match(/data-relation=/g) ?? []).length, 2);
});

test("수첩에 인물 관계 탭을 추가 탭으로 붙일 수 있다", () => {
  const html = notebook(fresh(), "relations", [["relations", "인물 관계", null, "<p>관계</p>"]]);
  assert.match(html, /data-id="relations" aria-pressed="true">인물 관계</);
  assert.match(html, /<p>관계<\/p>/);
});

test("보고서 근거 칸은 '근거 추가'로 보이고 필요한 근거의 종류를 안내한다", () => {
  assert.equal(basisSummary(0), "＋ 근거 추가");
  assert.match(basisSummary(2), /근거 2개 선택됨/);
  const options = [{ ...OPTIONS[0], basisHint: "현장에서 일어난 일을 보여 주는 근거" }];
  const html = reportView(fresh(), { options, verdict: null, draft: {} });
  assert.match(html, /<summary>＋ 근거 추가<\/summary>/);
  assert.match(html, /필요한 근거 · 현장에서 일어난 일을 보여 주는 근거/);
});

test("제출 확인 창은 주장별 답과 근거를 보이고, 고르지 않은 주장은 미제출로 적는다", () => {
  const state = withStatement(fresh());
  const html = reportSummary(state, {
    options: OPTIONS,
    draft: {
      culprit: { valueId: "haewon", refs: ["evidence:E01", "statement:ev-3"] },
      victim: { valueId: "yoonjae", refs: [] },
    },
  });
  assert.match(html, /<strong>범인<\/strong><span>윤해원<\/span>/);
  assert.match(html, /E01 · 태석의 자백서/);
  assert.match(html, /일반 답변 · 판정 제외/);
  assert.match(
    html,
    /<strong>피해자 신원<\/strong><span>박윤재<\/span><p class="warn">근거를 고르지 않았습니다/,
  );
  assert.match(html, /<strong>실제 한지우<\/strong><span>미제출/);
});

test("입증 부족 주장은 정답 없이 이유와 필요한 근거의 종류를 안내한다", () => {
  const options = [
    { ...OPTIONS[0], basisHint: "시각을 정한 근거" },
    {
      claimType: "motive",
      label: "동기",
      question: "왜?",
      current: true,
      options: [{ id: "prevent-disclosure", label: "공개를 막으려" }],
      basisHint: "이유를 보여 주는 근거",
      requiresProven: "culprit",
    },
    OPTIONS[1],
  ];
  const html = verdictView(withStatement(fresh()), {
    options,
    verdict: {
      ending: "incomplete",
      caseSolved: false,
      claims: [
        {
          claimType: "culprit",
          status: "unproven",
          basisRefs: [{ type: "statement", id: "ev-3" }],
        },
        {
          claimType: "motive",
          status: "unproven",
          basisRefs: [{ type: "evidence", id: "E01" }],
        },
        { claimType: "victim", status: "proven", basisRefs: [{ type: "evidence", id: "E01" }] },
      ],
    },
    ending: { title: "t", text: "x" },
  });
  assert.match(html, /일반 면담 답변만 제출했습니다/);
  assert.match(html, /필요한 근거 · 시각을 정한 근거/);
  assert.match(html, /범인 주장이 함께 입증되어야 인정됩니다/);
  assert.match(html, /제출한 근거로 인정되었습니다/);
  // 정답 선택지 이름은 판정 안내에 나오지 않는다.
  assert.doesNotMatch(html, /윤해원|공개를 막으려/);
});
