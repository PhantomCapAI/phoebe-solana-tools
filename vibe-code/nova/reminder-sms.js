const axios = require('axios');

const TWILIO_SID = process.env.TWILIO_ACCOUNT_SID;
const TWILIO_TOKEN = process.env.TWILIO_AUTH_TOKEN;
const TWILIO_PHONE = process.env.TWILIO_PHONE_NUMBER;
const RESEND_KEY = process.env.RESEND_KEY;

async function sendSMS(toNumber, message) {
  const response = await axios.post(
    `https://api.twilio.com/2010-04-01/Accounts/${TWILIO_SID}/Messages.json`,
    new URLSearchParams({
      From: TWILIO_PHONE,
      To: toNumber,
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

  return response.data;
}

async function sendAppointmentReminder(appointment) {
  const { name, phone, email, date, time, business_name, business_type } = appointment;

  const smsMessages = {
    dentist: `Hi ${name}! Reminder: your dental appointment is tomorrow at ${time}. Reply CONFIRM to confirm or CANCEL to cancel. - ${business_name}`,
    real_estate: `Hi ${name}! Your property viewing is tomorrow at ${time}. Address will be sent 1 hour before. - ${business_name}`,
    estate_planner: `Hi ${name}! Reminder: your estate planning consultation is tomorrow at ${time}. See you then. - ${business_name}`,
  };

  const message = smsMessages[business_type] || `Hi ${name}! Your appointment is tomorrow at ${time}. - ${business_name}`;

  const results = {};

  if (phone) {
    results.sms = await sendSMS(phone, message);
    console.log(`[NOVA] SMS reminder sent to ${phone}`);
  }

  if (email) {
    results.email = await axios.post(
      'https://api.resend.com/emails',
      {
        from: `${business_name} <reminders@phantomcapital.io>`,
        to: email,
        subject: `Reminder: Your appointment tomorrow at ${time}`,
        html: `<p>${message}</p><p>Need to reschedule? Reply to this email or call us directly.</p>`
      },
      {
        headers: {
          Authorization: `Bearer ${RESEND_KEY}`
        }
      }
    );

    console.log(`[NOVA] Email reminder sent to ${email}`);
  }

  return results;
}

async function sendFollowUpAfterAppointment(appointment) {
  const { name, phone, email, business_name, business_type } = appointment;

  const followUps = {
    dentist: `Hi ${name}, thanks for coming in today! How are you feeling? If you have any questions, we're here. See you at your next visit! - ${business_name}`,
    real_estate: `Hi ${name}, great meeting you today! I'll send over the property details we discussed. Any questions just reply. - ${business_name}`,
    estate_planner: `Hi ${name}, thanks for meeting with us. I'm putting together your personalized plan now. You'll have it by end of week. - ${business_name}`,
  };

  const message = followUps[business_type] || `Hi ${name}, thanks for coming in! - ${business_name}`;

  if (phone) {
    await sendSMS(phone, message);
  }

  return { sent: true, message };
}

module.exports = {
  sendSMS,
  sendAppointmentReminder,
  sendFollowUpAfterAppointment
};
