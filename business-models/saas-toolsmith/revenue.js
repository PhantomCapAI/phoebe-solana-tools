#!/usr/bin/env node
/**
 * SaaS Toolsmith — Revenue Projection Calculator
 * Run: node revenue.js
 *
 * Models a freemium relationship advice chatbot with
 * free tier, Pro ($9.99), Premium ($19.99), and per-session ($1.99).
 */

// ─────────────────────────────────────────────────────────────────────────
// ASSUMPTIONS
// ─────────────────────────────────────────────────────────────────────────

const CONFIG = {
  // User growth
  users_month1: 50,
  user_growth_rate: 0.35,            // 35% MoM organic + content monolith referrals
  max_free_sessions_per_week: 3,

  // Conversion rates (free → paid)
  pro_conversion_start: 0.02,        // 2% convert to Pro month 1
  pro_conversion_max: 0.07,          // 7% ceiling
  pro_conversion_ramp_months: 8,     // Months to reach max
  premium_share: 0.20,               // 20% of paid users choose Premium

  // Pricing
  pro_price: 9.99,
  premium_price: 19.99,
  session_price: 1.99,

  // Per-session purchases (non-subscribers who pay per use)
  session_purchase_rate: 0.05,       // 5% of free users buy a session per month
  sessions_per_purchase: 2,          // Average sessions bought per paying free user

  // Churn
  churn_start: 0.08,                 // 8% monthly churn initially
  churn_floor: 0.03,                 // 3% floor
  churn_improvement_months: 10,      // Months to reach floor

  // Costs
  cost_hosting: 15,
  cost_llm_per_user: 0.30,          // Average API cost per active user per month
  cost_stripe_rate: 0.029,           // 2.9% + $0.30 per transaction
  cost_stripe_fixed: 0.30,
  cost_domain_tools: 20,

  // Projection
  months: 12,
};

// ─────────────────────────────────────────────────────────────────────────
// ENGINE
// ─────────────────────────────────────────────────────────────────────────

function runProjection(c) {
  const results = [];
  let totalPaidEver = 0;
  let cumRevenue = 0;
  let cumCost = 0;

  for (let month = 1; month <= c.months; month++) {
    // --- User base ---
    const totalUsers = Math.round(
      c.users_month1 * Math.pow(1 + c.user_growth_rate, month - 1)
    );

    // --- Conversion rate (ramps up over time) ---
    const ramp = Math.min(month / c.pro_conversion_ramp_months, 1);
    const convRate = c.pro_conversion_start + (c.pro_conversion_max - c.pro_conversion_start) * ramp;

    // --- Churn (improves over time) ---
    const churnRamp = Math.min(month / c.churn_improvement_months, 1);
    const churn = c.churn_start - (c.churn_start - c.churn_floor) * churnRamp;

    // --- Paid users ---
    const newPaid = Math.round(totalUsers * convRate);
    totalPaidEver += newPaid;
    const activePaid = Math.round(totalPaidEver * (1 - churn));
    totalPaidEver = activePaid; // Apply churn

    const premiumUsers = Math.round(activePaid * c.premium_share);
    const proUsers = activePaid - premiumUsers;
    const freeUsers = totalUsers - activePaid;

    // --- Revenue ---
    const proRevenue = proUsers * c.pro_price;
    const premiumRevenue = premiumUsers * c.premium_price;
    const sessionBuyers = Math.round(freeUsers * c.session_purchase_rate);
    const sessionRevenue = sessionBuyers * c.sessions_per_purchase * c.session_price;
    const totalRevenue = proRevenue + premiumRevenue + sessionRevenue;

    // --- Costs ---
    const llmCost = totalUsers * c.cost_llm_per_user;
    const stripeTransactions = proUsers + premiumUsers + sessionBuyers;
    const stripeCost = stripeTransactions > 0
      ? (totalRevenue * c.cost_stripe_rate) + (stripeTransactions * c.cost_stripe_fixed)
      : 0;
    const totalCost = c.cost_hosting + llmCost + stripeCost + c.cost_domain_tools;

    const profit = totalRevenue - totalCost;
    cumRevenue += totalRevenue;
    cumCost += totalCost;

    results.push({
      month,
      totalUsers,
      freeUsers,
      proUsers,
      premiumUsers,
      activePaid,
      convRate: (convRate * 100).toFixed(1),
      churn: (churn * 100).toFixed(1),
      proRevenue: r2(proRevenue),
      premiumRevenue: r2(premiumRevenue),
      sessionRevenue: r2(sessionRevenue),
      totalRevenue: r2(totalRevenue),
      totalCost: r2(totalCost),
      profit: r2(profit),
      mrr: r2(totalRevenue),
      cumRevenue: r2(cumRevenue),
      cumProfit: r2(cumRevenue - cumCost),
    });
  }
  return results;
}

function r2(n) { return Math.round(n * 100) / 100; }

// ─────────────────────────────────────────────────────────────────────────
// OUTPUT
// ─────────────────────────────────────────────────────────────────────────

function printResults(results) {
  console.log("═══════════════════════════════════════════════════════════════════════");
  console.log("  SAAS TOOLSMITH — 12-MONTH REVENUE PROJECTION");
  console.log("  Product: Relationship Advice Chatbot (Freemium)");
  console.log("═══════════════════════════════════════════════════════════════════════\n");

  console.log("Month │ Users │ Free │ Pro  │ Prem │ Conv% │Churn%│   MRR   │  Cost  │ Profit  │ Cum Profit");
  console.log("──────┼───────┼──────┼──────┼──────┼───────┼──────┼─────────┼────────┼─────────┼──────────");

  for (const r of results) {
    console.log(
      `  ${String(r.month).padStart(2)}  │` +
      ` ${String(r.totalUsers).padStart(4)}  │` +
      ` ${String(r.freeUsers).padStart(4)} │` +
      ` ${String(r.proUsers).padStart(4)} │` +
      ` ${String(r.premiumUsers).padStart(4)} │` +
      ` ${r.convRate.padStart(4)}% │` +
      ` ${r.churn.padStart(3)}% │` +
      ` $${String(r.mrr.toFixed(0)).padStart(5)}  │` +
      ` $${String(r.totalCost.toFixed(0)).padStart(4)}  │` +
      ` $${String(r.profit.toFixed(0)).padStart(5)}  │` +
      ` $${String(r.cumProfit.toFixed(0)).padStart(7)}`
    );
  }

  const last = results[results.length - 1];
  console.log("\n═══════════════════════════════════════════════════════════════════════");
  console.log("  YEAR 1 SUMMARY");
  console.log(`  Total Revenue:     $${last.cumRevenue.toFixed(2)}`);
  console.log(`  Total Costs:       $${(last.cumRevenue - last.cumProfit).toFixed(2)}`);
  console.log(`  Net Profit:        $${last.cumProfit.toFixed(2)}`);
  console.log(`  Final MRR:         $${last.mrr.toFixed(2)}`);
  console.log(`  Final Users:       ${last.totalUsers}`);
  console.log(`  Paid Users:        ${last.activePaid} (${last.convRate}% conversion)`);
  console.log(`  Monthly Churn:     ${last.churn}%`);
  console.log(`  Break-even Month:  ${results.findIndex(r => r.profit > 0) + 1 || "N/A"}`);
  console.log("═══════════════════════════════════════════════════════════════════════\n");
  console.log("  Assumptions: Pro $" + CONFIG.pro_price + "/mo | Premium $" + CONFIG.premium_price +
              "/mo | Session $" + CONFIG.session_price + " | " + (CONFIG.user_growth_rate*100) + "% MoM growth");
  console.log("  Edit CONFIG object at top of file to model different scenarios.\n");
}

const results = runProjection(CONFIG);
printResults(results);

