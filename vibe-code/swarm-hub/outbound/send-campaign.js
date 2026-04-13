#!/usr/bin/env node
// Send Miami HVAC Campaign via Resend
const fs = require('fs');
const path = require('path');
const axios = require('axios');

const RESEND_KEY = process.env.RESEND_KEY;

if (!RESEND_KEY) {
  console.error('❌ RESEND_KEY not set');
  process.exit(1);
}

async function sendEmail(business) {
  const { email, email_generated } = business;
  
  try {
    const response = await axios.post('https://api.resend.com/emails', {
      from: 'Phoebe @ HVACFlow AI <onboarding@resend.dev>',
      to: email,
      subject: email_generated.subject,
      text: email_generated.body
    }, {
      headers: {
        Authorization: `Bearer ${RESEND_KEY}`,
        'Content-Type': 'application/json'
      }
    });
    
    return { success: true, id: response.data.id, email };
  } catch (error) {
    return { 
      success: false, 
      email, 
      error: error.response?.data || error.message 
    };
  }
}

async function runCampaign(logFile) {
  console.log('📧 Loading campaign data...');
  
  const campaignData = JSON.parse(fs.readFileSync(logFile, 'utf8'));
  const businesses = campaignData.businesses;
  
  console.log(`\n🚀 Sending ${businesses.length} emails via Resend\n`);
  
  const results = [];
  let sent = 0;
  let failed = 0;
  
  for (const business of businesses) {
    console.log(`Sending to ${business.name} (${business.owner})...`);
    
    const result = await sendEmail(business);
    results.push(result);
    
    if (result.success) {
      sent++;
      console.log(`  ✅ Sent (ID: ${result.id})`);
    } else {
      failed++;
      console.log(`  ❌ Failed: ${JSON.stringify(result.error)}`);
    }
    
    // Rate limit: wait 1 second between emails
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  
  console.log(`\n📊 Campaign Results:`);
  console.log(`   Sent: ${sent}`);
  console.log(`   Failed: ${failed}`);
  console.log(`   Total: ${businesses.length}`);
  
  // Save results
  const resultsFile = logFile.replace('.json', '-results.json');
  fs.writeFileSync(resultsFile, JSON.stringify({
    campaign: campaignData.campaign,
    sent_at: new Date().toISOString(),
    total: businesses.length,
    sent,
    failed,
    results
  }, null, 2));
  
  console.log(`\n💾 Results saved to: ${resultsFile}`);
  
  return { sent, failed, results };
}

// Main
const logFile = process.argv[2] || path.join(__dirname, 'logs', 'miami-hvac-campaign-1.json');

if (!fs.existsSync(logFile)) {
  console.error(`❌ Log file not found: ${logFile}`);
  process.exit(1);
}

runCampaign(logFile)
  .then(results => {
    console.log('\n✅ Campaign complete');
    process.exit(results.failed > 0 ? 1 : 0);
  })
  .catch(error => {
    console.error('❌ Campaign failed:', error);
    process.exit(1);
  });
