import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, AlertTriangle, CheckCircle, Info, Clock, Loader2, AlertCircle } from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../components/ui/dialog';
import { getAlerts, resolveAlert } from '../../services/api';

interface AlertItem {
  id: number;
  user_id: number;
  api_id?: number | null;
  ip_address?: string | null;
  type: string;
  title: string;
  message: string;
  severity: string;
  status: string;
  created_at: string;
}

interface AlertStats {
  critical: number;
  warnings: number;
  resolved: number;
  info: number;
}

export function AlertsPage() {
  const navigate = useNavigate();
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [stats, setStats] = useState<AlertStats>({ critical: 0, warnings: 0, resolved: 0, info: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedAlert, setSelectedAlert] = useState<AlertItem | null>(null);

  const fetchAlerts = async () => {
    setError('');
    try {
      const res = await getAlerts();
      setAlerts(res.data.alerts);
      setStats(res.data.stats);
    } catch {
      setError('Failed to load alerts. Please verify the backend is running.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, []);

  const handleResolve = async (id: number) => {
    setError('');
    try {
      await resolveAlert(id);
      if (selectedAlert?.id === id) setSelectedAlert(null);
      await fetchAlerts();
    } catch {
      setError('Failed to resolve alert.');
    }
  };

  const getAlertIcon = (type: string) => {
    switch (type) {
      case 'error': return <AlertTriangle className="w-5 h-5 text-[#EF4444]" />;
      case 'warning': return <Clock className="w-5 h-5 text-[#F59E0B]" />;
      case 'success': return <CheckCircle className="w-5 h-5 text-[#22C55E]" />;
      default: return <Info className="w-5 h-5 text-[#6366F1]" />;
    }
  };

  const getAlertBg = (type: string) => {
    switch (type) {
      case 'error': return 'bg-[#EF4444]/10 border-[#EF4444]/30';
      case 'warning': return 'bg-[#F59E0B]/10 border-[#F59E0B]/30';
      case 'success': return 'bg-[#22C55E]/10 border-[#22C55E]/30';
      default: return 'bg-[#6366F1]/10 border-[#6366F1]/30';
    }
  };

  const formatTime = (ts: string) => {
    const diff = Date.now() - new Date(ts).getTime();
    const mins = Math.max(0, Math.floor(diff / 60000));
    if (mins < 60) return `${mins} minute${mins !== 1 ? 's' : ''} ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs} hour${hrs !== 1 ? 's' : ''} ago`;
    return `${Math.floor(hrs / 24)} day(s) ago`;
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">Alerts</h1>
          <p className="text-[#94A3B8]">Monitor and manage your account alerts</p>
        </div>
        <button
          onClick={() => navigate('/settings')}
          className="flex items-center gap-2 px-4 py-2 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all shadow-lg shadow-[#6366F1]/30"
        >
          <Bell className="w-5 h-5" />
          Configure Alerts
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg text-[#EF4444] text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
          <div className="flex items-center gap-3 mb-2">
            <div className="p-2 rounded-lg bg-[#EF4444]/10">
              <AlertTriangle className="w-5 h-5 text-[#EF4444]" />
            </div>
            <span className="text-sm text-[#94A3B8]">Critical</span>
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{stats.critical}</p>
        </div>
        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
          <div className="flex items-center gap-3 mb-2">
            <div className="p-2 rounded-lg bg-[#F59E0B]/10">
              <Clock className="w-5 h-5 text-[#F59E0B]" />
            </div>
            <span className="text-sm text-[#94A3B8]">Warnings</span>
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{stats.warnings}</p>
        </div>
        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
          <div className="flex items-center gap-3 mb-2">
            <div className="p-2 rounded-lg bg-[#22C55E]/10">
              <CheckCircle className="w-5 h-5 text-[#22C55E]" />
            </div>
            <span className="text-sm text-[#94A3B8]">Resolved</span>
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{stats.resolved}</p>
        </div>
        <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
          <div className="flex items-center gap-3 mb-2">
            <div className="p-2 rounded-lg bg-[#6366F1]/10">
              <Info className="w-5 h-5 text-[#6366F1]" />
            </div>
            <span className="text-sm text-[#94A3B8]">Info</span>
          </div>
          <p className="text-2xl font-semibold text-[#E2E8F0]">{stats.info}</p>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-32 text-[#94A3B8]">
          <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading alerts...
        </div>
      ) : (
        <div className="space-y-4">
          {alerts.length === 0 ? (
            <div className="bg-[#1E293B] rounded-xl p-8 border border-white/10 text-center text-[#94A3B8]">
              No alerts at this time.
            </div>
          ) : (
            alerts.map((alert) => (
              <div
                key={alert.id}
                className={`bg-[#1E293B] rounded-xl p-6 border backdrop-blur-lg ${getAlertBg(alert.type)}`}
              >
                <div className="flex items-start gap-4">
                  <div className="mt-1">{getAlertIcon(alert.type)}</div>
                  <div className="flex-1">
                    <div className="flex items-start justify-between mb-2">
                      <h3 className="text-lg font-semibold text-[#E2E8F0]">{alert.title}</h3>
                      <span className="text-sm text-[#94A3B8]">{formatTime(alert.created_at)}</span>
                    </div>
                    <p className="text-[#94A3B8] mb-4">{alert.message}</p>
                    <div className="flex gap-3">
                      <button
                        onClick={() => setSelectedAlert(alert)}
                        className="px-4 py-2 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all text-sm"
                      >
                        View Details
                      </button>
                      {alert.status !== 'resolved' ? (
                        <button
                          onClick={() => handleResolve(alert.id)}
                          className="px-4 py-2 bg-white/5 text-[#E2E8F0] border border-white/10 rounded-lg hover:bg-white/10 transition-all text-sm"
                        >
                          Mark as Resolved
                        </button>
                      ) : (
                        <span className="px-4 py-2 text-[#22C55E] text-sm flex items-center gap-1">
                          <CheckCircle className="w-4 h-4" /> Resolved
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      <Dialog open={!!selectedAlert} onOpenChange={(open) => { if (!open) setSelectedAlert(null); }}>
        <DialogContent className="bg-[#1E293B] border-white/10">
          <DialogHeader>
            <DialogTitle className="text-[#E2E8F0]">{selectedAlert?.title}</DialogTitle>
          </DialogHeader>
          {selectedAlert && (
            <div className="space-y-3 text-sm mt-2">
              <p className="text-[#E2E8F0]">{selectedAlert.message}</p>
              <div className="grid grid-cols-2 gap-3 p-4 bg-[#0F172A] rounded-lg border border-white/10">
                <div>
                  <span className="text-[#94A3B8] block text-xs">Alert ID</span>
                  <span className="text-[#E2E8F0] font-mono">#{selectedAlert.id}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8] block text-xs">Status</span>
                  <span className="text-[#E2E8F0] capitalize">{selectedAlert.status}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8] block text-xs">Severity</span>
                  <span className="text-[#E2E8F0] capitalize">{selectedAlert.severity}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8] block text-xs">Source IP</span>
                  <span className="text-[#E2E8F0] font-mono">{selectedAlert.ip_address || '—'}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8] block text-xs">API ID</span>
                  <span className="text-[#E2E8F0] font-mono">{selectedAlert.api_id ?? '—'}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8] block text-xs">Created At</span>
                  <span className="text-[#E2E8F0]">{new Date(selectedAlert.created_at).toLocaleString()}</span>
                </div>
              </div>
              {selectedAlert.status !== 'resolved' && (
                <button
                  onClick={() => handleResolve(selectedAlert.id)}
                  className="w-full py-2 bg-[#22C55E] text-[#0F172A] font-semibold rounded-lg hover:bg-[#16A34A] transition-all"
                >
                  Mark as Resolved
                </button>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
