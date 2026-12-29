import React, { useEffect, useState } from 'react';
import {
  LineChart, Line, BarChart, Bar, AreaChart, Area,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from 'recharts';
import { TrendingUp, Activity, AlertTriangle, AlertCircle, Loader2 } from 'lucide-react';
import { getAnalytics } from '../../services/api';

interface AnalyticsData {
  requests_per_minute: { time: string; requests: number }[];
  error_rate_trend: { date: string; rate: number }[];
  response_time_distribution: { range: string; count: number }[];
  top_apis: { name: string; requests: number; avgResponse: number; errorRate: number }[];
  summary: { avg_rpm: number; total_calls: number; success_rate: number; active_alerts: number };
}

export function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    getAnalytics()
      .then((res) => setData(res.data))
      .catch(() => setError('Failed to load analytics. Please verify the backend is running.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-[#6366F1] mr-2" />
        <span className="text-[#94A3B8]">Loading analytics...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center gap-2 p-4 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-xl text-[#EF4444]">
        <AlertCircle className="w-5 h-5 shrink-0" />
        <span>{error}</span>
      </div>
    );
  }

  if (!data) return null;

  const formatCalls = (n: number) => {
    if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`;
    if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
    return String(n);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">Analytics</h1>
        <p className="text-[#94A3B8]">Deep dive into recorded API performance metrics</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-[#94A3B8]">Avg Requests/Min</span>
            <TrendingUp className="w-4 h-4 text-[#22C55E]" />
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{data.summary.avg_rpm}</p>
          <p className="text-xs text-[#94A3B8] mt-1">Last 10 minutes</p>
        </div>

        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-[#94A3B8]">Total API Calls</span>
            <Activity className="w-4 h-4 text-[#6366F1]" />
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{formatCalls(data.summary.total_calls)}</p>
          <p className="text-xs text-[#94A3B8] mt-1">All recorded logs</p>
        </div>

        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-[#94A3B8]">Success Rate</span>
            <TrendingUp className="w-4 h-4 text-[#22C55E]" />
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{data.summary.success_rate}%</p>
          <p className="text-xs text-[#94A3B8] mt-1">HTTP &lt; 400 responses</p>
        </div>

        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-[#94A3B8]">Active Alerts</span>
            <AlertTriangle className="w-4 h-4 text-[#F59E0B]" />
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{data.summary.active_alerts}</p>
          <p className="text-xs text-[#94A3B8] mt-1">Your unresolved alerts</p>
        </div>
      </div>

      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Requests Per Minute</h2>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.requests_per_minute}>
              <defs>
                <linearGradient id="colorRequests" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366F1" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#6366F1" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
              <XAxis dataKey="time" stroke="#94A3B8" />
              <YAxis stroke="#94A3B8" />
              <Tooltip contentStyle={{ backgroundColor: '#1E293B', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#E2E8F0' }} />
              <Area type="monotone" dataKey="requests" stroke="#6366F1" strokeWidth={3} fillOpacity={1} fill="url(#colorRequests)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Error Rate Trend (8 days)</h2>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.error_rate_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                <XAxis dataKey="date" stroke="#94A3B8" />
                <YAxis stroke="#94A3B8" />
                <Tooltip contentStyle={{ backgroundColor: '#1E293B', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#E2E8F0' }} />
                <Legend />
                <Line type="monotone" dataKey="rate" stroke="#EF4444" strokeWidth={3} dot={{ fill: '#EF4444', r: 6 }} name="Error Rate %" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Response Time Distribution</h2>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.response_time_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                <XAxis dataKey="range" stroke="#94A3B8" />
                <YAxis stroke="#94A3B8" />
                <Tooltip contentStyle={{ backgroundColor: '#1E293B', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#E2E8F0' }} />
                <Bar dataKey="count" fill="#22C55E" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Top APIs Performance</h2>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-white/10">
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">API Name</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Total Requests</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Avg Response Time</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Error Rate</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Share</th>
              </tr>
            </thead>
            <tbody>
              {data.top_apis.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-6 text-center text-[#94A3B8]">No API analytics available yet.</td>
                </tr>
              ) : (
                data.top_apis.map((api, index) => (
                  <tr key={index} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                    <td className="py-4 px-4">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 bg-[#6366F1]/10 rounded-lg flex items-center justify-center">
                          <span className="text-[#6366F1] font-semibold">{index + 1}</span>
                        </div>
                        <span className="text-[#E2E8F0] font-medium">{api.name}</span>
                      </div>
                    </td>
                    <td className="py-4 px-4 text-[#E2E8F0]">{api.requests.toLocaleString()}</td>
                    <td className="py-4 px-4 text-[#E2E8F0]">{api.avgResponse}ms</td>
                    <td className="py-4 px-4">
                      <span className={`${api.errorRate < 2 ? 'text-[#22C55E]' : api.errorRate < 5 ? 'text-[#F59E0B]' : 'text-[#EF4444]'}`}>
                        {api.errorRate}%
                      </span>
                    </td>
                    <td className="py-4 px-4">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-2 bg-[#0F172A] rounded-full overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-[#22C55E] to-[#6366F1] rounded-full"
                            style={{ width: `${Math.min(100, (api.requests / (data.top_apis[0]?.requests || 1)) * 100)}%` }}
                          />
                        </div>
                        <span className="text-xs text-[#94A3B8]">
                          {Math.min(100, Math.round((api.requests / (data.top_apis[0]?.requests || 1)) * 100))}%
                        </span>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
