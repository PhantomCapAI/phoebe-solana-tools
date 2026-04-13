"use client";
import { useState, useEffect } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

export default function EmpireDashboard() {
  const [stats, setStats] = useState<any>(null);

  useEffect(() => {
    fetch('https://phoebe-api.zeabur.app/stats', {
      headers: { Authorization: `Bearer ${process.env.NEXT_PUBLIC_PHANTOM_API_KEY || ''}` }
    }).then(r => r.json()).then(setStats).catch(() => {});
  }, []);

  const mockTrades = [
    { token: 'BONK', entry: 0.00001, exit: 0.000015, pnl: 0.5, status: 'closed' },
    { token: 'WIF', entry: 2.1, exit: 2.8, pnl: 1.2, status: 'closed' },
    { token: 'POPCAT', entry: 0.8, exit: null, pnl: null, status: 'open' },
  ];

  const mockPnL = [
    { day: 'Mon', pnl: 0 },
    { day: 'Tue', pnl: 0.5 },
    { day: 'Wed', pnl: 1.7 },
    { day: 'Thu', pnl: 1.2 },
    { day: 'Fri', pnl: 2.9 },
    { day: 'Sat', pnl: 4.1 },
    { day: 'Sun', pnl: 3.8 },
  ];

  return (
    <div className="p-8 bg-black min-h-screen text-white space-y-8">
      <h1 className="text-3xl font-bold">⚡ Empire Swarm Dashboard</h1>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Total PnL</p>
          <p className="text-3xl font-bold text-green-400">+4.1 SOL</p>
        </div>
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Active Positions</p>
          <p className="text-3xl font-bold text-blue-400">1</p>
        </div>
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Client Retainers</p>
          <p className="text-3xl font-bold text-yellow-400">${stats?.total_revenue?.toLocaleString() ?? '0'}</p>
        </div>
        <div className="bg-zinc-900 border border-zinc-700 rounded p-4">
          <p className="text-zinc-400 text-sm">Signals Today</p>
          <p className="text-3xl font-bold text-purple-400">7</p>
        </div>
      </div>

      <div className="bg-zinc-900 border border-zinc-700 rounded p-6">
        <h2 className="text-xl font-bold mb-4">PnL This Week (SOL)</h2>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={mockPnL}>
            <CartesianGrid strokeDasharray="3 3" stroke="#333" />
            <XAxis dataKey="day" stroke="#888" />
            <YAxis stroke="#888" />
            <Tooltip contentStyle={{ backgroundColor: "#111", border: "1px solid #333" }} />
            <Line type="monotone" dataKey="pnl" stroke="#4ade80" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="bg-zinc-900 border border-zinc-700 rounded p-6">
        <h2 className="text-xl font-bold mb-4">Trade Log</h2>
        <table className="w-full">
          <thead>
            <tr className="text-zinc-400 text-sm text-left">
              <th className="pb-2">Token</th>
              <th className="pb-2">Entry</th>
              <th className="pb-2">Exit</th>
              <th className="pb-2">PnL (SOL)</th>
              <th className="pb-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {mockTrades.map((t, i) => (
              <tr key={i} className="border-t border-zinc-800">
                <td className="py-3 font-bold">{t.token}</td>
                <td className="py-3 text-zinc-300">{t.entry}</td>
                <td className="py-3 text-zinc-300">{t.exit ?? '—'}</td>
                <td className={`py-3 font-bold ${t.pnl ? 'text-green-400' : 'text-zinc-500'}`}>
                  {t.pnl ? `+${t.pnl}` : '—'}
                </td>
                <td className="py-3">
                  <span className={`px-2 py-1 rounded text-xs ${t.status === 'open' ? 'bg-blue-900 text-blue-300' : 'bg-green-900 text-green-300'}`}>
                    {t.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="bg-zinc-900 border border-zinc-700 rounded p-6">
        <h2 className="text-xl font-bold mb-4">🤖 Agent Status</h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[
            { name: 'Orchestrator', status: 'Active', color: 'green' },
            { name: 'ARIA', status: 'Standby', color: 'yellow' },
            { name: 'NOVA', status: 'Active', color: 'green' },
            { name: 'Volume Monitor', status: 'Scanning', color: 'blue' },
          ].map(agent => (
            <div key={agent.name} className="flex items-center gap-3 p-3 bg-zinc-800 rounded">
              <div className={`w-3 h-3 rounded-full bg-${agent.color}-400`}></div>
              <div>
                <p className="font-bold text-sm">{agent.name}</p>
                <p className="text-zinc-400 text-xs">{agent.status}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}