import { NextRequest, NextResponse } from 'next/server';

export async function GET() {
  return NextResponse.json({
    status: 'Swarm Hub API active',
    agents: ['ARIA', 'NOVA', 'ECHO', 'Analytics'],
    timestamp: new Date().toISOString()
  });
}

export async function POST(req: NextRequest) {
  const authHeader = req.headers.get('authorization');
  
  if (authHeader !== `Bearer ${process.env.PHANTOM_API_KEY}`) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const body = await req.json();
  const { client_id, event_type, outcome, nps, revenue, metadata } = body;

  console.log(`[Swarm] Event: ${event_type} | Client: ${client_id} | Outcome: ${outcome}`);

  return NextResponse.json({
    success: true,
    logged: true,
    event: {
      client_id,
      event_type,
      outcome,
      nps,
      revenue,
      metadata,
      timestamp: new Date().toISOString()
    }
  });
}
