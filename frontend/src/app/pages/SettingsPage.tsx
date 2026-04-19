import React, { useEffect, useState } from 'react';
import { User, Bell, Shield, Key, Loader2, CheckCircle, Copy, RefreshCw } from 'lucide-react';
import { Switch } from '../components/ui/switch';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Button } from '../components/ui/button';
import { getSettings, updateSettings, generateApiKey } from '../../services/api';

interface SettingsData {
  email_notifications: boolean;
  slack_notifications: boolean;
  alerts_enabled: boolean;
  two_factor_auth: boolean;
  alert_threshold: number;
}

export function SettingsPage() {
  const [settings, setSettings] = useState<SettingsData>({
    email_notifications: true,
    slack_notifications: false,
    alerts_enabled: true,
    two_factor_auth: false,
    alert_threshold: 70,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [apiKey, setApiKey] = useState<string>('');
  const [generatingKey, setGeneratingKey] = useState(false);
  const [copied, setCopied] = useState(false);
  const [profile, setProfile] = useState({ name: '', email: '' });

  useEffect(() => {
    try {
      const stored = localStorage.getItem('user');
      if (stored) {
        const u = JSON.parse(stored);
        setProfile({ name: u.name || '', email: u.email || '' });
        setApiKey(u.api_key || '');
      }
    } catch {}

    getSettings()
      .then(res => setSettings(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleToggle = async (field: keyof SettingsData, value: boolean) => {
    const prev = settings;
    setSettings(s => ({ ...s, [field]: value }));
    try {
      await updateSettings({ [field]: value });
    } catch {
      setSettings(prev);
    }
  };

  const handleSaveSettings = async () => {
    setSaving(true);
    try {
      await updateSettings(settings);
      flashSaved();
    } catch {
      alert('Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const flashSaved = () => {
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  const handleGenerateKey = async () => {
    setGeneratingKey(true);
    try {
      const res = await generateApiKey();
      const newKey = res.data.api_key;
      setApiKey(newKey);
      // Update localStorage
      const stored = localStorage.getItem('user');
      if (stored) {
        const u = JSON.parse(stored);
        localStorage.setItem('user', JSON.stringify({ ...u, api_key: newKey }));
      }
      flashSaved();
    } catch {
      alert('Failed to generate API key.');
    } finally {
      setGeneratingKey(false);
    }
  };

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-[#6366F1] mr-2" />
        <span className="text-[#94A3B8]">Loading settings...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-3xl font-semibold text-[#E2E8F0] mb-2">Settings</h1>
        <p className="text-[#94A3B8]">Manage your account and application preferences</p>
      </div>

      {saved && (
        <div className="flex items-center gap-2 p-3 bg-[#22C55E]/10 border border-[#22C55E]/30 rounded-lg text-[#22C55E] text-sm">
          <CheckCircle className="w-4 h-4" /> Saved successfully.
        </div>
      )}

      {/* Profile */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-6">
          <User className="w-5 h-5 text-[#6366F1]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Profile Information</h2>
        </div>
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="name" className="text-[#E2E8F0]">Full Name</Label>
              <Input id="name" value={profile.name}
                onChange={(e) => setProfile(p => ({ ...p, name: e.target.value }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2" />
            </div>
            <div>
              <Label htmlFor="email" className="text-[#E2E8F0]">Email Address</Label>
              <Input id="email" type="email" value={profile.email}
                onChange={(e) => setProfile(p => ({ ...p, email: e.target.value }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2" />
            </div>
          </div>
          <Button onClick={flashSaved} className="bg-[#6366F1] hover:bg-[#5558E3] text-white">
            Save Changes
          </Button>
        </div>
      </div>

      {/* Notifications */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-6">
          <Bell className="w-5 h-5 text-[#6366F1]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Notifications</h2>
        </div>
        <div className="space-y-4">
          {[
            { field: 'email_notifications' as const, label: 'Email Notifications', desc: 'Receive alerts and updates via email' },
            { field: 'slack_notifications' as const, label: 'Slack Notifications', desc: 'Get notifications in your Slack workspace' },
            { field: 'alerts_enabled' as const, label: 'Performance Alerts', desc: 'Alerts when APIs exceed threshold limits' },
          ].map(({ field, label, desc }, i) => (
            <div key={field} className={`flex items-center justify-between py-3 ${i > 0 ? 'border-t border-white/10' : ''}`}>
              <div>
                <p className="text-[#E2E8F0] font-medium">{label}</p>
                <p className="text-sm text-[#94A3B8]">{desc}</p>
              </div>
              <Switch checked={settings[field]} onCheckedChange={(v) => handleToggle(field, v)} />
            </div>
          ))}
        </div>
      </div>

      {/* Security */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-6">
          <Shield className="w-5 h-5 text-[#6366F1]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Security</h2>
        </div>
        <div className="space-y-4">
          <div className="flex items-center justify-between py-3">
            <div>
              <p className="text-[#E2E8F0] font-medium">Two-Factor Authentication</p>
              <p className="text-sm text-[#94A3B8]">Add an extra layer of security to your account</p>
            </div>
            <Switch checked={settings.two_factor_auth} onCheckedChange={(v) => handleToggle('two_factor_auth', v)} />
          </div>
          <div className="pt-3 border-t border-white/10 space-y-4">
            <div>
              <Label htmlFor="currentPassword" className="text-[#E2E8F0]">Current Password</Label>
              <Input id="currentPassword" type="password" placeholder="Enter current password"
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2" />
            </div>
            <div>
              <Label htmlFor="newPassword" className="text-[#E2E8F0]">New Password</Label>
              <Input id="newPassword" type="password" placeholder="Enter new password"
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2" />
            </div>
            <Button className="bg-[#6366F1] hover:bg-[#5558E3] text-white">Update Password</Button>
          </div>
        </div>
      </div>

      {/* API Key System */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-2">
          <Key className="w-5 h-5 text-[#6366F1]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">API Key</h2>
          <span className="text-xs text-[#6366F1] bg-[#6366F1]/10 border border-[#6366F1]/30 px-2 py-0.5 rounded-full">
            SaaS Feature
          </span>
        </div>
        <p className="text-sm text-[#94A3B8] mb-6">
          Use this key to authenticate programmatic access to the API Monitor platform.
          Pass it as the <code className="text-[#6366F1]">x-api-key</code> header.
        </p>

        {apiKey ? (
          <div className="space-y-4">
            <div className="bg-[#0F172A] rounded-lg p-4 border border-white/10">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-[#94A3B8]">Your API Key</span>
                <span className="text-xs text-[#22C55E] flex items-center gap-1">
                  <span className="w-1.5 h-1.5 bg-[#22C55E] rounded-full inline-block" /> Active
                </span>
              </div>
              <div className="flex items-center gap-3">
                <code className="text-sm text-[#E2E8F0] font-mono flex-1 break-all">
                  {apiKey}
                </code>
                <button
                  onClick={() => handleCopy(apiKey)}
                  className="p-2 hover:bg-white/5 rounded-lg transition-all shrink-0"
                  title="Copy to clipboard"
                >
                  {copied
                    ? <CheckCircle className="w-4 h-4 text-[#22C55E]" />
                    : <Copy className="w-4 h-4 text-[#94A3B8]" />}
                </button>
              </div>
            </div>
            <Button
              onClick={handleGenerateKey}
              disabled={generatingKey}
              variant="outline"
              className="border-white/10 text-[#E2E8F0] hover:bg-white/5"
            >
              {generatingKey
                ? <Loader2 className="w-4 h-4 animate-spin mr-2" />
                : <RefreshCw className="w-4 h-4 mr-2" />}
              {generatingKey ? 'Regenerating...' : 'Regenerate Key'}
            </Button>
            <p className="text-xs text-[#94A3B8]">
              ⚠️ Regenerating will invalidate your current key immediately.
            </p>
          </div>
        ) : (
          <Button
            onClick={handleGenerateKey}
            disabled={generatingKey}
            className="bg-[#6366F1] hover:bg-[#5558E3] text-white"
          >
            {generatingKey
              ? <Loader2 className="w-4 h-4 animate-spin mr-2" />
              : <Key className="w-4 h-4 mr-2" />}
            {generatingKey ? 'Generating...' : 'Generate API Key'}
          </Button>
        )}
      </div>

      {/* Rate Limiting Threshold */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-6">
          <Shield className="w-5 h-5 text-[#F59E0B]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Rate Limiting Threshold</h2>
        </div>
        <div className="space-y-4">
          <div>
            <Label htmlFor="threshold" className="text-[#E2E8F0]">Alert Threshold (Risk Score 0–100)</Label>
            <p className="text-sm text-[#94A3B8] mb-2">
              Requests with risk score above this value trigger an alert.
              <span className="ml-2 text-[#F59E0B] font-medium">Current: {settings.alert_threshold}</span>
            </p>
            <div className="flex items-center gap-4">
              <Input
                id="threshold"
                type="number"
                min={0}
                max={100}
                value={settings.alert_threshold}
                onChange={(e) => setSettings(s => ({ ...s, alert_threshold: Number(e.target.value) }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] w-32"
              />
              <div className="flex gap-2 text-xs text-[#94A3B8]">
                <span className="px-2 py-1 bg-[#22C55E]/10 text-[#22C55E] rounded">0–29 Safe</span>
                <span className="px-2 py-1 bg-[#F59E0B]/10 text-[#F59E0B] rounded">30–69 Warning</span>
                <span className="px-2 py-1 bg-[#EF4444]/10 text-[#EF4444] rounded">70–100 Block</span>
              </div>
            </div>
          </div>
          <Button
            onClick={handleSaveSettings}
            disabled={saving}
            className="bg-[#6366F1] hover:bg-[#5558E3] text-white"
          >
            {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
            {saving ? 'Saving...' : 'Save Settings'}
          </Button>
        </div>
      </div>
    </div>
  );
}
