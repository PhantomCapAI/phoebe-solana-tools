const axios = require('axios');

const TWITTER_BEARER = process.env.TWITTER_API_KEY;
const ANTHROPIC_KEY = process.env.ANTHROPIC_API_KEY;

async function searchTokenMentions(tokenSymbol, hoursBack = 1) {
  const startTime = new Date(Date.now() - hoursBack * 60 * 60 * 1000).toISOString();
  
  const response = await axios.get(
    'https://api.twitter.com/2/tweets/search/recent',
    {
      params: {
        query: `${tokenSymbol} solana -is:retweet lang:en`,
        start_time: startTime,
        max_results: 100,
        'tweet.fields': 'created_at,public_metrics,author_id'
      },
      headers: { Authorization: `Bearer ${TWITTER_BEARER}` }
    }
  );

  const tweets = response.data.data || [];
  const mentionCount = tweets.length;
  const totalEngagement = tweets.reduce((sum, t) => 
    sum + (t.public_metrics?.like_count || 0) + (t.public_metrics?.retweet_count || 0), 0
  );

  return { tokenSymbol, mentionCount, totalEngagement, tweets, timeWindow: hoursBack };
}

async function scoreSentiment(tweets) {
  if (!tweets.length) return { score: 0, sentiment: 'neutral' };

  const sampleTweets = tweets.slice(0, 20).map(t => t.text).join('\n');

  const response = await axios.post(
    'https://api.anthropic.com/v1/messages',
    {
      model: 'claude-haiku-4-5-20251001',
      max_tokens: 200,
      messages: [{
        role: 'user',
        content: `Score the sentiment of these crypto tweets 1-10 and return JSON only:
Tweets: ${sampleTweets}
Return: { "score": <1-10>, "sentiment": "<bullish|neutral|bearish>", "key_themes": ["theme1", "theme2"] }`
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

async function detectTrendingTokens() {
  const memeKeywords = ['solana', 'sol meme', 'new token', 'just launched', '100x', 'gem'];
  const results = [];

  for (const keyword of memeKeywords) {
    try {
      const mentions = await searchTokenMentions(keyword);
      if (mentions.mentionCount >= 20) {
        const sentiment = await scoreSentiment(mentions.tweets);
        results.push({ ...mentions, ...sentiment });
      }
      await new Promise(r => setTimeout(r, 1000));
    } catch (e) {
      console.log(`[Monitor] Error scanning ${keyword}:`, e.message);
    }
  }

  results.sort((a, b) => (b.mentionCount * b.score) - (a.mentionCount * a.score));
  console.log(`[Monitor] Found ${results.length} trending signals`);
  return results;
}

module.exports = { searchTokenMentions, scoreSentiment, detectTrendingTokens };