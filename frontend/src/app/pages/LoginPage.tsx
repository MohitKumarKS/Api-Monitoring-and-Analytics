import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, Lock, Mail, Github, Chrome, AlertCircle } from 'lucide-react';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { login } from '../../services/api';

export function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState('demo@apimonitor.com');
  const [password, setPassword] = useState('demo1234');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await login(email, password);
      localStorage.setItem('access_token', res.data.access_token);
      localStorage.setItem('user', JSON.stringify(res.data.user));
      navigate('/dashboard');
    } catch {
      setError('Invalid email or password. Try demo@apimonitor.com / demo1234');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0F172A] flex items-center justify-center p-6">
      <div className="absolute inset-0 overflow-hidden">
        <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-[#6366F1]/10 rounded-full blur-3xl" />
        <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-[#8B5CF6]/10 rounded-full blur-3xl" />
      </div>

      <div className="relative w-full max-w-md">
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-3 mb-4">
            <div className="p-3 rounded-xl bg-gradient-to-br from-[#6366F1] to-[#8B5CF6]">
              <Activity className="w-8 h-8 text-white" />
            </div>
          </div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">API Monitor</h1>
          <p className="text-[#94A3B8]">Sign in to your account</p>
        </div>

        <div className="bg-[#1E293B]/80 backdrop-blur-lg rounded-2xl p-8 border border-white/10 shadow-2xl">
          {error && (
            <div className="flex items-center gap-2 p-3 mb-4 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg text-[#EF4444] text-sm">
              <AlertCircle className="w-4 h-4 shrink-0" />
              {error}
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-6">
            <div>
              <Label htmlFor="email" className="text-[#E2E8F0] flex items-center gap-2">
                <Mail className="w-4 h-4" />
                Email Address
              </Label>
              <Input
                id="email"
                type="email"
                placeholder="demo@apimonitor.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2 h-12"
                required
              />
            </div>

            <div>
              <Label htmlFor="password" className="text-[#E2E8F0] flex items-center gap-2">
                <Lock className="w-4 h-4" />
                Password
              </Label>
              <Input
                id="password"
                type="password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2 h-12"
                required
              />
            </div>

            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" className="w-4 h-4 rounded border-white/10 bg-[#0F172A]" />
                <span className="text-sm text-[#94A3B8]">Remember me</span>
              </label>
              <a href="#" className="text-sm text-[#6366F1] hover:text-[#5558E3]">
                Forgot password?
              </a>
            </div>

            <Button
              type="submit"
              disabled={loading}
              className="w-full h-12 bg-gradient-to-r from-[#6366F1] to-[#8B5CF6] hover:from-[#5558E3] hover:to-[#7C3AED] text-white shadow-lg shadow-[#6366F1]/30 disabled:opacity-60"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </Button>
          </form>

          <div className="relative my-6">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-white/10" />
            </div>
            <div className="relative flex justify-center text-sm">
              <span className="px-4 bg-[#1E293B] text-[#94A3B8]">Demo credentials pre-filled</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <button className="flex items-center justify-center gap-2 h-12 bg-[#0F172A] border border-white/10 rounded-lg text-[#E2E8F0] hover:bg-white/5 transition-all opacity-50 cursor-not-allowed">
              <Github className="w-5 h-5" />
              <span>GitHub</span>
            </button>
            <button className="flex items-center justify-center gap-2 h-12 bg-[#0F172A] border border-white/10 rounded-lg text-[#E2E8F0] hover:bg-white/5 transition-all opacity-50 cursor-not-allowed">
              <Chrome className="w-5 h-5" />
              <span>Google</span>
            </button>
          </div>

          <p className="text-center text-sm text-[#94A3B8] mt-6">
            Don't have an account?{' '}
            <a href="#" className="text-[#6366F1] hover:text-[#5558E3]">
              Sign up for free
            </a>
          </p>
        </div>

        <p className="text-center text-sm text-[#94A3B8] mt-8">
          © 2026 API Monitor. All rights reserved.
        </p>
      </div>
    </div>
  );
}
