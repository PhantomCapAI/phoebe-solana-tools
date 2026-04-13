#!/usr/bin/env node
// Verify phantom-worker is processing jobs
const { createClient } = require('redis');
const axios = require('axios');

const REDIS_URL = process.env.REDIS_URL;
if (!REDIS_URL) { console.error('REDIS_URL not set'); process.exit(1); }
const API_URL = process.argv[2] || 'http://localhost:8000';

async function verifyWorker() {
  console.log('🔍 Verifying phantom-worker deployment...\n');
  
  // Check API health
  console.log('1️⃣  Testing API health...');
  try {
    const health = await axios.get(`${API_URL}/health`);
    console.log('   ✅ API responding:', health.data.status);
  } catch (error) {
    console.error('   ❌ API not reachable:', error.message);
    process.exit(1);
  }
  
  // Check Redis queue
  console.log('\n2️⃣  Checking Redis job queue...');
  const redis = createClient({ url: REDIS_URL });
  await redis.connect();
  
  const queueLength = await redis.lLen('phantom_economy:jobs');
  console.log(`   📋 Jobs in queue: ${queueLength}`);
  
  if (queueLength === 0) {
    console.log('   ℹ️  Queue is empty (worker may have processed all jobs)');
  }
  
  // Check processing queue
  const processingLength = await redis.lLen('phantom_economy:processing');
  console.log(`   ⚙️  Jobs processing: ${processingLength}`);
  
  // Push a test job
  console.log('\n3️⃣  Pushing test job to queue...');
  const testJob = JSON.stringify({
    type: 'test',
    data: { test: true, timestamp: new Date().toISOString() }
  });
  await redis.lPush('phantom_economy:jobs', testJob);
  console.log('   ✅ Test job queued');
  
  // Wait and check if job was processed
  console.log('\n4️⃣  Waiting 5 seconds for worker to process...');
  await new Promise(resolve => setTimeout(resolve, 5000));
  
  const newQueueLength = await redis.lLen('phantom_economy:jobs');
  
  if (newQueueLength < queueLength + 1) {
    console.log('   ✅ WORKER IS PROCESSING JOBS');
    console.log(`   📊 Queue went from ${queueLength + 1} → ${newQueueLength}`);
  } else {
    console.log('   ⚠️  Worker may not be running');
    console.log('   📊 Queue unchanged (still has test job)');
    console.log('\n   Check worker logs in Zeabur dashboard');
  }
  
  await redis.quit();
  
  console.log('\n✅ Verification complete');
}

verifyWorker().catch(console.error);
