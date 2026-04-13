// ARIA Call Simulation - Restaurant Reservation Request
// Simulating full flow without actual API calls

const mockTranscript = `
[00:00] Aria: Hi! Thanks for calling. I'm Aria, your 24/7 assistant. How can I help you today?
[00:05] Marcus: Hi, I'd like to make a reservation for tomorrow evening.
[00:09] Aria: I'd be happy to help you with that! What time works best for you?
[00:12] Marcus: 7pm would be perfect.
[00:14] Aria: Great! And how many people will be joining you?
[00:17] Marcus: Four people total.
[00:19] Aria: Perfect. And can I get your name for the reservation?
[00:22] Marcus: It's Marcus.
[00:24] Aria: Excellent, Marcus. Let me confirm: tomorrow at 7pm for 4 people. Is that correct?
[00:28] Marcus: Yes, that's right.
[00:30] Aria: Perfect! I've got you booked. You'll receive a confirmation shortly. Is there anything else I can help with?
[00:34] Marcus: No, that's all. Thanks!
[00:36] Aria: You're welcome! We look forward to seeing you tomorrow at 7pm. Have a great day!
`;

// Step 1: FAQ Check
function simulateFAQCheck(transcript) {
  const query = transcript.toLowerCase();
  
  if (query.includes('reservation')) {
    return {
      matched: true,
      key: 'reservation',
      answer: "I can book a reservation for you right now. What date and time works best?",
      action: 'proceed_to_booking'
    };
  }
  
  return { matched: false };
}

// Step 2: Lead Scoring (simulating Claude's analysis)
function simulateLeadScoring(transcript) {
  // Extract booking details from transcript
  const hasName = /marcus/i.test(transcript);
  const hasTime = /7pm|7 pm/i.test(transcript);
  const hasDate = /tomorrow/i.test(transcript);
  const hasPartySize = /four|4 people/i.test(transcript);
  const confirmed = /yes|correct|right/i.test(transcript);
  
  // Calculate score based on completeness
  let score = 5; // base score
  if (hasName) score += 1;
  if (hasTime) score += 1;
  if (hasDate) score += 1;
  if (hasPartySize) score += 1;
  if (confirmed) score += 1;
  
  // Determine tomorrow's date
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  const tomorrowDate = tomorrow.toISOString().split('T')[0];
  
  return {
    score: score,
    intent: "booking",
    urgency: "high",
    requested_date: tomorrowDate,
    requested_time: "19:00",
    party_size: "4",
    customer_name: "Marcus",
    phone: "+1-555-0123", // Would be extracted from call metadata
    summary: "Customer Marcus wants to book a table for 4 people tomorrow at 7pm.",
    action: score >= 7 ? "book_now" : "follow_up",
    confidence: "high"
  };
}

// Step 3: Booking Confirmation
function simulateBooking(leadData) {
  const { customer_name, requested_date, requested_time, party_size } = leadData;
  
  // Simulate calendar booking
  const bookingId = `ARIA-${Date.now()}`;
  
  return {
    success: true,
    eventId: bookingId,
    confirmation: {
      customer: customer_name,
      date: requested_date,
      time: requested_time,
      party_size: party_size,
      status: "confirmed",
      created_at: new Date().toISOString()
    }
  };
}

// Run Full Simulation
console.log('='.repeat(80));
console.log('ARIA CALL SIMULATION - Restaurant Reservation Request');
console.log('='.repeat(80));
console.log('\n📞 INCOMING CALL: +1-555-0123\n');

console.log('--- TRANSCRIPT ---');
console.log(mockTranscript);

console.log('\n--- STEP 1: FAQ CHECK ---');
const faqResult = simulateFAQCheck(mockTranscript);
console.log(JSON.stringify(faqResult, null, 2));

console.log('\n--- STEP 2: LEAD SCORING (Claude Analysis) ---');
const leadScore = simulateLeadScoring(mockTranscript);
console.log(JSON.stringify(leadScore, null, 2));

console.log('\n--- STEP 3: BOOKING DECISION ---');
if (leadScore.score >= 7 && leadScore.action === 'book_now') {
  console.log(`✅ Lead score ${leadScore.score}/10 meets threshold. Proceeding with booking...`);
  
  console.log('\n--- STEP 4: BOOKING CONFIRMATION ---');
  const booking = simulateBooking(leadScore);
  console.log(JSON.stringify(booking, null, 2));
  
  console.log('\n--- FINAL RESULT ---');
  console.log(`✅ BOOKING CONFIRMED`);
  console.log(`   Customer: ${leadScore.customer_name}`);
  console.log(`   Date: ${leadScore.requested_date}`);
  console.log(`   Time: ${leadScore.requested_time}`);
  console.log(`   Party Size: ${leadScore.party_size}`);
  console.log(`   Booking ID: ${booking.eventId}`);
  console.log(`   Lead Score: ${leadScore.score}/10`);
  console.log(`   Confidence: ${leadScore.confidence}`);
} else {
  console.log(`⚠️ Lead score ${leadScore.score}/10 below threshold. Action: ${leadScore.action}`);
}

console.log('\n' + '='.repeat(80));
console.log('SIMULATION COMPLETE');
console.log('='.repeat(80));
