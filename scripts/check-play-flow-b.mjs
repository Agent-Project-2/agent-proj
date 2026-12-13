// B 측 브라우저 플레이 검증: #8 2-13(실제 런타임 면담 응답 표시), #17 4-3(시작→판정 화면 연결),
// #19 4-8(두 경로의 화면·상태·대체 증거·판정·복원·비허용 요청).
//
// `scripts/serve_play_b.py`로 A의 제품 조립을 고정 모델과 함께 띄우고, Playwright 브라우저로 화면을 눌러
// 플레이한다. 실제 모델 호출은 0회다. 사전 준비와 실행 방법은 docs/play-flow-verification-b.md를 본다.
//
//   node scripts/check-play-flow-b.mjs [--port 3100] [--shots <스크린샷 폴더>]
import { spawn } from "node:child_process";
import { mkdtemp, mkdir, rm } from "node:fs/promises";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { parseArgs } from "node:util";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const ROOT = resolve(import.meta.dirname, "..");
const { values: args } = parseArgs({
  options: { port: { type: "string", default: "3100" }, shots: { type: "string" } },
});
const BASE = `http://127.0.0.1:${args.port}`;
const results = [];
const passed = (label) => {
  results.push(label);
  console.log(`  통과: ${label}`);
};

// ---------- 서버 ----------
async function startServer(dir) {
  const python = join(ROOT, "agent/.venv/bin/python");
  const env = { ...process.env };
  env.PYTHONPATH = [
    join(ROOT, "game/server"),
    join(ROOT, "game/server/.venv/lib/python3.12/site-packages"),
  ].join(":");
  for (const key of ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY"]) delete env[key];
  const child = spawn(
    python,
    [
      join(ROOT, "scripts/serve_play_b.py"),
      "--game-db",
      join(dir, "game.db"),
      "--npc-db",
      join(dir, "private/npc.db"),
      "--port",
      args.port,
    ],
    { env, stdio: ["ignore", "inherit", "inherit"] },
  );
  for (let i = 0; i < 100; i += 1) {
    try {
      if ((await fetch(`${BASE}/__verification/model-calls`)).ok) return child;
    } catch {
      // 아직 뜨지 않았다.
    }
    await new Promise((done) => setTimeout(done, 200));
  }
  child.kill();
  throw new Error("검증 서버가 시작되지 않았습니다.");
}

// ---------- 화면 조작 ----------
async function idle(page) {
  await page.locator("body:not(.working)").waitFor();
}
async function cmd(page, name, id) {
  const selector = id ? `[data-cmd="${name}"][data-id="${id}"]` : `[data-cmd="${name}"]`;
  await page.locator(selector).filter({ visible: true }).first().click();
  await idle(page);
}
async function closeDetail(page) {
  // 면담 창의 닫기는 면담 종료이므로 건드리지 않는다. 상세·안내 창의 '돌아가기'만 누른다.
  if (await page.locator("#sheet[open] #interview-form").count()) return;
  const close = page.locator('#sheet[open] .dialog-actions [data-cmd="close"]');
  if (await close.count()) {
    await close.click();
    await idle(page);
  }
}
async function session(page) {
  return (await page.request.get(`${BASE}/api/session`)).json();
}
async function waitFor(check, label, timeout = 15000) {
  const until = Date.now() + timeout;
  while (Date.now() < until) {
    const value = await check();
    if (value) return value;
    await new Promise((done) => setTimeout(done, 200));
  }
  throw new Error(`시간 안에 확인하지 못함: ${label}`);
}
async function begin(page, fresh) {
  await page.goto(BASE);
  await page.locator(".arrival").waitFor();
  await cmd(page, "map");
  await page.locator(".main-nav").waitFor();
  if (fresh) {
    // 수첩의 '새 조사'는 판정 뒤에도 늘 있다(시작 화면의 버튼은 이어 볼 기록이 있을 때만 나온다).
    await cmd(page, "notes");
    await cmd(page, "restart");
    await cmd(page, "confirm-restart");
    const state = await session(page);
    assert.equal(state.events.length, 1, "새 조사는 도착 기록 하나로 시작");
    assert.equal(state.evidence.length, 1);
  }
}
/** 장소에 들어가 조사 대상을 차례로 조사하고, 증거 상세 창을 닫는다. 얻은 증거 ID를 돌려준다. */
async function investigate(page, place, objects) {
  await cmd(page, "map");
  await cmd(page, "select", place);
  await cmd(page, "enter", place);
  await closeDetail(page);
  const found = [];
  for (const object of objects) {
    const before = (await session(page)).evidence.map((e) => e.id);
    await cmd(page, "inspect", object);
    const heading = await page.locator("#sheet[open] h2, #sheet[open] h1").first().textContent();
    assert.ok(heading?.trim(), `${object} 조사 결과 창`);
    await closeDetail(page);
    const after = (await session(page)).evidence.map((e) => e.id);
    found.push(...after.filter((id) => !before.includes(id)));
  }
  return found;
}
async function openInterview(page, npcId) {
  await cmd(page, "map");
  await cmd(page, "interview", npcId);
  await closeDetail(page);
  if (!(await page.locator("#interview-form").count())) await cmd(page, "interview", npcId);
  await page.locator("#interview-form").waitFor();
}
/** 면담에서 한마디 하고, 새로 추가된 기록 문단(answer)과 공식 진술 표시를 돌려준다. */
async function say(page, intent, text) {
  const before = await page.locator("#transcript article").count();
  await cmd(page, "intent", intent);
  await page.locator("#speech-input").fill(text);
  await page.locator('#interview-form [type="submit"]').click();
  await idle(page);
  await page.locator("#transcript article").nth(before).waitFor();
  const turn = page.locator("#transcript article").nth(before);
  return {
    answer: ((await turn.locator(".answer").textContent()) ?? "").trim(),
    official: await turn.locator(".official").count(),
  };
}
async function present(page, evidenceId) {
  const before = await page.locator("#transcript article").count();
  await cmd(page, "intent", "present_evidence");
  await page.locator("#evidence-select").selectOption(evidenceId);
  await page.locator('#interview-form [type="submit"]').click();
  await idle(page);
  await closeDetail(page);
  const turn = page.locator("#transcript article").nth(before);
  await turn.waitFor();
  return ((await turn.locator(".answer").textContent()) ?? "").trim();
}
async function endInterview(page) {
  await cmd(page, "end");
  await closeDetail(page);
}
// 공식 진술 후보 ID → 수첩 기록 요약(기준 문구)에 들어 있는 구절(CASE 01 statementCandidates).
const CANDIDATE_TEXT = {
  "haewon-push-and-fall": "밀쳤고",
  "taeseok-protection-motive": "허위 자백",
  "seonwoo-protection-conversation": "직접 들",
};
/** 승인된 공식 진술을 후보 ID → 진술 ID로 돌려준다. 화면 근거 선택과 같은 수첩 기록을 읽는다. */
async function officialStatementIds(page) {
  const { records } = await (await page.request.get(`${BASE}/api/notebook`)).json();
  const official = records.filter((r) => r.kind === "statement" && r.id.startsWith("official."));
  return Object.fromEntries(
    Object.entries(CANDIDATE_TEXT).flatMap(([candidate, phrase]) => {
      const record = official.find((r) => r.summary.includes(phrase));
      return record ? [[candidate, record.basisRefs[0].id]] : [];
    }),
  );
}
/** 최종 보고 화면에서 주장 값·근거를 고르고 제출한 뒤 판정 화면 내용을 돌려준다. */
async function submitReport(page, claims, shot) {
  await cmd(page, "notes");
  await cmd(page, "report");
  await page.locator("#report-form").waitFor();
  // 공식 진술 근거는 수첩 기록을 불러온 뒤에 양식에 나온다.
  await page.locator(".report-body").waitFor();
  await waitFor(
    async () => !(await page.locator(".empty[role=status]").count()),
    "보고 양식 근거 불러오기",
  );
  for (const [claimType, valueId, refs] of claims) {
    const fieldset = page.locator(`fieldset[data-claim="${claimType}"]`);
    await fieldset.locator("select").selectOption(valueId);
    await fieldset.locator("summary").click();
    for (const ref of refs)
      await fieldset.locator(`input[type="checkbox"][value="${ref}"]`).check();
  }
  await page.locator('#report-form [type="submit"]').click();
  await cmd(page, "confirm-report");
  await page.locator(".verdict").waitFor();
  await page.locator(".ending-close").waitFor({ timeout: 30000 });
  if (shot) await screenshot(page, shot);
  const ending = await page.locator(".verdict").getAttribute("class");
  return {
    ending: ending.match(/ending-(\w+)/)[1],
    title: (await page.locator(".verdict h1").textContent()).trim(),
    statuses: await page.locator(".claim-results li").allTextContents(),
    lines: await page.locator(".ending-line").count(),
    fallbacks: await page.locator(".ending-line .fallback-mark").count(),
  };
}
async function screenshot(page, name) {
  if (!args.shots) return;
  await mkdir(args.shots, { recursive: true });
  await page.screenshot({ path: join(args.shots, `${name}.png`), fullPage: true });
}
const ev = (...ids) => ids.map((id) => `evidence:${id}`);

// ---------- 시나리오 ----------
async function trustRoute(page) {
  console.log("[신뢰 경로] 면담·공식 진술·자발적 제공 중심, 녹음기(E11) 없이");
  await begin(page, true);
  const start = await session(page);
  const found = [
    ...(await investigate(page, "office", ["scene-report", "pass", "id-papers", "envelope"])),
    ...(await investigate(page, "archive", [
      "call",
      "old-file",
      "clinic-copy",
      "forensic-reply",
      "protection-inquiry",
    ])),
  ];
  assert.ok(!found.includes("E11"));

  // 2-13: 실제 런타임(구조화 면담)의 답변을 화면이 그린다.
  await openInterview(page, "haewon");
  const plain = await say(page, "question", "그날 저녁 일곱 시 반에는 어디 계셨나요?");
  assert.ok(plain.answer.length > 0 && plain.official === 0, plain);
  passed("면담 질문: 제품 런타임 답변이 이전 대화에 표시, 공식 진술 표시 없음");
  const truth = await say(page, "persuade", "사실대로 말씀해 주세요. 다 알고 있습니다.");
  await page.locator("#transcript .official").first().waitFor();
  assert.ok(truth.answer.length > 0, truth);
  passed("설득 뒤 승인된 공식 진술: 답변과 '공식 진술로 기록됨' 기준 문구 표시");

  // 대체 증거: 해원의 자발적 자료 제공(서버 검증 뒤 반영, 조사관 요청 아님)
  await say(page, "persuade", "혹시 그때 일을 보여 줄 자료가 있다면 맡겨 주세요.");
  const offered = await waitFor(async () => {
    const state = await session(page);
    return state.evidence.find((e) => e.acquired.sourceId === "haewon");
  }, "해원의 자발적 제공");
  await endInterview(page);
  await cmd(page, "notes");
  await cmd(page, "evidence", offered.id);
  const acquisition = await page.locator("#sheet[open] dl").textContent();
  assert.match(acquisition, /윤해원의 자발적 제공/u);
  await closeDetail(page);
  passed(`대체 증거: 해원이 ${offered.id}를 자발적으로 제공, 수첩 상세에 제공자 표시`);

  await openInterview(page, "taeseok");
  await say(page, "persuade", "사실대로 말씀해 주세요. 누구를 지키려는 겁니까?");
  await endInterview(page);
  await openInterview(page, "seonwoo");
  await say(page, "persuade", "사실대로 말씀해 주세요. 그날 밤 무슨 이야기를 들었나요?");
  await endInterview(page);
  const statements = await officialStatementIds(page);
  for (const id of [
    "haewon-push-and-fall",
    "taeseok-protection-motive",
    "seonwoo-protection-conversation",
  ])
    assert.ok(statements[id], id);
  passed("공식 진술 3건(해원·태석·선우)이 수첩 기록에 승인되어 근거로 선택 가능");

  // 복원: 새로고침해도 같은 세션의 증거·면담·공식 진술이 이어진다.
  const before = await session(page);
  await page.reload();
  await page.locator(".arrival").waitFor();
  assert.match(await page.locator(".arrival").textContent(), /조사 이어가기/u);
  await cmd(page, "map");
  const after = await session(page);
  assert.equal(after.sessionId, before.sessionId);
  assert.deepEqual(
    after.evidence.map((e) => e.id),
    before.evidence.map((e) => e.id),
  );
  assert.deepEqual(after.interviews, before.interviews);
  assert.deepEqual(await officialStatementIds(page), statements);
  passed("새로고침 복원: 세션·증거·면담 기록·공식 진술 유지, 시작 화면 '조사 이어가기'");

  const stmt = (id) => `statement:${statements[id]}`;
  const verdict = await submitReport(
    page,
    [
      ["culprit", "haewon", [stmt("haewon-push-and-fall"), ...ev("E10", "E12", "E05")]],
      ["method", "push-fall", [stmt("haewon-push-and-fall"), ...ev("E10", "E12", "E05")]],
      ["motive", "prevent-disclosure", ev("E10")],
      ["victim", "yoonjae", ev("E06")],
      ["pastIncident", "jiwoo-survived", ev("E07", "E09")],
      ["actualIdentity", "seonwoo", ev("E09")],
      [
        "protectionMotive",
        "protect-seonwoo",
        [
          ...ev("E01", "E04"),
          stmt("taeseok-protection-motive"),
          stmt("seonwoo-protection-conversation"),
        ],
      ],
    ],
    "trust-true",
  );
  assert.equal(verdict.ending, "true", JSON.stringify(verdict));
  assert.equal(verdict.lines, 3, "면담한 주민 3명의 마지막 대사");
  assert.equal(verdict.fallbacks, 0, "제품 반응기가 생성한 대사(기본 대사 표시 없음)");
  passed(
    `증언 근거 판정: True 엔딩 '${verdict.title}', 제품 반응기가 생성한 주민 마지막 대사 ${verdict.lines}건(기본 대사 0)과 종료 안내 표시`,
  );
  return { start, evidence: after.evidence.map((e) => e.id), verdict };
}

async function pressureRoute(page) {
  console.log("[압박 경로] 현장 조사·기록 대조·증거 제시 중심, 공식 진술 없이");
  await begin(page, true);
  await investigate(page, "office", ["scene-report", "pass", "id-papers", "envelope", "tape"]);
  await investigate(page, "archive", [
    "call",
    "old-file",
    "clinic-copy",
    "forensic-reply",
    "protection-inquiry",
  ]);
  await openInterview(page, "haewon");
  const answer = await present(page, "E11");
  assert.ok(answer.length > 0);
  await endInterview(page);
  passed("증거 제시(E11 녹취): 제품 런타임 답변을 면담 기록에 표시");
  assert.deepEqual(await officialStatementIds(page), {});

  // 비허용 요청: 화면 밖에서 직접 보낸 요청도 서버가 거절하고 상태를 바꾸지 않는다.
  const state = await session(page);
  const denied = async (action) => {
    const response = await page.request.post(`${BASE}/api/actions`, {
      data: { sessionId: state.sessionId, requestId: `deny-${Math.random()}`, action },
    });
    const body = await response.json();
    assert.equal(body.result.status, "rejected", JSON.stringify(body));
    return body.result.error.code;
  };
  const codes = [
    await denied({ type: "inspect", objectId: "letter-copy" }),
    await denied({ type: "inspect", objectId: "no-such-object" }),
    await denied({
      type: "submit_deduction",
      claims: [
        {
          claimType: "culprit",
          valueId: "haewon",
          basisRefs: [{ type: "evidence", id: "E16" }],
        },
      ],
    }),
    await denied({ type: "persuade", npcId: "seonwoo", text: "사실대로 말씀해 주세요." }),
  ];
  const unchanged = await session(page);
  assert.equal(unchanged.stateVersion, state.stateVersion);
  assert.deepEqual(unchanged.evidence, state.evidence);
  passed(
    `비허용 요청 4건(다른 장소·없는 대상·미확보 근거·자리에 없는 주민) 거절 [${codes.join(", ")}], 상태 버전 불변`,
  );

  const verdict = await submitReport(
    page,
    [
      ["culprit", "haewon", ev("E11", "E12", "E05")],
      ["method", "push-fall", ev("E11", "E12", "E05")],
      ["motive", "prevent-disclosure", ev("E10")],
      ["victim", "yoonjae", ev("E06")],
      ["pastIncident", "jiwoo-survived", ev("E07", "E09")],
      ["actualIdentity", "seonwoo", ev("E09")],
      ["protectionMotive", "protect-seonwoo", ev("E01", "E03", "E04")],
    ],
    "pressure-true",
  );
  assert.equal(verdict.ending, "true", JSON.stringify(verdict));
  assert.equal(verdict.lines, 1);
  assert.equal(verdict.fallbacks, 0);
  passed(
    `물증 근거 판정: True 엔딩 '${verdict.title}', 면담한 해원 1명의 생성 대사 표시(기본 대사 0)`,
  );

  const again = await denied({ type: "submit_deduction", claims: [] });
  passed(`판정 뒤 재제출 거절 [${again}]`);
  return { evidence: (await session(page)).evidence.map((e) => e.id), verdict };
}

async function otherEndings(page) {
  console.log("[기본 엔딩] Normal·Bad·Incomplete 판정과 결과 화면");
  const seen = {};
  await begin(page, true);
  await investigate(page, "office", ["scene-report", "pass", "id-papers", "envelope", "tape"]);
  await investigate(page, "archive", ["call", "clinic-copy", "forensic-reply"]);
  seen.normal = await submitReport(
    page,
    [
      ["culprit", "haewon", ev("E11", "E12", "E05")],
      ["method", "push-fall", ev("E11", "E12", "E05")],
      ["motive", "prevent-disclosure", ev("E10")],
      ["victim", "yoonjae", ev("E06")],
    ],
    "normal",
  );
  await begin(page, true);
  seen.bad = await submitReport(page, [["culprit", "taeseok", ev("E01")]], "bad");
  await begin(page, true);
  seen.incomplete = await submitReport(page, [["culprit", "haewon", ev("E01")]], "incomplete");
  for (const [ending, verdict] of Object.entries(seen)) {
    assert.equal(verdict.ending, ending, JSON.stringify(verdict));
    // 면담하지 않았으므로 마지막 대사 대신 빈 안내와 종료 문구가 나온다.
    assert.equal(verdict.lines, 0);
  }
  passed(
    `기본 엔딩 3종 화면: ${Object.entries(seen)
      .map(([k, v]) => `${k} '${v.title}'`)
      .join(", ")}, 면담 없는 판정은 빈 대사 안내와 종료 문구`,
  );
  // 활동 기록 없이 판정만 남은 세션을 다시 열어도 이어하기와 새 조사를 고를 수 있다(4-8 기록 결함 수정).
  await page.goto(BASE);
  const arrival = page.locator(".arrival");
  await arrival.waitFor();
  assert.equal((await session(page)).events.length, 1, "판정만 남은 세션");
  assert.match(await arrival.textContent(), /조사 이어가기/u);
  assert.equal(await arrival.locator('[data-cmd="restart"]').count(), 1);
  passed("판정만 남은 세션 다시 열기: 시작 화면 '조사 이어가기'와 '새 조사' 표시");
}

// ---------- 실행 ----------
const dir = await mkdtemp(join(tmpdir(), "muyeon-play-"));
const server = await startServer(dir);
const browser = await chromium.launch();
try {
  const page = await (
    await browser.newContext({ viewport: { width: 1280, height: 900 } })
  ).newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));

  const trust = await trustRoute(page);
  const pressure = await pressureRoute(page);
  assert.equal(trust.verdict.ending, pressure.verdict.ending);
  assert.ok(!trust.evidence.includes("E11") && pressure.evidence.includes("E11"));
  const onlyTrust = trust.evidence.filter((id) => !pressure.evidence.includes(id));
  passed(
    `두 경로 비교: 같은 사건 진실·True 판정, 근거는 공식 진술(신뢰) 대 E11·E03 물증(압박), 신뢰 경로만의 증거 [${onlyTrust.join(", ")}]`,
  );
  await otherEndings(page);

  const calls = await (await fetch(`${BASE}/__verification/model-calls`)).json();
  // 마지막 대사 판단: 신뢰 경로 3명 + 압박 경로 1명. 면담 없는 판정은 호출하지 않는다.
  assert.ok(calls.interview > 0 && calls.statement === 3 && calls.offer >= 1, calls);
  assert.equal(calls.ending, 4, JSON.stringify(calls));
  assert.deepEqual(errors, [], "브라우저 콘솔 오류");
  passed(
    `고정 모델 판단 호출: 면담 ${calls.interview}회(공식 진술 ${calls.statement}건), 사회적 판단 ${calls.social}회(자료 제공 ${calls.offer}건), 마지막 대사 ${calls.ending}회, 콘솔 오류 0`,
  );
} finally {
  await browser.close();
  server.kill();
  await rm(dir, { recursive: true, force: true });
}
console.log(`B 측 브라우저 플레이 검증 ${results.length}건 통과 (외부 모델 호출 0회)`);
