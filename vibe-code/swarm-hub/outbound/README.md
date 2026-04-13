# Swarm Hub Outbound Sales System

**Autonomous lead generation and outreach for AI agency services.**

---

## 🎯 What It Does

1. **Scrapes** local businesses from Google Maps (dentists, realtors, estate planners)
2. **Qualifies** leads based on:
   - Website has NO online booking system
   - Fewer than 50 Google reviews
3. **Sends** personalized cold emails via Resend
4. **Follows up** automatically on Day 3 if no reply
5. **Tracks** all activity in structured logs

---

## 📁 Files

| File | Purpose |
|------|---------|
| `scraper.js` | Google Maps scraping via Firecrawl API |
| `qualifier.js` | Website analysis + review count checking |
| `outreach.js` | AI-generated personalized emails via Resend |
| `follow-up.js` | Automated Day 3 follow-up sequence |
| `tracker.js` | Activity logging and stats tracking |
| `run.js` | Main orchestrator (CLI entry point) |

---

## 🚀 Usage

### Full Campaign (Scrape → Qualify → Outreach → Follow-up)

```bash
node run.js
```

### Mock Mode (Test with sample data)

```bash
node run.js --mock
```

### Limit Outreach (Max emails per run)

```bash
node run.js --max=5
```

---

## 📊 Output

### Logs

- `logs/scraped-{timestamp}.json` — All scraped leads
- `logs/qualified-{timestamp}.json` — Qualified vs rejected
- `outreach-log.json` — All sent emails with responses
- `stats.json` — Campaign performance metrics

### Console Report

```
═══════════════════════════════════════════
📊 OUTBOUND CAMPAIGN STATS
═══════════════════════════════════════════

Total Emails Sent: 8
Total Failed: 2
Success Rate: 80.0%

By Vertical:
  dentist: 5 sent, 1 failed
  real_estate: 2 sent, 1 failed
  estate_planner: 1 sent, 0 failed

Last Updated: 2026-03-06T10:30:00.000Z
═══════════════════════════════════════════
```

---

## 🔑 Required Environment Variables

```bash
FIRECRAWL_API_KEY=fc_...           # For web scraping
ANTHROPIC_API_KEY=sk-ant-...       # For email generation
RESEND_KEY=re_...                  # For email sending
```

---

## 🎯 Qualification Logic

**A lead is qualified if:**
- ✅ Has fewer than 50 Google reviews
- ✅ Website does NOT have online booking (Calendly, Acuity, etc.)

**Why these criteria?**
- Low review count = needs reputation management (ECHO)
- No booking system = needs automation (ARIA + NOVA)

---

## 📧 Email Template Logic

Each vertical gets custom pain points:

**Dentists:**
- Pain: Missed calls during busy hours
- Solution: AI phone assistant (ARIA)
- Hook: "$1,800+ lost per month in missed bookings"

**Real Estate:**
- Pain: Leads going cold before follow-up
- Solution: Automated lead nurturing (NOVA)
- Hook: "Miss 30-40% of buyer inquiries after hours"

**Estate Planners:**
- Pain: Lengthy scheduling back-and-forth
- Solution: Automated scheduling + intake (NOVA)
- Hook: "5-10 hours/week wasted on admin"

---

## 🔄 Follow-Up Sequence

**Day 0:** Initial cold email sent  
**Day 3:** Automatic follow-up if no reply  
**Day 7:** (Future) Final follow-up with case study  

---

## 📈 Expected Results

**Per 100 Leads Scraped:**
- ~30 qualified (30% qualification rate)
- ~24 emails sent (80% deliverability)
- ~4-6 replies (15-20% reply rate)
- ~1-2 booked calls (5-10% conversion)

**Revenue Projection:**
- 2 booked calls/month
- 50% close rate = 1 new client
- $1,200-2,000/month retainer
- **Net: $1,200-2,000/month new MRR**

---

## 🛠️ Dependencies

```json
{
  "axios": "^1.6.0",
  "cheerio": "^1.0.0-rc.12",
  "@anthropic-ai/sdk": "^0.20.0",
  "resend": "^3.0.0"
}
```

---

## ⚠️ Rate Limits

- **Scraping:** 2 seconds between queries
- **Qualifying:** 1 second between checks
- **Outreach:** 3 seconds between sends
- **Follow-ups:** 3 seconds between sends

---

## 🔒 Privacy & Compliance

- Only scrapes public Google Maps data
- Uses business contact info (not personal emails)
- Includes unsubscribe mechanism in all emails
- Respects CAN-SPAM and GDPR guidelines

---

## 🎯 Next Steps

1. Run campaign: `node run.js --mock` (test first)
2. Check logs: `cat outreach-log.json`
3. Monitor replies in your email
4. Book demos with interested leads
5. Close deals → onboard to Swarm Hub

---

**Built by Phantom Capital AI**  
Automated sales for AI agency services.
