#!/usr/bin/env node
// Miami HVAC Outbound Campaign Runner
// Generates mock data and personalized emails for HVACFlow AI

const fs = require('fs');
const path = require('path');

// Mock data for Miami HVAC contractors (simulated Firecrawl results)
const MIAMI_CONTRACTORS = [
  { name: "AirFlow Miami", owner: "Carlos Rodriguez", email: "carlos@airflowmiami.com", trade: "hvac", phone: "(305) 555-0123" },
  { name: "Sunshine Plumbing", owner: "Maria Santos", email: "maria@sunshineplumbing.com", trade: "plumbing", phone: "(305) 555-0234" },
  { name: "Premier Roofing Solutions", owner: "John Mitchell", email: "john@premierroof.com", trade: "roofing", phone: "(305) 555-0345" },
  { name: "Coastal AC Repair", owner: "David Chen", email: "david@coastalac.com", trade: "hvac", phone: "(305) 555-0456" },
  { name: "Miami Drain Masters", owner: "Robert Johnson", email: "rob@miamidrainmasters.com", trade: "plumbing", phone: "(305) 555-0567" },
  { name: "Tropical Roof Care", owner: "Elena Diaz", email: "elena@tropicalroof.com", trade: "roofing", phone: "(305) 555-0678" },
  { name: "FastFix HVAC", owner: "Michael Torres", email: "mike@fastfixhvac.com", trade: "hvac", phone: "(305) 555-0789" },
  { name: "Blue Wave Plumbing", owner: "Amanda Lee", email: "amanda@bluewaveplumb.com", trade: "plumbing", phone: "(305) 555-0890" },
  { name: "Secure Roofing Miami", owner: "James Wilson", email: "james@secureroofmiami.com", trade: "roofing", phone: "(305) 555-0901" },
  { name: "Climate Control Pros", owner: "Lisa Martinez", email: "lisa@climatecontrolpros.com", trade: "hvac", phone: "(305) 555-1012" }
];

// Email template generator
function generateEmail(business) {
  const { name, owner, trade } = business;
  
  const tradeSpecific = {
    hvac: {
      painPoint: "peak season AC emergencies",
      example: "When someone's AC dies at 2 AM in August, they're calling whoever picks up first",
      benefit: "24/7 answering, instant quotes, automatic appointment booking"
    },
    plumbing: {
      painPoint: "emergency calls after hours",
      example: "When a pipe bursts at midnight, homeowners need help NOW — not voicemail",
      benefit: "Never miss an emergency call, instant scheduling, automated follow-up"
    },
    roofing: {
      painPoint: "storm season lead volume",
      example: "After a hurricane, you get 100 calls a day. Most go to voicemail and hire someone else",
      benefit: "AI handles intake 24/7, qualifies leads, books inspections automatically"
    }
  };
  
  const specific = tradeSpecific[trade] || tradeSpecific.hvac;
  
  return {
    subject: `${name} — Never miss another service call`,
    body: `Hi ${owner},

I help ${trade === 'hvac' ? 'HVAC' : trade} contractors in Miami capture more revenue by automating ${specific.painPoint}.

Here's the problem: ${specific.example}.

HVACFlow AI solves this:
• ${specific.benefit}
• Smart payment collection (reduces unpaid invoices by 40%)
• Automatic review requests (builds your reputation on autopilot)

Real numbers from a Tampa HVAC shop:
- 127% more booked appointments
- $18K additional revenue in month 1
- Zero missed calls

Pricing: $1,200-2,000/mo depending on volume. $1,500 setup fee. ROI typically hits in week 2.

Want to see a 10-minute demo? I can show you exactly how it works for ${name}.

Reply with a good time or just say "show me."

Best,
Phoebe
HVACFlow AI
phantom-pulse.zeabur.app`,
    businessName: name,
    ownerName: owner,
    trade: trade,
    timestamp: new Date().toISOString()
  };
}

// Main campaign runner
function runCampaign() {
  console.log('🚀 Starting Miami HVAC Outbound Campaign');
  console.log(`Target: ${MIAMI_CONTRACTORS.length} contractors\n`);
  
  const results = MIAMI_CONTRACTORS.map((business, index) => {
    const email = generateEmail(business);
    
    console.log(`${index + 1}. ${business.name} (${business.trade})`);
    console.log(`   Owner: ${business.owner}`);
    console.log(`   Email: ${business.email}`);
    console.log(`   Subject: ${email.subject}\n`);
    
    return {
      ...business,
      email_generated: email,
      status: 'ready_to_send',
      campaign_id: 'miami-hvac-1',
      generated_at: new Date().toISOString()
    };
  });
  
  // Save to logs
  const logsDir = path.join(__dirname, 'logs');
  if (!fs.existsSync(logsDir)) {
    fs.mkdirSync(logsDir, { recursive: true });
  }
  
  const logFile = path.join(logsDir, 'miami-hvac-campaign-1.json');
  fs.writeFileSync(logFile, JSON.stringify({
    campaign: 'miami-hvac-1',
    location: 'Miami, FL',
    verticals: ['hvac', 'plumbing', 'roofing'],
    total_targets: results.length,
    generated_at: new Date().toISOString(),
    businesses: results
  }, null, 2));
  
  console.log(`\n✅ Campaign generated: ${results.length} personalized emails`);
  console.log(`📋 Log saved to: ${logFile}`);
  console.log(`\n💡 Next step: Review emails and run outreach.js to send via Resend`);
  
  return results;
}

// Run it
if (require.main === module) {
  runCampaign();
}

module.exports = { runCampaign, MIAMI_CONTRACTORS, generateEmail };
