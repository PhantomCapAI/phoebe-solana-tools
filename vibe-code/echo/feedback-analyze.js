const axios = require('axios');

const ANTHROPIC_KEY = process.env.ANTHROPIC_API_KEY;
const RESEND_KEY = process.env.RESEND_KEY;

async function analyzeSentiment(feedbackText, npsScore) {
  const response = await axios.post(
    'https://api.anthropic.com/v1/messages',
    {
      model: 'claude-sonnet-4-5',
      max_tokens: 400,
      messages: [{
        role: 'user',
        content: `Analyze this customer feedback and return JSON only:

Feedback: "${feedbackText}"
NPS Score: ${npsScore}/10

Return:
{
  "sentiment": "<positive|neutral|negative>",
  "score": <1-10>,
  "key_themes": ["<theme1>", "<theme2>"],
  "risk_level": "<low|medium|high>",
  "upsell_opportunity": "<true|false>",
  "upsell_offer": "<relevant offer or null>",
  "action": "<send_upsell|send_winback|flag_for_review|no_action>",
  "response_suggestion": "<brief suggested response>"
}`
      }]
    },
    {
      headers: {
        'x-api-key': ANTHROPIC_KEY,
        'anthropic-version': '2023-06-01',
        'content-type': 'application/json'
      }
    }
  );

  return JSON.parse(response.data.content[0].text);
}

async function triggerUpsell(client, offer) {
  const { name, email, business_name } = client;

  const response = await axios.post(
    'https://api.resend.com/emails',
    {
      from: `${business_name} <offers@phantomcapital.io>`,
      to: email,
      subject: `A little something for you, ${name}`,
      html: `
        <h2>Thank you for being a valued client, ${name}!</h2>
        <p>${offer}</p>
        <p>This offer is exclusively for clients like you. Just reply to this email to claim it.</p>
        <p>— The ${business_name} Team</p>
      `
    },
    {
      headers: {
        Authorization: `Bearer ${RESEND_KEY}`
      }
    }
  );

  console.log(`[ECHO] Upsell sent to ${email}`);
  return response.data;
}

async function triggerWinback(client) {
  const { name, email, business_name } = client;

  const response = await axios.post(
    'https://api.resend.com/emails',
    {
      from: `${business_name} <care@phantomcapital.io>`,
      to: email,
      subject: `We want to make it right, ${name}`,
      html: `
        <h2>Hi ${name},</h2>
        <p>We noticed your recent experience may not have met your expectations, and we're sorry about that.</p>
        <p>We'd love the chance to make it right. Please reply to this email or call us directly — we'll take care of you personally.</p>
        <p>— The ${business_name} Team</p>
      `
    },
    {
      headers: {
        Authorization: `Bearer ${RESEND_KEY}`
      }
    }
  );

  console.log(`[ECHO] Winback email sent to ${email}`);
  return response.data;
}

async function processNPSResponse(client, npsScore, feedbackText) {
  const analysis = await analyzeSentiment(feedbackText || '', npsScore);
  
  console.log(`[ECHO] Sentiment: ${analysis.sentiment} | Action: ${analysis.action}`);

  if (analysis.action === 'send_upsell' && analysis.upsell_offer) {
    await triggerUpsell(client, analysis.upsell_offer);
  } else if (analysis.action === 'send_winback') {
    await triggerWinback(client);
  }

  return { analysis, client };
}

module.exports = {
  analyzeSentiment,
  triggerUpsell,
  triggerWinback,
  processNPSResponse
};
