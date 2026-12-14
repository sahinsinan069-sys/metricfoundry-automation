# TikTok-first AI Media Studio V4 alpha
Separate, opt-in test package. Existing production and YouTube workflows are untouched. No publish credentials or private account identifiers in this public repo. No automated live publishing is implemented here: existing vidIQ creator-approved workflow remains the actual publishing transport. Do not use a private/internal Direct Post app as a way around TikTok review or creator consent.

## Run
Python 3.10+. Unit tests: python -m unittest discover -s tests -p test_studio_v4.py -v
Pilot: install FFmpeg, eSpeak, DejaVu fonts and Pillow 11.3.0, then python -m studio_v4.demo studio-output
Pilot is a moving 2D engineering schematic, not photorealistic character animation. It has original geometry and synthetic speech; independent semantic/rights and subtitle accuracy review remain required. The CI must not publish or charge providers. Local SQLite state is not distributed or persistent across ephemeral runners unless explicitly provisioned.

## TikTok operating contract
Three daily short-form slots (14:00, 19:00, 23:00 Europe/Istanbul) are targets, not promised throughput. Start with engineering/science/technology audience; other five channel groups inactive. 25–45 s tests; 65–90 s longer TikTok tests only when capable. YouTube long-form target remains separate and gated by capacity/budget. 40/30/20/10 character/story/3D/experimental mix is an eventual target, not current capacity. 30 character briefs are unique planning identities, NOT rendered faces/voices/references or licensed avatars. Cross-platform adapters and actual avatar/lip-sync are not implemented.

Provider registry is deny-by-default; capability, verified access, license and authorized budget must all pass. Only local schematic renderer is implemented. Paid video/voice services not called; API keys not verified. Budget reservations are integer cents, UTC day, fail closed; local ledger prevents duplicate claims, but external uncertain submission must reconcile using provider receipt, never blindly retry. Network retry/circuit breaker and persistent scheduler integration still pending.

Trend inputs must be source-attributed; missing values stay null, editorial estimates explicitly distinct from observations. No live scraping or trend connector in CI. Performance windows 1/6/24/48/72/168/720 h; compare same platform, format and age; min 5 posts and 1000 views before provisional cohort recommendations; no causal claims. Metrics must be genuine, never infer watch time or qualified views from public counters. Dashboard aggregation is basic and does not yet fetch provider data. Keep 70/20/10 strategy only after sufficient evidence; start balanced otherwise.

## Policy sources (verify before each policy change)
- https://developers.tiktok.com/docs/en/content-sharing-guidelines
- https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post
- https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content
- https://newsroom.tiktok.com/introducing-the-new-creator-rewards-program/?lang=en

Creator Rewards: eligibility depends on account and country; original qualifying videos over one minute, 10k followers and 100k views in last 30 days among requirements. Do not infer eligibility, qualified views or revenue. User's specific eligibility not verified. Technical QA is separate from facts, rights, originality, anatomy, lip sync, disclosure, and creator approval. Approval digest detects mutations but is NOT authentication: use trusted approval receipts; never synthesize approval. Existing vidIQ drafts and schedules are not changed by this package.

## Outstanding
Actual photorealistic character assets, natural voice and lip sync, provider integrations with verified licenses and costs, direct trend feeds, durable cloud state, actual dashboard UI, production scheduler integration, distributed budget/idempotency, authenticated review UI, live analytics, TikTok upload bridge, cross-platform adapters, advanced semantic checks and paid capacity all require additional implementation/verification.

## Alpha iteration 2
Generate real stylized character reference PNGs and one five-second 2D motion study with python -m studio_v4.characters studio-output/characters. No lip sync, natural voice, photorealism, or commercial clearance claim. Run the offline planning/dashboard CLI with python -m studio_v4.runtime input.json report-output. Input accepts data_source, candidates (topic, channel, niche, policy_ok, source_id, evidence), used_topics, used_source_ids, occupied_slots, posts, snapshots. It never accesses an account. The read retry helper accepts only an explicitly idempotent read; callers must provide HTTP timeout. Unknown write results require reconciliation, never replay. Rights manifest requires documented commercial use, source and asset hash; independent review required. Pilot SRT timing check and gear pitch placement improved; still schematic, not a CAD gear model.

## Shared budget compatibility
The latest main added production/studio-budget.json and production/provider_router.py independently. Both are preserved. V4 local render and character generation require the canonical zero-spend policy via production_bridge.py before execution; the V4 registry alone cannot authorize a paid provider. eSpeak is a local test dependency, not a production-quality voice. The bridge does not grant a paid budget, external account access, or posting approval. Existing production budget regression tests and bridge tests run in isolated V4 CI.
