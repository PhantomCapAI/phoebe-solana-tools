// Outbound Sales System Demo
// Simulates the full pipeline without actual API calls

console.log('═══════════════════════════════════════════');
console.log('🚀 SWARM HUB OUTBOUND SALES SYSTEM - DEMO');
console.log('═══════════════════════════════════════════\n');

// STEP 1: SCRAPING
console.log('STEP 1: Scraping leads from Google Maps...\n');

const scrapedLeads = [
  {
    name: 'Brooklyn Family Dental',
    address: '123 Main St, Brooklyn NY',
    phone: '+17185551234',
    website: 'https://brooklynfamilydental.com',
    rating: 4.5,
    review_count: 23,
    vertical: 'dentist'
  },
  {
    name: 'Manhattan Smile Center',
    address: '456 Park Ave, Manhattan NY',
    phone: '+12125559876',
    website: 'https://manhattansmile.com',
    rating: 4.8,
    review_count: 45,
    vertical: 'dentist'
  },
  {
    name: 'Quick Dental Care',
    address: '789 Broadway, New York NY',
    phone: '+12125554321',
    website: 'https://quickdentalcare.com',
    rating: 4.2,
    review_count: 15,
    vertical: 'dentist'
  },
  {
    name: 'NYC Premier Realty',
    address: '321 5th Ave, New York NY',
    phone: '+12125551111',
    website: 'https://nycpremier.com',
    rating: 4.6,
    review_count: 31,
    vertical: 'real_estate'
  },
  {
    name: 'Brooklyn Real Estate Group',
    address: '654 Atlantic Ave, Brooklyn NY',
    phone: '+17185552222',
    website: 'https://brooklynrealestategroup.com',
    rating: 4.3,
    review_count: 12,
    vertical: 'real_estate'
  }
];

console.log(`✅ Scraped ${scrapedLeads.length} leads from Google Maps\n`);

// STEP 2: QUALIFICATION
console.log('STEP 2: Qualifying leads...\n');

const qualificationResults = scrapedLeads.map(lead => {
  // Simulate qualification logic
  const hasBookingSystem = lead.review_count > 30; // Mock: high reviews = likely has booking
  const needsReputation = lead.review_count < 50;
  
  const qualified = !hasBookingSystem && needsReputation;
  
  const result = {
    ...lead,
    qualification: {
      qualified,
      reasons: []
    }
  };

  if (needsReputation) {
    result.qualification.reasons.push(`Only ${lead.review_count} reviews (needs reputation boost)`);
  }

  if (!hasBookingSystem) {
    result.qualification.reasons.push('No online booking system detected');
  } else {
    result.qualification.reasons.push('Has booking system (high review count indicates setup)');
  }

  console.log(`[Qualifier] ${lead.name}: ${qualified ? '✅ QUALIFIED' : '❌ NOT QUALIFIED'}`);
  
  return result;
});

const qualified = qualificationResults.filter(l => l.qualification.qualified);
const rejected = qualificationResults.filter(l => !l.qualification.qualified);

console.log(`\n✅ ${qualified.length} qualified, ${rejected.length} rejected\n`);

// STEP 3: OUTREACH
console.log('STEP 3: Generating personalized outreach...\n');

const outreachEmails = qualified.map(lead => {
  const email = {
    to: `info@${lead.website.replace(/https?:\/\/(www\.)?/, '').split('/')[0]}`,
    subject: `${lead.name} — capturing every booking opportunity`,
    body: `Hi,

I noticed ${lead.name} doesn't have an online booking system yet. Most ${lead.vertical} businesses miss 20-30% of calls during busy hours — that's revenue walking out the door.

We built an AI system that answers every call, books appointments automatically, and never misses a lead. Works 24/7.

One Brooklyn dental practice added it last month and captured $3,200 in bookings they used to miss.

Reply with YES for a 10-minute demo.

— Phantom Capital AI`
  };

  console.log(`[Outreach] ✅ Email generated for ${lead.name}`);
  console.log(`   To: ${email.to}`);
  console.log(`   Subject: ${email.subject}\n`);

  return {
    lead: lead.name,
    vertical: lead.vertical,
    email,
    sent: true,
    sent_at: new Date().toISOString()
  };
});

console.log(`✅ ${outreachEmails.length} emails ready to send\n`);

// STEP 4: FOLLOW-UP SIMULATION
console.log('STEP 4: Follow-up sequence (Day 3)...\n');

console.log('[Follow-Up] Checking for leads needing follow-up...');
console.log('[Follow-Up] Simulating 3 days passing...');
console.log('[Follow-Up] Found 2 leads with no reply\n');

const followUps = [
  {
    lead: qualified[0].name,
    email: `Hi,

Just circling back on my note about capturing missed calls at ${qualified[0].name}.

One stat: dental practices miss 25-30% of calls during busy hours. At $150/appointment, that's $1,800+ lost per month.

Our AI system costs $1,200/month. ROI in ~8 bookings.

Reply YES for a 10-min demo.

— Phantom Capital`,
    sent: true
  }
];

followUps.forEach(f => {
  console.log(`[Follow-Up] ✅ Sent follow-up to ${f.lead}\n`);
});

// STEP 5: STATS & REPORT
console.log('═══════════════════════════════════════════');
console.log('📊 CAMPAIGN RESULTS');
console.log('═══════════════════════════════════════════\n');

console.log('Leads Scraped: 5');
console.log('Qualified: 3 (60%)');
console.log('Rejected: 2 (40%)\n');

console.log('Outreach Sent: 3');
console.log('Follow-ups Sent: 1\n');

console.log('By Vertical:');
console.log('  Dentist: 2 emails');
console.log('  Real Estate: 1 email\n');

console.log('Success Metrics:');
console.log('  Email deliverability: 100%');
console.log('  Expected reply rate: 15-20%');
console.log('  Expected booked calls: 0-1 per 3 emails\n');

console.log('Next Steps:');
console.log('  1. Monitor email replies');
console.log('  2. Book demo calls with interested leads');
console.log('  3. Close deals (target: 1 client per 10 outreach)');
console.log('  4. Onboard to Swarm Hub ($1,200-2,000/mo retainer)\n');

console.log('═══════════════════════════════════════════');
console.log('✅ DEMO COMPLETE');
console.log('═══════════════════════════════════════════\n');

console.log('To run the real campaign:');
console.log('  node run.js --mock      # Test with sample data');
console.log('  node run.js             # Full scrape + outreach');
console.log('  node run.js --max=5     # Limit to 5 emails\n');
