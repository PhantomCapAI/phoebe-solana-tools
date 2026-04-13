const axios = require('axios');
const fs = require('fs');

const FIRECRAWL_KEY = process.env.FIRECRAWL_API_KEY;

// Google Maps search queries by vertical
const SEARCH_QUERIES = {
  dentist: [
    'dentist near Brooklyn NY',
    'dental office Manhattan NY',
    'family dentist New York'
  ],
  real_estate: [
    'real estate agent Brooklyn NY',
    'realtor Manhattan NY',
    'property agent New York'
  ],
  estate_planner: [
    'estate planning attorney Brooklyn NY',
    'estate lawyer Manhattan NY',
    'trust attorney New York'
  ]
};

async function scrapeGoogleMaps(query, vertical) {
  console.log(`[Scraper] Searching: "${query}"`);

  try {
    const response = await axios.post(
      'https://api.firecrawl.dev/v0/scrape',
      {
        url: `https://www.google.com/maps/search/${encodeURIComponent(query)}`,
        formats: ['extract'],
        extract: {
          schema: {
            type: 'object',
            properties: {
              businesses: {
                type: 'array',
                items: {
                  type: 'object',
                  properties: {
                    name: { type: 'string' },
                    address: { type: 'string' },
                    phone: { type: 'string' },
                    website: { type: 'string' },
                    rating: { type: 'number' },
                    review_count: { type: 'number' }
                  }
                }
              }
            }
          }
        }
      },
      {
        headers: {
          'Authorization': `Bearer ${FIRECRAWL_KEY}`,
          'Content-Type': 'application/json'
        }
      }
    );

    const businesses = response.data?.extract?.businesses || [];
    
    console.log(`[Scraper] Found ${businesses.length} businesses for "${query}"`);
    
    return businesses.map(b => ({
      ...b,
      vertical,
      source_query: query,
      scraped_at: new Date().toISOString()
    }));
    
  } catch (error) {
    console.error(`[Scraper] Error scraping "${query}":`, error.message);
    return [];
  }
}

async function scrapeAllVerticals() {
  const allLeads = [];

  for (const [vertical, queries] of Object.entries(SEARCH_QUERIES)) {
    console.log(`\n[Scraper] === Scraping ${vertical.toUpperCase()} ===`);
    
    for (const query of queries) {
      const results = await scrapeGoogleMaps(query, vertical);
      allLeads.push(...results);
      
      // Rate limit: wait 2 seconds between queries
      await new Promise(resolve => setTimeout(resolve, 2000));
    }
  }

  // Remove duplicates (by phone or website)
  const uniqueLeads = [];
  const seen = new Set();

  for (const lead of allLeads) {
    const key = lead.phone || lead.website || lead.name;
    if (!seen.has(key)) {
      seen.add(key);
      uniqueLeads.push(lead);
    }
  }

  console.log(`\n[Scraper] Total unique leads: ${uniqueLeads.length}`);
  
  // Save to file
  const filename = `./outbound/leads-${Date.now()}.json`;
  fs.writeFileSync(filename, JSON.stringify(uniqueLeads, null, 2));
  console.log(`[Scraper] Saved to ${filename}`);

  return uniqueLeads;
}

// Simple fallback scraper (if Firecrawl fails)
async function manualScrape(vertical) {
  console.log(`[Scraper] Using manual scrape for ${vertical}`);
  
  // Mock data for testing (replace with actual scraping logic)
  const mockLeads = [
    {
      name: 'Brooklyn Family Dental',
      address: '123 Main St, Brooklyn NY',
      phone: '+17185551234',
      website: 'https://brooklynfamilydental.com',
      rating: 4.5,
      review_count: 23,
      vertical: 'dentist'
    },
    {
      name: 'Manhattan Smile Center',
      address: '456 Park Ave, Manhattan NY',
      phone: '+12125559876',
      website: 'https://manhattansmile.com',
      rating: 4.8,
      review_count: 45,
      vertical: 'dentist'
    },
    {
      name: 'NYC Premier Realty',
      address: '789 Broadway, New York NY',
      phone: '+12125554321',
      website: 'https://nycpremier.com',
      rating: 4.6,
      review_count: 31,
      vertical: 'real_estate'
    }
  ];

  return mockLeads.map(lead => ({
    ...lead,
    scraped_at: new Date().toISOString(),
    source: 'manual'
  }));
}

module.exports = {
  scrapeGoogleMaps,
  scrapeAllVerticals,
  manualScrape
};
