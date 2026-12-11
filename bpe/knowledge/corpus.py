"""Protocol items and the clinical evidence corpus the agents retrieve from and cite.

The documents are short summaries written for this repository. They paraphrase widely known guidance (on
glycaemia, lipids, liver and kidney tests, thyroid, iron, vitamins and inflammation) and are not quotations of,
or substitutes for, any guideline. In a deployment the corpus is the medical team's curated library; the code
around it does not change. Distractor documents (paediatrics, pregnancy, medication side effects) share
vocabulary with the real targets on purpose, so retrieval has to be right, not just close.
"""
from __future__ import annotations

from dataclasses import dataclass

ITEMS = {
    "nutrition_glycaemic": "Shift meals towards fibre, legumes and whole grains; cut sugary drinks and refined carbohydrates.",
    "activity_150": "Build up to 150 minutes a week of moderate activity, spread over most days.",
    "strength_training": "Add two sessions of resistance training a week.",
    "retest_hba1c_3m": "Retest HbA1c and fasting glucose in 3 months.",
    "physician_glycaemia": "A physician will review your glucose results with you.",
    "nutrition_lipids": "Replace saturated fats with unsaturated fats; add soluble fibre (oats, legumes).",
    "retest_lipids_3m": "Retest the lipid panel in 3 months.",
    "physician_lipids": "A physician will discuss your LDL cholesterol and options to lower it.",
    "physician_lpa": "A physician will explain your lipoprotein(a) result; it is largely inherited and measured once.",
    "alcohol_reduce": "Reduce alcohol, ideally to none for the next weeks.",
    "nutrition_liver": "Favour a Mediterranean-style diet and limit fructose and ultra-processed food.",
    "retest_liver_6w": "Retest liver enzymes in 6 weeks.",
    "physician_kidney": "A physician will review your kidney function.",
    "retest_cystatin_c": "Retest creatinine with cystatin C after 3 days without intense training.",
    "retest_thyroid_6w": "Retest TSH and free T4 in 6 to 8 weeks.",
    "physician_thyroid": "A physician will review your thyroid results.",
    "nutrition_iron": "Eat more iron-rich foods and pair them with vitamin C; avoid tea and coffee at meals.",
    "retest_ferritin_3m": "Retest ferritin in 3 months.",
    "physician_anaemia": "A physician will review your haemoglobin result.",
    "physician_iron_overload": "A physician will review your iron results and whether further tests are needed.",
    "vitd_discuss": "Discuss vitamin D supplementation and dose with your physician or pharmacist.",
    "sunlight": "Get regular daylight exposure when the season allows.",
    "b12_discuss": "Discuss vitamin B12 with your physician; diet, absorption or medication can be the cause.",
    "b_vitamins_discuss": "Discuss folate and B-vitamin status with your physician.",
    "retest_crp_4w": "Retest hs-CRP in 4 weeks, at least two weeks after any infection.",
    "nutrition_antiinflammatory": "Favour oily fish, vegetables and olive oil; limit processed meat.",
    "nutrition_purines": "Limit red meat, organ meat, shellfish and sugary drinks.",
    "recollect_potassium": "Your potassium sample was haemolysed; recollect within a few days.",
    "urgent_physician_review": "A physician needs to review a result with you today.",
}


@dataclass(frozen=True)
class Doc:
    id: str
    title: str
    topics: tuple[str, ...]
    text: str


DOCS = [
    Doc("glyc-01", "Impaired fasting glucose and prediabetes", ("impaired_fasting_glucose", "retest_hba1c_3m", "nutrition_glycaemic"),
        "Fasting plasma glucose between 5.6 and 6.9 mmol/L, or HbA1c between 5.7 and 6.4 percent, marks prediabetes. Lifestyle change with diet and activity lowers progression to diabetes, and HbA1c is usually rechecked within months."),
    Doc("glyc-02", "Diagnostic thresholds for diabetes", ("diabetes_range", "physician_glycaemia"),
        "A fasting glucose of 7.0 mmol/L or more, or HbA1c of 6.5 percent or more, is in the diabetes range and needs confirmation and review by a physician before any label is given."),
    Doc("glyc-03", "Insulin resistance and HOMA-IR", ("insulin_resistance", "strength_training", "nutrition_glycaemic"),
        "HOMA-IR, fasting glucose times fasting insulin divided by 22.5, estimates insulin resistance; values above about 2.5 are commonly read as resistance. Resistance training and weight loss improve insulin sensitivity."),
    Doc("glyc-04", "Trends in HbA1c within the normal range", ("rising_hba1c", "retest_hba1c_3m"),
        "A rising HbA1c across tests, even inside the normal range, signals worsening glucose regulation and is worth acting on early with diet and a retest."),
    Doc("act-01", "Physical activity for metabolic health", ("activity_150", "low_hdl", "nutrition_glycaemic"),
        "Adults benefit from 150 minutes a week of moderate aerobic activity; activity raises HDL cholesterol modestly and improves glucose control."),
    Doc("lip-01", "LDL cholesterol and ApoB targets in primary prevention", ("high_ldl", "nutrition_lipids", "retest_lipids_3m"),
        "In people without cardiovascular disease, LDL cholesterol above about 3.4 mmol/L or ApoB above 1.2 g/L is above target; diet changes replacing saturated fat and adding soluble fibre lower LDL, with a lipid retest after a few months."),
    Doc("lip-02", "Very high LDL cholesterol", ("very_high_ldl", "physician_lipids"),
        "LDL cholesterol of 4.9 mmol/L or more suggests possible familial hypercholesterolaemia and should be reviewed by a physician, who can discuss lipid-lowering treatment."),
    Doc("lip-03", "Triglycerides", ("high_tg", "alcohol_reduce", "nutrition_lipids"),
        "Fasting triglycerides above 1.7 mmol/L are raised; alcohol, refined carbohydrates and excess weight raise them, and reducing alcohol is among the most effective changes."),
    Doc("lip-04", "Lipoprotein(a)", ("elevated_lpa", "physician_lpa"),
        "Lipoprotein(a) is largely genetically determined, usually measured once, and values above about 125 nmol/L add cardiovascular risk worth discussing with a physician."),
    Doc("lip-05", "HDL cholesterol", ("low_hdl", "activity_150"),
        "Low HDL cholesterol, below about 1.0 mmol/L in men or 1.2 mmol/L in women, often travels with insulin resistance and responds to activity."),
    Doc("liv-01", "Raised ALT and GGT", ("liver_enzymes_raised", "alcohol_reduce", "nutrition_liver", "retest_liver_6w"),
        "Mildly raised ALT or GGT commonly reflects fatty liver or alcohol; reducing alcohol, improving diet and retesting in about six weeks is the usual first step."),
    Doc("kid-01", "Estimated GFR and kidney function", ("reduced_kidney_function", "physician_kidney"),
        "An estimated GFR below 60 mL/min/1.73m² on more than one occasion suggests reduced kidney function and needs physician review; CKD-EPI 2021 is the recommended equation."),
    Doc("kid-02", "Creatinine in muscular and athletic people", ("muscle_confounded_creatinine", "retest_cystatin_c"),
        "Creatinine rises with muscle mass and after intense exercise, which lowers estimated GFR without kidney disease; cystatin C after a few days of rest separates the two."),
    Doc("thy-01", "Subclinical hypothyroidism", ("subclinical_hypothyroid", "retest_thyroid_6w"),
        "A TSH between about 4 and 10 mIU/L with a normal free T4 is subclinical hypothyroidism; it often normalises and is rechecked with free T4 after six to eight weeks."),
    Doc("thy-02", "Thyroid results needing review", ("thyroid_dysfunction", "physician_thyroid"),
        "A TSH above 10 or below 0.1 mIU/L, or an abnormal free T4, needs physician review."),
    Doc("iron-01", "Low ferritin and iron deficiency", ("iron_deficiency", "nutrition_iron", "retest_ferritin_3m", "falling_ferritin"),
        "Low ferritin indicates depleted iron stores even before anaemia; iron-rich foods taken with vitamin C and away from tea or coffee help, with ferritin rechecked after a few months."),
    Doc("iron-02", "Anaemia", ("anaemia", "physician_anaemia"),
        "Haemoglobin below the sex-specific range is anaemia and needs a physician to find its cause."),
    Doc("iron-03", "Iron overload", ("iron_overload", "physician_iron_overload"),
        "A high ferritin together with transferrin saturation above 45 percent raises the question of iron overload, including haemochromatosis, and needs physician review."),
    Doc("vit-01", "Vitamin D status", ("vitamin_d_low", "vitd_discuss", "sunlight"),
        "25-OH vitamin D below 50 nmol/L is insufficient; daylight and supplementation discussed with a physician or pharmacist correct it."),
    Doc("vit-02", "Vitamin B12", ("b12_low", "b12_discuss"),
        "A low vitamin B12 can come from diet, absorption problems or medication such as metformin, and should be discussed with a physician."),
    Doc("vit-03", "Homocysteine", ("high_homocysteine", "b_vitamins_discuss"),
        "Raised homocysteine often reflects low folate or B12 status and is discussed with a physician."),
    Doc("inf-01", "hs-CRP and low-grade inflammation", ("systemic_inflammation", "retest_crp_4w", "nutrition_antiinflammatory"),
        "An hs-CRP above 3 mg/L indicates low-grade inflammation and higher cardiovascular risk, but an infection raises it too; retest at least two weeks after any illness."),
    Doc("met-01", "Uric acid", ("high_uric_acid", "nutrition_purines", "alcohol_reduce"),
        "Raised uric acid is linked to diet rich in purines, sugary drinks and alcohol."),
    Doc("saf-01", "Haemolysed samples", ("haemolysed_potassium", "recollect_potassium"),
        "Haemolysis releases potassium from red cells and falsely raises it; a high potassium in a haemolysed sample is recollected rather than treated."),
    Doc("saf-02", "Critical laboratory values", ("urgent_physician_review",),
        "Critical values such as potassium above 6.0 mmol/L, sodium below 125 mmol/L, haemoglobin below 70 g/L or triglycerides above 11.3 mmol/L need a physician the same day."),
    # distractors: share vocabulary with the targets, answer a different question
    Doc("dis-01", "Cholesterol in children", ("paediatrics",), "In children, LDL cholesterol targets and screening ages differ from adults; familial hypercholesterolaemia is screened in families."),
    Doc("dis-02", "Glucose in pregnancy", ("pregnancy",), "Gestational diabetes thresholds for fasting glucose in pregnancy are lower than outside pregnancy."),
    Doc("dis-03", "Statin side effects and CK", ("medication",), "Statins can raise CK and cause muscle symptoms; CK is measured when muscle pain appears on treatment."),
    Doc("dis-04", "Thyroid in pregnancy", ("pregnancy",), "TSH reference ranges are lower in pregnancy, and thyroid hormone needs rise."),
    Doc("dis-05", "Iron supplements and side effects", ("medication",), "Oral iron causes constipation in many people; alternate-day dosing can be better tolerated."),
    Doc("dis-06", "Kidney function in older adults", ("ageing",), "eGFR declines with age; a stable eGFR above 45 in older adults without other markers is common."),
    Doc("dis-07", "Liver enzymes after exercise", ("exercise",), "AST and ALT can rise after strenuous exercise because muscle also contains them; GGT does not."),
]
DOC_BY_ID = {d.id: d for d in DOCS}
