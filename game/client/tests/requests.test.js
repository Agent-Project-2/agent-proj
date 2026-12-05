import assert from "node:assert/strict";
import { test } from "node:test";

import {
  createPendingRequests,
  outcomeOf,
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
  const action = { type: "question", npcId: "dohyeon", text: "어제 어디 있었나요?" };
  assert.equal(pending.reuse(action, "new-1"), "new-1");
  pending.remember(action, "first");
  // 키 순서가 달라도 같은 내용이면 같은 요청이다. 다른 내용은 새 ID다.
  assert.equal(
    pending.reuse({ text: action.text, npcId: "dohyeon", type: "question" }, "x"),
    "first",
  );
  assert.equal(pending.reuse({ ...action, text: "다른 질문" }, "new-2"), "new-2");
  // 확정 결과를 받으면 모두 잊어, 이후 같은 행동은 새 요청이 된다.
  pending.clear();
  assert.equal(pending.reuse(action, "new-3"), "new-3");
  assert.equal(pending.size, 0);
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
