const fs = require('fs');
const path = require('path');

const LOG_DIR = './outbound/logs';
const OUTREACH_LOG = './outbound/outreach-log.json';
const STATS_FILE = './outbound/stats.json';

// Ensure directories exist
function ensureDirectories() {
  if (!fs.existsSync(LOG_DIR)) {
    fs.mkdirSync(LOG_DIR, { recursive: true });
  }
}

function logScrapedLeads(leads) {
  ensureDirectories();
  
  const filename = path.join(LOG_DIR, `scraped-${Date.now()}.json`);
  fs.writeFileSync(filename, JSON.stringify(leads, null, 2));
  
  console.log(`[Tracker] Logged ${leads.length} scraped leads to ${filename}`);
}

function logQualifiedLeads(qualified, rejected) {
  ensureDirectories();
  
  const filename = path.join(LOG_DIR, `qualified-${Date.now()}.json`);
  fs.writeFileSync(filename, JSON.stringify({ qualified, rejected }, null, 2));
  
  console.log(`[Tracker] Logged ${qualified.length} qualified, ${rejected.length} rejected to ${filename}`);
}

function logOutreach(results) {
  ensureDirectories();
  
  // Load existing log or create new
  let log = [];
  if (fs.existsSync(OUTREACH_LOG)) {
    const data = fs.readFileSync(OUTREACH_LOG, 'utf8');
    log = JSON.parse(data);
  }

  // Append new results
  log.push(...results);

  // Save updated log
  fs.writeFileSync(OUTREACH_LOG, JSON.stringify(log, null, 2));
  
  console.log(`[Tracker] Logged ${results.length} outreach attempts`);
}

function updateStats(results) {
  ensureDirectories();
  
  // Load existing stats or create new
  let stats = {
    total_sent: 0,
    total_failed: 0,
    by_vertical: {},
    last_updated: null
  };

  if (fs.existsSync(STATS_FILE)) {
    const data = fs.readFileSync(STATS_FILE, 'utf8');
    stats = JSON.parse(data);
  }

  // Update stats
  for (const result of results) {
    if (result.send_result.sent) {
      stats.total_sent++;
    } else {
      stats.total_failed++;
    }

    const vertical = result.vertical;
    if (!stats.by_vertical[vertical]) {
      stats.by_vertical[vertical] = { sent: 0, failed: 0 };
    }

    if (result.send_result.sent) {
      stats.by_vertical[vertical].sent++;
    } else {
      stats.by_vertical[vertical].failed++;
    }
  }

  stats.last_updated = new Date().toISOString();

  // Save stats
  fs.writeFileSync(STATS_FILE, JSON.stringify(stats, null, 2));
  
  console.log(`[Tracker] Updated stats: ${stats.total_sent} sent, ${stats.total_failed} failed`);
}

function getStats() {
  if (!fs.existsSync(STATS_FILE)) {
    return null;
  }

  const data = fs.readFileSync(STATS_FILE, 'utf8');
  return JSON.parse(data);
}

function generateReport() {
  const stats = getStats();
  
  if (!stats) {
    console.log('[Tracker] No stats available yet');
    return;
  }

  console.log('\n═══════════════════════════════════════════');
  console.log('📊 OUTBOUND CAMPAIGN STATS');
  console.log('═══════════════════════════════════════════');
  console.log(`\nTotal Emails Sent: ${stats.total_sent}`);
  console.log(`Total Failed: ${stats.total_failed}`);
  console.log(`Success Rate: ${((stats.total_sent / (stats.total_sent + stats.total_failed)) * 100).toFixed(1)}%`);
  
  console.log('\nBy Vertical:');
  for (const [vertical, counts] of Object.entries(stats.by_vertical)) {
    console.log(`  ${vertical}: ${counts.sent} sent, ${counts.failed} failed`);
  }
  
  console.log(`\nLast Updated: ${stats.last_updated}`);
  console.log('═══════════════════════════════════════════\n');
}

module.exports = {
  ensureDirectories,
  logScrapedLeads,
  logQualifiedLeads,
  logOutreach,
  updateStats,
  getStats,
  generateReport
};
