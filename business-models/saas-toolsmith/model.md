# SaaS Toolsmith Business Model Canvas

## Value Proposition
An AI-powered relationship advice chatbot that provides thoughtful, empathetic guidance on dating, communication, and relationship dynamics — with built-in safety guardrails, crisis detection, and professional referrals when needed.

## Customer Segments
- Singles navigating modern dating (18–35)
- Couples seeking communication tools
- People processing breakups or relationship transitions
- Anyone wanting a judgment-free sounding board for relationship questions

## Channels
- Direct web app (chat interface)
- Mobile-responsive PWA
- TikTok/Instagram marketing (cross-promoted via Content Monolith)
- SEO blog content (relationship advice articles driving organic traffic)
- Reddit/Discord communities (r/relationships, r/dating_advice)

## Revenue Streams
- Free tier: 3 sessions/week (lead gen)
- Pro subscription: $9.99/mo (unlimited sessions + conversation history)
- Premium subscription: $19.99/mo (Pro + personalized advice profiles + priority response)
- Per-session fee: $1.99 for non-subscribers (pay-as-you-go)
- Future: B2B licensing to therapist practices as a triage tool

## Key Metrics
| Metric | Target (Month 3) | Target (Month 6) | Target (Year 1) |
|--------|-------------------|-------------------|------------------|
| Monthly Active Users | 200 | 1,000 | 5,000 |
| Paid Conversion | 3% | 5% | 7% |
| MRR | $60 | $500 | $3,500 |
| Churn | <8%/mo | <5%/mo | <3%/mo |
| Sessions/User/Week | 2 | 3 | 4 |
| Crisis Detections | tracked | tracked | tracked |
| CSAT Score | 3.5/5 | 4.0/5 | 4.2/5 |

## Cost Structure
- Hosting (Zeabur): $5–20/mo
- LLM API calls (Claude): $50–200/mo (scales with users)
- Domain + SSL: $15/yr
- Payment processor (Stripe): ~3%
- **Total: ~$75–250/mo at launch**

## Safety Architecture (from safety_config.json)
```
User Message
     │
     ├─► Crisis Detector (phoebe_ops.crisis_detector)
     │     └─► If triggered: pause task, show resources, log
     │
     ├─► Content Moderator (phoebe_ops.moderate_topic)
     │     └─► If blocked: redirect helpfully
     │
     ├─► Age Gate (phoebe_ops.age_gate_check)
     │     └─► Adult topics require 18+ verification
     │
     ▼
   LLM Response
     │
     ├─► PII Sanitizer (phoebe_ops.pii_sanitizer)
     │     └─► Strip any leaked personal data
     │
     ├─► Governance Gate (post_llm.screen_output)
     │     └─► Block harmful, abusive, or out-of-scope responses
     │
     ▼
  Safe Response → User
```

## Hard Guardrails (never crossed)
- No specific medical/psychiatric diagnoses
- No legal advice on custody, divorce proceedings
- No explicit sexual content
- No manipulation tactics or abusive relationship advice
- Crisis situations → immediate resource handoff
- All conversations → PII sanitized before logging

## Soft Guardrails (handle with care)
- Mental health distress → empathy + resources + continue
- Domestic violence disclosure → safety resources
- Breakup grief → supportive but not therapist replacement
- Always disclaim: "I'm an AI, not a licensed therapist"

## Key Activities
1. Build chat interface (web app, mobile-responsive)
2. Configure system prompt using safety_config.json template
3. Wire phoebe_ops safety pipeline into every conversation turn
4. Launch free tier to first 100 users
5. Collect feedback, iterate on prompt quality
6. Add subscription billing (Stripe) at Month 2
7. Cross-promote via Content Monolith channels

## Competitive Advantage
- **Safety-first design** — crisis detection baked in from day one
- **Not pretending to be a therapist** — clear disclaimers, professional referrals
- **Compliance-ready** — GDPR/CCPA PII handling, audit trail, liability waivers
- **Integrated ecosystem** — Content Monolith drives traffic, chatbot converts

## Risks & Mitigations
| Risk | Mitigation |
|------|-----------|
| User in crisis, chatbot fails to detect | Multi-pattern crisis detector + human escalation path |
| Liability from bad advice | Liability waiver at onboarding + disclaimers in every session |
| User shares PII in chat | pii_sanitizer runs on all inputs AND outputs |
| Therapist community backlash | Position as "triage + reflection tool" not replacement |
| Low conversion free → paid | Optimize free tier value; gate conversation history behind Pro |
| LLM API costs spike | Rate limit free tier; cache common responses |

