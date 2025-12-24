Score using a simple scorecard inspired by early-stage checklists (e.g., team, market, product, moat, traction):
- Team/Founder quality
- Market size and growth
- Product/Problem fit and pricing model
- Moat/Defensibility (data, distribution, ecosystem)
- Traction (users/revenue/KPIs)

Return JSON only (no extra text):
{"score": int, "verdict": "recommend|hold|pass", "rationale": "...", "missing": ["..."]}

Rules:
- Be concise and numeric when possible.
- If key evidence is missing, add concrete missing items into "missing" (max 5).
