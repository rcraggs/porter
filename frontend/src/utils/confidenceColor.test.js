import { describe, expect, it } from "vitest";
import {
  beatConfidenceColor,
  timeSignatureConfidenceColor,
} from "./confidenceColor";

describe("beatConfidenceColor", () => {
  it("uses normal colour only for manual/inherited/confirmed values", () => {
    expect(beatConfidenceColor(null)).toBeUndefined();
    expect(beatConfidenceColor(undefined)).toBeUndefined();
  });

  it("uses red below 1.5", () => {
    expect(beatConfidenceColor(0)).toBe("red.7");
    expect(beatConfidenceColor(1.49)).toBe("red.7");
  });

  it("uses orange from 1.5 to below 2.25", () => {
    expect(beatConfidenceColor(1.5)).toBe("orange.7");
    expect(beatConfidenceColor(2.24)).toBe("orange.7");
  });

  it("uses yellow from 2.25 for unconfirmed values", () => {
    expect(beatConfidenceColor(2.25)).toBe("yellow.7");
    expect(beatConfidenceColor(3.95)).toBe("yellow.7");
  });
});

describe("timeSignatureConfidenceColor", () => {
  it("uses normal colour only for manual/inherited/confirmed values", () => {
    expect(timeSignatureConfidenceColor(null)).toBeUndefined();
    expect(timeSignatureConfidenceColor(undefined)).toBeUndefined();
  });

  it("uses red below 0.10", () => {
    expect(timeSignatureConfidenceColor(0)).toBe("red.7");
    expect(timeSignatureConfidenceColor(0.09)).toBe("red.7");
  });

  it("uses orange from 0.10 to below 0.25", () => {
    expect(timeSignatureConfidenceColor(0.10)).toBe("orange.7");
    expect(timeSignatureConfidenceColor(0.24)).toBe("orange.7");
  });

  it("uses yellow from 0.25 for unconfirmed values", () => {
    expect(timeSignatureConfidenceColor(0.25)).toBe("yellow.7");
    expect(timeSignatureConfidenceColor(1)).toBe("yellow.7");
  });
});
