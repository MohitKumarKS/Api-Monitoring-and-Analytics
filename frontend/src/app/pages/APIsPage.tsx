import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Plus, Eye, Pencil, Trash2, Search, Loader2, AlertCircle,
  Copy, CheckCircle, HeartPulse, XCircle,
} from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../components/ui/dialog';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  getAPIs, createAPI, updateAPI, deleteAPI,
  runHealthCheck, getHealthChecks, getGatewayUrl,
} from '../../services/api';

interface APIItem {
  id: number;
  name: string;
  base_url: string;
  description?: string;
  health_check_path: string;
  timeout_seconds: number;
  rate_limit_rpm: number;
  total_requests: number;
  created_at: string;
}

interface HealthCheckItem {
  id: number;
  status_code: number | null;
  response_time_ms: number;
  is_healthy: boolean;
  error_message?: string | null;
  checked_at: string;
}

interface HealthHistory {
  availability_percent: number;
  total_checks: number;
  checks: HealthCheckItem[];
}

export function APIsPage() {
  const navigate = useNavigate();
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [editingApi, setEditingApi] = useState<APIItem | null>(null);
  const [viewingApi, setViewingApi] = useState<APIItem | null>(null);
  const [healthHistory, setHealthHistory] = useState<HealthHistory | null>(null);
  const [probing, setProbing] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [apis, setApis] = useState<APIItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState('');
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: '',
    base_url: '',
    description: '',
    health_check_path: '/health',
    timeout_seconds: 10,
    rate_limit_rpm: 120,
  });
  const [formError, setFormError] = useState('');

  const fetchAPIs = async () => {
    setPageError('');
    try {
      const res = await getAPIs();
      setApis(res.data);
    } catch {
      setPageError('Failed to load APIs. Please verify the backend is running.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAPIs();
  }, []);

  const filteredApis = apis.filter(
    (api) =>
      api.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      api.base_url.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const openAdd = () => {
    setForm({ name: '', base_url: '', description: '', health_check_path: '/health', timeout_seconds: 10, rate_limit_rpm: 120 });
    setFormError('');
    setIsAddOpen(true);
  };

  const openEdit = (api: APIItem) => {
    setForm({
      name: api.name,
      base_url: api.base_url,
      description: api.description || '',
      health_check_path: api.health_check_path || '/health',
      timeout_seconds: api.timeout_seconds || 10,
      rate_limit_rpm: api.rate_limit_rpm || 120,
    });
    setFormError('');
    setEditingApi(api);
  };

  const openDetails = async (api: APIItem) => {
    setViewingApi(api);
    setHealthHistory(null);
    try {
      const res = await getHealthChecks(api.id, 5);
      setHealthHistory(res.data);
    } catch {
      // show modal without history
    }
  };

  const handleRunHealthCheck = async (apiId: number) => {
    setProbing(true);
    try {
      await runHealthCheck(apiId);
      const res = await getHealthChecks(apiId, 5);
      setHealthHistory(res.data);
    } catch {
      setPageError('Health check probe failed.');
    } finally {
      setProbing(false);
    }
  };

  const handleCopyGateway = (apiId: number) => {
    navigator.clipboard.writeText(getGatewayUrl(apiId));
    setCopiedId(apiId);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const validateUrl = (url: string) => /^https?:\/\/.+/i.test(url.trim());

  const handleAdd = async () => {
    if (!form.name.trim() || !form.base_url.trim()) {
      setFormError('Name and Base URL are required.');
      return;
    }
    if (!validateUrl(form.base_url)) {
      setFormError('Base URL must start with http:// or https://.');
      return;
    }
    setSaving(true);
    setFormError('');
    try {
      await createAPI({
        ...form,
        timeout_seconds: Number(form.timeout_seconds) || 10,
        rate_limit_rpm: Number(form.rate_limit_rpm) || 120,
      });
      setIsAddOpen(false);
      await fetchAPIs();
    } catch (err: any) {
      setFormError(err.response?.data?.detail || 'Failed to add API. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const handleUpdate = async () => {
    if (!editingApi) return;
    if (!form.name.trim() || !form.base_url.trim()) {
      setFormError('Name and Base URL are required.');
      return;
    }
    if (!validateUrl(form.base_url)) {
      setFormError('Base URL must start with http:// or https://.');
      return;
    }
    setSaving(true);
    setFormError('');
    try {
      await updateAPI(editingApi.id, {
        ...form,
        timeout_seconds: Number(form.timeout_seconds) || 10,
        rate_limit_rpm: Number(form.rate_limit_rpm) || 120,
      });
      setEditingApi(null);
      await fetchAPIs();
    } catch (err: any) {
      setFormError(err.response?.data?.detail || 'Failed to update API.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this API and all its logs and health checks?')) return;
    setPageError('');
    try {
      await deleteAPI(id);
      setApis((prev) => prev.filter((a) => a.id !== id));
    } catch {
      setPageError('Failed to delete API.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">API Management</h1>
          <p className="text-[#94A3B8]">
            Register upstream APIs, route real traffic through the gateway, and run health probes
          </p>
        </div>

        <Dialog open={isAddOpen} onOpenChange={(open) => { setIsAddOpen(open); setFormError(''); }}>
          <DialogTrigger asChild>
            <button
              onClick={openAdd}
              className="flex items-center gap-2 px-4 py-2 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all shadow-lg shadow-[#6366F1]/30"
            >
              <Plus className="w-5 h-5" />
              Add New API
            </button>
          </DialogTrigger>
          <DialogContent className="bg-[#1E293B] border-white/10">
            <DialogHeader>
              <DialogTitle className="text-[#E2E8F0]">Register Upstream API</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 mt-4">
              {formError && (
                <p className="text-sm text-[#EF4444] bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg px-3 py-2">
                  {formError}
                </p>
              )}
              <div>
                <Label htmlFor="apiName" className="text-[#E2E8F0]">API Name *</Label>
                <Input
                  id="apiName"
                  placeholder="e.g., Users Service"
                  value={form.name}
                  onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div>
                <Label htmlFor="baseUrl" className="text-[#E2E8F0]">Upstream Base URL *</Label>
                <Input
                  id="baseUrl"
                  placeholder="e.g., http://127.0.0.1:8001"
                  value={form.base_url}
                  onChange={(e) => setForm((f) => ({ ...f, base_url: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <Label htmlFor="healthPath" className="text-[#E2E8F0]">Health Path</Label>
                  <Input
                    id="healthPath"
                    placeholder="/health"
                    value={form.health_check_path}
                    onChange={(e) => setForm((f) => ({ ...f, health_check_path: e.target.value }))}
                    className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                  />
                </div>
                <div>
                  <Label htmlFor="timeoutSec" className="text-[#E2E8F0]">Timeout (s)</Label>
                  <Input
                    id="timeoutSec"
                    type="number"
                    min={1}
                    max={60}
                    step={0.5}
                    value={form.timeout_seconds}
                    onChange={(e) => setForm((f) => ({ ...f, timeout_seconds: Number(e.target.value) }))}
                    className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                  />
                </div>
                <div>
                  <Label htmlFor="rateLimitRpm" className="text-[#E2E8F0]">Limit (RPM)</Label>
                  <Input
                    id="rateLimitRpm"
                    type="number"
                    min={1}
                    max={100000}
                    value={form.rate_limit_rpm}
                    onChange={(e) => setForm((f) => ({ ...f, rate_limit_rpm: Number(e.target.value) }))}
                    className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                  />
                </div>
              </div>
              <div>
                <Label htmlFor="description" className="text-[#E2E8F0]">Description</Label>
                <Input
                  id="description"
                  placeholder="Brief description of the API"
                  value={form.description}
                  onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div className="flex gap-3 pt-4">
                <Button onClick={handleAdd} disabled={saving} className="flex-1 bg-[#6366F1] hover:bg-[#5558E3] text-white">
                  {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
                  {saving ? 'Adding...' : 'Add API'}
                </Button>
                <Button onClick={() => setIsAddOpen(false)} variant="outline" className="flex-1 border-white/10 text-[#E2E8F0] hover:bg-white/5">
                  Cancel
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {pageError && (
        <div className="flex items-center gap-2 p-3 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg text-[#EF4444] text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {pageError}
        </div>
      )}

      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-[#94A3B8]" />
          <input
            type="text"
            placeholder="Search APIs by name or URL..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-3 bg-[#0F172A] border border-white/10 rounded-lg text-[#E2E8F0] placeholder-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#6366F1] focus:border-transparent transition-all"
          />
        </div>
      </div>

      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        {loading ? (
          <div className="flex items-center justify-center h-32 text-[#94A3B8]">
            <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading APIs...
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-white/10">
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">API Name</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">Upstream URL</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">Gateway Route</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">Total Logs</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredApis.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-[#94A3B8]">
                      {apis.length === 0 ? 'No APIs registered yet. Add your first API.' : 'No APIs match your search.'}
                    </td>
                  </tr>
                ) : (
                  filteredApis.map((api) => (
                    <tr key={api.id} className="border-b border-white/5 hover:bg-white/5 transition-colors">
                      <td className="py-4 px-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 bg-[#6366F1]/10 rounded-lg flex items-center justify-center">
                            <div className="w-2 h-2 bg-[#6366F1] rounded-full" />
                          </div>
                          <div>
                            <span className="text-[#E2E8F0] font-medium">{api.name}</span>
                            {api.description && (
                              <p className="text-xs text-[#94A3B8] mt-0.5">{api.description}</p>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="py-4 px-4">
                        <span className="text-[#94A3B8] font-mono text-sm">{api.base_url}</span>
                      </td>
                      <td className="py-4 px-4">
                        <div className="flex items-center gap-2">
                          <code className="text-xs text-[#6366F1] bg-[#6366F1]/10 px-2 py-1 rounded">
                            /gateway/{api.id}/
                          </code>
                          <button
                            onClick={() => handleCopyGateway(api.id)}
                            title="Copy full gateway URL"
                            className="p-1 hover:bg-white/5 rounded"
                          >
                            {copiedId === api.id ? (
                              <CheckCircle className="w-3.5 h-3.5 text-[#22C55E]" />
                            ) : (
                              <Copy className="w-3.5 h-3.5 text-[#94A3B8]" />
                            )}
                          </button>
                        </div>
                      </td>
                      <td className="py-4 px-4">
                        <span className="text-[#E2E8F0]">{api.total_requests.toLocaleString()}</span>
                      </td>
                      <td className="py-4 px-4">
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => openDetails(api)}
                            title="Details & health checks"
                            className="p-2 hover:bg-[#6366F1]/10 rounded-lg transition-all group"
                          >
                            <Eye className="w-4 h-4 text-[#94A3B8] group-hover:text-[#6366F1]" />
                          </button>
                          <button
                            onClick={() => openEdit(api)}
                            title="Edit API"
                            className="p-2 hover:bg-[#F59E0B]/10 rounded-lg transition-all group"
                          >
                            <Pencil className="w-4 h-4 text-[#94A3B8] group-hover:text-[#F59E0B]" />
                          </button>
                          <button
                            onClick={() => handleDelete(api.id)}
                            title="Delete API"
                            className="p-2 hover:bg-[#EF4444]/10 rounded-lg transition-all group"
                          >
                            <Trash2 className="w-4 h-4 text-[#94A3B8] group-hover:text-[#EF4444]" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Edit API Modal */}
      <Dialog open={!!editingApi} onOpenChange={(open) => { if (!open) setEditingApi(null); setFormError(''); }}>
        <DialogContent className="bg-[#1E293B] border-white/10">
          <DialogHeader>
            <DialogTitle className="text-[#E2E8F0]">Edit API</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 mt-4">
            {formError && (
              <p className="text-sm text-[#EF4444] bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg px-3 py-2">
                {formError}
              </p>
            )}
            <div>
              <Label htmlFor="editApiName" className="text-[#E2E8F0]">API Name *</Label>
              <Input
                id="editApiName"
                value={form.name}
                onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
              />
            </div>
            <div>
              <Label htmlFor="editBaseUrl" className="text-[#E2E8F0]">Upstream Base URL *</Label>
              <Input
                id="editBaseUrl"
                value={form.base_url}
                onChange={(e) => setForm((f) => ({ ...f, base_url: e.target.value }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
              />
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <Label htmlFor="editHealthPath" className="text-[#E2E8F0]">Health Path</Label>
                <Input
                  id="editHealthPath"
                  value={form.health_check_path}
                  onChange={(e) => setForm((f) => ({ ...f, health_check_path: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div>
                <Label htmlFor="editTimeoutSec" className="text-[#E2E8F0]">Timeout (s)</Label>
                <Input
                  id="editTimeoutSec"
                  type="number"
                  min={1}
                  max={60}
                  step={0.5}
                  value={form.timeout_seconds}
                  onChange={(e) => setForm((f) => ({ ...f, timeout_seconds: Number(e.target.value) }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div>
                <Label htmlFor="editRateLimitRpm" className="text-[#E2E8F0]">Limit (RPM)</Label>
                <Input
                  id="editRateLimitRpm"
                  type="number"
                  min={1}
                  max={100000}
                  value={form.rate_limit_rpm}
                  onChange={(e) => setForm((f) => ({ ...f, rate_limit_rpm: Number(e.target.value) }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
            </div>
            <div>
              <Label htmlFor="editDescription" className="text-[#E2E8F0]">Description</Label>
              <Input
                id="editDescription"
                value={form.description}
                onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
              />
            </div>
            <div className="flex gap-3 pt-4">
              <Button onClick={handleUpdate} disabled={saving} className="flex-1 bg-[#6366F1] hover:bg-[#5558E3] text-white">
                {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
                {saving ? 'Saving...' : 'Save Changes'}
              </Button>
              <Button onClick={() => setEditingApi(null)} variant="outline" className="flex-1 border-white/10 text-[#E2E8F0] hover:bg-white/5">
                Cancel
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* View Details & Health Checks Modal */}
      <Dialog open={!!viewingApi} onOpenChange={(open) => { if (!open) setViewingApi(null); }}>
        <DialogContent className="bg-[#1E293B] border-white/10 max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-[#E2E8F0]">{viewingApi?.name}</DialogTitle>
          </DialogHeader>
          {viewingApi && (
            <div className="space-y-4 mt-2 text-sm">
              <div className="p-4 bg-[#0F172A] rounded-lg border border-white/10 space-y-2">
                <div>
                  <span className="text-[#94A3B8] text-xs block">Upstream Base URL</span>
                  <span className="text-[#E2E8F0] font-mono break-all">{viewingApi.base_url}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8] text-xs block">Gateway Proxy URL</span>
                  <code className="text-[#6366F1] text-xs break-all">{getGatewayUrl(viewingApi.id)}</code>
                </div>
                <div className="grid grid-cols-3 gap-3 pt-1">
                  <div>
                    <span className="text-[#94A3B8] text-xs block">Health Path</span>
                    <span className="text-[#E2E8F0] font-mono">{viewingApi.health_check_path}</span>
                  </div>
                  <div>
                    <span className="text-[#94A3B8] text-xs block">Timeout</span>
                    <span className="text-[#E2E8F0]">{viewingApi.timeout_seconds}s</span>
                  </div>
                  <div>
                    <span className="text-[#94A3B8] text-xs block">API Limit</span>
                    <span className="text-[#E2E8F0]">{viewingApi.rate_limit_rpm} RPM</span>
                  </div>
                </div>
              </div>

              {/* Separate Active Health Probes section */}
              <div className="p-4 bg-[#0F172A] rounded-lg border border-white/10 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <HeartPulse className="w-4 h-4 text-[#22C55E]" />
                    <span className="text-[#E2E8F0] font-medium">Active Health Checks</span>
                  </div>
                  <Button
                    size="sm"
                    onClick={() => handleRunHealthCheck(viewingApi.id)}
                    disabled={probing}
                    className="bg-[#22C55E] hover:bg-[#16A34A] text-[#0F172A] font-medium"
                  >
                    {probing ? <Loader2 className="w-3.5 h-3.5 animate-spin mr-1" /> : null}
                    {probing ? 'Probing...' : 'Run Probe'}
                  </Button>
                </div>

                {healthHistory && healthHistory.total_checks > 0 ? (
                  <>
                    <p className="text-xs text-[#94A3B8]">
                      Availability: <span className="text-[#E2E8F0] font-semibold">{healthHistory.availability_percent}%</span>
                      {' '}({healthHistory.total_checks} probe{healthHistory.total_checks !== 1 ? 's' : ''})
                    </p>
                    <div className="space-y-1.5 max-h-40 overflow-y-auto">
                      {healthHistory.checks.map((c) => (
                        <div key={c.id} className="flex items-center justify-between text-xs py-1 border-t border-white/5">
                          <span className="flex items-center gap-1.5">
                            {c.is_healthy ? (
                              <CheckCircle className="w-3.5 h-3.5 text-[#22C55E]" />
                            ) : (
                              <XCircle className="w-3.5 h-3.5 text-[#EF4444]" />
                            )}
                            <span className="text-[#E2E8F0]">
                              {c.status_code ?? 'ERR'} · {c.response_time_ms}ms
                            </span>
                          </span>
                          <span className="text-[#94A3B8]">
                            {c.error_message || new Date(c.checked_at).toLocaleTimeString()}
                          </span>
                        </div>
                      ))}
                    </div>
                  </>
                ) : (
                  <p className="text-xs text-[#94A3B8]">No health probes recorded yet (tracked separately from traffic logs).</p>
                )}
              </div>

              <Button
                onClick={() => navigate(`/logs?api_id=${viewingApi.id}`)}
                className="w-full bg-[#6366F1] hover:bg-[#5558E3] text-white"
              >
                View Traffic Logs
              </Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
