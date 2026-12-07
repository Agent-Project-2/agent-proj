"""CASE 01 NPC starting perspectives from docs/game-design/cases/case-01/characters.md."""

CASE_ID = "case-01"
CASE_VERSION = "case-01-draft-2"
START_MINUTE = 840

# Each row describes a source already known to this NPC when the investigation opens.
# The row identifier refers to the character's experience or account.
PROFILES = {
    "taeseok": {
        "name": "강태석",
        "age": 34,
        "role": "수리공",
        "traits": ["다정하고 눈치가 빠름", "농담으로 무거운 일을 넘김", "자기희생적"],
        "goals": ["선우를 지키고 아버지의 비극이 반복되는 것을 막는다.", "바닷가에 수리점을 연다."],
        "knowledge": [
            ("father-arrest", "direct", "taeseok", "부친의 체포를 겪었고 부친의 편지를 보관한다."),
            (
                "clinic-work",
                "direct",
                "taeseok",
                "사건일 진료소에서 수리했고 선우의 일부 행적을 보았다.",
            ),
            (
                "protection-talk",
                "conversation",
                "seonwoo",
                "21시 대화에서 선우를 지키겠다고 했다.",
            ),
            (
                "confession",
                "action_result",
                "taeseok",
                "출입증 소유자 확인 때 보호를 요청한 뒤 스스로 자백했다.",
            ),
            (
                "argument-account",
                "transmitted",
                "seonwoo",
                "선우에게 18시 다툼과 출입증 분실 가능성을 들었다.",
            ),
            (
                "pass-recovery",
                "conversation",
                "investigation-team",
                "조사팀에서 출입증 수거 사실을 확인했다.",
            ),
        ],
        "secrets": [
            (
                "false-confession",
                "자신이 하지 않은 일을 했다고 의도적으로 자백했다.",
                "치명상 시점과 선우의 행적 확인 후 정정을 고려한다.",
            ),
            (
                "private-protection",
                "선우를 보호하기 위해 21시 대화의 상세를 숨긴다.",
                "선우의 보호와 공개 범위를 확인한다.",
            ),
            (
                "father-letter",
                "부친의 편지는 개인 자료다.",
                "스스로 제공할 수 있는 범위를 확인한다.",
            ),
        ],
        "beliefs": [
            (
                "argument-caused-death",
                "18시 다툼에서 생긴 부상으로 선우가 뒤늦게 사망을 일으켰다고 믿는다.",
                ["argument-account"],
            ),
            (
                "father-innocent",
                "아버지가 무고했다고 믿지만 직접 증명하지 못했다.",
                ["father-arrest"],
            ),
        ],
    },
    "yeojin": {
        "name": "한여진",
        "age": 31,
        "role": "기록관 실무자",
        "traits": ["분석적", "정확한 표현과 근거를 중시함", "건조한 유머"],
        "goals": ["동생의 실종과 현재 사건을 확인한다.", "마을 기록을 정리해 출판한다."],
        "knowledge": [
            (
                "family-memories",
                "direct",
                "yeojin",
                "동생의 실종과 남매의 기억을 안다. 해마다 생일 편지를 썼다.",
            ),
            (
                "father-account",
                "transmitted",
                "yeojin-father",
                "아버지에게 과거 사건에 대한 설명을 들었다.",
            ),
            (
                "meeting-at-17",
                "conversation",
                "man-claiming-to-be-jiu",
                "17시에 동생을 자처한 남자와 이야기했다.",
            ),
            (
                "archive-index",
                "official_record",
                "archive",
                "옛 사건철의 위치와 요약, 편철 구조를 안다.",
            ),
            (
                "confession-report",
                "transmitted",
                "investigation-team",
                "태석이 자백했다는 사실을 안다.",
            ),
        ],
        "secrets": [
            (
                "family-letters",
                "남매의 사적 기억과 동생에게 쓴 생일 편지를 보류한다.",
                "신뢰와 가족의 사적 경계를 확인한다.",
            ),
            (
                "identity-suspicion",
                "동생을 자처한 남자가 사칭한다고 판단한다.",
                "가족 기억과 공식 신원 근거를 구분해 공개를 고려한다.",
            ),
        ],
        "beliefs": [
            (
                "impostor-suspicion",
                "동생을 자처한 남자가 동생이 아니라고 의심하며 공식 확인은 아직 하지 못했다.",
                ["family-memories", "meeting-at-17"],
            ),
            (
                "past-verdict-doubt",
                "아버지의 설명을 들었지만 과거 판결에는 의문이 있다.",
                ["father-account", "archive-index"],
            ),
            (
                "confession-doubt",
                "태석의 자백만으로는 범행을 확신하기 어렵다.",
                ["confession-report"],
            ),
        ],
    },
    "haewon": {
        "name": "윤해원",
        "age": 30,
        "role": "카페 주인",
        "traits": [
            "사교적이고 대담함",
            "타인의 감정과 욕망을 잘 읽음",
            "농담과 역질문으로 반응을 살핌",
        ],
        "goals": [
            "카페와 관계를 지킨다.",
            "현재 책임과 어머니의 비밀을 감추고 선우의 이름을 지킨다.",
        ],
        "knowledge": [
            (
                "childhood-testimony",
                "direct",
                "haewon",
                "어린 시절 유도에 따라 허위 증언한 일을 기억한다.",
            ),
            (
                "identity-confidence",
                "conversation",
                "seonwoo",
                "편지와 선우의 확인으로 선우가 한지우임을 알며 공개 범위를 존중하기로 했다.",
            ),
            ("blackmail", "direct", "haewon", "협박과 19:30 만남 요구를 직접 받았다."),
            (
                "last-encounter",
                "direct",
                "haewon",
                "19:30에 상대가 살아 있었고, 이후 자신이 밀친 뒤 추락한 일을 기억한다.",
            ),
            ("argument-account", "transmitted", "blackmail-sender", "상대에게 18시 다툼을 들었다."),
        ],
        "secrets": [
            (
                "current-responsibility",
                "윤재의 사망에 책임이 있음을 숨긴다.",
                "실제로 공개된 E11·E12의 범위에서 부분 인정이나 정정을 고려한다.",
            ),
            (
                "false-testimony",
                "어린 시절 허위 증언과 그 배경을 숨긴다.",
                "안전한 범위와 약속 이행 여부를 확인한다.",
            ),
            (
                "known-identity",
                "선우가 한지우라는 사실을 안다.",
                "신원 공개에는 선우의 별도 동의와 권한이 필요하다.",
            ),
        ],
        "beliefs": [
            (
                "fear-of-abandonment",
                "옛 일과 현재 책임이 밝혀지면 세 사람이 모두 떠날 것이라고 확신한다.",
                ["childhood-testimony", "last-encounter"],
            ),
            (
                "confession-time-doubt",
                "19:30에 상대를 직접 만났으므로 18시 즉시 사망 주장을 믿지 않는다.",
                ["last-encounter"],
            ),
        ],
    },
    "seonwoo": {
        "name": "이선우",
        "age": 26,
        "role": "진료소 직원",
        "traits": ["침착하고 정중함", "관찰력이 뛰어남", "질문으로 조용히 되묻기도 함"],
        "goals": ["현재 이름과 삶을 지키며 태석의 누명을 막는다.", "정식 의료인이 된다."],
        "knowledge": [
            ("childhood-shelter", "direct", "seonwoo", "어릴 때 보호처에 맡겨진 경험을 기억한다."),
            ("own-record", "official_record", "protection-agency", "자신의 기록과 옛 이름을 안다."),
            ("identity-promise", "conversation", "haewon", "해원과 신원을 지키기로 약속했다."),
            (
                "argument-and-survival",
                "direct",
                "seonwoo",
                "18시 다툼 후에도 상대는 살아 있었고 태석은 다툼 현장에 없었다.",
            ),
            ("clinic-work", "direct", "seonwoo", "사건일 진료소로 복귀해 근무했다."),
            (
                "protection-talk",
                "conversation",
                "taeseok",
                "21시에 태석이 자신의 이름을 지키겠다는 말을 직접 들었다.",
            ),
            (
                "confession-report",
                "transmitted",
                "investigation-team",
                "태석의 18시 자백을 들었으며 직접 겪은 일과 모순됨을 안다.",
            ),
        ],
        "secrets": [
            (
                "protected-identity",
                "실제 한지우이며 어릴 때 안전한 보호자에게 맡겨졌다.",
                "현재 이름과 사적 경계를 존중하는지 보고 제한 제공을 고려한다.",
            ),
            (
                "argument",
                "처음에는 18시 다툼에 대해 말하지 않는다.",
                "다툼 뒤 직접 본 생존과 21시 대화부터 공개할 수 있다.",
            ),
        ],
        "beliefs": [
            (
                "argument-caused-death",
                "18시 다툼이 사망에 영향을 줬을 가능성을 걱정한다.",
                ["argument-and-survival"],
            ),
        ],
    },
}

# These findings describe the visible extract, which the game host must certify at presentation.
FINDING_SOURCES = {
    "earlier-injury-ruled-out": "E12",
    "clinic-alibi-confirmed": "E05",
    "victim-identity-confirmed": "E06",
    "past-verdict-record-confirmed": "E07",
    "past-survival-confirmed": "E09",
}

BELIEF_REVISIONS = {
    ("taeseok", "argument-caused-death"): (
        ("earlier-injury-ruled-out", "clinic-alibi-confirmed"),
        "감식과 진료소 행적을 대조해 18시 다툼이 사망을 일으켰다는 믿음을 철회한다.",
    ),
    ("seonwoo", "argument-caused-death"): (
        ("earlier-injury-ruled-out",),
        "감식 결과에 따라 자신의 18시 다툼이 사망에 영향을 줬다는 걱정을 거둔다.",
    ),
    ("yeojin", "impostor-suspicion"): (
        ("victim-identity-confirmed",),
        "공식 대조로 동생을 자처한 남자가 박윤재임을 확인했다. 동생의 현재 신원은 별개다.",
    ),
    ("yeojin", "past-verdict-doubt"): (
        ("past-verdict-record-confirmed", "past-survival-confirmed"),
        "과거 판결과 생존 확인을 대조해 강문식이 지우를 살해했다는 결론을 받아들이지 않는다.",
    ),
    ("taeseok", "father-innocent"): (
        ("past-verdict-record-confirmed", "past-survival-confirmed"),
        "과거 판결과 생존 확인을 대조해 부친의 무고에 근거를 얻었다.",
    ),
}
