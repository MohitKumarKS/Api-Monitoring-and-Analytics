import React from 'react';
import { TrendingUp, TrendingDown, LucideIcon } from 'lucide-react';
import { LineChart, Line, ResponsiveContainer } from 'recharts';

interface MetricCardProps {
  title: string;
  value: string;
  change: number | null | undefined;
  changeLabel?: string;
  icon: LucideIcon;
  data: number[];
  iconColor?: string;
}

export function MetricCard({
  title,
  value,
  change,
  changeLabel = '24h',
  icon: Icon,
  data,
  iconColor = '#6366F1',
}: MetricCardProps) {
  const hasChange = typeof change === 'number' && !Number.isNaN(change);
  const isPositive = hasChange && change >= 0;
  const chartData = data.map((v, index) => ({ value: v, index }));

  return (
    <div className="relative overflow-hidden rounded-xl bg-[#1E293B] p-6 backdrop-blur-lg border border-white/10 hover:border-[#6366F1]/50 transition-all duration-300 hover:shadow-lg hover:shadow-[#6366F1]/20">
      <div className="absolute inset-0 bg-gradient-to-br from-white/5 to-transparent pointer-events-none" />

      <div className="relative">
        <div className="flex items-center justify-between mb-4">
          <div className="p-3 rounded-lg bg-white/5 backdrop-blur-sm">
            <Icon className="w-6 h-6" style={{ color: iconColor }} />
          </div>
          {hasChange ? (
            <div
              className={`flex items-center gap-1 text-sm ${
                isPositive ? 'text-[#22C55E]' : 'text-[#EF4444]'
              }`}
              title={`Change vs previous ${changeLabel}`}
            >
              {isPositive ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
              <span>{Math.abs(change)}%</span>
            </div>
          ) : (
            <span className="text-xs text-[#94A3B8]">—</span>
          )}
        </div>

        <div className="space-y-1 mb-4">
          <p className="text-sm text-[#94A3B8]">{title}</p>
          <p className="text-3xl font-semibold text-[#E2E8F0]">{value}</p>
        </div>

        <div className="h-12 -mb-2">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <Line
                type="monotone"
                dataKey="value"
                stroke={iconColor}
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
