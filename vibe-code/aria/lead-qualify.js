const axios = require('axios');

const ANTHROPIC_KEY = process.env.ANTHROPIC_API_KEY;
const CALENDAR_API = process.env.CALENDAR_API_KEY;

async function scoreLeadFromTranscript(transcript) {
  const response = await axios.post(
    'https://api.anthropic.com/v1/messages',
    {
      model: 'claude-sonnet-4-5',
      max_tokens: 500,
      messages: [{
        role: 'user',
        content: `Analyze this call transcript and score the lead 1-10.

Transcript: ${transcript}

Return JSON only:
{
  "score": <1-10>,
  "intent": "<booking|inquiry|complaint|other>",
  "urgency": "<high|medium|low>",
  "requested_date": "<date or null>",
  "requested_time": "<time or null>",
  "party_size": "<number or null>",
  "customer_name": "<name or null>",
  "phone": "<phone or null>",
  "summary": "<one sentence>",
  "action": "<book_now|follow_up|no_action>"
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

  const content = response.data.content[0].text;
  return JSON.parse(content);
}

async function bookAppointment(leadData) {
  const { customer_name, phone, requested_date, requested_time, party_size } = leadData;

  if (!requested_date || !requested_time) {
    return { success: false, reason: 'Missing date or time' };
  }

  if (CALENDAR_API) {
    const response = await axios.post(
      'https://www.googleapis.com/calendar/v3/calendars/primary/events',
      {
        summary: `Reservation — ${customer_name} (${party_size} guests)`,
        description: `Phone: ${phone}`,
        start: {
          dateTime: `${requested_date}T${requested_time}:00`,
          timeZone: 'America/New_York'
        },
        end: {
          dateTime: `${requested_date}T${requested_time}:00`,
          timeZone: 'America/New_York'
        }
      },
      {
        headers: {
          Authorization: `Bearer ${CALENDAR_API}`
        }
      }
    );

    return { success: true, eventId: response.data.id };
  }

  console.log(`[ARIA] Booking logged: ${customer_name} — ${requested_date} at ${requested_time}`);
  return { success: true, eventId: 'logged' };
}

async function qualifyAndBook(transcript) {
  const lead = await scoreLeadFromTranscript(transcript);
  
  console.log(`[ARIA] Lead score: ${lead.score} | Action: ${lead.action}`);

  if (lead.score >= 7 && lead.action === 'book_now') {
    const booking = await bookAppointment(lead);
    return { ...lead, booking };
  }

  return { ...lead, booking: null };
}

module.exports = {
  scoreLeadFromTranscript,
  bookAppointment,
  qualifyAndBook
};
