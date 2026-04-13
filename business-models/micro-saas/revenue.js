#!/usr/bin/env node
// Tiny revenue calculator scaffold for Micro-SaaS
const price = 19; // monthly price per user
const churn = 0.02; // monthly churn rate
const churnGrowth = 0.0;
function revenue(subs){
  return Math.max(0, subs * price * (1 - churn));
}
console.log("Tiny SaaS Revenue Playground");
console.log("Users\tMonthly Revenue");
for(let i=0;i<=2000;i+=200){
  const m = revenue(i);
  console.log(i+"\t$"+m.toFixed(2));
}
