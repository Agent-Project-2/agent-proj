// 쓰기 요청 실패의 적용 여부 구분과 재시도 요청 ID 관리.
//
// - 적용되지 않음(not_applied): 서버가 `failed` + `application: "not_sent"`로 답했다. 상태는 그대로다.
// - 적용 여부 모름(unknown): 응답이 없거나(연결 끊김·시간 초과·본문 없는 5xx) 서버가
//   `application: "unknown"`으로 답했다. 서버에 반영됐을 수 있다.
// 서버는 같은 (주체, 요청 ID)를 한 번만 반영하고 재전송에 기존 결과를 `replayed: true`로 돌려준다.
// 그래서 결과를 모르는 요청은 같은 내용을 다시 보낼 때 반드시 같은 요청 ID를 써야 중복 반영되지 않는다.

/** 서버 응답 본문(없으면 null)을 확정 결과·적용되지 않음·적용 여부 모름으로 나눈다. */
export function outcomeOf(body) {
  const result = body?.result;
  if (!result || typeof result.status !== "string") return "unknown";
  if (result.status !== "failed") return "settled";
  return result.application === "not_sent" ? "not_applied" : "unknown";
}

/**
 * 승인된 면담 응답의 공개 표시 종류(#78 확정 계약 `displayKind`).
 * `notice`는 장애 안내라 진술·증거·시간을 바꾸지 않았으므로 주민의 발화로 보여 주지 않는다.
 * 표시 종류가 없는 결과(이동·조사·면담 종료·이전 저장본의 재생)는 기존처럼 안내 문구로 읽는다.
 */
export function replyDisplayOf(result) {
  return ["dialogue", "testimony", "notice"].includes(result?.displayKind)
    ? result.displayKind
    : null;
}

/** 키 순서와 무관하게 같은 내용이면 같은 문자열을 만든다. */
export function stableKey(value) {
  if (Array.isArray(value)) return `[${value.map(stableKey).join(",")}]`;
  if (value && typeof value === "object") {
    const keys = Object.keys(value).sort();
    return `{${keys.map((key) => `${JSON.stringify(key)}:${stableKey(value[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

/**
 * 결과가 확정되지 않은 요청을 내용별로 기억한다.
 * 같은 내용을 다시 보내면 처음 요청 ID(와 처음 본문)를 돌려준다.
 * 기억은 **그 요청 ID의 결과가 확인됐을 때만** 지운다. 다른 요청이 성공해도 지우지 않는다.
 * 지우면 같은 행동을 다시 요청할 때 새 ID로 보내 서버에 두 번 반영될 수 있기 때문이다.
 * 같은 내용을 다시 보내면 처음 ID로 가므로, 이미 반영됐다면 서버가 기존 결과를 재생하고
 * 그 결과로 확인되어 기억이 지워진다. 그다음 같은 행동부터 새 요청이 된다.
 */
export function createPendingRequests() {
  const pending = new Map();
  return {
    /** 같은 내용의 미확정 요청이 있으면 그 값을, 없으면 fallback을 돌려준다. */
    reuse(content, fallback) {
      const key = stableKey(content);
      return pending.has(key) ? pending.get(key) : fallback;
    },
    remember(content, value) {
      pending.set(stableKey(content), value);
    },
    /** content의 미확정 요청이 requestId일 때만 지운다. 값은 요청 ID 또는 requestId를 가진 본문이다. */
    settle(content, requestId) {
      const key = stableKey(content);
      const stored = pending.get(key);
      const storedId = typeof stored === "string" ? stored : stored?.requestId;
      if (storedId === requestId) pending.delete(key);
    },
    get size() {
      return pending.size;
    },
  };
}
