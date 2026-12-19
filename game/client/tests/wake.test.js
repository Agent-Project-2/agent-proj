import assert from "node:assert/strict";
import { test } from "node:test";

import {
  HEALTH_PATH,
  isGatewayFailure,
  isTimeout,
  requestAwake,
  waitUntilAwake,
} from "../src/features/investigation/wake.js";

const reply = (status, type = "application/json") => ({
  status,
  ok: status >= 200 && status < 300,
  headers: new Headers(type ? { "content-type": type } : {}),
});

/** 가짜 시계: sleep만큼 시간이 흐르고, 예약한 안내는 그 시각이 지나면 실행된다. */
function fakeClock() {
  let time = 0;
  const pending = [];
  const fire = () => {
    for (const item of pending.filter((p) => !p.done && p.at <= time)) {
      item.done = true;
      item.fn();
    }
  };
  return {
    now: () => time,
    advance(ms) {
      time += ms;
      fire();
    },
    async sleep(ms) {
      time += ms;
      fire();
    },
    timers: {
      setTimeout(fn, ms) {
        const item = { fn, at: time + ms, done: false };
        pending.push(item);
        return item;
      },
      clearTimeout(item) {
        item.done = true;
      },
    },
  };
}

test("호스팅 앞단의 502·503·504만 콜드 스타트 실패로 본다", () => {
  assert.equal(isGatewayFailure(reply(502, "text/html")), true);
  assert.equal(isGatewayFailure(reply(504, null)), true);
  assert.equal(isGatewayFailure(reply(503, "text/plain; charset=utf-8")), true);
  // 앱의 응답기 장애(503)는 {result, state} JSON 본문이 있어 기존 처리에 맡긴다.
  assert.equal(isGatewayFailure(reply(503)), false);
  assert.equal(isGatewayFailure(reply(500, "text/html")), false);
  assert.equal(isGatewayFailure(reply(401, "text/plain")), false);
  assert.equal(isGatewayFailure(reply(200)), false);
});

test("서버가 깨어날 때까지 헬스 체크를 다시 읽고, 오래 걸리면 한 번만 안내한다", async () => {
  const clock = fakeClock();
  const calls = [];
  let slow = 0;
  const answers = [new TypeError("refused"), reply(502, "text/html"), reply(200, "text/plain")];
  const awake = await waitUntilAwake({
    fetchFn: async (path, options) => {
      calls.push([path, options.cache]);
      clock.advance(1500);
      const answer = answers.shift();
      if (answer instanceof Error) throw answer;
      return answer;
    },
    now: clock.now,
    sleep: clock.sleep,
    timers: clock.timers,
    onSlow: () => slow++,
  });
  assert.equal(awake, true);
  assert.deepEqual(calls, [
    [HEALTH_PATH, "no-store"],
    [HEALTH_PATH, "no-store"],
    [HEALTH_PATH, "no-store"],
  ]);
  assert.equal(slow, 1);
});

test("바로 응답하면 안내를 띄우지 않는다", async () => {
  const clock = fakeClock();
  let slow = 0;
  const awake = await waitUntilAwake({
    fetchFn: async () => reply(200, "text/plain"),
    now: clock.now,
    sleep: clock.sleep,
    timers: clock.timers,
    onSlow: () => slow++,
  });
  assert.equal(awake, true);
  clock.advance(60000);
  assert.equal(slow, 0);
});

test("기한 안에 깨어나지 않으면 false를 돌려준다", async () => {
  const clock = fakeClock();
  let attempts = 0;
  const awake = await waitUntilAwake({
    fetchFn: async () => {
      attempts++;
      clock.advance(3000);
      throw new TypeError("refused");
    },
    now: clock.now,
    sleep: clock.sleep,
    timers: clock.timers,
    deadlineMs: 20000,
  });
  assert.equal(awake, false);
  assert.ok(attempts >= 2 && clock.now() <= 20000 + 3000, `${attempts} ${clock.now()}`);
});

test("콜드 스타트로 실패한 요청은 깨어난 뒤 같은 요청으로 한 번 다시 보낸다", async () => {
  const sent = [];
  const answers = [reply(502, "text/html"), reply(200)];
  const response = await requestAwake(
    async () => {
      sent.push("same-request-id");
      return answers.shift();
    },
    { wait: async () => true },
  );
  assert.equal(response.status, 200);
  assert.deepEqual(sent, ["same-request-id", "same-request-id"]);

  // 시간 초과·연결 끊김도 같다.
  let tries = 0;
  const after = await requestAwake(
    async () => {
      if (tries++ === 0) throw new DOMException("timeout", "TimeoutError");
      return reply(200);
    },
    { wait: async () => true },
  );
  assert.equal(after.status, 200);
  assert.equal(tries, 2);
});

test("앱이 돌려준 응답은 그대로 쓰고 기다리지 않는다", async () => {
  let waited = 0;
  for (const status of [200, 401, 409, 503]) {
    const response = await requestAwake(async () => reply(status), {
      wait: async () => {
        waited++;
        return true;
      },
    });
    assert.equal(response.status, status);
  }
  assert.equal(waited, 0);
});

test("깨어나지 않으면 다시 보내지 않고 처음 실패를 넘긴다", async () => {
  let sent = 0;
  const gateway = reply(502, "text/html");
  assert.equal(
    await requestAwake(
      async () => {
        sent++;
        return gateway;
      },
      { wait: async () => false },
    ),
    gateway,
  );
  await assert.rejects(
    requestAwake(
      async () => {
        sent++;
        throw new TypeError("refused");
      },
      { wait: async () => false },
    ),
    TypeError,
  );
  assert.equal(sent, 2);
});

test("행동·기록은 시간 초과로 다시 보내지 않는다: 원 요청과 겹쳐 면담 모델이 두 번 불리지 않게", async () => {
  let sent = 0;
  let waited = 0;
  const timeout = new DOMException("timeout", "TimeoutError");
  await assert.rejects(
    requestAwake(
      async () => {
        sent++;
        throw timeout;
      },
      {
        retryOnTimeout: false,
        wait: async () => {
          waited++;
          return true;
        },
      },
    ),
    (error) => error === timeout,
  );
  assert.equal(sent, 1);
  assert.equal(waited, 0);

  // 앱에 닿지 않은 것이 분명한 실패(앞단 502, 연결 거부)는 깨어난 뒤 같은 요청 ID로 한 번 다시 보낸다.
  for (const first of [reply(502, "text/html"), new TypeError("refused")]) {
    const bodies = [];
    const response = await requestAwake(
      async () => {
        bodies.push("request-1");
        if (bodies.length === 1) {
          if (first instanceof Error) throw first;
          return first;
        }
        return reply(200);
      },
      { retryOnTimeout: false, wait: async () => true },
    );
    assert.equal(response.status, 200);
    assert.deepEqual(bodies, ["request-1", "request-1"]);
  }
});

test("제한 시간 초과와 중단만 시간 초과로 본다", () => {
  assert.equal(isTimeout(new DOMException("t", "TimeoutError")), true);
  assert.equal(isTimeout(new DOMException("a", "AbortError")), true);
  assert.equal(isTimeout(new TypeError("Failed to fetch")), false);
  assert.equal(isTimeout(undefined), false);
});
