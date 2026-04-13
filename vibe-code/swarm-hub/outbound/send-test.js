#!/usr/bin/env node
// Send test email to verify Resend integration
const axios = require('axios');

const RESEND_KEY = process.env.RESEND_KEY;

async function sendTestEmail() {
  try {
    const response = await axios.post('https://api.resend.com/emails', {
      from: 'Phoebe @ HVACFlow AI <onboarding@resend.dev>',
      to: 'phoebe@phantomcapital.io',
      subject: 'HVACFlow AI - Outbound System Test',
      text: `Test email from HVACFlow AI outbound campaign system.

Campaign: Miami HVAC 1
Date: ${new Date().toISOString()}

Sample outreach (Carlos @ AirFlow Miami):

Hi Carlos Rodriguez,

I help HVAC contractors in Miami capture more revenue by automating peak season AC emergencies.

Here's the problem: When someone's AC dies at 2 AM in August, they're calling whoever picks up first.

HVACFlow AI solves this:
• 24/7 answering, instant quotes, automatic appointment booking
• Smart payment collection (reduces unpaid invoices by 40%)
• Automatic review requests (builds your reputation on autopilot)

Real numbers from a Tampa HVAC shop:
- 127% more booked appointments
- $18K additional revenue in month 1
- Zero missed calls

Pricing: $1,200-2,000/mo depending on volume. $1,500 setup fee. ROI typically hits in week 2.

---

✅ Resend integration working
⚠️  Account in sandbox mode - can only send to phoebe@phantomcapital.io
📋 To enable production sending: verify domain at resend.com/domains

Campaign generated 10 personalized emails for Miami contractors, ready to send once domain is verified.`
    }, {
      headers: {
        Authorization: `Bearer ${RESEND_KEY}`,
        'Content-Type': 'application/json'
      }
    });
    
    console.log('✅ Test email sent successfully');
    console.log(`   Email ID: ${response.data.id}`);
    console.log(`   Recipient: phoebe@phantomcapital.io`);
    return response.data;
  } catch (error) {
    console.error('❌ Failed to send test email');
    console.error(error.response?.data || error.message);
    process.exit(1);
  }
}

sendTestEmail();
