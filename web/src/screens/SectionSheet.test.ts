import { describe, expect, it } from "vitest";
import { paragraphStarts } from "./SectionSheet";

describe("paragraphStarts", () => {
  it("finds the start of every paragraph", () => {
    const text = "Title\n\nFirst para\nwraps.\n\nSecond";
    expect(paragraphStarts(text)).toEqual([0, 7, 26]);
    expect(text.slice(26)).toBe("Second");
  });
});
