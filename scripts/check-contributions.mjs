import { readFile } from "node:fs/promises";

const categories = [
  "기획 및 설계",
  "기술 연구 및 선정",
  "기능 개발 및 구현",
  "검증 및 문제 해결",
  "프로젝트 관리 및 협업 조율",
  "코드 리뷰 및 품질 관리",
  "문서화 및 발표 준비",
];
const subheadings = categories.map((category) => `### ${category}`);
const expected = [
  "# 팀원별 기여 기록",
  "## 1. 김민경 (A)",
  ...subheadings,
  "## 2. 윤청우 (B)",
  ...subheadings,
  "## 3. 공동 기여 및 의사결정",
  "## 4. 기록 기준",
];

const source = await readFile(new URL("../docs/contributions.md", import.meta.url), "utf8");
const lines = source.split(/\r?\n/u);
const actual = lines.filter((line) => /^#{1,6}\s/u.test(line));

if (actual.length !== expected.length || actual.some((line, index) => line !== expected[index])) {
  console.error("docs/contributions.md: keep the agreed headings and section order.");
  process.exitCode = 1;
}

let heading = "";
let inEntry = false;
for (const [index, line] of lines.entries()) {
  if (/^#{1,6}\s/u.test(line)) {
    heading = line;
    inEntry = false;
    continue;
  }
  if (!line.trim()) continue;
  if (heading === expected[0]) continue;
  if (line.startsWith("- ")) {
    inEntry = true;
    continue;
  }
  if (heading === "### 문서화 및 발표 준비" && line.startsWith("AI 활용: ")) {
    inEntry = false;
    continue;
  }
  if (inEntry && /^ {2,}\S/u.test(line)) continue;
  console.error(`docs/contributions.md:${index + 1}: use a contribution bullet, not a new format.`);
  process.exitCode = 1;
}
