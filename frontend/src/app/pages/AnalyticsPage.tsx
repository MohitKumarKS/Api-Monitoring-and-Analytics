import React, { useEffect, useState } from 'react';
import {
  LineChart, Line, BarChart, Bar, AreaChart, Area,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from 'recharts';
import { TrendingUp, Activity, AlertTriangle, AlertCircle, Loader2, Gauge } from 'lucide-react';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Switch } from '../components/ui/switch';
import { getAnalytics, getAPIs } from '../../services/api';

interface APIItem { id: number; name: string }

interface AnalyticsData {
  requests_per_minute: { time: string; requests: number }[];
  error_rate_trend: { date: string; rate: number }[];
  response_time_distribution: { range: string; count: number }[];
  top_apis: {
    api_id: number;
    name: string;
    requests: number;
    avgResponse: number;
    errorRate: number;
    availability: number | null;
    healthChecks: number;
  }[];
  latency_percentiles: { p50: number; p95: number; p99: number };
  data_breakdown: { live_count: number; simulated_count: number };
  summary: { avg_rpm: number; total_calls: number; success_rate: number; active_alerts: number };
}

export function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [apis, setApis] = useState<APIItem[]>([]);
  const [timeRange, setTimeRange] = useState<'1h' | '24h' | '7d' | '30d'>('7d');
  const [includeSimulated, setIncludeSimulated] = useState(true);
  const [selectedApiId, setSelectedApiId] = useState<string>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    getAPIs().then((res) => setApis(res.data)).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    setError('');
    getAnalytics({
      time_range: timeRange,
      include_simulated: includeSimulated,
      api_id: selectedApiId !== 'all' ? Number(selectedApiId) : undefined,
    })
      .then((res) => setData(res.data))
      .catch(() => setError('Failed to load analytics. Please verify the backend is running.'))
      .finally(() => setLoading(false));
  }, [timeRange, includeSimulated, selectedApiId]);

  const formatCalls = (n: number) => {
    if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`;
    if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
    return String(n);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">Analytics</h1>
          <p className="text-[#94A3B8]">Latency percentiles, availability probes, and traffic trends</p>
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-3 bg-[#1E293B] border border-white/10 rounded-xl px-4 py-2.5">
          <Select value={timeRange} onValueChange={(v) => setTimeRange(v as '1h' | '24h' | '7d' | '30d')}>
            <SelectTrigger className="w-28 bg-[#0F172A] border-white/10 text-[#E2E8F0]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="bg-[#1E293B] border-white/10">
              <SelectItem value="1h">Last 1h</SelectItem>
              <SelectItem value="24h">Last 24h</SelectItem>
              <SelectItem value="7d">Last 7d</SelectItem>
              <SelectItem value="30d">Last 30d</SelectItem>
            </SelectContent>
          </Select>

          <Select value={selectedApiId} onValueChange={setSelectedApiId}>
            <SelectTrigger className="w-44 bg-[#0F172A] border-white/10 text-[#E2E8F0]">
              <SelectValue placeholder="All APIs" />
            </SelectTrigger>
            <SelectContent className="bg-[#1E293B] border-white/10">
              <SelectItem value="all">All APIs</SelectItem>
              {apis.map((a) => (
                <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>

          <label className="flex items-center gap-2 text-xs text-[#E2E8F0] whitespace-nowrap pl-3 border-l border-white/10 cursor-pointer">
            <Switch checked={!includeSimulated} onCheckedChange={(liveOnly) => setIncludeSimulated(!liveOnly)} />
            <span>Live only</span>
          </label>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <Loader2 className="w-6 h-6 animate-spin text-[#6366F1] mr-2" />
          <span className="text-[#94A3B8]">Loading analytics...</span>
        </div>
      ) : error ? (
        <div className="flex items-center gap-2 p-4 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-xl text-[#EF4444]">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      ) : data ? (
        <>
          {/* Live vs Demo Breakdown Banner */}
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span className="px-2.5 py-1 rounded-full bg-[#22C55E]/10 border border-[#22C55E]/30 text-[#22C55E]">
              Live measured: {data.data_breakdown.live_count.toLocaleString()}
            </span>
            <span className="px-2.5 py-1 rounded-full bg-[#F59E0B]/10 border border-[#F59E0B]/30 text-[#F59E0B]">
              Synthetic demo: {data.data_breakdown.simulated_count.toLocaleString()}
            </span>
            <span className="text-[#94A3B8]">
              Showing {includeSimulated ? 'live + demo traffic' : 'live measured traffic only'} ({timeRange})
            </span>
          </div>

          {/* Summary KPIs */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
            <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-[#94A3B8]">Avg Requests/Min</span>
                <TrendingUp className="w-4 h-4 text-[#22C55E]" />
              </div>
              <p className="text-2xl font-semibold text-[#E2E8F0]">{data.summary.avg_rpm}</p>
              <p className="text-xs text-[#94A3B8] mt-1">Last 10 minutes</p>
            </div>

            <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-[#94A3B8]">Total API Calls</span>
                <Activity className="w-4 h-4 text-[#6366F1]" />
              </div>
              <p className="text-2xl font-semibold text-[#E2E8F0]">{formatCalls(data.summary.total_calls)}</p>
              <p className="text-xs text-[#94A3B8] mt-1">Selected window ({timeRange})</p>
            </div>

            <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-[#94A3B8]">Success Rate</span>
                <TrendingUp className="w-4 h-4 text-[#22C55E]" />
              </div>
              <p className="text-2xl font-semibold text-[#E2E8F0]">{data.summary.success_rate}%</p>
              <p className="text-xs text-[#94A3B8] mt-1">HTTP &lt; 400 responses</p>
            </div>

            <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-[#94A3B8]">Active Alerts</span>
                <AlertTriangle className="w-4 h-4 text-[#F59E0B]" />
              </div>
              <p className="text-2xl font-semibold text-[#E2E8F0]">{data.summary.active_alerts}</p>
              <p className="text-xs text-[#94A3B8] mt-1">Your unresolved alerts</p>
            </div>
          </div>

          {/* Latency Percentiles */}
          <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
            <div className="flex items-center gap-2 mb-4">
              <Gauge className="w-5 h-5 text-[#6366F1]" />
              <h2 className="text-lg font-semibold text-[#E2E8F0]">Latency Percentiles ({timeRange})</h2>
            </div>
            <div className="grid grid-cols-3 gap-4">
              {[
                { label: 'p50 (Median)', value: data.latency_percentiles.p50, color: '#22C55E' },
                { label: 'p95', value: data.latency_percentiles.p95, color: '#F59E0B' },
                { label: 'p99 (Tail)', value: data.latency_percentiles.p99, color: '#EF4444' },
              ].map((p) => (
                <div key={p.label} className="bg-[#0F172A] rounded-lg p-4 border border-white/10">
                  <span className="text-xs text-[#94A3B8] block mb-1">{p.label}</span>
                  <span className="text-2xl font-semibold" style={{ color: p.color }}>{p.value}ms</span>
                </div>
              ))}
            </div>
          </div>

          {/* Requests Per Minute */}
          <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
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
            <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
              <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Error Rate Trend ({timeRange})</h2>
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.error_rate_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                    <XAxis dataKey="date" stroke="#94A3B8" />
                    <YAxis stroke="#94A3B8" />
                    <Tooltip contentStyle={{ backgroundColor: '#1E293B', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#E2E8F0' }} />
                    <Legend />
                    <Line type="monotone" dataKey="rate" stroke="#EF4444" strokeWidth={3} dot={{ fill: '#EF4444', r: 5 }} name="Error Rate %" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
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

          <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
            <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Top APIs Performance &amp; Probe Availability</h2>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-white/10">
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">API Name</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Requests</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Avg Latency</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Error Rate</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Availability (Probes)</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Share</th>
                  </tr>
                </thead>
                <tbody>
                  {data.top_apis.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-[#94A3B8]">No API analytics available for this filter.</td>
                    </tr>
                  ) : (
                    data.top_apis.map((api, index) => (
                      <tr key={api.api_id} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                        <td className="py-4 px-4">
                          <div className="flex items-center gap-3">
                            <div className="w-9 h-9 bg-[#6366F1]/10 rounded-lg flex items-center justify-center">
                              <span className="text-[#6366F1] font-semibold text-sm">{index + 1}</span>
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
                        <td className="py-4 px-4 text-sm">
                          {api.availability !== null ? (
                            <span className={api.availability >= 99 ? 'text-[#22C55E]' : api.availability >= 90 ? 'text-[#F59E0B]' : 'text-[#EF4444]'}>
                              {api.availability}% <span className="text-xs text-[#94A3B8]">({api.healthChecks})</span>
                            </span>
                          ) : (
                            <span className="text-[#94A3B8]">—</span>
                          )}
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
        </>
      ) : null}
    </div>
  );
}
