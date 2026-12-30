# Synthetic Evaluation Fixtures (`datasets/ai/samples/`)

These JSON files contain **small, synthetic, clearly labelled** test cases used by `backend/app/intelligence/evaluation/` for repeatable regression checks.

- `extraction_eval.json` — 10 synthetic Hindi, English, and Hinglish text reports.
- `passability_eval.json` — 8 hypothetical vehicle-passability scenarios.

**Important:** These fixtures test rule logic and safety invariants—they do **not** represent real-world rural field accuracy or replace testing on real citizen photographs and audio recordings.
