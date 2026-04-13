const axios = require('axios');

const RESEND_KEY = process.env.RESEND_KEY;
const TWILIO_SID = process.env.TWILIO_ACCOUNT_SID;
const TWILIO_TOKEN = process.env.TWILIO_AUTH_TOKEN;
const TWILIO_PHONE = process.env.TWILIO_PHONE_NUMBER;

const CHASE_SEQUENCES = [
  { day: 1, channel: 'email', subject: 'Invoice ready — {business}', body: 'Hi {name}, your invoice for ${amount} is ready. Pay here: {link}' },
  { day: 3, channel: 'sms', body: 'Hi {name}, just a reminder your invoice of ${amount} is due. Pay: {link}' },
  { day: 7, channel: 'email', subject: 'Action needed — invoice overdue', body: 'Hi {name}, your invoice of ${amount} is now overdue. Please pay to avoid a late fee: {link}' },
  { day: 14, channel: 'sms', body: 'Final notice: ${amount} invoice overdue. Pay now: {link} or call us.' },
];

async function chasePayment(invoice) {
  const { customer_name, customer_email, customer_phone, amount, payment_link, days_overdue, business_name } = invoice;

  const sequence = CHASE_SEQUENCES.find(s => s.day <= days_overdue) || CHASE_SEQUENCES[0];

  const body = sequence.body
    .replace(/{name}/g, customer_name)
    .replace(/{amount}/g, amount)
    .replace(/{link}/g, payment_link)
    .replace(/{business}/g, business_name);

  if (sequence.channel === 'email') {
    await axios.post('https://api.resend.com/emails', {
      from: `${business_name} <billing@phantomcapital.io>`,
      to: customer_email,
      subject: sequence.subject.replace(/{business}/g, business_name),
      html: `<p>${body}</p>`
    }, {
      headers: { Authorization: `Bearer ${RESEND_KEY}` }
    });
  } else {
    await axios.post(`https://api.twilio.com/2010-04-01/Accounts/${TWILIO_SID}/Messages.json`,
      new URLSearchParams({
        From: TWILIO_PHONE,
        To: customer_phone,
        Body: body
      }), {
        auth: { username: TWILIO_SID, password: TWILIO_TOKEN },
        headers: { 'content-type': 'application/x-www-form-urlencoded' }
      }
    );
  }

  console.log(`[HVACFlow] Payment chase sent via ${sequence.channel} to ${customer_name} (Day ${days_overdue})`);
  return { sent: true, channel: sequence.channel, day: days_overdue };
}

module.exports = { chasePayment, CHASE_SEQUENCES };
