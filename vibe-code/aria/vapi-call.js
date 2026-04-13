const axios = require('axios');

const VAPI_KEY = process.env.VAPI_KEY;
const PHONE_NUMBER_ID = process.env.VAPI_PHONE_NUMBER_ID;
const ASSISTANT_ID = process.env.VAPI_ASSISTANT_ID;

async function handleInboundCall(callData) {
  const { callId, callerNumber, transcript } = callData;
  
  console.log(`[ARIA] Inbound call from ${callerNumber}`);
  
  const response = await axios.post(
    'https://api.vapi.ai/call',
    {
      phoneNumberId: PHONE_NUMBER_ID,
      assistantId: ASSISTANT_ID,
      customer: {
        number: callerNumber
      },
      assistantOverrides: {
        firstMessage: "Hi! Thanks for calling. I'm Aria, your 24/7 assistant. How can I help you today?",
        model: {
          provider: "anthropic",
          model: "claude-sonnet-4-5",
          systemPrompt: `You are Aria, a friendly AI assistant for a local business. You handle reservations, appointments, and FAQs. Always be warm, concise, and professional. If someone wants to book, collect: name, date, time, party size. Current date: ${new Date().toLocaleDateString()}`
        }
      }
    },
    {
      headers: {
        Authorization: `Bearer ${VAPI_KEY}`
      }
    }
  );
  
  return response.data;
}

async function makeOutboundCall(toNumber, message) {
  const response = await axios.post(
    'https://api.vapi.ai/call',
    {
      phoneNumberId: PHONE_NUMBER_ID,
      assistantId: ASSISTANT_ID,
      customer: {
        number: toNumber
      },
      assistantOverrides: {
        firstMessage: message
      }
    },
    {
      headers: {
        Authorization: `Bearer ${VAPI_KEY}`
      }
    }
  );
  
  return response.data;
}

async function getCallTranscript(callId) {
  const response = await axios.get(
    `https://api.vapi.ai/call/${callId}`,
    {
      headers: {
        Authorization: `Bearer ${VAPI_KEY}`
      }
    }
  );
  
  return response.data.transcript;
}

module.exports = {
  handleInboundCall,
  makeOutboundCall,
  getCallTranscript
};
