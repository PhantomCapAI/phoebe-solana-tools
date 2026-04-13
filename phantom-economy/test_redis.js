#!/usr/bin/env node
const { createClient } = require('redis');

const REDIS_URL = process.env.REDIS_URL;
if (!REDIS_URL) { console.error('REDIS_URL not set'); process.exit(1); }

async function testRedis() {
  console.log('📡 Connecting to Upstash Redis...');
  
  // Convert redis:// to rediss:// for TLS
  const redisUrlWithTLS = REDIS_URL.replace('redis://', 'rediss://');
  
  const client = createClient({
    url: redisUrlWithTLS
  });

  client.on('error', (err) => console.error('Redis Client Error', err));

  try {
    await client.connect();
    console.log('✅ Connected to Redis\n');
    
    // Test write
    console.log('✍️  Testing WRITE operation...');
    await client.set('phantom_economy:test', JSON.stringify({
      timestamp: new Date().toISOString(),
      message: 'Connection test from phantom-economy'
    }));
    console.log('   ✅ Write successful');
    
    // Test read
    console.log('\n📖 Testing READ operation...');
    const value = await client.get('phantom_economy:test');
    const parsed = JSON.parse(value);
    console.log('   ✅ Read successful');
    console.log('   📄 Data:', parsed);
    
    // Test delete
    console.log('\n🗑️  Testing DELETE operation...');
    await client.del('phantom_economy:test');
    console.log('   ✅ Delete successful');
    
    // Test queue operations (used by worker)
    console.log('\n📋 Testing QUEUE operations...');
    await client.lPush('phantom_economy:test_queue', 'job1', 'job2', 'job3');
    const queueLength = await client.lLen('phantom_economy:test_queue');
    console.log(`   ✅ Queue created with ${queueLength} items`);
    
    const job = await client.rPop('phantom_economy:test_queue');
    console.log(`   ✅ Popped job: ${job}`);
    
    await client.del('phantom_economy:test_queue');
    console.log('   ✅ Queue cleaned up');
    
    console.log('\n✅ ALL REDIS OPERATIONS VERIFIED');
    
  } catch (error) {
    console.error('❌ Redis test failed:', error.message);
    process.exit(1);
  } finally {
    await client.quit();
    console.log('✅ Redis connection closed');
  }
}

testRedis();
