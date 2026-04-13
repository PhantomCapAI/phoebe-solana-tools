#!/usr/bin/env node
const { Client } = require('pg');
const fs = require('fs');

const DATABASE_URL = process.env.DATABASE_URL;
if (!DATABASE_URL) { console.error('DATABASE_URL not set'); process.exit(1); }

async function runSchema() {
  const client = new Client({
    connectionString: DATABASE_URL,
    ssl: { rejectUnauthorized: false }
  });

  try {
    console.log('📡 Connecting to Neon Postgres...');
    await client.connect();
    
    console.log('📄 Reading schema.sql...');
    const schema = fs.readFileSync('db/schema.sql', 'utf8');
    
    console.log('🔨 Executing schema...');
    await client.query(schema);
    
    console.log('✅ Schema executed successfully\n');
    
    console.log('📋 Listing all tables...');
    const tablesResult = await client.query(`
      SELECT table_name 
      FROM information_schema.tables 
      WHERE table_schema = 'public' 
      ORDER BY table_name;
    `);
    
    console.log(`\n✅ Found ${tablesResult.rows.length} tables:`);
    tablesResult.rows.forEach(row => {
      console.log(`   • ${row.table_name}`);
    });
    
    console.log('\n🔍 Verifying key tables exist...');
    const requiredTables = ['clients', 'leads', 'outreach_emails', 'agent_jobs', 'revenue', 'daily_mrr_snapshots'];
    
    for (const table of requiredTables) {
      const result = await client.query(`SELECT to_regclass('public.${table}')`);
      if (result.rows[0].to_regclass) {
        console.log(`   ✅ ${table}`);
      } else {
        console.log(`   ❌ ${table} MISSING`);
      }
    }
    
  } catch (error) {
    console.error('❌ Error:', error.message);
    process.exit(1);
  } finally {
    await client.end();
    console.log('\n✅ Database connection closed');
  }
}

runSchema();
