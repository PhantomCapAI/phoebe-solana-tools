#!/usr/bin/env node
/**
 * Content Monolith — Revenue Projection Calculator
 * Run: node revenue.js
 *
 * Models revenue growth across YouTube, TikTok, and affiliate channels
 * based on configurable assumptions. Conservative by default.
 */

// ─────────────────────────────────────────────────────────────────────────
// ASSUMPTIONS (edit these to model different scenarios)
// ─────────────────────────────────────────────────────────────────────────

const CONFIG = {
  // Publishing cadence
  videos_per_week_start: 3,
  videos_per_week_max: 15,
  ramp_up_months: 6,

  // YouTube
  yt_rpm_low: 4.00,                  // Revenue per 1000 views (education niche floor)
  yt_rpm_high: 12.00,                // RPM ceiling (finance niche)
  yt_rpm_used: 6.00,                 // Conservative blend
  yt_views_per_video_month1: 200,    // Average views per video, month 1
  yt_views_growth_rate: 0.25,        // 25% month-over-month growth
  yt_partner_threshold_subs: 1000,   // Need this many subs for monetization
  yt_partner_threshold_hours: 4000,  // Watch hours needed
  yt_avg_watch_minutes: 6,           // Average watch time per view
  yt_sub_conversion_rate: 0.02,      // 2% of viewers subscribe

  // TikTok
  tt_rpm: 0.50,                      // TikTok Creator Fund RPM (much lower)
  tt_views_per_video_month1: 1000,   // TikTok has higher initial reach
  tt_views_growth_rate: 0.30,        // Faster growth on TikTok
  tt_creativity_program_rpm: 1.00,   // Creativity Program beta RPM

  // Affiliate
  aff_conversion_rate: 0.015,        // 1.5% of viewers click affiliate link
  aff_purchase_rate: 0.08,           // 8% of clickers purchase
  aff_avg_commission: 8.00,          // Average commission per sale ($)
  aff_start_month: 2,               // Start adding affiliate links month 2

  // Sponsorships (unlocked at subscriber threshold)
  sponsor_min_subs: 10000,
  sponsor_rate_per_1k_subs: 20,      // $20 per 1K subs per sponsored video
  sponsor_videos_per_month: 2,       // Max sponsored videos per month

  // Costs
  cost_hosting: 15,
  cost_llm_api: 60,
  cost_music: 15,
  cost_tts: 50,
  cost_tools: 20,

  // Projection period
  months: 12,
};

// ─────────────────────────────────────────────────────────────────────────
// PROJECTION ENGINE
// ─────────────────────────────────────────────────────────────────────────

function runProjection(config) {
  const results = [];
  let totalSubs = 0;
  let totalWatchHours = 0;
  let ytMonetized = false;
  let cumRevenue = 0;
  let cumCost = 0;

  for (let month = 1; month <= config.months; month++) {
    // --- Videos published this month ---
    const rampFactor = Math.min(month / config.ramp_up_months, 1);
    const videosPerWeek = Math.round(
      config.videos_per_week_start +
      (config.videos_per_week_max - config.videos_per_week_start) * rampFactor
    );
    const videosThisMonth = videosPerWeek * 4;

    // --- YouTube ---
    const ytViewsPerVideo = Math.round(
      config.yt_views_per_video_month1 * Math.pow(1 + config.yt_views_growth_rate, month - 1)
    );
    const ytTotalViews = ytViewsPerVideo * videosThisMonth;
    const newSubs = Math.round(ytTotalViews * config.yt_sub_conversion_rate);
    totalSubs += newSubs;
    const watchHoursThisMonth = (ytTotalViews * config.yt_avg_watch_minutes) / 60;
    totalWatchHours += watchHoursThisMonth;

    // Check YouTube Partner Program eligibility
    if (!ytMonetized && totalSubs >= config.yt_partner_threshold_subs && totalWatchHours >= config.yt_partner_threshold_hours) {
      ytMonetized = true;
    }

    const ytAdRevenue = ytMonetized ? (ytTotalViews / 1000) * config.yt_rpm_used : 0;

    // --- TikTok ---
    const ttViewsPerVideo = Math.round(
      config.tt_views_per_video_month1 * Math.pow(1 + config.tt_views_growth_rate, month - 1)
    );
    const ttTotalViews = ttViewsPerVideo * videosThisMonth;
    const ttRevenue = (ttTotalViews / 1000) * config.tt_creativity_program_rpm;

    // --- Affiliate ---
    let affRevenue = 0;
    if (month >= config.aff_start_month) {
      const totalViews = ytTotalViews + ttTotalViews;
      const clicks = totalViews * config.aff_conversion_rate;
      const purchases = clicks * config.aff_purchase_rate;
      affRevenue = purchases * config.aff_avg_commission;
    }

    // --- Sponsorships ---
    let sponsorRevenue = 0;
    if (totalSubs >= config.sponsor_min_subs) {
      const ratePerVideo = (totalSubs / 1000) * config.sponsor_rate_per_1k_subs;
      sponsorRevenue = ratePerVideo * config.sponsor_videos_per_month;
    }

    // --- Costs ---
    const monthlyCost =
      config.cost_hosting +
      config.cost_llm_api +
      config.cost_music +
      config.cost_tts +
      config.cost_tools;

    // --- Totals ---
    const totalRevenue = ytAdRevenue + ttRevenue + affRevenue + sponsorRevenue;
    const profit = totalRevenue - monthlyCost;
    cumRevenue += totalRevenue;
    cumCost += monthlyCost;

    results.push({
      month,
      videosPerWeek,
      videosThisMonth,
      ytViewsPerVideo,
      ytTotalViews,
      totalSubs,
      ytMonetized,
      totalWatchHours: Math.round(totalWatchHours),
      ytAdRevenue: round2(ytAdRevenue),
      ttTotalViews,
      ttRevenue: round2(ttRevenue),
      affRevenue: round2(affRevenue),
      sponsorRevenue: round2(sponsorRevenue),
      totalRevenue: round2(totalRevenue),
      monthlyCost,
      profit: round2(profit),
      cumRevenue: round2(cumRevenue),
      cumProfit: round2(cumRevenue - cumCost),
    });
  }

  return results;
}

function round2(n) {
  return Math.round(n * 100) / 100;
}

// ─────────────────────────────────────────────────────────────────────────
// OUTPUT
// ─────────────────────────────────────────────────────────────────────────

function printResults(results) {
  console.log("═══════════════════════════════════════════════════════════════════");
  console.log("  CONTENT MONOLITH — 12-MONTH REVENUE PROJECTION");
  console.log("═══════════════════════════════════════════════════════════════════\n");

  console.log("Month │ Videos │ YT Views │  Subs  │ YT Rev  │ TT Rev  │ Aff Rev │ Spon Rev │  Total  │  Profit │ Cum Profit");
  console.log("──────┼────────┼──────────┼────────┼─────────┼─────────┼─────────┼──────────┼─────────┼─────────┼──────────");

  for (const r of results) {
    const ytFlag = r.ytMonetized ? "✓" : " ";
    console.log(
      `  ${String(r.month).padStart(2)}  │` +
      `  ${String(r.videosThisMonth).padStart(4)}  │` +
      ` ${String(r.ytTotalViews).padStart(7)}  │` +
      ` ${String(r.totalSubs).padStart(5)}${ytFlag} │` +
      ` $${String(r.ytAdRevenue.toFixed(0)).padStart(5)}  │` +
      ` $${String(r.ttRevenue.toFixed(0)).padStart(5)}  │` +
      ` $${String(r.affRevenue.toFixed(0)).padStart(5)}  │` +
      `  $${String(r.sponsorRevenue.toFixed(0)).padStart(5)}   │` +
      ` $${String(r.totalRevenue.toFixed(0)).padStart(5)}  │` +
      ` $${String(r.profit.toFixed(0)).padStart(5)}  │` +
      ` $${String(r.cumProfit.toFixed(0)).padStart(7)}`
    );
  }

  const last = results[results.length - 1];
  console.log("\n═══════════════════════════════════════════════════════════════════");
  console.log(`  YEAR 1 SUMMARY`);
  console.log(`  Total Revenue:     $${last.cumRevenue.toFixed(2)}`);
  console.log(`  Total Costs:       $${(last.cumRevenue - last.cumProfit).toFixed(2)}`);
  console.log(`  Net Profit:        $${last.cumProfit.toFixed(2)}`);
  console.log(`  Final Subs:        ${last.totalSubs}`);
  console.log(`  YT Monetized:      ${last.ytMonetized ? "YES" : "Not yet"}`);
  console.log(`  Watch Hours:       ${last.totalWatchHours}`);
  console.log(`  Monthly Costs:     $${last.monthlyCost}/mo`);
  console.log(`  Break-even Month:  ${results.findIndex(r => r.profit > 0) + 1 || "N/A"}`);
  console.log("═══════════════════════════════════════════════════════════════════\n");

  // Assumptions reminder
  console.log("  Assumptions: YT RPM $" + CONFIG.yt_rpm_used + " | TT RPM $" + CONFIG.tt_creativity_program_rpm +
              " | Aff commission $" + CONFIG.aff_avg_commission + " | " + CONFIG.videos_per_week_start + "-" +
              CONFIG.videos_per_week_max + " videos/week ramp");
  console.log("  Edit CONFIG object at top of file to model different scenarios.\n");
}

// ─────────────────────────────────────────────────────────────────────────
// RUN
// ─────────────────────────────────────────────────────────────────────────

const results = runProjection(CONFIG);
printResults(results);
