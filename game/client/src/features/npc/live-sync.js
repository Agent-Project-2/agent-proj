// 주민 행동의 화면 반영(#24 완료 기준: NPC 위치·활동, 이벤트와 승인된 행동 확인).
//
// 주민의 이동·자료 제공·공식 진술은 조사관의 요청이 아니라 NPC 행동 요청(#82)으로 서버에 반영된다.
// 화면은 조사관이 행동할 때만 상태를 받으므로, 쉬는 동안에는 공개 세션을 주기적으로 다시 읽어
// 공개 상태 버전이 올랐을 때만 바꾼다. 서버가 공개한 상태(`PublicSession`)만 쓰고 NPC 전용 이벤트는 받지 않는다.
//
// - 같은 세션이고 공개 `stateVersion`이 커졌을 때만 반영한다. 다른 세션(다른 탭의 새 조사 등)은
//   다음 행동의 `SESSION_MISMATCH` 안내에 맡긴다.
// - 요청을 보내는 중이거나 대화창이 열려 있으면 미룬다. 응답을 기다리는 행동의 결과나 입력 중인 질문을 덮지 않는다.
// - 응답이 늦게 와도 그사이 받은 더 새로운 상태를 되돌리지 않는다(반영 직전에 다시 비교).

/** 공개 상태를 다시 읽는 간격. 서버 읽기 한 번이라 짧게 두되, 탭이 보이지 않으면 읽지 않는다. */
export const POLL_INTERVAL_MS = 5000;

/** 새로 받은 공개 상태를 지금 화면에 반영해도 되는지. */
export function shouldApply(current, incoming, { busy = false, modal = null } = {}) {
  if (busy || modal) return false;
  if (!current || !incoming || typeof incoming !== "object") return false;
  if (incoming.sessionId !== current.sessionId) return false;
  return Number.isInteger(incoming.stateVersion) && incoming.stateVersion > current.stateVersion;
}

/** 이전 상태에 없던 주민 행동 공개 요약(`npc_action_applied`)의 문구. 화면 낭독용이다. */
export function newResidentActions(current, incoming) {
  const known = new Set((current?.events ?? []).map((event) => event.eventId));
  return (incoming?.events ?? [])
    .filter((event) => event.type === "npc_action_applied" && !known.has(event.eventId))
    .map((event) => event.text);
}

/**
 * 공개 상태를 주기적으로 다시 읽는다.
 * readState는 공개 세션을 돌려주거나(실패하면 null) 던지고, canRead가 거짓이면 그 차례는 건너뛴다.
 * 반영 여부는 받은 시점의 상태로 apply 안에서 다시 판단한다. 한 번에 읽기 하나만 진행한다.
 */
export function createLiveSync({
  readState,
  canRead,
  apply,
  interval = POLL_INTERVAL_MS,
  timers = globalThis,
}) {
  let handle = null;
  let reading = false;

  async function tick() {
    if (reading || !canRead()) return;
    reading = true;
    try {
      const incoming = await readState();
      if (incoming) apply(incoming);
    } catch {
      // 연결이 잠시 끊겨도 다음 차례에 다시 읽는다. 조사관의 행동 실패 안내와 섞지 않는다.
    } finally {
      reading = false;
    }
  }

  return {
    tick,
    start() {
      if (handle === null) handle = timers.setInterval(tick, interval);
    },
    stop() {
      if (handle !== null) timers.clearInterval(handle);
      handle = null;
    },
  };
}

/**
 * 수첩 기록을 공개 상태 버전에 맞춰 읽는다.
 *
 * 주민 행동으로 공개 상태가 바뀌는 동안 이전 버전에서 보낸 수첩 조회가 늦게 오면, 그 응답은 오래된 기록이다.
 * 요청할 때의 `sessionId`·`stateVersion`(versionOf)을 기억해 두고, 응답이 왔을 때
 * - 그사이 더 새 버전으로 다시 요청했으면 버린다(새 요청의 응답이 반영한다).
 * - 상태 버전이 바뀌었으면 버리고 지금 버전으로 다시 읽는다.
 * - 같은 버전일 때만 onLoaded로 반영한다. 버려진 요청의 실패는 안내하지 않는다.
 */
export function createRecordsLoader({ fetchRecords, versionOf, onLoaded, onFailed }) {
  let pending = null;

  async function load() {
    const version = versionOf();
    if (version === null || pending === version) return;
    pending = version;
    let items;
    try {
      items = await fetchRecords();
    } catch {
      if (pending !== version) return;
      pending = null;
      if (versionOf() === version) onFailed();
      else load();
      return;
    }
    if (pending !== version) return;
    pending = null;
    if (versionOf() !== version) {
      load();
      return;
    }
    onLoaded(items);
  }

  return { load };
}
