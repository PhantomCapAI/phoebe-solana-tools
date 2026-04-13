# Content Monolith Business Model Canvas

## Value Proposition
An automated content studio that creates, moderates, and publishes narrated/dubbed public-domain content across YouTube, TikTok, and Instagram — with built-in legal compliance, attribution, and monetization.

## Customer Segments
- The channels/brands WE operate (Phoebe-managed properties)
- Future: white-label content pipeline for other creators (Phase 2)

## Channels
- YouTube (long-form narrated content, 8–20 min)
- TikTok (short-form clips, 60–180 sec)
- Instagram Reels (cross-posted, 30–90 sec)
- Blog (SEO long-form, evergreen)
- Twitter/X (threads, trend commentary)

## Content Verticals (from content_rules.json)
| Niche | Examples | Monetization |
|-------|----------|-------------|
| Educational | History explainers, science, book summaries | Ads + affiliate |
| Motivational | Productivity, stoicism, habit building | Ads + courses |
| Health & Wellness | Fitness, sleep, stress management | Ads + affiliate |
| Financial Literacy | Budgeting, investing basics, side hustles | Ads + affiliate |
| Trending & Culture | Tech news commentary, trend analysis | Ads + sponsorships |

## Revenue Streams
- YouTube AdSense (RPM $4–12 depending on niche)
- TikTok Creator Fund / Creativity Program
- Affiliate commissions (Amazon, course platforms, SaaS tools)
- Sponsored content (once channels reach 10K+ subscribers)
- Future: licensing pipeline to other creators

## Key Metrics
| Metric | Target (Month 3) | Target (Month 6) | Target (Year 1) |
|--------|-------------------|-------------------|------------------|
| Monthly Revenue | $500 | $2,500 | $8,000 |
| YouTube Subscribers | 1,000 | 5,000 | 20,000 |
| TikTok Followers | 5,000 | 25,000 | 100,000 |
| Videos Published/Week | 5 | 10 | 15 |
| Avg Views/Video (YT) | 500 | 2,000 | 5,000 |
| Copyright Strikes | 0 | 0 | 0 |

## Cost Structure
- Hosting (Zeabur): $5–20/mo
- AI/LLM API calls: $30–100/mo
- Stock music (royalty-free): $15/mo
- Voiceover TTS (ElevenLabs/similar): $22–99/mo
- Domain + tools: $20/mo
- **Total: ~$100–250/mo**

## Content Pipeline (Automated by Phoebe)
```
1. SOURCE     → Find public-domain work (pd_verify)
2. VERIFY     → Confirm PD status + log to audit
3. SCRIPT     → Generate narration with 20%+ original commentary
4. ATTRIBUTE  → Insert credits (check_attribution)
5. MODERATE   → Screen for blocked topics (moderate_topic)
6. PRODUCE    → Generate voiceover + visuals
7. REVIEW     → Final governance gate
8. PUBLISH    → Upload to platforms (within frequency limits)
9. MONITOR    → Watch for copyright claims (handle_tos_incident)
10. LOG       → Everything → audit_log.jsonl
```

## Key Activities
1. Build publishing pipeline (connects phoebe_ops → platform APIs)
2. Launch first channel with 10 videos (educational niche)
3. Cross-post to TikTok/Instagram for discovery
4. Scale to 2nd niche by Month 2
5. Add affiliate links once content is ranking
6. Apply for YouTube Partner Program at 1,000 subs

## Competitive Advantage
- **Zero copyright risk** — only public-domain sources, verified by code
- **Automated compliance** — every video passes 7-step copyright check
- **Tamper-proof audit trail** — can prove compliance to any platform
- **Scalable** — adding a new niche = adding a config, not hiring a team

## Risks & Mitigations
| Risk | Mitigation |
|------|-----------|
| False copyright claims on PD content | Document PD status in description + audit log; appeal within 30 days |
| Platform algorithm changes | Diversify across 3+ platforms; never depend on one |
| Content quality drops at scale | Governance gate blocks low-quality; human review for first 50 videos |
| TOS violation | handle_tos_incident auto-responds; backups on secondary channels |
| Audience fatigue | Rotate niches; follow posting frequency limits in content_rules.json |

