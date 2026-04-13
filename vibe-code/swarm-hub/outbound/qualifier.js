const axios = require('axios');
const cheerio = require('cheerio');

// Keywords that indicate online booking systems
const BOOKING_KEYWORDS = [
  'calendly', 'acuity', 'booksy', 'square appointments',
  'mindbody', 'setmore', 'appointy', 'book online',
  'schedule appointment', 'book now', 'reserve now',
  'zocdoc', 'opencare', 'healthgrades booking'
];

async function checkWebsiteForBooking(url) {
  if (!url) return { has_booking: false, confidence: 'unknown' };

  try {
    const response = await axios.get(url, {
      timeout: 10000,
      headers: {
        'User-Agent': 'Mozilla/5.0 (compatible; SwarmBot/1.0)'
      }
    });

    const html = response.data.toLowerCase();
    const $ = cheerio.load(html);
    
    // Check for booking keywords in HTML
    const foundKeywords = BOOKING_KEYWORDS.filter(keyword => 
      html.includes(keyword.toLowerCase())
    );

    // Check for common booking iframe/widget patterns
    const hasBookingIframe = $('iframe').toArray().some(iframe => {
      const src = $(iframe).attr('src') || '';
      return BOOKING_KEYWORDS.some(kw => src.toLowerCase().includes(kw));
    });

    // Check for scheduling buttons
    const hasBookingButton = $('a, button').toArray().some(el => {
      const text = $(el).text().toLowerCase();
      const href = $(el).attr('href') || '';
      return text.includes('book') || text.includes('schedule') || 
             href.includes('book') || href.includes('appointment');
    });

    const has_booking = foundKeywords.length > 0 || hasBookingIframe || hasBookingButton;
    
    return {
      has_booking,
      confidence: has_booking ? 'high' : 'low',
      found_keywords: foundKeywords,
      has_iframe: hasBookingIframe,
      has_button: hasBookingButton
    };

  } catch (error) {
    console.error(`[Qualifier] Error checking ${url}:`, error.message);
    return { has_booking: false, confidence: 'error', error: error.message };
  }
}

function qualifyByReviewCount(review_count) {
  // Target: fewer than 50 reviews
  if (!review_count || review_count === 0) {
    return { qualified: true, reason: 'No reviews (needs reputation management)' };
  }
  
  if (review_count < 50) {
    return { qualified: true, reason: `Only ${review_count} reviews (growth opportunity)` };
  }
  
  return { qualified: false, reason: `${review_count} reviews (already established)` };
}

async function qualifyLead(lead) {
  console.log(`[Qualifier] Checking: ${lead.name}`);

  // Check 1: Review count
  const reviewQualification = qualifyByReviewCount(lead.review_count);
  
  // Check 2: Website booking system
  let bookingCheck = { has_booking: false, confidence: 'unknown' };
  if (lead.website) {
    bookingCheck = await checkWebsiteForBooking(lead.website);
  }

  // Final qualification logic
  const qualified = 
    reviewQualification.qualified &&  // Must have <50 reviews
    !bookingCheck.has_booking;         // Must NOT have booking system

  const result = {
    ...lead,
    qualification: {
      qualified,
      review_check: reviewQualification,
      booking_check: bookingCheck,
      score: qualified ? 10 : 0,
      reasons: []
    }
  };

  if (reviewQualification.qualified) {
    result.qualification.reasons.push(reviewQualification.reason);
  }

  if (!bookingCheck.has_booking) {
    result.qualification.reasons.push('No online booking system detected');
  } else {
    result.qualification.reasons.push(`Has booking system: ${bookingCheck.found_keywords.join(', ')}`);
  }

  console.log(`[Qualifier] ${lead.name}: ${qualified ? '✅ QUALIFIED' : '❌ NOT QUALIFIED'}`);
  
  return result;
}

async function qualifyLeads(leads) {
  const qualified = [];
  const rejected = [];

  for (const lead of leads) {
    const result = await qualifyLead(lead);
    
    if (result.qualification.qualified) {
      qualified.push(result);
    } else {
      rejected.push(result);
    }

    // Rate limit: wait 1 second between checks
    await new Promise(resolve => setTimeout(resolve, 1000));
  }

  console.log(`\n[Qualifier] Results:`);
  console.log(`  ✅ Qualified: ${qualified.length}`);
  console.log(`  ❌ Rejected: ${rejected.length}`);

  return { qualified, rejected };
}

module.exports = {
  checkWebsiteForBooking,
  qualifyByReviewCount,
  qualifyLead,
  qualifyLeads
};
