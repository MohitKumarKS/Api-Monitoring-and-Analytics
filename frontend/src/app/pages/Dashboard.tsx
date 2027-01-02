import React, { useEffect, useState, useCallback } from 'react';
import { Activity, AlertCircle, Clock, Database, Zap, Loader2, Shield } from 'lucide-react';
import { MetricCard } from '../components/MetricCard';
import { StatusBadge } from '../components/StatusBadge';
import {
  LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import { getDashboard, getLogs, simulateTraffic } from '../../services/api';
import { Switch } from '../components/ui/switch';
import { useNavigate } from 'react-router-dom';

interface RiskyIP { ip: string; requests: number; risk: number }

interface DashboardData {
  total_requests: number;
  error_rate: number;
  avg_response_time: number;
  active_apis: number;
  active_alerts: number;
  threat_level: string;
  avg_risk_score: number;
  latency_percentiles?: { p50: number; p95: number; p99: number };
  data_breakdown?: { live_count: number; simulated_count: number };
  changes: {
    total_requests: number | null;
    error_rate: number | null;
    avg_response_time: number | null;
  };
  sparklines: {
    total_requests: number[];
    error_rate: number[];
    response_time: number[];
    active_apis: number[];
  };
  traffic_chart: { time: string; requests: number }[];
  status_distribution: { name: string; value: number; color: string }[];
  top_endpoints: { endpoint: string; requests: number }[];
  top_risky_ips: RiskyIP[];
}

interface RecentLog {
  id: number; timestamp: string; endpoint: string; method: string;
  status_code: number; response_time: number; region: string;
  risk_score: number; risk_reason: string; is_simulated?: boolean; source?: string;
}

export function Dashboard() {
  const navigate = useNavigate();
  const [data, setData] = useState<DashboardData | null>(null);
  const [recentLogs, setRecentLogs] = useState<RecentLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [simulating, setSimulating] = useState(false);
  const [simMsg, setSimMsg] = useState('');
  const [includeSimulated, setIncludeSimulated] = useState(true);

  const fetchAll = useCallback(async () => {
    setError('');
    try {
      const [dashRes, logsRes] = await Promise.all([
        getDashboard({ include_simulated: includeSimulated }),
        getLogs({ page: 1, page_size: 5 }),
      ]);
      setData(dashRes.data);
      setRecentLogs(logsRes.data.logs || []);
    } catch {
      setError('Failed to load dashboard metrics. Please verify the backend is running.');
    } finally {
      setLoading(false);
    }
  }, [includeSimulated]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const handleSimulate = async () => {
    setSimulating(true);
    setSimMsg('');
    try {
      const res = await simulateTraffic();
      setSimMsg(res.data.count > 0 ? `${res.data.count} demo logs generated` : res.data.message);
      await fetchAll();
    } catch {
      setSimMsg('Simulation failed');
    } finally {
      setSimulating(false);
      setTimeout(() => setSimMsg(''), 4000);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-[#6366F1] mr-2" />
        <span className="text-[#94A3B8] text-lg">Loading dashboard...</span>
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

  const formatNumber = (n: number) => {
    if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`;
    if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
    return String(n);
  };

  const getRiskRowClass = (score: number) => {
    if (score >= 70) return 'border-b border-white/5 bg-[#EF4444]/5 hover:bg-[#EF4444]/10 transition-colors';
    if (score >= 30) return 'border-b border-white/5 bg-[#F59E0B]/5 hover:bg-[#F59E0B]/10 transition-colors';
    return 'border-b border-white/5 hover:bg-white/5 transition-colors';
  };

  const getRiskColor = (score: number) => {
    if (score >= 70) return 'text-[#EF4444] font-semibold';
    if (score >= 30) return 'text-[#F59E0B] font-medium';
    return 'text-[#22C55E]';
  };

  const getRiskIpColor = (risk: number) => {
    if (risk >= 70) return '#EF4444';
    if (risk >= 30) return '#F59E0B';
    return '#22C55E';
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">Dashboard</h1>
          <p className="text-[#94A3B8]">API performance and traffic security overview (24h deltas)</p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <label className="flex items-center gap-2 text-xs text-[#E2E8F0] whitespace-nowrap bg-[#1E293B] border border-white/10 rounded-lg px-3 py-2 cursor-pointer">
            <Switch checked={!includeSimulated} onCheckedChange={(liveOnly) => setIncludeSimulated(!liveOnly)} />
            <span>Live only</span>
          </label>
          {simMsg && <span className="text-sm text-[#94A3B8] whitespace-nowrap">{simMsg}</span>}
          <button
            onClick={handleSimulate}
            disabled={simulating}
            className="flex items-center gap-2 px-4 py-2 whitespace-nowrap bg-[#F59E0B] text-[#0F172A] font-semibold rounded-lg hover:bg-[#D97706] transition-all shadow-lg shadow-[#F59E0B]/30 disabled:opacity-60"
          >
            {simulating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
            {simulating ? 'Generating...' : 'Simulate Demo Traffic'}
          </button>
        </div>
      </div>

      {/* Metric Cards (real backend-computed 24h deltas) */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <MetricCard
          title="Total Requests"
          value={formatNumber(data.total_requests)}
          change={data.changes?.total_requests}
          icon={Activity}
          data={data.sparklines.total_requests}
          iconColor="#6366F1"
        />
        <MetricCard
          title="Error Rate"
          value={`${data.error_rate}%`}
          change={data.changes?.error_rate}
          icon={AlertCircle}
          data={data.sparklines.error_rate}
          iconColor="#EF4444"
        />
        <MetricCard
          title="Avg Response Time"
          value={`${data.avg_response_time}ms`}
          change={data.changes?.avg_response_time}
          icon={Clock}
          data={data.sparklines.response_time}
          iconColor="#22C55E"
        />
        <MetricCard
          title="Registered APIs"
          value={String(data.active_apis)}
          change={null}
          icon={Database}
          data={data.sparklines.active_apis}
          iconColor="#F59E0B"
        />
      </div>

      {/* Traffic Chart */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">API Requests Over Time (Last 6h)</h2>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data.traffic_chart}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
              <XAxis dataKey="time" stroke="#94A3B8" />
              <YAxis stroke="#94A3B8" />
              <Tooltip contentStyle={{ backgroundColor: '#1E293B', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#E2E8F0' }} />
              <Legend />
              <Line type="monotone" dataKey="requests" stroke="#6366F1" strokeWidth={3}
                dot={{ fill: '#6366F1', r: 5 }} activeDot={{ r: 8 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Status Distribution + Top Endpoints */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Status Code Distribution</h2>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.status_distribution} cx="50%" cy="50%" labelLine={false}
                  label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(0)}%`}
                  outerRadius={100} dataKey="value">
                  {data.status_distribution.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: '#1E293B', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#E2E8F0' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
          <h2 className="text-xl font-semibold text-[#E2E8F0] mb-6">Top Endpoints</h2>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.top_endpoints} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                <XAxis type="number" stroke="#94A3B8" />
                <YAxis dataKey="endpoint" type="category" stroke="#94A3B8" width={130} tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#1E293B', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#E2E8F0' }} />
                <Bar dataKey="requests" fill="#6366F1" radius={[0, 8, 8, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Top Risky IPs */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-6">
          <Shield className="w-5 h-5 text-[#EF4444]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Top Risky IPs</h2>
          <span className="text-xs text-[#94A3B8] ml-auto">Ranked by avg risk score</span>
        </div>
        <div className="space-y-3">
          {data.top_risky_ips.length === 0 ? (
            <p className="text-[#94A3B8] text-sm">No IP traffic recorded yet.</p>
          ) : (
            data.top_risky_ips.map((item, i) => (
              <div key={item.ip} className="flex items-center gap-4 p-3 bg-[#0F172A] rounded-lg border border-white/5">
                <span className="text-[#94A3B8] text-sm w-5 text-center font-semibold">{i + 1}</span>
                <code className="text-[#E2E8F0] text-sm font-mono flex-1">{item.ip}</code>
                <span className="text-[#94A3B8] text-sm">{item.requests.toLocaleString()} reqs</span>
                <div className="flex items-center gap-2">
                  <div className="w-24 h-2 bg-[#1E293B] rounded-full overflow-hidden border border-white/10">
                    <div
                      className="h-full rounded-full transition-all"
                      style={{
                        width: `${Math.min(100, item.risk)}%`,
                        backgroundColor: getRiskIpColor(item.risk),
                      }}
                    />
                  </div>
                  <span className="text-sm font-semibold w-10 text-right" style={{ color: getRiskIpColor(item.risk) }}>
                    {item.risk.toFixed(0)}
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Recent Logs */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Recent API Logs</h2>
          <button
            onClick={() => navigate('/logs')}
            className="px-4 py-2 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all"
          >
            View All Logs
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-white/10">
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Timestamp</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Endpoint</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Method</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Status</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Response</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Risk</th>
                <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Reason</th>
              </tr>
            </thead>
            <tbody>
              {recentLogs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-[#94A3B8]">No logs recorded yet.</td>
                </tr>
              ) : (
                recentLogs.map((log) => (
                  <tr key={log.id} className={getRiskRowClass(log.risk_score)}>
                    <td className="py-3 px-4 text-sm text-[#E2E8F0]">{new Date(log.timestamp).toLocaleString()}</td>
                    <td className="py-3 px-4 text-sm text-[#E2E8F0] font-mono">
                      {log.endpoint}
                      {log.source === 'gateway' ? (
                        <span className="ml-2 px-1.5 py-0.5 text-[10px] rounded bg-[#22C55E]/20 text-[#22C55E]">GATEWAY</span>
                      ) : log.is_simulated ? (
                        <span className="ml-2 px-1.5 py-0.5 text-[10px] rounded bg-[#F59E0B]/20 text-[#F59E0B]">DEMO</span>
                      ) : log.source === 'protected_demo' ? (
                        <span className="ml-2 px-1.5 py-0.5 text-[10px] rounded bg-[#6366F1]/20 text-[#6366F1]">PROTECTED</span>
                      ) : null}
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-1 rounded text-xs font-medium ${
                        log.method === 'GET' ? 'bg-[#22C55E]/10 text-[#22C55E]' :
                        log.method === 'POST' ? 'bg-[#6366F1]/10 text-[#6366F1]' :
                        log.method === 'PUT' ? 'bg-[#F59E0B]/10 text-[#F59E0B]' :
                        'bg-[#EF4444]/10 text-[#EF4444]'
                      }`}>{log.method}</span>
                    </td>
                    <td className="py-3 px-4"><StatusBadge status={log.status_code} /></td>
                    <td className="py-3 px-4 text-sm text-[#E2E8F0]">{log.response_time}ms</td>
                    <td className={`py-3 px-4 text-sm ${getRiskColor(log.risk_score)}`}>
                      {log.risk_score.toFixed(0)}
                    </td>
                    <td className="py-3 px-4 text-sm text-[#94A3B8]">{log.risk_reason || 'Normal'}</td>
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
