import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, Bell, User, ShieldAlert, ShieldCheck, ShieldX } from 'lucide-react';
import { getDashboard } from '../../services/api';

type ThreatLevel = 'LOW' | 'MEDIUM' | 'HIGH';

const THREAT_CONFIG: Record<ThreatLevel, { label: string; icon: React.ReactNode; classes: string }> = {
  LOW: {
    label: 'System Stable',
    icon: <ShieldCheck className="w-4 h-4" />,
    classes: 'bg-[#22C55E]/10 border-[#22C55E]/30 text-[#22C55E]',
  },
  MEDIUM: {
    label: 'Moderate Risk',
    icon: <ShieldAlert className="w-4 h-4" />,
    classes: 'bg-[#F59E0B]/10 border-[#F59E0B]/30 text-[#F59E0B]',
  },
  HIGH: {
    label: 'High Threat',
    icon: <ShieldX className="w-4 h-4" />,
    classes: 'bg-[#EF4444]/10 border-[#EF4444]/30 text-[#EF4444]',
  },
};

export function TopNavbar() {
  const navigate = useNavigate();
  const [userName, setUserName] = useState('User');
  const [threatLevel, setThreatLevel] = useState<ThreatLevel>('LOW');
  const [avgRisk, setAvgRisk] = useState(0);
  const [activeAlerts, setActiveAlerts] = useState(0);
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    try {
      const stored = localStorage.getItem('user');
      if (stored) setUserName(JSON.parse(stored).name || 'User');
    } catch {
      // ignore malformed localStorage
    }

    const fetchStatus = () => {
      getDashboard()
        .then((res) => {
          setThreatLevel((res.data.threat_level as ThreatLevel) || 'LOW');
          setAvgRisk(res.data.avg_risk_score || 0);
          setActiveAlerts(res.data.active_alerts || 0);
        })
        .catch(() => {
          // handled silently in navbar indicator
        });
    };

    fetchStatus();
    const interval = setInterval(fetchStatus, 30000);
    return () => clearInterval(interval);
  }, []);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    navigate(q ? `/logs?search=${encodeURIComponent(q)}` : '/logs');
  };

  const threat = THREAT_CONFIG[threatLevel];

  return (
    <div className="h-16 bg-[#1E293B]/80 backdrop-blur-lg border-b border-white/10 flex items-center justify-between px-6 sticky top-0 z-10">
      <form onSubmit={handleSearchSubmit} className="flex-1 max-w-xl">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-[#94A3B8]" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search logs by endpoint or IP (Enter)..."
            className="w-full pl-10 pr-4 py-2 bg-[#0F172A] border border-white/10 rounded-lg text-[#E2E8F0] placeholder-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#6366F1] focus:border-transparent transition-all"
          />
        </div>
      </form>

      <div className="flex items-center gap-4">
        <div className={`flex items-center gap-2 px-3 py-1.5 border rounded-full transition-all ${threat.classes}`}>
          {threat.icon}
          <span className="text-sm font-medium">{threat.label}</span>
          <span className="text-xs opacity-70">· Risk {avgRisk.toFixed(0)}</span>
        </div>

        <button
          onClick={() => navigate('/alerts')}
          title={activeAlerts > 0 ? `${activeAlerts} active alert(s)` : 'No active alerts'}
          className="relative p-2 hover:bg-white/5 rounded-lg transition-all"
        >
          <Bell className="w-5 h-5 text-[#94A3B8]" />
          {activeAlerts > 0 && (
            <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 bg-[#EF4444] text-white text-[10px] font-semibold rounded-full flex items-center justify-center">
              {activeAlerts > 99 ? '99+' : activeAlerts}
            </span>
          )}
        </button>

        <div className="flex items-center gap-3 pl-4 border-l border-white/10">
          <div className="text-right">
            <p className="text-sm text-[#E2E8F0]">{userName}</p>
            <p className="text-xs text-[#94A3B8]">Developer</p>
          </div>
          <div className="w-10 h-10 bg-gradient-to-br from-[#6366F1] to-[#8B5CF6] rounded-full flex items-center justify-center">
            <User className="w-5 h-5 text-white" />
          </div>
        </div>
      </div>
    </div>
  );
}
