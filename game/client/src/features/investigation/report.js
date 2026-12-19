// 수첩 기록·타임라인(#13, TodoList 3-13·3-14)과 최종 보고·판정 결과(3-15·3-16) 화면.
// 서버가 돌려준 공개 상태·수첩 기록·판정만 그린다. 정답이나 근거 조합은 화면에 없다.
import { officialStatements } from "./statements.js";
import { button, esc, person, when } from "./view.js";

export const RECORD_KINDS = {
  link: { label: "연결", hint: "두 근거가 같은 사실을 가리킨다", min: 2 },
  contradiction: { label: "모순", hint: "두 근거가 서로 맞지 않는다", min: 2 },
  inference: { label: "추론", hint: "근거에서 이끌어 낸 생각", min: 1 },
};
const KIND_LABELS = {
  evidence: "증거",
  statement: "진술",
  ...Object.fromEntries(Object.entries(RECORD_KINDS).map(([id, kind]) => [id, kind.label])),
};
const ENDING_LABELS = { true: "True", normal: "Normal", bad: "Bad", incomplete: "Incomplete" };
const STATUS_LABELS = { proven: "입증", unproven: "입증 부족", missing: "미제출" };
const CLAIM_NOTES = {
  proven: "고른 답이 제출한 근거로 확인됐습니다.",
  unproven:
    "제출한 근거만으로는 이 주장을 확인하지 못했습니다. 고른 답이 맞더라도 그 답을 직접 뒷받침하는 증거·공식 진술이 더 필요할 수 있습니다. 확보한 자료를 수첩에서 다시 대조해 보세요.",
};

export const refKey = (ref) => `${ref.type}:${ref.id}`;
export function parseRef(key) {
  const [type, id] = key.split(":");
  return { type, id };
}

// 플레이어가 근거로 고를 수 있는 공개 항목: 확보한 증거, 공개된 면담 진술, 승인된 공식 진술.
// 공식 진술은 불러온 수첩 기록(records)에서 온다. 최종 판정의 진술 조합에는 공식 진술만 쓰인다(#76 합의).
export function basisItems(state, records = null) {
  const evidence = state.evidence.map((e) => ({
    key: refKey({ type: "evidence", id: e.id }),
    label: `${e.id} · ${e.title}`,
  }));
  // 승인된 공식 진술이 된 면담 답변은 같은 말이므로 공식 진술 항목만 남긴다.
  const officialTurns = new Set(officialStatements(records).map((s) => s.turnEventId));
  const statements = Object.values(state.interviews)
    .flat()
    .filter((turn) => !officialTurns.has(turn.eventId))
    .map((turn) => {
      const npc = state.residents.find((n) => n.id === turn.sourceId);
      const text = turn.text.length > 40 ? turn.text.slice(0, 40) + "…" : turn.text;
      return {
        key: refKey({ type: "statement", id: turn.eventId }),
        label: `${npc?.name ?? turn.sourceId} 진술 · ${when(turn.gameMinute)} · ${text}`,
      };
    });
  const official = officialStatements(records).map((s) => ({
    key: refKey({ type: "statement", id: s.statementId }),
    label: `공식 진술 · ${when(s.gameMinute)} · ${s.text.length > 40 ? s.text.slice(0, 40) + "…" : s.text}`,
  }));
  return [...evidence, ...statements, ...official];
}

function refLabel(state, ref, records = null) {
  const item = basisItems(state, records).find((entry) => entry.key === refKey(ref));
  if (item) return item.label;
  // 공식 진술과 합쳐 목록에서 뺀 면담 답변도 이전 기록의 근거로 남을 수 있어 공식 진술 이름으로 읽는다.
  const official = officialStatements(records).find((s) => s.turnEventId === ref.id);
  if (official) return refLabel(state, { type: "statement", id: official.statementId }, records);
  return ref.id;
}

function checkboxes(name, items, selected) {
  if (!items.length) return '<p class="empty">아직 확보한 근거가 없습니다.</p>';
  return `<div class="basis-list">${items
    .map(
      (item) =>
        `<label><input type="checkbox" name="${esc(name)}" value="${esc(item.key)}" ${selected.includes(item.key) ? "checked" : ""}> <span>${esc(item.label)}</span></label>`,
    )
    .join("")}</div>`;
}

// 수첩 기록 탭: 플레이어가 남긴 연결·모순·추론과 새 기록 작성 양식.
export function recordsTab(state, records, draft) {
  if (records === null) return '<p class="empty" role="status">수첩 기록을 불러오는 중…</p>';
  const own = records.filter((r) => r.kind in RECORD_KINDS).toReversed();
  const list =
    own
      .map(
        (r) =>
          `<article class="record note-${esc(r.kind)}"><header><strong>${esc(KIND_LABELS[r.kind])}</strong><time>${when(r.gameMinute)}</time></header><p>${esc(r.summary)}</p><ul class="refs">${r.basisRefs.map((ref) => `<li>${esc(refLabel(state, ref, records))}</li>`).join("")}</ul></article>`,
      )
      .join("") || '<p class="empty">아직 남긴 연결·모순 기록이 없습니다.</p>';
  const kinds = Object.entries(RECORD_KINDS)
    .map(
      ([id, kind]) =>
        `<label><input type="radio" name="kind" value="${id}" ${id === draft.kind ? "checked" : ""}> ${esc(kind.label)}<small>${esc(kind.hint)}</small></label>`,
    )
    .join("");
  const need = RECORD_KINDS[draft.kind].min;
  return `<form id="record-form" class="note-form"><fieldset class="kinds"><legend>기록 종류</legend>${kinds}</fieldset>
    <fieldset><legend>근거 추가 · 최소 ${need}개</legend>${checkboxes("basis", basisItems(state, records), draft.refs)}</fieldset>
    <label for="record-summary">메모</label><textarea id="record-summary" name="summary" maxlength="240" rows="2" required>${esc(draft.summary)}</textarea>
    <div class="form-actions"><button class="gold" type="submit">수첩에 기록</button></div></form>${list}`;
}

// 면담 화면의 수첩 칸(#8 TodoList 2-14). 이 주민의 공개 진술, 그 답변에서 승인된 공식 진술(진술 ID),
// 이 주민에게 제시한 증거를 근거로 쓴 플레이어 기록과, 면담 중 고른 다음 기록의 근거를 보여 준다.
// 기록 작성은 수첩의 연결·모순 탭에서 한다.
export function interviewNotes(state, records, npcId, draftRefs) {
  const turns = state.interviews[npcId] ?? [];
  const turnIds = new Set(turns.map((t) => t.eventId));
  const related = new Set([
    ...turns.map((t) => refKey({ type: "statement", id: t.eventId })),
    ...officialStatements(records)
      .filter((s) => turnIds.has(s.turnEventId))
      .map((s) => refKey({ type: "statement", id: s.statementId })),
    ...turns
      .filter((t) => t.presentedEvidenceId)
      .map((t) => refKey({ type: "evidence", id: t.presentedEvidenceId })),
  ]);
  let list;
  if (records === null) list = '<p class="empty" role="status">수첩 기록을 불러오는 중…</p>';
  else {
    list =
      records
        .filter(
          (r) => r.kind in RECORD_KINDS && r.basisRefs.some((ref) => related.has(refKey(ref))),
        )
        .toReversed()
        .map(
          (r) =>
            `<article class="record note-${esc(r.kind)}"><header><strong>${esc(KIND_LABELS[r.kind])}</strong><time>${when(r.gameMinute)}</time></header><p>${esc(r.summary)}</p><ul class="refs">${r.basisRefs.map((ref) => `<li>${esc(refLabel(state, ref, records))}</li>`).join("")}</ul></article>`,
        )
        .join("") || '<p class="empty">이 주민과 관련해 남긴 연결·모순 기록이 없습니다.</p>';
  }
  const chosen = draftRefs.length
    ? `<p class="draft-refs">다음 수첩 기록 근거 ${draftRefs.length}개 · ${draftRefs.map((key) => esc(refLabel(state, parseRef(key), records))).join(", ")}</p>`
    : "";
  return `<details class="interview-notes" ${chosen ? "open" : ""}><summary>수첩 기록 · 이 주민 관련</summary>${chosen}${list}</details>`;
}

// 타임라인 탭: 확보 시각 순서로 증거·진술·기록을 나열하고 증거의 사건 시각을 함께 보인다.
export function timelineTab(state, records) {
  if (records === null) return '<p class="empty" role="status">수첩 기록을 불러오는 중…</p>';
  const evidence = new Map(state.evidence.map((e) => [e.id, e]));
  return (
    records
      .map((r) => {
        const item = r.kind === "evidence" ? evidence.get(r.basisRefs[0].id) : null;
        const eventTime = item ? `<small>사건 시각 · ${esc(item.eventTime)}</small>` : "";
        return `<article class="event timeline-${esc(r.kind)}"><time>${when(r.gameMinute)}</time><span><strong>${esc(KIND_LABELS[r.kind])}</strong> ${esc(r.summary)}${eventTime}</span></article>`;
      })
      .join("") || '<p class="empty">아직 기록이 없습니다.</p>'
  );
}

// 인물 관계 탭(#13 3-14, A 답변 1번 안). 서버(`/api/relationships`)가 준 알려진 관계와 조사로 확인한
// 사실만 그린다. 사실마다 근거(확보한 증거·공식 진술)를 수첩과 같은 이름으로 보인다.
export function relationsTab(state, relations, records = null) {
  if (relations === null) return '<p class="empty" role="status">인물 관계를 불러오는 중…</p>';
  const name = (id) => state.residents.find((n) => n.id === id) ?? { id, name: id };
  const cards = relations
    .map((relation) => {
      const [a, b] = relation.between.map(name);
      const facts = relation.facts.length
        ? `<ul class="relation-facts">${relation.facts
            .map(
              (fact) =>
                `<li><strong>${esc(fact.title)}</strong><p>${esc(fact.text)}</p><ul class="refs">${fact.basisRefs.map((ref) => `<li>${esc(refLabel(state, ref, records))}</li>`).join("")}</ul></li>`,
            )
            .join("")}</ul>`
        : '<p class="empty">조사로 확인한 사실이 아직 없습니다. 관련 증거나 공식 진술을 더 확보하면 이곳에 추가됩니다.</p>';
      return `<article class="record relation" data-relation="${esc(relation.id)}"><header><span class="relation-pair">${person(a)}${person(b)}<strong>${esc(a.name)} · ${esc(b.name)}</strong></span><span class="relation-label">${esc(relation.label)}</span></header>${facts}</article>`;
    })
    .join("");
  return `<p class="relation-note">마을에 알려진 관계와, 확보한 증거·공식 진술로 확인한 사실만 적습니다.</p>${cards || '<p class="empty">기록할 인물 관계가 없습니다.</p>'}`;
}

// 최종 보고 화면. 주장마다 선택 값과 근거를 고른다. 선택하지 않은 주장은 제출하지 않는다.
export function reportView(state, report, records = null) {
  if (!report.options) {
    return `<section class="panel report"><p class="empty" role="status">최종 보고 양식을 불러오는 중…</p></section>`;
  }
  if (report.verdict) return verdictView(state, report, records);
  const items = basisItems(state, records);
  const claims = report.options
    .map((claim) => {
      const draft = report.draft[claim.claimType] ?? { valueId: "", refs: [] };
      const options = claim.options
        .map(
          (o) =>
            `<option value="${esc(o.id)}" ${o.id === draft.valueId ? "selected" : ""}>${esc(o.label)}</option>`,
        )
        .join("");
      return `<fieldset class="claim ${claim.current ? "current" : "extended"}" data-claim="${esc(claim.claimType)}">
        <legend>${esc(claim.label)}${claim.current ? "" : " <small>추가 진실</small>"}</legend>
        <label for="value-${esc(claim.claimType)}">${esc(claim.question)}</label>
        <select id="value-${esc(claim.claimType)}" name="value-${esc(claim.claimType)}"><option value="">선택하지 않음</option>${options}</select>
        <details ${draft.refs.length ? "open" : ""}><summary>근거 추가 · ${draft.refs.length}개 선택됨</summary>${checkboxes("basis-" + claim.claimType, items, draft.refs)}</details>
      </fieldset>`;
    })
    .join("");
  return `<section class="panel report"><header class="panel-head"><div><p class="eyeline">무연리 · 사건 01</p><h1>최종 보고서</h1></div>${button("notes", "수첩으로", "", "text-btn")}</header>
    <div class="report-body"><p class="brief">현재 사건의 범인·방법·동기·피해자를 근거와 함께 적어 주세요. 추가 진실은 선택 사항입니다. 확보한 증거와 공개된 진술만 근거로 쓸 수 있고, 제출하면 수정할 수 없습니다.</p>
    <form id="report-form">${claims}<div class="form-actions"><button class="gold" type="submit">보고서 제출</button></div></form></div></section>`;
}

// 제출 확인창: 제출할 주장마다 고른 답과 선택한 근거를 함께 보인다.
export function submissionSummary(state, options, draft, records = null) {
  const items = options
    .filter((claim) => draft[claim.claimType]?.valueId)
    .map((claim) => {
      const { valueId, refs } = draft[claim.claimType];
      const answer = claim.options.find((o) => o.id === valueId)?.label ?? valueId;
      const basis = refs.length
        ? `<ul class="refs">${refs.map((key) => `<li>${esc(refLabel(state, parseRef(key), records))}</li>`).join("")}</ul>`
        : '<p class="empty">선택한 근거가 없습니다.</p>';
      return `<li><strong>${esc(claim.label)}</strong><p>${esc(answer)}</p>${basis}</li>`;
    })
    .join("");
  return `<ol class="submit-summary">${items}</ol>`;
}

// 보고서 양식 초안을 계약 Deduction.claims로 바꾼다. 값을 고르지 않은 주장은 뺀다.
export function deductionClaims(options, draft) {
  return options
    .filter((claim) => draft[claim.claimType]?.valueId)
    .map((claim) => ({
      claimType: claim.claimType,
      valueId: draft[claim.claimType].valueId,
      basisRefs: draft[claim.claimType].refs.map(parseRef),
    }));
}

// 판정 결과 화면. 서버 판정만 표시하며 미입증 주장의 정답은 알려 주지 않는다.
export function verdictView(state, report, records = null) {
  const { verdict, ending } = report;
  const labels = Object.fromEntries(report.options.map((c) => [c.claimType, c.label]));
  const answers = Object.fromEntries(
    report.options.map((c) => [c.claimType, new Map(c.options.map((o) => [o.id, o.label]))]),
  );
  // 정답과 근거 조합은 알리지 않는다. 제출한 답과 근거, 판정 결과에 따른 안내만 보인다.
  const claims =
    verdict.claims
      .map((c) => {
        const answer = answers[c.claimType]?.get(report.draft?.[c.claimType]?.valueId) ?? null;
        const note = CLAIM_NOTES[c.status];
        return `<li class="claim-${esc(c.status)}"><strong>${esc(labels[c.claimType] ?? c.claimType)}</strong><span>${esc(STATUS_LABELS[c.status])}</span>${answer ? `<small>제출한 답 · ${esc(answer)}</small>` : ""}<small>${c.basisRefs.map((ref) => esc(refLabel(state, ref, records))).join(" / ") || "근거 없음"}</small>${note ? `<small class="claim-note">${esc(note)}</small>` : ""}</li>`;
      })
      .join("") || '<li class="empty">제출한 주장이 없습니다.</li>';
  return `<section class="panel report verdict ending-${esc(verdict.ending)}"><header class="panel-head"><div><p class="eyeline">판정 · ${esc(ENDING_LABELS[verdict.ending])} 엔딩</p><h1>${esc(ending.title)}</h1></div><span class="meta">${verdict.caseSolved ? "사건 해결" : "사건 미해결"}</span></header>
    <div class="report-body"><p class="brief">${esc(ending.text)}</p><h2>주장별 판정</h2><ul class="claim-results">${claims}</ul>
    ${endingReactions(state, report.reactions)}
    <div class="form-actions">${button("notes", "수첩 다시 보기")}${button("restart", "새 조사", "", "gold")}</div></div></section>`;
}

// 확정 판정 뒤 면담한 주민의 마지막 대사(#84). 면담 기록과 같은 대사 표시를 쓴다.
// reactions: null(아직 요청 전), {phase: "loading"|"failed"}, {phase: "ready", items}.
// 기본 대사(status "fallback")는 생성 대사와 구분해 표시한다. 대사 결과와 관계없이 판정은 그대로다.
export function endingReactions(state, reactions) {
  const head = '<h2 id="ending-lines">주민들의 마지막 한마디</h2>';
  const close =
    '<p class="ending-close">조사를 마쳤습니다. 수첩을 다시 보거나 새 조사를 시작할 수 있습니다.</p>';
  if (!reactions || reactions.phase === "loading") {
    return `<section class="ending-reactions" aria-labelledby="ending-lines" aria-busy="true">${head}<p class="reaction" role="status">주민들이 마지막으로 남길 말을 고르는 중…</p></section>`;
  }
  if (reactions.phase === "failed") {
    return `<section class="ending-reactions" aria-labelledby="ending-lines">${head}<p class="reaction" role="alert">마지막 대사를 불러오지 못했습니다. 판정 결과는 그대로 남아 있습니다.</p><div class="form-actions">${button("reactions", "다시 불러오기", "", "small-btn")}</div>${close}</section>`;
  }
  const lines = reactions.items
    .map((item) => {
      const npc = state.residents.find((n) => n.id === item.npcId);
      if (!npc) return "";
      const mark =
        item.status === "fallback" ? '<small class="fallback-mark">기본 대사</small>' : "";
      return `<article class="record ending-line">${person(npc)}<div><header><strong>${esc(npc.name)}</strong>${mark}</header><p class="answer">${esc(item.text)}</p></div></article>`;
    })
    .join("");
  return `<section class="ending-reactions" aria-labelledby="ending-lines">${head}${lines || '<p class="empty">이번 조사에서 면담한 주민이 없어 남긴 말이 없습니다.</p>'}${close}</section>`;
}
