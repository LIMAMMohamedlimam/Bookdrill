import { render } from "@testing-library/react";
import { cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Markdown, parseBlocks } from "./Markdown";

afterEach(cleanup);

describe("parseBlocks", () => {
  it("handles headings, lists, paragraphs and code", () => {
    const blocks = parseBlocks("# Title\n\nOne\ntwo.\n\n- a\n- b\n\n1. x\n\n```\ncode\n```");
    expect(blocks.map((b) => b.kind)).toEqual(["h", "p", "ul", "ol", "code"]);
    expect(blocks[1]).toEqual({ kind: "p", text: "One two." });
  });
});

describe("Markdown", () => {
  it("renders inline styles and never raw HTML", () => {
    const { container } = render(
      <Markdown source={"**Bold** and *it* and `x` <img src=x onerror=alert(1)>"} />,
    );
    expect(container.querySelector("strong")?.textContent).toBe("Bold");
    expect(container.querySelector("em")?.textContent).toBe("it");
    expect(container.querySelector("code")?.textContent).toBe("x");
    expect(container.querySelector("img")).toBeNull();
  });
});
