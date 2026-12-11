export type Claim = { id: string; text: string; citation: string | null; citation_ok: boolean };
export type Biomarker = { id: string; name: string; unit: string; ref: [number, number]; optimal: [number, number]; series: (number | null)[] };
export type Assessment = {
  level: "urgent" | "physician" | "none"; urgent_reasons: string[]; quarantined: string[];
  fallbacks: string[]; disagreements: string[]; trace: Record<string, unknown>[]; calls: number; cost_eur: number; latency_s: number;
  findings: Claim[]; items: Claim[];
};
export type Case = {
  case: string; kind: string; lab: string; sex: string; age: number; flags: string[]; report: string;
  truth: { level: string; findings: string[] }; biomarkers: Biomarker[]; assessment: Assessment;
};
export type Gate = { passed: boolean; cases_passed: number; cases_total: number; failed_bars: string[]; failed_cases: string[] };
export type Design = {
  id: string; label: string; note: string; gate: Gate; red_flag_recall: number; false_urgent_rate: number; finding_f1: number;
  unsupported_claim_rate: number; citation_faithfulness: number; silent_misread_rate: number; data_review_rate: number;
  review_queue_rate: number; physician_load: number; cost_eur_per_case: number; latency_p95_s: number;
  haemolysed_false_urgent: number; athlete_called_kidney_disease: number;
};
export type ClaimResult = { id: string; text: string; holds: boolean };
export type Results = {
  split: "dev" | "heldout"; seeds: number[]; cohort: { cases: number; urgent: number; physician: number };
  lead: string; designs: Design[]; cases: Case[]; docs: Record<string, { title: string; text: string }>;
  claims: ClaimResult[]; held: number; total: number;
};
