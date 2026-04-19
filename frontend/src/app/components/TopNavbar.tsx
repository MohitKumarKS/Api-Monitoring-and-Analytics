import React, { useEffect, useState } from 'react';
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
  const [userName, setUserName] = useState('User');
  const [threatLevel, setThreatLevel] = useState<ThreatLevel>('LOW');
  const [avgRisk, setAvgRisk] = useState(0);

  useEffect(() => {
    try {
      const stored = localStorage.getItem('user');
      if (stored) setUserName(JSON.parse(stored).name || 'User');
    } catch {}

    // Poll threat level every 30s
    const fetchThreat = () => {
      getDashboard()
        .then((res) => {
          setThreatLevel((res.data.threat_level as ThreatLevel) || 'LOW');
          setAvgRisk(res.data.avg_risk_score || 0);
        })
        .catch(() => {});
    };

    fetchThreat();
    const interval = setInterval(fetchThreat, 30000);
    return () => clearInterval(interval);
  }, []);

  const threat = THREAT_CONFIG[threatLevel];

  return (
    <div className="h-16 bg-[#1E293B]/80 backdrop-blur-lg border-b border-white/10 flex items-center justify-between px-6 sticky top-0 z-10">
      <div className="flex-1 max-w-xl">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-[#94A3B8]" />
          <input
            type="text"
            placeholder="Search endpoints, logs, APIs..."
            className="w-full pl-10 pr-4 py-2 bg-[#0F172A] border border-white/10 rounded-lg text-[#E2E8F0] placeholder-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#6366F1] focus:border-transparent transition-all"
          />
        </div>
      </div>

      <div className="flex items-center gap-4">
        {/* Live Threat Indicator */}
        <div className={`flex items-center gap-2 px-3 py-1.5 border rounded-full transition-all ${threat.classes}`}>
          {threat.icon}
          <span className="text-sm font-medium">{threat.label}</span>
          <span className="text-xs opacity-70">· Risk {avgRisk.toFixed(0)}</span>
        </div>

        <button className="relative p-2 hover:bg-white/5 rounded-lg transition-all">
          <Bell className="w-5 h-5 text-[#94A3B8]" />
          <span className="absolute top-1 right-1 w-2 h-2 bg-[#EF4444] rounded-full ring-2 ring-[#1E293B]" />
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
