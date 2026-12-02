// O mesmo build serve a demonstração e o servidor: as telas decidem pelo que o motor oferece
// (capabilities), nunca pelo modo. E o web app não tem ponte com janela de programa desktop.
import { describe, expect, it } from "vitest";

const ALLOWED = new Set(["../api/engine.tsx", "../api/schema.d.ts", "../api/types.ts"]);

const sources = import.meta.glob(["../**/*.ts", "../**/*.tsx", "!../**/*.test.ts"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

describe("sem verificação de modo fora do contexto", () => {
  it("lê o código das telas", () => {
    expect(Object.keys(sources).length).toBeGreaterThan(20);
  });

  it("nenhuma tela compara o modo do motor nem procura a janela de um programa desktop", () => {
    const offenders = Object.entries(sources)
      .filter(([path]) => !ALLOWED.has(path))
      .filter(([, text]) => /\.mode\b|"desktop"|pywebview/.test(text))
      .map(([path]) => path);
    expect(offenders).toEqual([]);
  });
});
