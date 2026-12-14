# JD criteria fixtures

Each `jd_crit_*.json` is a JD input. `expected.yaml` maps its filename to hand-labelled atomic criteria.
Responsibility `line` and `part` are zero-based. Skill options sit in `fields.options`. Required and preferred labels use `required: true` and `required: false`.
Coverage 1, 13: `jd_crit_01_noisy_018.json` adapts the English scraped JD. `jd_crit_04_mixed_services.json` mixes Vietnamese and English.
Coverage 2, 4–5, 12, 14–15: `jd_crit_02_payment_backend.json` covers AND/OR, clause splitting, a shared object, fintech, generic lines, and a required activity.
Coverage 3, 8–10, 16: `jd_crit_03_java_baseline.json` covers slash OR, total/relevant tenure, degree equivalence, TOEIC, and skill-only lines.
Coverage 6, 8, 10: `jd_crit_04_mixed_services.json` covers section and phrase-level preferences, Spring Boot tenure, and IELTS.
Coverage 7, 9–11: `jd_crit_05_enterprise_ops.json` covers enterprise Windows Server tenure, a degree without equivalence, B2, and AWS certification.
Coverage 17: All 16 fixtures include `title_level`, with mini-KB ranks 0–5, unranked titles, and an unmapped title.
