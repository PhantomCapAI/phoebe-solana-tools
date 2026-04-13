const axios = require('axios');

const ANTHROPIC_KEY = process.env.ANTHROPIC_API_KEY;
const RESEND_KEY = process.env.RESEND_KEY;

const PRICING = {
  hvac: {
    diagnostic: 89,
    ac_repair: [150, 450],
    ac_install: [3500, 8000],
    furnace_repair: [150, 400],
    furnace_install: [2500, 6000]
  },
  plumbing: {
    diagnostic: 75,
    drain_clear: [150, 300],
    pipe_repair: [200, 800],
    water_heater: [800, 2000]
  },
  roofing: {
    inspection: 0,
    repair: [300, 1500],
    replacement: [8000, 25000]
  }
};

async function generateQuote(jobData) {
  const { customer_name, trade, issue, system_age, address, email } = jobData;

  const response = await axios.post('https://api.anthropic.com/v1/messages', {
    model: 'claude-sonnet-4-5',
    max_tokens: 400,
    messages: [{
      role: 'user',
      content: `Generate a professional service quote for:
Customer: ${customer_name}
Trade: ${trade}
Issue: ${issue}
System Age: ${system_age} years
Address: ${address}

Pricing reference: ${JSON.stringify(PRICING[trade] || PRICING.hvac)}

Return JSON: {
  "estimate_low": number,
  "estimate_high": number,
  "recommended_service": string,
  "urgency": "emergency|urgent|standard",
  "upsell": string,
  "quote_text": string
}`
    }]
  }, {
    headers: {
      'x-api-key': ANTHROPIC_KEY,
      'anthropic-version': '2023-06-01',
      'content-type': 'application/json'
    }
  });

  return JSON.parse(response.data.content[0].text);
}

async function emailQuote(jobData, quote) {
  await axios.post('https://api.resend.com/emails', {
    from: 'HVACFlow <quotes@phantomcapital.io>',
    to: jobData.email,
    subject: `Your Service Estimate — ${jobData.customer_name}`,
    html: `<h2>Service Estimate</h2><p>${quote.quote_text}</p><p><strong>Estimate: $${quote.estimate_low} - $${quote.estimate_high}</strong></p><p>${quote.upsell}</p>`
  }, {
    headers: { Authorization: `Bearer ${RESEND_KEY}` }
  });
}

module.exports = { generateQuote, emailQuote };
