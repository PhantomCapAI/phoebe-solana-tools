const axios = require('axios');

const ANTHROPIC_KEY = process.env.ANTHROPIC_API_KEY;
const RESEND_KEY = process.env.RESEND_KEY;

const FOLLOW_UP_SEQUENCES = {
  dentist: [
    {
      day: 0,
      subject: "We received your appointment request",
      body: "Hi {name}, thanks for reaching out. We'd love to get you scheduled. Are you available this week?"
    },
    {
      day: 1,
      subject: "Quick follow up on your appointment",
      body: "Hi {name}, just checking in. We have openings tomorrow and Thursday. Want me to hold a spot?"
    },
    {
      day: 3,
      subject: "Last chance to book your spot",
      body: "Hi {name}, we still have a few openings this week. After that we're fully booked for 2 weeks."
    },
  ],
  real_estate: [
    {
      day: 0,
      subject: "Your property inquiry",
      body: "Hi {name}, thanks for your interest. I have 3 properties that match exactly what you're looking for. When can we talk?"
    },
    {
      day: 1,
      subject: "New listings just came in",
      body: "Hi {name}, two new properties hit the market this morning that fit your criteria perfectly. Want details?"
    },
    {
      day: 4,
      subject: "Market update for your search",
      body: "Hi {name}, the market moved this week. I want to make sure you don't miss the right property. Can we connect?"
    },
  ],
  estate_planner: [
    {
      day: 0,
      subject: "Your estate planning consultation",
      body: "Hi {name}, protecting your assets starts with one conversation. I have availability this week for a free 30-min consultation."
    },
    {
      day: 2,
      subject: "Important: estate planning deadlines",
      body: "Hi {name}, many families wait too long and miss key tax advantages. Let's make sure that doesn't happen to you."
    },
    {
      day: 5,
      subject: "One last thought",
      body: "Hi {name}, I know this stuff feels heavy. My job is to make it simple and give you peace of mind. 30 minutes is all it takes."
    },
  ],
};

async function qualifyLead(leadData) {
  const response = await axios.post(
    'https://api.anthropic.com/v1/messages',
    {
      model: 'claude-sonnet-4-5',
      max_tokens: 300,
      messages: [{
        role: 'user',
        content: `Qualify this lead and return JSON only:

Lead: ${JSON.stringify(leadData)}

Return:
{
  "score": <1-10>,
  "intent": "<high|medium|low>",
  "business_type": "<dentist|real_estate|estate_planner|other>",
  "urgency": "<immediate|this_week|browsing>",
  "recommended_sequence": "<dentist|real_estate|estate_planner>",
  "first_message_tweak": "<personalization note>"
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

async function sendEmail(to, subject, body, name) {
  const personalizedBody = body.replace(/{name}/g, name);

  const response = await axios.post(
    'https://api.resend.com/emails',
    {
      from: 'NOVA <nova@phantomcapital.io>',
      to,
      subject,
      html: `<p>${personalizedBody}</p>`
    },
    {
      headers: {
        Authorization: `Bearer ${RESEND_KEY}`
      }
    }
  );

  return response.data;
}

async function startFollowUpSequence(leadData) {
  const qualification = await qualifyLead(leadData);
  const sequence = FOLLOW_UP_SEQUENCES[qualification.recommended_sequence] || FOLLOW_UP_SEQUENCES.dentist;

  console.log(`[NOVA] Lead score: ${qualification.score} | Type: ${qualification.business_type}`);

  // Send day 0 immediately
  const firstEmail = sequence[0];
  await sendEmail(leadData.email, firstEmail.subject, firstEmail.body, leadData.name);

  console.log(`[NOVA] Day 0 email sent to ${leadData.email}`);

  return {
    qualification,
    sequence_started: true,
    emails_queued: sequence.length,
    lead: leadData
  };
}

module.exports = {
  qualifyLead,
  sendEmail,
  startFollowUpSequence
};
