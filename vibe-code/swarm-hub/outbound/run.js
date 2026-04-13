#!/usr/bin/env node

const { scrapeAllVerticals, manualScrape } = require('./scraper');
const { qualifyLeads } = require('./qualifier');
const { sendOutreach } = require('./outreach');
const { runFollowUpSequence } = require('./follow-up');
const tracker = require('./tracker');

async function runOutboundCampaign(options = {}) {
  console.log('═══════════════════════════════════════════');
  console.log('🚀 SWARM HUB OUTBOUND SALES SYSTEM');
  console.log('═══════════════════════════════════════════\n');

  try {
    // STEP 1: SCRAPE LEADS
    console.log('STEP 1: Scraping leads from Google Maps...\n');
    
    let leads = [];
    if (options.useMockData) {
      console.log('[Mock Mode] Using test data instead of scraping');
      leads = await manualScrape('dentist');
    } else {
      leads = await scrapeAllVerticals();
    }
    
    tracker.logScrapedLeads(leads);
    
    if (leads.length === 0) {
      console.log('❌ No leads found. Exiting.');
      return;
    }

    console.log(`\n✅ Scraped ${leads.length} leads\n`);

    // STEP 2: QUALIFY LEADS
    console.log('STEP 2: Qualifying leads...\n');
    
    const { qualified, rejected } = await qualifyLeads(leads);
    
    tracker.logQualifiedLeads(qualified, rejected);
    
    console.log(`\n✅ Qualified ${qualified.length} leads\n`);

    if (qualified.length === 0) {
      console.log('❌ No qualified leads found. Exiting.');
      return;
    }

    // Limit outreach to avoid spam (max 10 per run)
    const leadsToContact = qualified.slice(0, options.maxOutreach || 10);
    
    if (leadsToContact.length < qualified.length) {
      console.log(`ℹ️  Limiting outreach to ${leadsToContact.length} leads (max per run)\n`);
    }

    // STEP 3: SEND OUTREACH
    console.log('STEP 3: Sending personalized outreach...\n');
    
    const outreachResults = await sendOutreach(leadsToContact);
    
    tracker.logOutreach(outreachResults);
    tracker.updateStats(outreachResults);
    
    console.log(`\n✅ Outreach complete\n`);

    // STEP 4: CHECK FOR FOLLOW-UPS
    console.log('STEP 4: Checking for follow-ups (Day 3)...\n');
    
    const followUpResults = await runFollowUpSequence();
    
    console.log(`\n✅ Follow-ups complete\n`);

    // STEP 5: GENERATE REPORT
    console.log('═══════════════════════════════════════════');
    tracker.generateReport();

    console.log('✅ Campaign complete!');
    console.log('═══════════════════════════════════════════\n');

    return {
      scraped: leads.length,
      qualified: qualified.length,
      outreach_sent: outreachResults.filter(r => r.send_result.sent).length,
      follow_ups_sent: followUpResults.filter(r => r.follow_up.sent).length
    };

  } catch (error) {
    console.error('❌ Campaign error:', error);
    throw error;
  }
}

// CLI support
if (require.main === module) {
  const args = process.argv.slice(2);
  const options = {
    useMockData: args.includes('--mock'),
    maxOutreach: parseInt(args.find(a => a.startsWith('--max='))?.split('=')[1]) || 10
  };

  runOutboundCampaign(options)
    .then(results => {
      console.log('\n📊 Final Results:', results);
      process.exit(0);
    })
    .catch(error => {
      console.error('Campaign failed:', error);
      process.exit(1);
    });
}

module.exports = { runOutboundCampaign };
