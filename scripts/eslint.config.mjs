import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import globals from "globals";
import tseslint from "typescript-eslint";

export default defineConfig([
  // 에이전트·게임 서버 문서의 설치 안내대로 저장소 안에 만든 가상환경(`agent/.venv` 등)은 검사하지 않는다.
  // v7 화면 원본(game/art/yeonri-v7/scripts)은 page.html에 이어 붙이는 조각이라 단독으로 검사하지 않는다.
  // game/client/index.html은 그 조각을 조립한 생성물이다.
  {
    ignores: [
      "**/dist/**",
      "**/coverage/**",
      "upload/**",
      ".codex/**",
      "**/.venv/**",
      "game/art/yeonri-v7/scripts/**",
    ],
  },
  js.configs.recommended,
  {
    files: ["**/*.{ts,tsx,mts,cts}"],
    extends: [tseslint.configs.recommended],
    rules: {
      "@typescript-eslint/naming-convention": [
        "error",
        { selector: "typeLike", format: ["PascalCase"] },
        { selector: "function", format: ["camelCase"] },
        { selector: "variable", modifiers: ["const"], format: ["camelCase", "UPPER_CASE"] },
        { selector: "variable", format: ["camelCase"] },
      ],
    },
  },
  {
    files: ["game/client/**/*.{js,ts,tsx}"],
    languageOptions: { globals: globals.browser },
  },
  {
    files: ["**/*.config.{js,mjs,cjs}", "scripts/**/*.{js,mjs,cjs}"],
    languageOptions: { globals: globals.node },
  },
]);
