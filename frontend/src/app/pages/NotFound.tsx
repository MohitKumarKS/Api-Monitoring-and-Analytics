import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Home, AlertTriangle } from 'lucide-react';

export function NotFound() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-[#0F172A] flex items-center justify-center p-6">
      <div className="text-center">
        <div className="inline-flex items-center justify-center w-20 h-20 rounded-full bg-[#EF4444]/10 mb-6">
          <AlertTriangle className="w-10 h-10 text-[#EF4444]" />
        </div>
        <h1 className="text-6xl font-bold text-[#E2E8F0] mb-4">404</h1>
        <h2 className="text-2xl font-semibold text-[#E2E8F0] mb-2">Page Not Found</h2>
        <p className="text-[#94A3B8] mb-8 max-w-md">
          The page you're looking for doesn't exist or has been moved.
        </p>
        <button
          onClick={() => navigate('/dashboard')}
          className="inline-flex items-center gap-2 px-6 py-3 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all shadow-lg shadow-[#6366F1]/30"
        >
          <Home className="w-5 h-5" />
          Back to Dashboard
        </button>
      </div>
    </div>
  );
}
