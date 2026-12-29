import React, { useEffect, useState, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Search, Download, Zap, Shield, Loader2, CheckCircle, XCircle, AlertTriangle, AlertCircle } from 'lucide-react';
import { StatusBadge } from '../components/StatusBadge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { getLogs, exportLogsUrl, getProtectedApiDemo } from '../../services/api';

interface LogItem {
  id: number; timestamp: string; endpoint: string; method: string;
  status_code: number; response_time: number; region: string;
  ip_address: string; risk_score: number; risk_reason: string;
  is_simulated?: boolean; source?: string;
}

interface DemoResult {
  status: 'ALLOWED' | 'WARNING' | 'BLOCKED';
  message: string;
  risk_score: number;
  risk_reason: string;
  response_time_ms?: number;
  tip: string;
}

export function LogsPage() {
  const [searchParams] = useSearchParams();
  const initialSearch = searchParams.get('search') || '';
  const apiIdParam = searchParams.get('api_id');
  const apiIdFilter = apiIdParam ? Number(apiIdParam) : undefined;

  const [searchQuery, setSearchQuery] = useState(initialSearch);
  const [methodFilter, setMethodFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [logs, setLogs] = useState<LogItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [exporting, setExporting] = useState(false);
  const [demoResult, setDemoResult] = useState<DemoResult | null>(null);
  const [demoError, setDemoError] = useState('');
  const [demoLoading, setDemoLoading] = useState(false);
  const PAGE_SIZE = 20;

  useEffect(() => {
    setSearchQuery(searchParams.get('search') || '');
    setPage(1);
  }, [searchParams]);

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await getLogs({
        search: searchQuery || undefined,
        method: methodFilter !== 'all' ? methodFilter : undefined,
        status_group: statusFilter !== 'all' ? statusFilter : undefined,
        api_id: Number.isFinite(apiIdFilter) ? apiIdFilter : undefined,
        page,
        page_size: PAGE_SIZE,
      });
      setLogs(res.data.logs);
      setTotal(res.data.total);
    } catch {
      setError('Failed to load logs. Please verify the backend is running.');
    } finally {
      setLoading(false);
    }
  }, [searchQuery, methodFilter, statusFilter, apiIdFilter, page]);

  useEffect(() => {
    const t = setTimeout(fetchLogs, 300);
    return () => clearTimeout(t);
  }, [fetchLogs]);

  const handleExport = async () => {
    setExporting(true);
    setError('');
    try {
      const { url, token } = exportLogsUrl({
        search: searchQuery || undefined,
        method: methodFilter !== 'all' ? methodFilter : undefined,
        status_group: statusFilter !== 'all' ? statusFilter : undefined,
        api_id: Number.isFinite(apiIdFilter) ? apiIdFilter : undefined,
      });
      const res = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) {
        throw new Error(`Export failed with status ${res.status}`);
      }
      const blob = await res.blob();
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = 'api_logs.csv';
      link.click();
      URL.revokeObjectURL(link.href);
    } catch {
      setError('CSV export failed. Please try again.');
    } finally {
      setExporting(false);
    }
  };

  const handleProtectedDemo = async () => {
    setDemoLoading(true);
    setDemoResult(null);
    setDemoError('');
    try {
      const res = await getProtectedApiDemo();
      setDemoResult(res.data);
    } catch (err: any) {
      if (err.response?.status === 429 && err.response?.data) {
        setDemoResult(err.response.data);
      } else {
        setDemoError(err.response?.data?.detail || 'Protected endpoint request failed.');
      }
    } finally {
      setDemoLoading(false);
      fetchLogs();
    }
  };

  const totalPages = Math.ceil(total / PAGE_SIZE);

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

  const getDemoStatusUI = () => {
    if (!demoResult) return null;
    const cfg = {
      ALLOWED: { icon: <CheckCircle className="w-5 h-5 text-[#22C55E]" />, cls: 'border-[#22C55E]/30 bg-[#22C55E]/10' },
      WARNING: { icon: <AlertTriangle className="w-5 h-5 text-[#F59E0B]" />, cls: 'border-[#F59E0B]/30 bg-[#F59E0B]/10' },
      BLOCKED: { icon: <XCircle className="w-5 h-5 text-[#EF4444]" />, cls: 'border-[#EF4444]/30 bg-[#EF4444]/10' },
    }[demoResult.status];
    return (
      <div className={`flex items-start gap-3 p-4 rounded-xl border ${cfg.cls}`}>
        <div className="mt-0.5">{cfg.icon}</div>
        <div>
          <p className="text-[#E2E8F0] font-semibold">{demoResult.status}: {demoResult.message}</p>
          <p className="text-sm text-[#94A3B8] mt-1">
            Risk Score: <span className={getRiskColor(demoResult.risk_score)}>{demoResult.risk_score.toFixed(0)}/100</span>
            {' · '}Reason: <span className="text-[#E2E8F0]">{demoResult.risk_reason}</span>
            {demoResult.response_time_ms !== undefined && (
              <>{' · '}Latency: <span className="text-[#E2E8F0]">{demoResult.response_time_ms}ms</span></>
            )}
          </p>
          <p className="text-xs text-[#94A3B8] mt-1 italic">{demoResult.tip}</p>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">Request Logs</h1>
          <p className="text-[#94A3B8]">
            View and export recorded API logs{apiIdFilter ? ` (filtered to API #${apiIdFilter})` : ''}
          </p>
        </div>
        <button
          onClick={handleExport}
          disabled={exporting}
          className="flex items-center gap-2 px-4 py-2 bg-[#1E293B] border border-white/10 text-[#E2E8F0] rounded-lg hover:bg-white/5 transition-all disabled:opacity-60"
        >
          {exporting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
          {exporting ? 'Exporting...' : 'Export CSV'}
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg text-[#EF4444] text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Rate Limiter Demo Panel */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-4">
          <Shield className="w-5 h-5 text-[#6366F1]" />
          <h2 className="text-lg font-semibold text-[#E2E8F0]">Smart Rate Limiter Demo</h2>
          <span className="text-xs text-[#94A3B8] bg-[#6366F1]/10 border border-[#6366F1]/30 px-2 py-0.5 rounded-full">
            Route-Level Limiter (Demo)
          </span>
        </div>
        <p className="text-sm text-[#94A3B8] mb-4">
          Hit the protected endpoint repeatedly to see the risk engine escalate: <span className="text-[#22C55E]">Allowed</span> → <span className="text-[#F59E0B]">Warning</span> → <span className="text-[#EF4444]">Blocked</span>.
          Latency is measured with <code className="text-[#E2E8F0]">perf_counter()</code>.
        </p>
        <div className="flex items-center gap-4">
          <button
            onClick={handleProtectedDemo}
            disabled={demoLoading}
            className="flex items-center gap-2 px-5 py-2.5 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all shadow-lg shadow-[#6366F1]/30 disabled:opacity-60 font-medium"
          >
            {demoLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
            {demoLoading ? 'Checking...' : 'Hit Protected API'}
          </button>
          <span className="text-xs text-[#94A3B8]">GET /logs/protected-api</span>
        </div>
        {demoError && (
          <div className="mt-4 flex items-center gap-2 p-3 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg text-[#EF4444] text-sm">
            <AlertCircle className="w-4 h-4 shrink-0" />
            {demoError}
          </div>
        )}
        {demoResult && <div className="mt-4">{getDemoStatusUI()}</div>}
      </div>

      {/* Filters */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-[#94A3B8]" />
            <input
              type="text"
              placeholder="Search by endpoint or IP..."
              value={searchQuery}
              onChange={(e) => { setSearchQuery(e.target.value); setPage(1); }}
              className="w-full pl-10 pr-4 py-3 bg-[#0F172A] border border-white/10 rounded-lg text-[#E2E8F0] placeholder-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#6366F1] focus:border-transparent transition-all"
            />
          </div>
          <Select value={methodFilter} onValueChange={(v) => { setMethodFilter(v); setPage(1); }}>
            <SelectTrigger className="w-40 bg-[#0F172A] border-white/10 text-[#E2E8F0]">
              <SelectValue placeholder="Method" />
            </SelectTrigger>
            <SelectContent className="bg-[#1E293B] border-white/10">
              <SelectItem value="all">All Methods</SelectItem>
              <SelectItem value="GET">GET</SelectItem>
              <SelectItem value="POST">POST</SelectItem>
              <SelectItem value="PUT">PUT</SelectItem>
              <SelectItem value="DELETE">DELETE</SelectItem>
            </SelectContent>
          </Select>
          <Select value={statusFilter} onValueChange={(v) => { setStatusFilter(v); setPage(1); }}>
            <SelectTrigger className="w-40 bg-[#0F172A] border-white/10 text-[#E2E8F0]">
              <SelectValue placeholder="Status" />
            </SelectTrigger>
            <SelectContent className="bg-[#1E293B] border-white/10">
              <SelectItem value="all">All Status</SelectItem>
              <SelectItem value="2xx">2xx Success</SelectItem>
              <SelectItem value="3xx">3xx Redirect</SelectItem>
              <SelectItem value="4xx">4xx Errors</SelectItem>
              <SelectItem value="5xx">5xx Errors</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Logs Table */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-4 mb-4 text-xs text-[#94A3B8]">
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-[#EF4444]/20 inline-block" /> High Risk (≥70)</span>
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-[#F59E0B]/20 inline-block" /> Medium Risk (30–69)</span>
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-[#22C55E]/20 inline-block" /> Safe (&lt;30)</span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-32 text-[#94A3B8]">
            <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading logs...
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-white/10">
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Timestamp</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Endpoint</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Method</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Status</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Response</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Region</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">IP Address</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Risk Score</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-[#94A3B8]">Risk Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="py-8 text-center text-[#94A3B8]">No logs found.</td>
                    </tr>
                  ) : (
                    logs.map((log) => (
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
                        <td className="py-3 px-4 text-sm text-[#94A3B8]">{log.region}</td>
                        <td className="py-3 px-4 text-sm text-[#94A3B8] font-mono">{log.ip_address}</td>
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

            <div className="flex items-center justify-between mt-6 pt-6 border-t border-white/10">
              <p className="text-sm text-[#94A3B8]">Showing {logs.length} of {total} logs</p>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                  className="px-4 py-2 bg-[#0F172A] border border-white/10 rounded-lg text-[#E2E8F0] hover:bg-white/5 transition-all disabled:opacity-40"
                >
                  Previous
                </button>
                <span className="px-4 py-2 text-[#94A3B8] text-sm">Page {page} of {totalPages || 1}</span>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page >= totalPages}
                  className="px-4 py-2 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
