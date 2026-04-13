const axios = require('axios');

const RESEND_KEY = process.env.RESEND_KEY;
const TWILIO_SID = process.env.TWILIO_ACCOUNT_SID;
const TWILIO_TOKEN = process.env.TWILIO_AUTH_TOKEN;
const TWILIO_PHONE = process.env.TWILIO_PHONE_NUMBER;
const GOOGLE_PLACES_ID = process.env.GOOGLE_PLACES_ID;
const YELP_URL = process.env.YELP_BUSINESS_URL;

function buildReviewLinks(businessType) {
  return {
    google: `https://search.google.com/local/writereview?placeid=${GOOGLE_PLACES_ID}`,
    yelp: YELP_URL || 'https://yelp.com',
  };
}

const REVIEW_MESSAGES = {
  dentist: (name, links) => 
    `Hi ${name}! Hope you're feeling great after your visit today. If we took good care of you, we'd love a quick review — it helps families find us: Google: ${links.google} | Yelp: ${links.yelp} 🙏`,
  
  real_estate: (name, links) => 
    `Hi ${name}! It was a pleasure working with you. If you're happy with the service, a quick review means the world to us: ${links.google}`,
  
  estate_planner: (name, links) => 
    `Hi ${name}, thank you for trusting us with something so important. If we gave you peace of mind, please share your experience: ${links.google}`,
};

async function sendReviewRequestSMS(client) {
  const { name, phone, business_type } = client;
  const links = buildReviewLinks(business_type);
  
  const message = REVIEW_MESSAGES[business_type] 
    ? REVIEW_MESSAGES[business_type](name, links)
    : `Hi ${name}! Thanks for visiting. We'd love your review: ${links.google}`;

  const response = await axios.post(
    `https://api.twilio.com/2010-04-01/Accounts/${TWILIO_SID}/Messages.json`,
    new URLSearchParams({
      From: TWILIO_PHONE,
      To: phone,
      Body: message
    }),
    {
      auth: {
        username: TWILIO_SID,
        password: TWILIO_TOKEN
      },
      headers: {
        'content-type': 'application/x-www-form-urlencoded'
      }
    }
  );

  console.log(`[ECHO] Review request SMS sent to ${phone}`);
  return response.data;
}

async function sendNPSSurvey(client) {
  const { name, email, business_name } = client;

  const html = `
    <h2>How did we do, ${name}?</h2>
    <p>On a scale of 0-10, how likely are you to recommend ${business_name} to a friend?</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap">
      ${[...Array(11).keys()].map(n => 
        `<a href="https://phoebe-api.zeabur.app/nps?score=${n}&email=${email}&business=${business_name}" style="padding:10px 16px;background:#111;color:#fff;border-radius:4px;text-decoration:none">${n}</a>`
      ).join('')}
    </div>
    <p style="margin-top:16px;color:#666">Your feedback helps us serve you better.</p>
  `;

  const response = await axios.post(
    'https://api.resend.com/emails',
    {
      from: `${business_name} <feedback@phantomcapital.io>`,
      to: email,
      subject: `How was your experience, ${name}?`,
      html
    },
    {
      headers: {
        Authorization: `Bearer ${RESEND_KEY}`
      }
    }
  );

  console.log(`[ECHO] NPS survey sent to ${email}`);
  return response.data;
}

async function sendReviewAndNPS(client) {
  const results = {};
  
  if (client.phone) results.sms = await sendReviewRequestSMS(client);
  if (client.email) results.nps = await sendNPSSurvey(client);
  
  return results;
}

module.exports = {
  sendReviewRequestSMS,
  sendNPSSurvey,
  sendReviewAndNPS
};
