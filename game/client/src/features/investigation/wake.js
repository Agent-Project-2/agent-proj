// 시연 서버의 콜드 스타트 대응(#182).
//
// Render 무료 인스턴스는 15분 동안 요청이 없으면 잠들고, 다음 요청에서 다시 기동한다. 기동에는 수십 초가
// 걸려 화면의 10초 요청 제한을 넘기거나, 호스팅 앞단이 502·503·504를 돌려줄 수 있다.
// 요청이 이렇게 실패하면 비밀번호 없이 열리는 `/healthz`로 서버가 깨어날 때까지 기다린 뒤 같은 요청을 한 번
// 다시 보낸다.
//
// - 조회(GET)는 상태와 모델 호출이 없으므로 시간 초과도 다시 보낸다.
// - 행동·수첩·마지막 대사(POST)는 시간 초과로 다시 보내지 않는다. 잠든 서버의 앞단은 첫 요청을 붙잡았다가
//   기동 뒤 넘기므로, 다시 보내면 원 요청과 겹쳐 면담 모델이 두 번 불릴 수 있다(#205 A 리뷰). 대신 제한 시간을
//   기동 시간보다 길게 두고, 앱에 닿지 않은 것이 분명한 실패(앞단 502·503·504, 연결 실패)만 다시 보낸다.
//   다시 보낼 때도 같은 요청 ID라 서버가 두 번 반영하지 않는다(replay).
// - 앱이 보낸 503(응답기 장애)은 JSON 본문 `{result, state}`가 있으므로 다시 보내지 않고 기존 처리에 맡긴다.
// - 기다림이 길어지면 onSlow로 한 번 알린다. 짧은 끊김에는 안내를 띄우지 않는다.

/** 서버가 깨어나기를 기다리는 최대 시간. 0.1 CPU 무료 인스턴스의 기동 시간에 여유를 둔다. */
export const WAKE_DEADLINE_MS = 90000;
/** 이 시간보다 오래 기다리면 '서버를 깨우는 중' 안내를 띄운다. */
export const WAKE_NOTICE_AFTER_MS = 2500;
/** 탭이 이 시간보다 오래 숨겨져 있었다면 돌아왔을 때 서버를 먼저 깨운다(인스턴스 잠들기 15분 전). */
export const IDLE_WAKE_AFTER_MS = 10 * 60 * 1000;
export const HEALTH_PATH = "/healthz";
/** 행동·기록(POST)의 제한 시간. 앞단이 잠든 서버의 기동을 기다리는 동안 원 요청을 끊지 않는다. */
export const SEND_TIMEOUT_MS = WAKE_DEADLINE_MS;
/** 행동·기록 응답이 이보다 늦으면 서버를 깨우는 중일 수 있다고 안내한다(면담 응답 기한 5초보다 길게). */
export const SLOW_SEND_AFTER_MS = 8000;

const GATEWAY_STATUSES = new Set([502, 503, 504]);

/** 제한 시간이 지나 요청을 끊은 실패인지. 요청이 앱에 닿았는지 알 수 없다. */
export function isTimeout(error) {
  return error?.name === "TimeoutError" || error?.name === "AbortError";
}

/** 앱이 아닌 호스팅 앞단이 보낸 실패인지. 앱의 오류 응답은 JSON 본문을 가진다. */
export function isGatewayFailure(response) {
  if (!GATEWAY_STATUSES.has(response.status)) return false;
  const type = response.headers?.get?.("content-type") ?? "";
  return !type.includes("application/json");
}

const sleepFor = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * 서버가 헬스 체크에 응답할 때까지 기다린다. 응답하면 true, 기한 안에 응답하지 않으면 false.
 * 잠든 인스턴스는 기동할 때까지 요청을 붙잡고 있으므로, 한 번의 요청도 남은 기한까지 기다린다.
 */
export async function waitUntilAwake({
  fetchFn = globalThis.fetch,
  now = Date.now,
  sleep = sleepFor,
  timers = globalThis,
  onSlow = () => {},
  deadlineMs = WAKE_DEADLINE_MS,
  noticeAfterMs = WAKE_NOTICE_AFTER_MS,
} = {}) {
  const started = now();
  const notice = timers.setTimeout(onSlow, noticeAfterMs);
  try {
    for (let attempt = 0; ; attempt++) {
      const remaining = deadlineMs - (now() - started);
      if (remaining <= 0) return false;
      try {
        const response = await fetchFn(HEALTH_PATH, {
          cache: "no-store",
          signal: AbortSignal.timeout(remaining),
        });
        if (response.ok) return true;
      } catch {
        // 연결 거부·시간 초과: 아직 기동 중이다.
      }
      const left = deadlineMs - (now() - started);
      if (left <= 0) return false;
      await sleep(Math.min(1000 * 2 ** Math.min(attempt, 2), left));
    }
  } finally {
    timers.clearTimeout(notice);
  }
}

/**
 * 요청을 보내고, 서버가 잠들었거나 다시 기동하는 중이라 실패하면 깨어난 뒤 한 번 다시 보낸다.
 * request는 매번 새 fetch를 시작하는 함수다(요청 본문·요청 ID는 그대로 둔다).
 * retryOnTimeout이 거짓이면 시간 초과는 기다리지도 다시 보내지도 않고 그대로 넘긴다(POST).
 * 다시 보낸 요청의 실패는 그대로 호출한 쪽에 넘긴다. 깨어나지 않으면 처음 실패를 넘긴다.
 */
export async function requestAwake(request, { wait = waitUntilAwake, retryOnTimeout = true } = {}) {
  let failure;
  try {
    const response = await request();
    if (!isGatewayFailure(response)) return response;
    failure = response;
  } catch (error) {
    if (!retryOnTimeout && isTimeout(error)) throw error;
    failure = error;
  }
  if (!(await wait())) {
    if (failure instanceof Error) throw failure;
    return failure;
  }
  return request();
}
