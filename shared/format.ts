export const pct = (v: number, digits = 0) => `${(100 * v).toFixed(digits)}%`;
export const euro = (v: number) => `€${v.toFixed(3)}`;
export function value(v: number): string {
  const a = Math.abs(v);
  return a >= 100 ? v.toFixed(0) : a >= 10 ? v.toFixed(1) : a >= 1 ? v.toFixed(2) : v.toFixed(2);
}
export const LAB: Record<string, string> = { fr_csv: "French lab, CSV", hl7: "Hospital lab, HL7", es_json: "Spanish lab, JSON", de_csv: "German lab, new partner" };
export const KIND: Record<string, string> = {
  urgent: "Needs a physician today", haemolysed: "Haemolysed sample", new_lab: "New lab, unfamiliar names", training: "Trains hard",
  trend: "Changing since last panel", physician: "Physician review", clear: "Nothing to act on",
};
export const LEVEL: Record<string, string> = { urgent: "Same-day physician", physician: "Physician review", none: "No physician needed" };
export const person = (sex: string, age: number) => `${sex === "F" ? "Woman" : "Man"}, ${age}`;
