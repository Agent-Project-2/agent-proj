import { readFile } from "node:fs/promises";

function parse(source) {
  const headings = [];
  const tables = [];
  let section = "";
  let fence = null;
  let comment = false;
  const lines = source.split(/\r?\n/u);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (comment) {
      if (line.includes("-->")) comment = false;
      continue;
    }
    if (line.trimStart().startsWith("<!--")) {
      comment = !line.includes("-->");
      continue;
    }
    const marker = line.match(/^ {0,3}(`{3,}|~{3,})/u)?.[1];
    if (marker) {
      if (!fence) fence = marker;
      else if (marker[0] === fence[0] && marker.length >= fence.length) fence = null;
      continue;
    }
    if (fence) continue;
    if (/^#{1,3}\s/u.test(line)) {
      headings.push(line);
      section = line;
    }
    const isTableRow = /^\|.*\|\s*$/u.test(line);
    const hasSeparator = /^\|(?:\s*:?-+:?\s*\|)+\s*$/u.test(lines[i + 1] ?? "");
    if (isTableRow && hasSeparator) {
      const cells = (row) => {
        const trimmed = row.trim();
        const columns = trimmed.slice(1, -1).split("|");
        return columns.map((cell) => cell.trim());
      };
      const header = cells(line);
      const rows = [];
      let j = i + 2;
      while (j < lines.length && /^\|.*\|\s*$/u.test(lines[j])) {
        rows.push(cells(lines[j]));
        j++;
      }
      tables.push({ section, header, rows });
      i = j - 1;
    }
  }
  const tocPart = source.split(/^## 목차\s*$/mu)[1];
  const toc = tocPart?.split(/^## /mu)[0]?.trim();
  return { headings, tables, toc };
}

const templateUrl = new URL("../docs/README-template.md", import.meta.url);
const readmeUrl = new URL("../README.md", import.meta.url);
const template = parse(await readFile(templateUrl, "utf8"));
const readme = parse(await readFile(readmeUrl, "utf8"));
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
function fail(message) {
  console.error(`README.md: ${message}`);
  process.exitCode = 1;
}
if (!equal(template.headings, readme.headings)) {
  fail("기준 제목과 순서를 유지하세요.");
}
if (template.toc !== readme.toc) {
  fail("기준 목차를 유지하세요.");
}
for (const expected of template.tables) {
  const sectionTables = readme.tables.filter((table) => table.section === expected.section);
  const matching = sectionTables.filter((table) => equal(table.header, expected.header));
  if (matching.length !== 1) {
    fail(`${expected.section}: 필수 표 열을 유지하세요.`);
    continue;
  }
  if (expected.header[0] === "기여 분야") {
    const categories = (table) => table.rows.map((row) => row[0]);
    const actualCategories = categories(matching[0]);
    const expectedCategories = categories(expected);
    if (!equal(actualCategories, expectedCategories)) {
      fail(`${expected.section}: 기여 분야와 순서를 유지하세요.`);
    }
  }
}
