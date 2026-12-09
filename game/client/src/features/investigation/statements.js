// 승인된 공식 진술(#76 합의)의 화면용 목록.
// 서버 수첩 기록 중 `official.<statementId>` 항목에서 만든다. 공개 세션(PublicSession)에는 공식 진술
// 목록이 없으므로, 면담 기록의 "공식 진술로 기록됨" 표시와 근거 선택은 불러온 수첩 기록을 따른다.
// 수첩 기록의 첫 근거는 진술 ID, 면담 중 승인한 진술이면 이어지는 근거에 그 면담 답변의 이벤트 ID가 있다.

/** 수첩 기록(없으면 null)에서 공식 진술 목록을 만든다. 기준 문구(`text`)는 기록 요약이다. */
export function officialStatements(records) {
  return (records ?? [])
    .filter((r) => r.kind === "statement" && r.id.startsWith("official."))
    .map((r) => ({
      statementId: r.basisRefs[0].id,
      turnEventId:
        r.basisRefs.slice(1).find((ref) => ref.type === "statement" && ref.id.startsWith("ev-"))
          ?.id ?? null,
      text: r.summary,
      gameMinute: r.gameMinute,
    }));
}

/** 면담 답변(이벤트 ID)에서 승인된 공식 진술. 없으면 null. */
export function officialForTurn(records, eventId) {
  return officialStatements(records).find((s) => s.turnEventId === eventId) ?? null;
}
