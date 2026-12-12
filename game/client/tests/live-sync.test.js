import assert from "node:assert/strict";
import { test } from "node:test";

import {
  POLL_INTERVAL_MS,
  createLiveSync,
  createRecordsLoader,
  newResidentActions,
  shouldApply,
} from "../src/features/npc/live-sync.js";

const session = (stateVersion, events = [], sessionId = "s-1") => ({
  sessionId,
  stateVersion,
  events,
});
const moved = {
  eventId: "ev-move",
  type: "npc_action_applied",
  gameMinute: 850,
  locationId: "cafe",
  sourceId: "seonwoo",
  text: "선우가 카페로 자리를 옮겼다.",
};

test("같은 세션의 공개 상태 버전이 올랐을 때만 반영한다", () => {
  assert.equal(shouldApply(session(3), session(4)), true);
  assert.equal(shouldApply(session(3), session(3)), false);
  // 늦게 온 옛 응답은 그사이 받은 더 새로운 상태를 되돌리지 않는다.
  assert.equal(shouldApply(session(5), session(4)), false);
  // 다른 탭의 새 조사 등 다른 세션은 따라가지 않는다(다음 행동의 SESSION_MISMATCH 안내).
  assert.equal(shouldApply(session(3), session(9, [], "s-2")), false);
  assert.equal(shouldApply(session(3), null), false);
  assert.equal(shouldApply(null, session(4)), false);
  assert.equal(shouldApply(session(3), { sessionId: "s-1", stateVersion: "4" }), false);
});

test("요청을 보내는 중이거나 대화창이 열려 있으면 미룬다", () => {
  assert.equal(shouldApply(session(3), session(4), { busy: true }), false);
  assert.equal(shouldApply(session(3), session(4), { modal: "interview" }), false);
  assert.equal(shouldApply(session(3), session(4), { modal: "detail" }), false);
  assert.equal(shouldApply(session(3), session(4), { busy: false, modal: null }), true);
});

test("새로 생긴 주민 행동 공개 요약만 낭독 문구로 고른다", () => {
  const travel = { eventId: "ev-1", type: "travelled", text: "카페로 이동했다." };
  const offer = {
    eventId: "ev-offer",
    type: "npc_action_applied",
    text: "해원 · 자료 제공 · 진료소 업무 기록 확보",
  };
  assert.deepEqual(newResidentActions(session(3, [travel]), session(5, [travel, moved, offer])), [
    moved.text,
    offer.text,
  ]);
  // 이미 본 행동은 다시 읽지 않는다.
  assert.deepEqual(
    newResidentActions(session(4, [travel, moved]), session(5, [travel, moved])),
    [],
  );
  assert.deepEqual(newResidentActions(null, session(1, [moved])), [moved.text]);
});

function fakeTimers() {
  const timers = {
    calls: [],
    cleared: [],
    setInterval(fn, ms) {
      timers.calls.push({ fn, ms });
      return timers.calls.length;
    },
    clearInterval(handle) {
      timers.cleared.push(handle);
    },
  };
  return timers;
}

test("정해진 간격으로 한 번만 등록하고 멈출 수 있다", () => {
  const timers = fakeTimers();
  const sync = createLiveSync({
    readState: async () => null,
    canRead: () => true,
    apply: () => {},
    timers,
  });
  sync.start();
  sync.start();
  assert.equal(timers.calls.length, 1);
  assert.equal(timers.calls[0].ms, POLL_INTERVAL_MS);
  sync.stop();
  assert.deepEqual(timers.cleared, [1]);
});

test("읽을 수 없는 차례는 건너뛰고, 읽기는 한 번에 하나만 진행한다", async () => {
  let allowed = false;
  let release;
  const reads = [];
  const applied = [];
  const sync = createLiveSync({
    readState: () => {
      reads.push(1);
      return new Promise((resolve) => {
        release = resolve;
      });
    },
    canRead: () => allowed,
    apply: (incoming) => applied.push(incoming),
    timers: fakeTimers(),
  });
  await sync.tick();
  assert.equal(reads.length, 0);
  allowed = true;
  const first = sync.tick();
  await sync.tick();
  assert.equal(reads.length, 1);
  release(session(4));
  await first;
  assert.deepEqual(applied, [session(4)]);
});

test("읽기 실패는 조용히 넘기고 다음 차례에 다시 읽는다", async () => {
  let fail = true;
  const applied = [];
  const sync = createLiveSync({
    readState: async () => {
      if (fail) throw new Error("offline");
      return session(2);
    },
    canRead: () => true,
    apply: (incoming) => applied.push(incoming),
    timers: fakeTimers(),
  });
  await sync.tick();
  assert.deepEqual(applied, []);
  fail = false;
  await sync.tick();
  assert.deepEqual(applied, [session(2)]);
});

// 응답 순서를 테스트에서 정하는 수첩 조회. resolve/reject를 직접 부른다.
function deferredFetches() {
  const calls = [];
  const fetchRecords = () =>
    new Promise((resolve, reject) => {
      calls.push({ resolve, reject });
    });
  return { calls, fetchRecords };
}
const settle = () => new Promise((resolve) => globalThis.setImmediate(resolve));

function recordsHarness() {
  const view = { version: "s-1:3", records: null, failures: 0 };
  const { calls, fetchRecords } = deferredFetches();
  const loader = createRecordsLoader({
    fetchRecords,
    versionOf: () => view.version,
    onLoaded(items) {
      view.records = items;
    },
    onFailed() {
      view.failures += 1;
    },
  });
  return { view, calls, loader };
}

test("상태 버전이 바뀐 뒤 늦게 온 이전 수첩 응답은 반영하지 않고 지금 버전으로 다시 읽는다", async () => {
  const { view, calls, loader } = recordsHarness();
  loader.load();
  // 주민 행동으로 공개 상태 버전이 올랐다(새 공식 진술 기록이 생김).
  view.version = "s-1:4";
  calls[0].resolve(["old"]);
  await settle();
  assert.equal(view.records, null);
  assert.equal(calls.length, 2);
  calls[1].resolve(["old", "statement"]);
  await settle();
  assert.deepEqual(view.records, ["old", "statement"]);
});

test("새 버전으로 다시 요청했으면 이전 요청의 응답은 순서와 무관하게 버린다", async () => {
  const { view, calls, loader } = recordsHarness();
  loader.load();
  view.version = "s-1:4";
  loader.load();
  assert.equal(calls.length, 2);
  // 새 응답이 먼저 오고 옛 응답이 나중에 와도 새 기록을 덮지 않는다.
  calls[1].resolve(["old", "statement"]);
  await settle();
  calls[0].resolve(["old"]);
  await settle();
  assert.deepEqual(view.records, ["old", "statement"]);
  assert.equal(calls.length, 2);
  // 버려진 요청의 실패는 안내하지 않는다.
  loader.load();
  view.version = "s-1:5";
  loader.load();
  calls[2].reject(new Error("late"));
  await settle();
  assert.equal(view.failures, 0);
});

test("같은 버전의 수첩 조회는 하나만 보내고 그 응답을 반영한다", async () => {
  const { view, calls, loader } = recordsHarness();
  loader.load();
  loader.load();
  assert.equal(calls.length, 1);
  calls[0].resolve(["a"]);
  await settle();
  assert.deepEqual(view.records, ["a"]);
  // 같은 버전에서 실패하면 한 번 안내한다.
  loader.load();
  calls[1].reject(new Error("down"));
  await settle();
  assert.equal(view.failures, 1);
  // 다른 세션으로 바뀐 뒤 온 응답도 버린다.
  loader.load();
  view.version = "s-2:1";
  calls[2].resolve(["other-session"]);
  await settle();
  assert.deepEqual(view.records, ["a"]);
  assert.equal(calls.length, 4);
});
