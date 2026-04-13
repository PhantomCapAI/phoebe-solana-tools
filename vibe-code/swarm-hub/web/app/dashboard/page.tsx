import { auth } from "@clerk/nextjs/server";
import { redirect } from "next/navigation";

async function getMetrics() {
  try {
    const res = await fetch('https://phoebe-api.zeabur.app/stats', {
      headers: { Authorization: `Bearer ${process.env.PHANTOM_API_KEY || ''}` },
      cache: 'no-store'
    });
    return res.ok ? await res.json() : null;
  } catch {
    return null;
  }
}

export default async function SwarmDashboard() {
  const { userId } = await auth();
  if (!userId) redirect('/sign-in');

  const metrics = await getMetrics();

  const clients = [
    { name: 'Downtown Dental', vertical: 'dentist', calls: 47, booked: 38, reviews: 12, nps: 9.2, revenue: 5700, retainer: 1200 },
    { name: 'Premier Realty', vertical: 'real_estate', calls: 31, booked: 24, reviews: 8, nps: 8.7, revenue: 9600, retainer: 2000 },
    { name: 'Legacy Estate Planning', vertical: 'estate_planner', calls: 19, booked: 15, reviews: 6, nps: 9.5, revenue: 7500, retainer: 1500 },
  ];

  const totalRevenue = clients.reduce((a, c) => a + c.revenue, 0);
  const totalRetainers = clients.reduce((a, c) => a + c.retainer, 0);
  const totalROI = ((totalRevenue - totalRetainers) / totalRetainers * 100).toFixed(1);

  return (
    <div className="p-8 bg-black min-h-screen text-white space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">🌐 Swarm Hub — Client Dashboard</h1>
        <span className="text-zinc-400 text-sm">Powered by Phantom Capital</span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Active Clients</p>
          <p className="text-3xl font-bold text-green-400">{clients.length}</p>
        </div>
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Monthly Retainers</p>
          <p className="text-3xl font-bold text-blue-400">${totalRetainers.toLocaleString()}</p>
        </div>
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Revenue Attributed</p>
          <p className="text-3xl font-bold text-yellow-400">${totalRevenue.toLocaleString()}</p>
        </div>
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Avg Client ROI</p>
          <p className="text-3xl font-bold text-purple-400">{totalROI}%</p>
        </div>
      </div>

      <div className="space-y-4">
        {clients.map((client) => {
          const roi = ((client.revenue - client.retainer) / client.retainer * 100).toFixed(1);
          return (
            <div key={client.name} className="bg-zinc-900 border border-zinc-700 rounded p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-xl font-bold">{client.name}</h2>
                  <p className="text-zinc-400 text-sm capitalize">{client.vertical.replace('_', ' ')}</p>
                </div>
                <span className="text-green-400 font-bold text-lg">{roi}% ROI</span>
              </div>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                <div><p className="text-zinc-400 text-xs">Calls Handled</p><p className="text-white font-semibold">{client.calls}</p></div>
                <div><p className="text-zinc-400 text-xs">Booked</p><p className="text-green-400 font-semibold">{client.booked}</p></div>
                <div><p className="text-zinc-400 text-xs">Reviews</p><p className="text-yellow-400 font-semibold">{client.reviews}</p></div>
                <div><p className="text-zinc-400 text-xs">Avg NPS</p><p className="text-blue-400 font-semibold">{client.nps}/10</p></div>
                <div><p className="text-zinc-400 text-xs">Revenue</p><p className="text-purple-400 font-semibold">${client.revenue.toLocaleString()}</p></div>
              </div>
            </div>
          );
        })}
      </div>

      <div className="bg-zinc-900 border border-zinc-700 rounded p-6">
        <h2 className="text-xl font-bold mb-4">🤖 Agent Status</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[
            { name: 'ARIA', role: 'Voice AI', status: 'Active', color: 'green' },
            { name: 'NOVA', role: 'Automation', status: 'Active', color: 'blue' },
            { name: 'ECHO', role: 'Feedback', status: 'Active', color: 'yellow' },
          ].map(agent => (
            <div key={agent.name} className="flex items-center gap-3 p-3 bg-zinc-800 rounded">
              <div className={`w-3 h-3 rounded-full bg-${agent.color}-400`}></div>
              <div>
                <p className="font-bold">{agent.name}</p>
                <p className="text-zinc-400 text-xs">{agent.role} — {agent.status}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
