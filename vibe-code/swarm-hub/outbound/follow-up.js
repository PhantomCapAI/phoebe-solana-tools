const axios = require('axios');
const fs = require('fs');

const RESEND_KEY = process.env.RESEND_KEY;

// Follow-up templates (day 3, if no reply)
const FOLLOW_UP_TEMPLATES = {
  dentist: {
    subject: "Quick follow-up",
    body: (name) => `Hi,

Just circling back on my note about capturing missed calls at ${name}.

One stat: dental practices miss 25-30% of calls during busy hours. At $150/appointment, that's $1,800+ lost per month.

Our AI system answers every call, books appointments automatically, costs $1,200/month. ROI in ~8 bookings.

Reply YES for a 10-min demo.

— Phantom Capital`
  },
  real_estate: {
    subject: "Following up",
    body: (name) => `Hi,

Following up on ${name} — wanted to make sure you saw my note.

Most agents miss 30-40% of buyer inquiries (after hours, during showings). That's deals going to whoever answers first.

We built an AI assistant that captures every lead, qualifies them, and books consultations automatically.

Reply YES if you want to see it.

— Phantom Capital`
  },
  estate_planner: {
    subject: "Last note",
    body: (name) => `Hi,

Last follow-up on ${name}.

Estate planners spend 5-10 hours/week on scheduling and intake forms. Our AI handles it all — captures inquiries, books consultations, collects intake data before meetings.

15-minute demo if you're interested. Reply YES.

— Phantom Capital`
  }
};

function loadOutreachLog() {
  const logPath = './outbound/outreach-log.json';
  
  if (!fs.existsSync(logPath)) {
    return [];
  }

  const data = fs.readFileSync(logPath, 'utf8');
  return JSON.parse(data);
}

function getLeadsForFollowUp() {
  const log = loadOutreachLog();
  const now = Date.now();
  const threeDaysMs = 3 * 24 * 60 * 60 * 1000;

  return log.filter(entry => {
    const sentAt = new Date(entry.timestamp).getTime();
    const daysSince = (now - sentAt) / (24 * 60 * 60 * 1000);
    
    // Follow up if:
    // - Email was sent successfully
    // - 3+ days have passed
    // - No follow-up sent yet
    return (
      entry.send_result?.sent &&
      daysSince >= 3 &&
      !entry.follow_up_sent
    );
  });
}

async function sendFollowUp(logEntry) {
  const { lead, vertical, send_result } = logEntry;
  const template = FOLLOW_UP_TEMPLATES[vertical] || FOLLOW_UP_TEMPLATES.dentist;
  
  const subject = template.subject;
  const body = template.body(lead);

  try {
    const response = await axios.post(
      'https://api.resend.com/emails',
      {
        from: 'Phantom Capital <outreach@phantomcapital.io>',
        to: send_result.email,
        subject,
        text: body
      },
      {
        headers: {
          Authorization: `Bearer ${RESEND_KEY}`
        }
      }
    );

    console.log(`[Follow-Up] ✅ Sent to ${lead} (${send_result.email})`);
    
    return {
      sent: true,
      message_id: response.data.id,
      sent_at: new Date().toISOString()
    };

  } catch (error) {
    console.error(`[Follow-Up] ❌ Failed to send to ${lead}:`, error.message);
    
    return {
      sent: false,
      error: error.message
    };
  }
}

async function runFollowUpSequence() {
  console.log('[Follow-Up] Checking for leads to follow up...');
  
  const leadsToFollowUp = getLeadsForFollowUp();
  
  if (leadsToFollowUp.length === 0) {
    console.log('[Follow-Up] No leads ready for follow-up');
    return [];
  }

  console.log(`[Follow-Up] Found ${leadsToFollowUp.length} leads to follow up`);
  
  const results = [];
  const log = loadOutreachLog();

  for (const entry of leadsToFollowUp) {
    const followUpResult = await sendFollowUp(entry);
    
    // Update log entry
    const index = log.findIndex(e => 
      e.lead === entry.lead && e.timestamp === entry.timestamp
    );
    
    if (index !== -1) {
      log[index].follow_up_sent = followUpResult.sent;
      log[index].follow_up_at = followUpResult.sent_at;
      log[index].follow_up_result = followUpResult;
    }

    results.push({
      lead: entry.lead,
      follow_up: followUpResult
    });

    // Rate limit
    await new Promise(resolve => setTimeout(resolve, 3000));
  }

  // Save updated log
  fs.writeFileSync('./outbound/outreach-log.json', JSON.stringify(log, null, 2));
  
  console.log(`[Follow-Up] Sent ${results.filter(r => r.follow_up.sent).length}/${results.length} follow-ups`);
  
  return results;
}

module.exports = {
  loadOutreachLog,
  getLeadsForFollowUp,
  sendFollowUp,
  runFollowUpSequence
};
