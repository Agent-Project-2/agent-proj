import assert from "node:assert/strict";
import { test } from "node:test";

import {
  createPendingRequests,
  outcomeOf,
  replyDisplayOf,
  stableKey,
} from "../src/features/investigation/requests.js";

const failed = (application) => ({
  result: {
    status: "failed",
    requestId: "r-1",
    error: { code: "RESPONSE_UNAVAILABLE", message: "대답하지 못했습니다." },
    ...(application ? { application } : {}),
  },
});

test("적용 전 실패만 '적용되지 않음'이고, 응답이 없거나 unknown이면 적용 여부를 모른다", () => {
  assert.equal(outcomeOf(failed("not_sent")), "not_applied");
  assert.equal(outcomeOf(failed("unknown")), "unknown");
  // application이 빠진 failed는 반영 여부를 보장하지 않는다.
  assert.equal(outcomeOf(failed()), "unknown");
  // 연결 끊김·시간 초과·본문 없는 5xx.
  assert.equal(outcomeOf(null), "unknown");
  assert.equal(outcomeOf({}), "unknown");
  assert.equal(outcomeOf({ result: { status: "accepted", replayed: true } }), "settled");
  assert.equal(
    outcomeOf({ result: { status: "rejected", error: { code: "REQUEST_CONFLICT" } } }),
    "settled",
  );
});

test("결과를 모르는 요청은 같은 내용으로 다시 보내면 처음 요청 ID를 쓴다", () => {
  const pending = createPendingRequests();
  const action = { type: "question", npcId: "taeseok", text: "어제 어디 있었나요?" };
  assert.equal(pending.reuse(action, "new-1"), "new-1");
  pending.remember(action, "first");
  // 키 순서가 달라도 같은 내용이면 같은 요청이다. 다른 내용은 새 ID다.
  assert.equal(
    pending.reuse({ text: action.text, npcId: "taeseok", type: "question" }, "x"),
    "first",
  );
  assert.equal(pending.reuse({ ...action, text: "다른 질문" }, "new-2"), "new-2");
  // 그 요청의 결과를 확인했을 때만 잊고, 이후 같은 행동은 새 요청이 된다.
  pending.settle(action, "first");
  assert.equal(pending.reuse(action, "new-3"), "new-3");
  assert.equal(pending.size, 0);
});

test("다른 요청이 확정돼도 미확정 요청의 ID는 남는다 (#70 A 리뷰)", () => {
  const pending = createPendingRequests();
  const question = { type: "question", npcId: "taeseok", text: "어제 어디 있었나요?" };
  const travel = { type: "travel", locationId: "office" };
  pending.remember(question, "unknown-1");
  // 이동이 정상 처리돼도 질문의 결과는 여전히 모른다.
  pending.settle(travel, "travel-1");
  // 다른 ID로 같은 내용을 확정해도 지우지 않는다.
  pending.settle(question, "other-id");
  assert.equal(pending.reuse(question, "new"), "unknown-1");
  assert.equal(pending.size, 1);
});

test("기록은 저장한 본문의 requestId가 맞을 때만 지운다", () => {
  const pending = createPendingRequests();
  const record = {
    kind: "inference",
    summary: "메모",
    basisRefs: [{ type: "evidence", id: "E01" }],
  };
  const body = { sessionId: "s", requestId: "rec-1", causationEventId: "ev-1", record };
  pending.remember(record, body);
  pending.settle(record, "rec-2");
  assert.equal(pending.reuse(record, null), body);
  pending.settle(record, "rec-1");
  assert.equal(pending.reuse(record, null), null);
});

test("기록은 처음 본문(요청 ID·원인 이벤트)을 그대로 다시 쓴다", () => {
  const pending = createPendingRequests();
  const record = { kind: "link", summary: "메모", basisRefs: [{ type: "evidence", id: "E02" }] };
  const first = { sessionId: "s", requestId: "a", causationEventId: "ev-3", record };
  pending.remember(record, first);
  const retyped = {
    sessionId: "s",
    requestId: "b",
    causationEventId: "ev-4",
    record: { ...record },
  };
  assert.equal(pending.reuse(retyped.record, retyped), first);
});

test("stableKey는 배열 순서는 지키고 객체 키 순서는 무시한다", () => {
  assert.equal(
    stableKey({ b: 1, a: [2, { d: 3, c: 4 }] }),
    stableKey({ a: [2, { c: 4, d: 3 }], b: 1 }),
  );
  assert.notEqual(stableKey([1, 2]), stableKey([2, 1]));
});

test("면담 응답의 표시 종류는 계약의 세 값만 읽고, 없거나 모르는 값은 표시 종류 없음이다", () => {
  const accepted = { status: "accepted", requestId: "r-1", message: "말씀드릴 게 없습니다." };
  assert.equal(replyDisplayOf({ ...accepted, displayKind: "dialogue" }), "dialogue");
  assert.equal(
    replyDisplayOf({ ...accepted, displayKind: "testimony", statementId: "stmt-1" }),
    "testimony",
  );
  assert.equal(replyDisplayOf({ ...accepted, displayKind: "notice" }), "notice");
  // 이동·조사·면담 종료, displayKind 도입 전 저장된 결과의 재생.
  assert.equal(replyDisplayOf(accepted), null);
  assert.equal(replyDisplayOf({ ...accepted, displayKind: "unknown" }), null);
  assert.equal(replyDisplayOf(null), null);
});
