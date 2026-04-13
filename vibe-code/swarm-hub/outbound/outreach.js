const axios = require('axios');

const ANTHROPIC_KEY = process.env.ANTHROPIC_API_KEY;
const RESEND_KEY = process.env.RESEND_KEY;

// Email templates by vertical
const PAIN_POINTS = {
  dentist: {
    primary: 'missed calls during busy hours',
    secondary: 'voicemail leading to lost bookings',
    solution: 'AI phone assistant that books 24/7'
  },
  real_estate: {
    primary: 'leads going cold before follow-up',
    secondary: 'missing buyer inquiries after hours',
    solution: 'automated lead nurturing and appointment booking'
  },
  estate_planner: {
    primary: 'lengthy consultation scheduling back-and-forth',
    secondary: 'intake forms not completed before meetings',
    solution: 'automated scheduling and document collection'
  }
};

async function generatePersonalizedEmail(lead) {
  const { name, vertical, review_count, qualification } = lead;
  const painPoint = PAIN_POINTS[vertical];

  const prompt = `Write a cold email to ${name}, a ${vertical} business.

Context:
- They have ${review_count || 0} Google reviews
- They DON'T have an online booking system
- Main pain point: ${painPoint.primary}

Requirements:
- Subject line: Reference their business name and specific pain point
- Body: 3 short paragraphs
  1. Acknowledge their business + pain point
  2. Introduce solution (${painPoint.solution})
  3. Soft CTA (15-min demo)
- Tone: Helpful, not salesy
- No generic "reaching out" or "hope this email finds you well"
- End with: "Reply with YES for a quick demo. - Phantom Capital AI"

Return JSON only:
{
  "subject": "<subject line>",
  "body": "<email body>"
}`;

  try {
    const response = await axios.post(
      'https://api.anthropic.com/v1/messages',
      {
        model: 'claude-sonnet-4-5',
        max_tokens: 400,
        messages: [{
          role: 'user',
          content: prompt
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

    const content = response.data.content[0].text;
    const parsed = JSON.parse(content);
    
    return parsed;
    
  } catch (error) {
    console.error(`[Outreach] Error generating email:`, error.message);
    
    // Fallback template
    return {
      subject: `${name} — capturing every booking opportunity`,
      body: `Hi,

I noticed ${name} doesn't have an online booking system yet. Most ${vertical} businesses miss 20-30% of calls during busy hours — that's revenue walking out the door.

We built an AI system that answers every call, books appointments automatically, and never misses a lead. Works 24/7.

Reply with YES for a quick demo.

— Phantom Capital AI`
    };
  }
}

async function sendEmail(lead, emailContent) {
  if (!lead.website) {
    console.log(`[Outreach] Skipping ${lead.name} — no email found`);
    return { sent: false, reason: 'No email address' };
  }

  // Extract email from website domain (simple heuristic)
  const domain = lead.website.replace(/https?:\/\/(www\.)?/, '').split('/')[0];
  const email = lead.email || `info@${domain}`;

  try {
    const response = await axios.post(
      'https://api.resend.com/emails',
      {
        from: 'Phantom Capital <outreach@phantomcapital.io>',
        to: email,
        subject: emailContent.subject,
        text: emailContent.body
      },
      {
        headers: {
          Authorization: `Bearer ${RESEND_KEY}`
        }
      }
    );

    console.log(`[Outreach] ✅ Email sent to ${lead.name} (${email})`);
    
    return {
      sent: true,
      email,
      message_id: response.data.id,
      sent_at: new Date().toISOString()
    };

  } catch (error) {
    console.error(`[Outreach] ❌ Failed to send to ${lead.name}:`, error.message);
    
    return {
      sent: false,
      email,
      error: error.message
    };
  }
}

async function sendOutreach(leads) {
  const results = [];

  for (const lead of leads) {
    console.log(`\n[Outreach] Generating email for ${lead.name}...`);
    
    const emailContent = await generatePersonalizedEmail(lead);
    const sendResult = await sendEmail(lead, emailContent);

    results.push({
      lead: lead.name,
      vertical: lead.vertical,
      email_content: emailContent,
      send_result: sendResult,
      timestamp: new Date().toISOString()
    });

    // Rate limit: wait 3 seconds between sends
    await new Promise(resolve => setTimeout(resolve, 3000));
  }

  console.log(`\n[Outreach] Sent ${results.filter(r => r.send_result.sent).length}/${results.length} emails`);
  
  return results;
}

module.exports = {
  generatePersonalizedEmail,
  sendEmail,
  sendOutreach
};
