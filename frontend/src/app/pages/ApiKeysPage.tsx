import React, { useEffect, useState } from 'react';
import {
  KeyRound, Plus, Copy, CheckCircle, RefreshCw, Trash2,
  ShieldOff, ShieldCheck, Loader2, AlertCircle,
} from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../components/ui/dialog';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import {
  getAPIs, getAPIKeys, createAPIKey, updateAPIKey, rotateAPIKey, deleteAPIKey,
} from '../../services/api';

interface APIItem {
  id: number;
  name: string;
}

interface APIKeyItem {
  id: number;
  api_id: number;
  api_name?: string | null;
  name: string;
  key_prefix: string;
  rate_limit_rpm: number;
  is_active: boolean;
  last_used_at?: string | null;
  expires_at?: string | null;
  created_at: string;
}

export function ApiKeysPage() {
  const [keys, setKeys] = useState<APIKeyItem[]>([]);
  const [apis, setApis] = useState<APIItem[]>([]);
  const [filterApiId, setFilterApiId] = useState<string>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [form, setForm] = useState({ api_id: '', name: '', rate_limit_rpm: 60, expires_in_days: '' });
  const [revealedKey, setRevealedKey] = useState<{ name: string; raw_key: string; message: string } | null>(null);
  const [copied, setCopied] = useState(false);

  const fetchAll = async () => {
    setError('');
    try {
      const apiParam = filterApiId !== 'all' ? Number(filterApiId) : undefined;
      const [keysRes, apisRes] = await Promise.all([getAPIKeys(apiParam), getAPIs()]);
      setKeys(keysRes.data);
      setApis(apisRes.data);
    } catch {
      setError('Failed to load API keys.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, [filterApiId]);

  const handleCreate = async () => {
    if (!form.api_id || !form.name.trim()) {
      setFormError('Select an API and enter a key name.');
      return;
    }
    setSaving(true);
    setFormError('');
    try {
      const payload: { api_id: number; name: string; rate_limit_rpm: number; expires_in_days?: number } = {
        api_id: Number(form.api_id),
        name: form.name.trim(),
        rate_limit_rpm: Number(form.rate_limit_rpm) || 60,
      };
      if (form.expires_in_days.trim()) {
        payload.expires_in_days = Number(form.expires_in_days);
      }
      const res = await createAPIKey(payload);
      setRevealedKey({
        name: res.data.name,
        raw_key: res.data.raw_key,
        message: res.data.message,
      });
      setIsAddOpen(false);
      setForm({ api_id: '', name: '', rate_limit_rpm: 60, expires_in_days: '' });
      await fetchAll();
    } catch (err: any) {
      setFormError(err.response?.data?.detail || 'Failed to create API key.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (key: APIKeyItem) => {
    setError('');
    try {
      await updateAPIKey(key.id, { is_active: !key.is_active });
      await fetchAll();
    } catch {
      setError('Failed to update API key status.');
    }
  };

  const handleRotate = async (key: APIKeyItem) => {
    if (!window.confirm(`Rotate "${key.name}"? The previous key will stop working immediately.`)) return;
    setError('');
    try {
      const res = await rotateAPIKey(key.id);
      setRevealedKey({
        name: res.data.name,
        raw_key: res.data.raw_key,
        message: res.data.message,
      });
      await fetchAll();
    } catch {
      setError('Failed to rotate API key.');
    }
  };

  const handleDelete = async (key: APIKeyItem) => {
    if (!window.confirm(`Permanently delete API key "${key.name}"?`)) return;
    setError('');
    try {
      await deleteAPIKey(key.id);
      setKeys((prev) => prev.filter((k) => k.id !== key.id));
    } catch {
      setError('Failed to delete API key.');
    }
  };

  const handleCopy = (val: string) => {
    navigator.clipboard.writeText(val);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const isExpired = (expiresAt?: string | null) =>
    !!expiresAt && new Date(expiresAt).getTime() <= Date.now();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">API Keys</h1>
          <p className="text-[#94A3B8]">
            Manage hashed per-API gateway credentials (<code className="text-[#6366F1]">X-API-Key</code> header)
          </p>
        </div>

        <Dialog open={isAddOpen} onOpenChange={(open) => { setIsAddOpen(open); setFormError(''); }}>
          <DialogTrigger asChild>
            <button
              disabled={apis.length === 0}
              className="flex items-center gap-2 px-4 py-2 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all shadow-lg shadow-[#6366F1]/30 disabled:opacity-50"
            >
              <Plus className="w-5 h-5" />
              Create API Key
            </button>
          </DialogTrigger>
          <DialogContent className="bg-[#1E293B] border-white/10">
            <DialogHeader>
              <DialogTitle className="text-[#E2E8F0]">Create Per-API Key</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 mt-4">
              {formError && (
                <p className="text-sm text-[#EF4444] bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg px-3 py-2">
                  {formError}
                </p>
              )}
              <div>
                <Label className="text-[#E2E8F0]">Target API *</Label>
                <div className="mt-2">
                  <Select value={form.api_id} onValueChange={(v) => setForm((f) => ({ ...f, api_id: v }))}>
                    <SelectTrigger className="w-full bg-[#0F172A] border-white/10 text-[#E2E8F0]">
                      <SelectValue placeholder="Select registered API" />
                    </SelectTrigger>
                    <SelectContent className="bg-[#1E293B] border-white/10">
                      {apis.map((a) => (
                        <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div>
                <Label htmlFor="keyName" className="text-[#E2E8F0]">Key Name *</Label>
                <Input
                  id="keyName"
                  placeholder="e.g., Mobile App Production"
                  value={form.name}
                  onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <Label htmlFor="rpm" className="text-[#E2E8F0]">Rate Limit (RPM)</Label>
                  <Input
                    id="rpm"
                    type="number"
                    min={1}
                    max={10000}
                    value={form.rate_limit_rpm}
                    onChange={(e) => setForm((f) => ({ ...f, rate_limit_rpm: Number(e.target.value) }))}
                    className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                  />
                </div>
                <div>
                  <Label htmlFor="expires" className="text-[#E2E8F0]">Expires In (Days)</Label>
                  <Input
                    id="expires"
                    type="number"
                    min={1}
                    max={3650}
                    placeholder="Never"
                    value={form.expires_in_days}
                    onChange={(e) => setForm((f) => ({ ...f, expires_in_days: e.target.value }))}
                    className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                  />
                </div>
              </div>
              <div className="flex gap-3 pt-2">
                <Button onClick={handleCreate} disabled={saving} className="flex-1 bg-[#6366F1] hover:bg-[#5558E3] text-white">
                  {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
                  {saving ? 'Creating...' : 'Create Key'}
                </Button>
                <Button onClick={() => setIsAddOpen(false)} variant="outline" className="flex-1 border-white/10 text-[#E2E8F0] hover:bg-white/5">
                  Cancel
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg text-[#EF4444] text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}

      {/* One-time Raw Key Reveal Banner */}
      {revealedKey && (
        <div className="bg-[#F59E0B]/10 border border-[#F59E0B]/40 rounded-xl p-5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-[#F59E0B]">
              One-Time Key Reveal — {revealedKey.name}
            </span>
            <button
              onClick={() => setRevealedKey(null)}
              className="text-xs text-[#94A3B8] hover:text-[#E2E8F0]"
            >
              Dismiss
            </button>
          </div>
          <p className="text-xs text-[#E2E8F0]">{revealedKey.message}</p>
          <div className="flex items-center gap-3 bg-[#0F172A] p-3 rounded-lg border border-white/10">
            <code className="text-sm text-[#22C55E] font-mono flex-1 break-all">{revealedKey.raw_key}</code>
            <button onClick={() => handleCopy(revealedKey.raw_key)} className="p-2 hover:bg-white/5 rounded-lg" title="Copy key">
              {copied ? <CheckCircle className="w-4 h-4 text-[#22C55E]" /> : <Copy className="w-4 h-4 text-[#94A3B8]" />}
            </button>
          </div>
        </div>
      )}

      {/* Filter Bar */}
      <div className="bg-[#1E293B] rounded-xl p-4 border border-white/10 flex items-center gap-4">
        <KeyRound className="w-5 h-5 text-[#6366F1]" />
        <span className="text-sm text-[#94A3B8]">Filter by API:</span>
        <Select value={filterApiId} onValueChange={setFilterApiId}>
          <SelectTrigger className="w-64 bg-[#0F172A] border-white/10 text-[#E2E8F0]">
            <SelectValue placeholder="All APIs" />
          </SelectTrigger>
          <SelectContent className="bg-[#1E293B] border-white/10">
            <SelectItem value="all">All APIs</SelectItem>
            {apis.map((a) => (
              <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Keys Table */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10">
        {loading ? (
          <div className="flex items-center justify-center h-32 text-[#94A3B8]">
            <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading API keys...
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-white/10">
                  <th className="text-left py-3 px-2.5 text-xs font-medium text-[#94A3B8]">Name</th>
                  <th className="text-left py-3 px-2.5 text-xs font-medium text-[#94A3B8]">API</th>
                  <th className="text-left py-3 px-2.5 text-xs font-medium text-[#94A3B8]">Key Prefix</th>
                  <th className="text-left py-3 px-2.5 text-xs font-medium text-[#94A3B8]">Limit</th>
                  <th className="text-left py-3 px-2.5 text-xs font-medium text-[#94A3B8]">Status</th>
                  <th className="text-left py-3 px-2.5 text-xs font-medium text-[#94A3B8]">Last Used</th>
                  <th className="text-left py-3 px-2.5 text-xs font-medium text-[#94A3B8]">Actions</th>
                </tr>
              </thead>
              <tbody>
                {keys.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-[#94A3B8]">
                      {apis.length === 0
                        ? 'Register an API first before creating API keys.'
                        : 'No API keys created yet.'}
                    </td>
                  </tr>
                ) : (
                  keys.map((k) => {
                    const expired = isExpired(k.expires_at);
                    return (
                      <tr key={k.id} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                        <td className="py-3 px-4 text-sm text-[#E2E8F0] font-medium">{k.name}</td>
                        <td className="py-3 px-4 text-sm text-[#94A3B8]">{k.api_name || `API #${k.api_id}`}</td>
                        <td className="py-3 px-4">
                          <code className="text-xs text-[#E2E8F0] font-mono bg-[#0F172A] px-2 py-1 rounded">
                            {k.key_prefix}••••
                          </code>
                        </td>
                        <td className="py-3 px-4 text-sm text-[#E2E8F0]">{k.rate_limit_rpm} RPM</td>
                        <td className="py-3 px-4">
                          {expired ? (
                            <span className="px-2 py-0.5 text-xs rounded bg-[#F59E0B]/10 text-[#F59E0B]">Expired</span>
                          ) : k.is_active ? (
                            <span className="px-2 py-0.5 text-xs rounded bg-[#22C55E]/10 text-[#22C55E]">Active</span>
                          ) : (
                            <span className="px-2 py-0.5 text-xs rounded bg-[#EF4444]/10 text-[#EF4444]">Revoked</span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-xs text-[#94A3B8]">
                          {k.last_used_at ? new Date(k.last_used_at).toLocaleString() : 'Never'}
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-1.5">
                            <button
                              onClick={() => handleRotate(k)}
                              title="Rotate key"
                              className="p-2 hover:bg-[#6366F1]/10 rounded-lg transition-all"
                            >
                              <RefreshCw className="w-4 h-4 text-[#94A3B8] hover:text-[#6366F1]" />
                            </button>
                            <button
                              onClick={() => handleToggleActive(k)}
                              title={k.is_active ? 'Revoke key' : 'Reactivate key'}
                              className="p-2 hover:bg-[#F59E0B]/10 rounded-lg transition-all"
                            >
                              {k.is_active ? (
                                <ShieldOff className="w-4 h-4 text-[#94A3B8] hover:text-[#F59E0B]" />
                              ) : (
                                <ShieldCheck className="w-4 h-4 text-[#94A3B8] hover:text-[#22C55E]" />
                              )}
                            </button>
                            <button
                              onClick={() => handleDelete(k)}
                              title="Delete key"
                              className="p-2 hover:bg-[#EF4444]/10 rounded-lg transition-all"
                            >
                              <Trash2 className="w-4 h-4 text-[#94A3B8] hover:text-[#EF4444]" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
