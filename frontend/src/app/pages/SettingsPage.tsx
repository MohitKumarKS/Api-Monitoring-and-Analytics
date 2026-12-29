import React, { useEffect, useState } from 'react';
import { User, Bell, Shield, Key, Loader2, CheckCircle, Copy, RefreshCw, AlertCircle } from 'lucide-react';
import { Switch } from '../components/ui/switch';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Button } from '../components/ui/button';
import {
  getMe,
  updateProfile,
  changePassword,
  getSettings,
  updateSettings,
  generateApiKey,
} from '../../services/api';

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
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const [apiKeyPrefix, setApiKeyPrefix] = useState<string>('');
  const [newlyGeneratedKey, setNewlyGeneratedKey] = useState<string>('');
  const [generatingKey, setGeneratingKey] = useState(false);
  const [copied, setCopied] = useState(false);

  const [profile, setProfile] = useState({ name: '', email: '' });
  const [passwords, setPasswords] = useState({ current_password: '', new_password: '' });

  useEffect(() => {
    Promise.all([getMe(), getSettings()])
      .then(([meRes, settingsRes]) => {
        setProfile({ name: meRes.data.name || '', email: meRes.data.email || '' });
        setApiKeyPrefix(meRes.data.api_key_prefix || '');
        localStorage.setItem('user', JSON.stringify(meRes.data));
        setSettings(settingsRes.data);
      })
      .catch(() => setError('Failed to load account settings.'))
      .finally(() => setLoading(false));
  }, []);

  const flashSuccess = (msg: string) => {
    setError('');
    setMessage(msg);
    setTimeout(() => setMessage(''), 3500);
  };

  const handleToggle = async (field: keyof SettingsData, value: boolean) => {
    const prev = settings;
    setSettings((s) => ({ ...s, [field]: value }));
    setError('');
    try {
      await updateSettings({ [field]: value });
      flashSuccess('Preference updated.');
    } catch {
      setSettings(prev);
      setError('Failed to update preference.');
    }
  };

  const handleSaveProfile = async () => {
    if (!profile.name.trim() || !profile.email.trim()) {
      setError('Name and email are required.');
      return;
    }
    setSavingProfile(true);
    setError('');
    try {
      const res = await updateProfile({ name: profile.name.trim(), email: profile.email.trim() });
      localStorage.setItem('user', JSON.stringify(res.data));
      flashSuccess('Profile updated successfully.');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleUpdatePassword = async () => {
    if (!passwords.current_password || !passwords.new_password) {
      setError('Enter both current and new passwords.');
      return;
    }
    if (passwords.new_password.length < 8) {
      setError('New password must be at least 8 characters.');
      return;
    }
    setSavingPassword(true);
    setError('');
    try {
      await changePassword(passwords);
      setPasswords({ current_password: '', new_password: '' });
      flashSuccess('Password updated successfully.');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update password.');
    } finally {
      setSavingPassword(false);
    }
  };

  const handleSaveSettings = async () => {
    const thr = Number(settings.alert_threshold);
    if (Number.isNaN(thr) || thr < 0 || thr > 100) {
      setError('Alert threshold must be between 0 and 100.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      await updateSettings({ ...settings, alert_threshold: thr });
      flashSuccess('Alert threshold saved.');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleGenerateKey = async () => {
    setGeneratingKey(true);
    setError('');
    try {
      const res = await generateApiKey();
      setNewlyGeneratedKey(res.data.api_key);
      setApiKeyPrefix(res.data.api_key_prefix);
      flashSuccess('API key rotated. Copy it now — it will not be shown again.');
    } catch {
      setError('Failed to rotate API key.');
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

      {message && (
        <div className="flex items-center gap-2 p-3 bg-[#22C55E]/10 border border-[#22C55E]/30 rounded-lg text-[#22C55E] text-sm">
          <CheckCircle className="w-4 h-4 shrink-0" /> {message}
        </div>
      )}
      {error && (
        <div className="flex items-center gap-2 p-3 bg-[#EF4444]/10 border border-[#EF4444]/30 rounded-lg text-[#EF4444] text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" /> {error}
        </div>
      )}

      {/* Profile */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-6">
          <User className="w-5 h-5 text-[#6366F1]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Profile Information</h2>
        </div>
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <Label htmlFor="name" className="text-[#E2E8F0]">Full Name</Label>
              <Input
                id="name"
                value={profile.name}
                onChange={(e) => setProfile((p) => ({ ...p, name: e.target.value }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
              />
            </div>
            <div>
              <Label htmlFor="email" className="text-[#E2E8F0]">Email Address</Label>
              <Input
                id="email"
                type="email"
                value={profile.email}
                onChange={(e) => setProfile((p) => ({ ...p, email: e.target.value }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
              />
            </div>
          </div>
          <Button onClick={handleSaveProfile} disabled={savingProfile} className="bg-[#6366F1] hover:bg-[#5558E3] text-white">
            {savingProfile ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
            {savingProfile ? 'Saving...' : 'Save Changes'}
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
            { field: 'alerts_enabled' as const, label: 'Risk & Rate-Limit Alerts', desc: 'Automatically create in-app alerts when risk thresholds are breached' },
            { field: 'email_notifications' as const, label: 'Email Notifications', desc: 'Preference stored (external email delivery not yet wired)' },
            { field: 'slack_notifications' as const, label: 'Slack Notifications', desc: 'Preference stored (webhook integration planned)' },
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
              <p className="text-sm text-[#94A3B8]">Preference flag stored (TOTP verification planned)</p>
            </div>
            <Switch checked={settings.two_factor_auth} onCheckedChange={(v) => handleToggle('two_factor_auth', v)} />
          </div>
          <div className="pt-3 border-t border-white/10 space-y-4">
            <div>
              <Label htmlFor="currentPassword" className="text-[#E2E8F0]">Current Password</Label>
              <Input
                id="currentPassword"
                type="password"
                value={passwords.current_password}
                onChange={(e) => setPasswords((p) => ({ ...p, current_password: e.target.value }))}
                placeholder="Enter current password"
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
              />
            </div>
            <div>
              <Label htmlFor="newPassword" className="text-[#E2E8F0]">New Password</Label>
              <Input
                id="newPassword"
                type="password"
                value={passwords.new_password}
                onChange={(e) => setPasswords((p) => ({ ...p, new_password: e.target.value }))}
                placeholder="Minimum 8 characters"
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] mt-2"
              />
            </div>
            <Button onClick={handleUpdatePassword} disabled={savingPassword} className="bg-[#6366F1] hover:bg-[#5558E3] text-white">
              {savingPassword ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
              {savingPassword ? 'Updating...' : 'Update Password'}
            </Button>
          </div>
        </div>
      </div>

      {/* API Key System (Hashed storage + one-time reveal) */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-2">
          <Key className="w-5 h-5 text-[#6366F1]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">API Key</h2>
          <span className="text-xs text-[#6366F1] bg-[#6366F1]/10 border border-[#6366F1]/30 px-2 py-0.5 rounded-full">
            Hashed Storage
          </span>
        </div>
        <p className="text-sm text-[#94A3B8] mb-6">
          Account key stored as a SHA-256 hash; full key values are displayed once at rotation.
          For per-API gateway credentials with expiry, revocation, and RPM limits, use the dedicated <strong className="text-[#E2E8F0]">API Keys</strong> page.
        </p>

        <div className="space-y-4">
          {newlyGeneratedKey ? (
            <div className="bg-[#0F172A] rounded-lg p-4 border border-[#F59E0B]/40">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-[#F59E0B] font-medium">New API Key (copy now — shown once!)</span>
              </div>
              <div className="flex items-center gap-3">
                <code className="text-sm text-[#E2E8F0] font-mono flex-1 break-all">
                  {newlyGeneratedKey}
                </code>
                <button
                  onClick={() => handleCopy(newlyGeneratedKey)}
                  className="p-2 hover:bg-white/5 rounded-lg transition-all shrink-0"
                  title="Copy to clipboard"
                >
                  {copied ? <CheckCircle className="w-4 h-4 text-[#22C55E]" /> : <Copy className="w-4 h-4 text-[#94A3B8]" />}
                </button>
              </div>
            </div>
          ) : apiKeyPrefix ? (
            <div className="bg-[#0F172A] rounded-lg p-4 border border-white/10">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-[#94A3B8]">Stored Key Prefix</span>
                <span className="text-xs text-[#22C55E] flex items-center gap-1">
                  <span className="w-1.5 h-1.5 bg-[#22C55E] rounded-full inline-block" /> Active (Hashed)
                </span>
              </div>
              <code className="text-sm text-[#E2E8F0] font-mono">{apiKeyPrefix}••••••••••••••••</code>
            </div>
          ) : null}

          <Button
            onClick={handleGenerateKey}
            disabled={generatingKey}
            variant="outline"
            className="border-white/10 text-[#E2E8F0] hover:bg-white/5"
          >
            {generatingKey ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : <RefreshCw className="w-4 h-4 mr-2" />}
            {generatingKey ? 'Rotating...' : apiKeyPrefix ? 'Rotate API Key' : 'Generate API Key'}
          </Button>
          <p className="text-xs text-[#94A3B8]">
            Rotating immediately replaces your previous key hash.
          </p>
        </div>
      </div>

      {/* Rate Limiting Threshold */}
      <div className="bg-[#1E293B] rounded-xl p-6 border border-white/10 backdrop-blur-lg">
        <div className="flex items-center gap-3 mb-6">
          <Shield className="w-5 h-5 text-[#F59E0B]" />
          <h2 className="text-xl font-semibold text-[#E2E8F0]">Rate Limiting Threshold</h2>
        </div>
        <div className="space-y-4">
          <div>
            <Label htmlFor="threshold" className="text-[#E2E8F0]">Block Threshold (Risk Score 0–100)</Label>
            <p className="text-sm text-[#94A3B8] mb-2">
              Requests at or above this score are blocked (HTTP 429) and generate a critical alert.
              <span className="ml-2 text-[#F59E0B] font-medium">Current: {settings.alert_threshold}</span>
            </p>
            <div className="flex items-center gap-4">
              <Input
                id="threshold"
                type="number"
                min={0}
                max={100}
                value={settings.alert_threshold}
                onChange={(e) => setSettings((s) => ({ ...s, alert_threshold: Number(e.target.value) }))}
                className="bg-[#0F172A] border-white/10 text-[#E2E8F0] w-32"
              />
              <div className="flex gap-2 text-xs text-[#94A3B8]">
                <span className="px-2 py-1 bg-[#22C55E]/10 text-[#22C55E] rounded">0–29 Safe</span>
                <span className="px-2 py-1 bg-[#F59E0B]/10 text-[#F59E0B] rounded">30–{Math.max(30, settings.alert_threshold - 1)} Warning</span>
                <span className="px-2 py-1 bg-[#EF4444]/10 text-[#EF4444] rounded">{settings.alert_threshold}–100 Block</span>
              </div>
            </div>
          </div>
          <Button onClick={handleSaveSettings} disabled={saving} className="bg-[#6366F1] hover:bg-[#5558E3] text-white">
            {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
            {saving ? 'Saving...' : 'Save Settings'}
          </Button>
        </div>
      </div>
    </div>
  );
}
