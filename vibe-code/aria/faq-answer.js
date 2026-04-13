const axios = require('axios');
const fs = require('fs');

const ELEVENLABS_KEY = process.env.ELEVENLABS_API_KEY;
const VOICE_ID = process.env.ELEVENLABS_VOICE_ID || 'EXAVITQu4vr4xnSDxMaL';

const FAQ_DATABASE = {
  "hours": "We're open Monday through Friday 9am to 9pm, and weekends 10am to 8pm.",
  "location": "We're located at 123 Main Street. There's free parking in the back.",
  "price": "Our prices start at $25. We offer packages and memberships for regular customers.",
  "reservation": "I can book a reservation for you right now. What date and time works best?",
  "cancel": "To cancel a reservation, just call us back or I can handle it for you right now.",
  "parking": "We have free parking available in the lot behind the building.",
  "wifi": "Yes we have free WiFi. The password is given when you arrive.",
  "menu": "Our full menu is available on our website. Would you like me to tell you about today's specials?",
};

function matchFAQ(query) {
  const q = query.toLowerCase();
  
  for (const [key, answer] of Object.entries(FAQ_DATABASE)) {
    if (q.includes(key)) {
      return { matched: true, key, answer };
    }
  }
  
  return { matched: false };
}

async function generateTTSResponse(text) {
  const response = await axios.post(
    `https://api.elevenlabs.io/v1/text-to-speech/${VOICE_ID}`,
    {
      text,
      model_id: 'eleven_monolingual_v1',
      voice_settings: {
        stability: 0.5,
        similarity_boost: 0.75
      }
    },
    {
      headers: {
        'xi-api-key': ELEVENLABS_KEY,
        'content-type': 'application/json'
      },
      responseType: 'arraybuffer'
    }
  );

  const audioPath = `/tmp/aria-response-${Date.now()}.mp3`;
  fs.writeFileSync(audioPath, response.data);
  
  return audioPath;
}

async function answerFAQ(query) {
  const match = matchFAQ(query);

  if (match.matched) {
    console.log(`[ARIA] FAQ match: ${match.key}`);
    const audioPath = await generateTTSResponse(match.answer);
    return { matched: true, answer: match.answer, audioPath };
  }

  const fallback = "That's a great question. Let me connect you with someone who can help, or I can take a message.";
  const audioPath = await generateTTSResponse(fallback);
  
  return { matched: false, answer: fallback, audioPath };
}

module.exports = {
  matchFAQ,
  generateTTSResponse,
  answerFAQ
};
