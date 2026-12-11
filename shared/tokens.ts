// The console's design tokens. Components read these through CSS variables; no colour or size is written anywhere else.
export const color = {
  canvas: "#eef1f4",
  paper: "#ffffff",
  ink: "#0f1f2e",
  inkSoft: "#5b6b79",
  line: "#d3dbe2",
  lead: "#2f3a9e", // the engine
  leadSoft: "#e6e8f7",
  base: "#8a6a1c", // the model alone
  other: "#9aa5b0", // every other design
  refBand: "#e3ece8",
  optBand: "#bcd8c8",
  urgent: "#b42318",
  urgentSoft: "#fbe9e7",
  physician: "#a15c07",
  physicianSoft: "#fdf1e1",
  clear: "#1d6b45",
  clearSoft: "#e5f2ea",
} as const;

export const space = { 1: "4px", 2: "8px", 3: "12px", 4: "16px", 5: "24px", 6: "32px", 7: "48px" } as const;
export const radius = { sm: "4px", md: "8px" } as const;
export const type = { small: "13px", body: "15px", lead: "18px", h2: "24px", h1: "34px", measure: "68ch" } as const;
export const motionTokens = { quick: 0.18, standard: 0.26, easeOut: [0.2, 0, 0, 1] as const, easeIn: [0.4, 0, 1, 1] as const };
export const chart = { stripHeight: 22, dot: 9, gap: 2 } as const;

export function cssVariables(): string {
  const v = [
    ...Object.entries(color).map(([k, x]) => `--c-${k}:${x}`),
    ...Object.entries(space).map(([k, x]) => `--sp-${k}:${x}`),
    ...Object.entries(radius).map(([k, x]) => `--r-${k}:${x}`),
    ...Object.entries(type).map(([k, x]) => `--t-${k}:${x}`),
  ];
  return `:root{${v.join(";")}}`;
}
