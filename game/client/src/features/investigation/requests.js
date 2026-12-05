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
 * 어떤 요청이든 확정 결과를 받으면 모두 잊는다. 그때 받은 최신 상태로 앞선 요청의 반영 여부가
 * 드러나므로, 이후 같은 내용은 플레이어가 새로 의도한 요청으로 본다.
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
    clear() {
      pending.clear();
    },
    get size() {
      return pending.size;
    },
  };
}
