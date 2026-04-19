import React from 'react';

interface StatusBadgeProps {
  status: number;
}

export function StatusBadge({ status }: StatusBadgeProps) {
  let color = '';
  let bgColor = '';
  
  if (status >= 200 && status < 300) {
    color = '#22C55E';
    bgColor = 'rgba(34, 197, 94, 0.1)';
  } else if (status >= 300 && status < 400) {
    color = '#F59E0B';
    bgColor = 'rgba(245, 158, 11, 0.1)';
  } else if (status >= 400 && status < 500) {
    color = '#F59E0B';
    bgColor = 'rgba(245, 158, 11, 0.1)';
  } else {
    color = '#EF4444';
    bgColor = 'rgba(239, 68, 68, 0.1)';
  }

  return (
    <span
      className="px-2 py-1 rounded text-xs font-medium"
      style={{ color, backgroundColor: bgColor }}
    >
      {status}
    </span>
  );
}
