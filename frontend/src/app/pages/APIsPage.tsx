import React, { useEffect, useState } from 'react';
import { Plus, Eye, Trash2, Search, Loader2 } from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../components/ui/dialog';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { getAPIs, createAPI, deleteAPI } from '../../services/api';

interface APIItem {
  id: number;
  name: string;
  base_url: string;
  description?: string;
  total_requests: number;
  created_at: string;
}

export function APIsPage() {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [apis, setApis] = useState<APIItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({ name: '', base_url: '', description: '' });
  const [formError, setFormError] = useState('');

  const fetchAPIs = async () => {
    try {
      const res = await getAPIs();
      setApis(res.data);
    } catch {
      // handled by interceptor
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchAPIs(); }, []);

  const filteredApis = apis.filter(api =>
    api.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    api.base_url.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleAdd = async () => {
    if (!form.name.trim() || !form.base_url.trim()) {
      setFormError('Name and Base URL are required.');
      return;
    }
    setSaving(true);
    setFormError('');
    try {
      await createAPI(form);
      setForm({ name: '', base_url: '', description: '' });
      setIsModalOpen(false);
      fetchAPIs();
    } catch {
      setFormError('Failed to add API. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this API and all its logs?')) return;
    try {
      await deleteAPI(id);
      setApis(prev => prev.filter(a => a.id !== id));
    } catch {
      alert('Failed to delete API.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">API Management</h1>
          <p className="text-[#94A3B8]">Manage and monitor your registered APIs</p>
        </div>

        <Dialog open={isModalOpen} onOpenChange={(open) => { setIsModalOpen(open); setFormError(''); }}>
          <DialogTrigger asChild>
            <button className="flex items-center gap-2 px-4 py-2 bg-[#6366F1] text-white rounded-lg hover:bg-[#5558E3] transition-all shadow-lg shadow-[#6366F1]/30">
              <Plus className="w-5 h-5" />
              Add New API
            </button>
          </DialogTrigger>
          <DialogContent className="bg-[#1E293B] border-white/10">
            <DialogHeader>
              <DialogTitle className="text-[#E2E8F0]">Add New API</DialogTitle>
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
                  placeholder="e.g., User Service API"
                  value={form.name}
                  onChange={(e) => setForm(f => ({ ...f, name: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div>
                <Label htmlFor="baseUrl" className="text-[#E2E8F0]">Base URL *</Label>
                <Input
                  id="baseUrl"
                  placeholder="e.g., https://api.example.com"
                  value={form.base_url}
                  onChange={(e) => setForm(f => ({ ...f, base_url: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div>
                <Label htmlFor="description" className="text-[#E2E8F0]">Description</Label>
                <Input
                  id="description"
                  placeholder="Brief description of the API"
                  value={form.description}
                  onChange={(e) => setForm(f => ({ ...f, description: e.target.value }))}
                  className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
                />
              </div>
              <div className="flex gap-3 pt-4">
                <Button
                  onClick={handleAdd}
                  disabled={saving}
                  className="flex-1 bg-[#6366F1] hover:bg-[#5558E3] text-white"
                >
                  {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
                  {saving ? 'Adding...' : 'Add API'}
                </Button>
                <Button
                  onClick={() => setIsModalOpen(false)}
                  variant="outline"
                  className="flex-1 border-white/10 text-[#E2E8F0] hover:bg-white/5"
                >
                  Cancel
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      </div>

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
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">Base URL</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">Total Requests</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-[#94A3B8]">Created Date</th>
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
                        <span className="text-[#E2E8F0]">{api.total_requests.toLocaleString()}</span>
                      </td>
                      <td className="py-4 px-4">
                        <span className="text-[#94A3B8]">{new Date(api.created_at).toLocaleDateString()}</span>
                      </td>
                      <td className="py-4 px-4">
                        <div className="flex items-center gap-2">
                          <button className="p-2 hover:bg-[#6366F1]/10 rounded-lg transition-all group">
                            <Eye className="w-4 h-4 text-[#94A3B8] group-hover:text-[#6366F1]" />
                          </button>
                          <button
                            onClick={() => handleDelete(api.id)}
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
    </div>
  );
}
