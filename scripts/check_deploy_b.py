"""B 측 배포 검증(#182): 배포 주소에서 접근 제한·게임 기능·재시작 영향을 확인한다.

로컬 컨테이너와 실제 Render 주소에 같은 절차를 쓴다. 표준 라이브러리만 쓰므로 저장소 가상환경 없이
실행할 수 있다. 공통 비밀번호는 명령행 인자 대신 `ACCESS_PASSWORD` 환경변수로 받고 출력하지 않는다.

    ACCESS_PASSWORD=... python scripts/check_deploy_b.py https://<서비스>.onrender.com \
        --state /tmp/deploy-state.json
    # 인스턴스 재시작(수동 배포·Restart·유휴 후 기동) 뒤
    ACCESS_PASSWORD=... python scripts/check_deploy_b.py https://<서비스>.onrender.com \
        --state /tmp/deploy-state.json --after-restart

확인하는 것:

0. 전송 보호: 외부 주소는 `https://`만 받는다(HTTP는 루프백·사설 주소의 로컬 검사에만 허용). HTTPS 주소이면
   같은 호스트의 `http://` 요청이 인증 정보 없이 HTTPS로 리다이렉트되는지 확인한다. 리다이렉트는 따라가지
   않으므로 인증 정보가 다른 주소로 넘어가지 않는다.
1. 접근 제한: `/healthz`는 비밀번호 없이 200, 화면·정적 파일·API는 비밀번호 없음·오답·Bearer에 401과
   `WWW-Authenticate: Basic`, 정답(사용자 이름 무관)이면 200. 거부 확인에는 실제 비밀번호 대신 매번 만든
   임의 값을 쓴다.
2. 게임 기능: 새 조사(`POST /api/session`) → 조사·이동 행동 accepted → 같은 요청 재전송은 replayed →
   쿠키로 같은 세션 복원 → 수첩 조회. `--interview`를 주면 강태석 면담 질문·종료까지 보낸다(모델 키가
   있으면 실제 호출 1회 이상을 쓰므로 기본은 끈다).
3. 재시작 영향(`--after-restart`): 재시작 전에 저장한 쿠키로 접속해 같은 세션이 이어지는지, 새 세션으로
   바뀌는지 기록하고, 어느 쪽이든 새 세션에서 게임을 계속할 수 있는지 확인한다. 저장 파일에는 세션
   쿠키만 남기며 비밀번호는 쓰지 않는다.
"""

import argparse
import base64
import ipaddress
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookies import SimpleCookie
from pathlib import Path

COOKIE_NAME = "muyeon"
REDIRECTS = {301, 302, 303, 307, 308}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """리다이렉트를 따라가지 않는다. urllib은 다른 주소로 이동할 때도 Authorization을 그대로 보낸다."""

    def redirect_request(self, *_):
        return None


OPENER = urllib.request.build_opener(NoRedirect)
FAILURES: list[str] = []


def check(condition: bool, label: str, detail: str = "") -> bool:
    print(f"[{'PASS' if condition else 'FAIL'}] {label}" + (f" ({detail})" if detail else ""))
    if not condition:
        FAILURES.append(label)
    return condition


def basic(password: str, user: str = "evaluator") -> str:
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


class Client:
    def __init__(self, base: str, authorization: str | None, timeout: float):
        self.base = base.rstrip("/")
        self.authorization = authorization
        self.timeout = timeout
        self.cookie: str | None = None

    def request(self, method: str, path: str, body=None, authorization=...):
        headers = {"Accept": "*/*"}
        auth = self.authorization if authorization is ... else authorization
        if auth:
            headers["Authorization"] = auth
        if self.cookie:
            headers["Cookie"] = f"{COOKIE_NAME}={self.cookie}"
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        started = time.monotonic()
        try:
            with OPENER.open(req, timeout=self.timeout) as response:
                status, response_headers, raw = response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            status, response_headers, raw = error.code, error.headers, error.read()
        elapsed = time.monotonic() - started
        for value in response_headers.get_all("Set-Cookie") or ():
            jar = SimpleCookie(value)
            if COOKIE_NAME in jar:
                self.cookie = jar[COOKIE_NAME].value
        return status, response_headers, raw, elapsed

    def json(self, method: str, path: str, body=None):
        status, _, raw, elapsed = self.request(method, path, body)
        try:
            return status, json.loads(raw), elapsed
        except ValueError:
            return status, None, elapsed


def check_access(base: str, password: str, timeout: float) -> None:
    anonymous = Client(base, None, timeout)
    status, _, raw, elapsed = anonymous.request("GET", "/healthz")
    check(status == 200 and raw == b"ok", "헬스 체크는 비밀번호 없이 200", f"{elapsed:.1f}s")

    authorized = Client(base, basic(password), timeout)
    status, _, index, _ = authorized.request("GET", "/")
    check(status == 200 and b"<html" in index.lower(), "정답 비밀번호로 시작 화면 200")
    assets = sorted(set(re.findall(rb'(?:src|href)="(/[^"]+\.(?:js|css))"', index)))
    check(bool(assets), "시작 화면이 정적 파일을 참조", f"{len(assets)}개")
    for asset in assets:
        status, _, _, _ = authorized.request("GET", asset.decode())
        check(status == 200, f"정적 파일 {asset.decode()} 정답 비밀번호로 200")

    other_user = Client(base, basic(password, user="anyone"), timeout)
    status, _, _, _ = other_user.request("GET", "/api/session")
    check(status == 200, "사용자 이름과 무관하게 정답 비밀번호면 API 200")

    # 거부 확인에는 실제 비밀번호를 담지 않고 매번 만든 임의 값을 쓴다.
    wrong = secrets.token_urlsafe(16)
    denied = {
        "비밀번호 없음": None,
        "오답 비밀번호": basic(wrong),
        "Bearer 형식": f"Bearer {wrong}",
        "사용자 이름 구분자 없음": "Basic " + base64.b64encode(wrong.encode()).decode(),
    }
    paths = ["/", "/api/session", *(asset.decode() for asset in assets[:1])]
    for label, header in denied.items():
        for path in paths:
            status, headers, _, _ = anonymous.request("GET", path, authorization=header)
            challenge = (headers.get("WWW-Authenticate") or "").startswith("Basic")
            check(status == 401 and challenge, f"{label}: GET {path} 401")
    status, _, _, _ = anonymous.request(
        "POST", "/api/actions", authorization=None, body={"action": {"type": "travel"}}
    )
    check(status == 401, "비밀번호 없음: POST /api/actions 401")
    check(anonymous.cookie is None, "미인증 요청에는 세션 쿠키를 발급하지 않음")


def local_address(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_private


def check_transport(base: str, timeout: float) -> None:
    """외부 주소는 HTTPS만 쓰고, HTTP 요청은 인증 정보 없이 HTTPS로 넘어가는지 확인한다."""
    url = urllib.parse.urlsplit(base)
    if url.scheme != "https":
        print("[INFO] 로컬 주소라 HTTP로 검사한다")
        return
    plain = Client(urllib.parse.urlunsplit(("http", url.netloc, "", "", "")), None, timeout)
    for path in ("/healthz", "/"):
        status, headers, _, _ = plain.request("GET", path, authorization=None)
        location = headers.get("Location") or ""
        check(
            status in REDIRECTS and location.startswith(f"https://{url.netloc}/"),
            f"HTTP GET {path}는 같은 주소의 HTTPS로 리다이렉트",
            f"{status} → {location or '-'}",
        )


def act(client: Client, session_id: str, request_id: str, action: dict):
    body = {"sessionId": session_id, "requestId": request_id, "action": action}
    return client.json("POST", "/api/actions", body)


def check_game(client: Client, interview: bool) -> dict:
    status, state, elapsed = client.json("POST", "/api/session")
    ok = check(
        status == 200 and isinstance(state, dict) and bool(state.get("sessionId")),
        "새 조사 시작(POST /api/session)",
        f"{status}, {elapsed:.1f}s",
    )
    if not ok:
        return {}
    session_id = state["sessionId"]
    check(state.get("locationId") == "square", "초기 장소는 광장", str(state.get("locationId")))
    check(client.cookie == session_id, "세션 쿠키 발급")

    status, body, _ = act(client, session_id, "deploy-1", {"type": "inspect", "objectId": "poster"})
    result = (body or {}).get("result", {})
    check(status == 200 and result.get("status") == "accepted", "광장 실종 전단 조사 accepted")
    status, body, _ = act(client, session_id, "deploy-1", {"type": "inspect", "objectId": "poster"})
    check(
        status == 200 and (body or {}).get("result", {}).get("replayed"),
        "같은 요청 재전송 replayed",
    )

    if interview:
        question = {"type": "question", "npcId": "taeseok", "text": "어제 저녁에 어디 계셨나요?"}
        status, body, elapsed = act(client, session_id, "deploy-2", question)
        result = (body or {}).get("result", {})
        check(
            status == 200 and result.get("status") == "accepted",
            "강태석 면담 질문 accepted",
            f"{elapsed:.1f}s, {str(result.get('message', ''))[:40]!r}",
        )
        end = {"type": "end_interview", "npcId": "taeseok"}
        status, body, _ = act(client, session_id, "deploy-3", end)
        check(status == 200, "강태석 면담 종료")

    status, body, _ = act(client, session_id, "deploy-4", {"type": "travel", "locationId": "cafe"})
    state = (body or {}).get("state", {})
    check(status == 200 and state.get("locationId") == "cafe", "카페로 이동 accepted")

    status, restored, _ = client.json("GET", "/api/session")
    check(
        status == 200 and (restored or {}).get("sessionId") == session_id,
        "쿠키로 같은 세션 복원(GET /api/session)",
    )
    check((restored or {}).get("locationId") == "cafe", "복원한 세션에 이동 결과 유지")
    status, _, _ = client.json("GET", "/api/notebook")
    check(status == 200, "수첩 조회(GET /api/notebook) 200")
    return {
        "cookie": client.cookie,
        "sessionId": session_id,
        "stateVersion": (restored or {}).get("stateVersion"),
        "locationId": (restored or {}).get("locationId"),
        "checkedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


def check_after_restart(client: Client, saved: dict) -> None:
    client.cookie = saved["cookie"]
    status, state, elapsed = client.json("GET", "/api/session")
    check(
        status == 200 and isinstance(state, dict),
        "재시작 뒤 이전 쿠키로 접속 200",
        f"{elapsed:.1f}s",
    )
    state = state or {}
    kept = state.get("sessionId") == saved["sessionId"]
    if kept:
        print(
            "[INFO] 재시작 뒤 같은 세션 유지: "
            f"stateVersion {saved['stateVersion']}→{state.get('stateVersion')}, "
            f"장소 {state.get('locationId')}"
        )
        check(state.get("locationId") == saved["locationId"], "유지된 세션의 장소가 같음")
    else:
        print("[INFO] 재시작 뒤 이전 세션이 없어 새 세션으로 시작함(임시 디스크 초기화)")
        check(state.get("locationId") == "square", "새 세션은 초기 장소(광장)에서 시작")
        check(client.cookie == state.get("sessionId"), "새 세션 쿠키로 교체")
    session_id = state.get("sessionId", "")
    status, body, _ = act(
        client, session_id, "restart-1", {"type": "travel", "locationId": "archive"}
    )
    check(
        status == 200 and body["result"].get("status") == "accepted", "재시작 뒤 이동 행동 accepted"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base_url")
    parser.add_argument("--state", type=Path, help="재시작 전후 비교용 세션 쿠키 저장 파일")
    parser.add_argument("--after-restart", action="store_true")
    parser.add_argument("--interview", action="store_true", help="면담 질문·종료까지 확인")
    parser.add_argument("--timeout", type=float, default=90.0, help="무료 인스턴스 기동 대기 포함")
    args = parser.parse_args()
    url = urllib.parse.urlsplit(args.base_url)
    if url.scheme not in ("http", "https") or not url.hostname:
        parser.error("base_url은 http(s)://호스트 형식이어야 합니다")
    if url.scheme != "https" and not local_address(url.hostname):
        parser.error("외부 배포 주소는 https://로만 검사합니다(비밀번호 평문 전송 방지)")
    password = os.environ.get("ACCESS_PASSWORD")
    if not password:
        parser.error("ACCESS_PASSWORD 환경변수가 필요합니다")
    client = Client(args.base_url, basic(password), args.timeout)

    if args.after_restart:
        if not args.state or not args.state.exists():
            parser.error("--after-restart에는 재시작 전에 저장한 --state 파일이 필요합니다")
        check_after_restart(client, json.loads(args.state.read_text()))
    else:
        check_transport(args.base_url, args.timeout)
        check_access(args.base_url, password, args.timeout)
        saved = check_game(client, args.interview)
        if args.state and saved:
            args.state.write_text(json.dumps(saved))
            args.state.chmod(0o600)
    print(f"\n결과: 실패 {len(FAILURES)}건" + (f" — {', '.join(FAILURES)}" if FAILURES else ""))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
