import React, { useState, useEffect } from 'react';
import { Check, AlertCircle, Save, Server, KeyRound, Cookie } from 'lucide-react';
import { YoutubeIcon, FacebookIcon } from '../components/Icons';
import type { AccountStatus } from '../types';
import { getStoredApiBase, setStoredApiBase } from '../services/nativeBridge';
import { fetchAccounts, updateFacebookToken, updateInstagramSession, fetchInstagramStatus } from '../services/api';

interface Props { accounts: AccountStatus | null; onRefreshAccounts: () => void; }

export const SettingsScreen: React.FC<Props> = ({ accounts, onRefreshAccounts }) => {
  const [apiUrl, setApiUrl]       = useState('');
  const [saving, setSaving]       = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; msg: string } | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [fbToken, setFbToken]     = useState('');
  const [savingFb, setSavingFb]   = useState(false);
  const [fbResult, setFbResult]   = useState<{ ok: boolean; msg: string } | null>(null);
  const [igSession, setIgSession] = useState('');
  const [savingIg, setSavingIg]   = useState(false);
  const [igResult, setIgResult]   = useState<{ ok: boolean; msg: string } | null>(null);

  useEffect(() => {
    getStoredApiBase().then(setApiUrl);
    fetchInstagramStatus().catch(() => {});
  }, []);

  const handleSave = async () => {
    setSaving(true); setTestResult(null);
    try {
      await setStoredApiBase(apiUrl);
      const acc = await fetchAccounts();
      const n = (acc.youtube.connected ? 1 : 0) + (acc.facebook.connected ? 1 : 0);
      setTestResult({ ok: true, msg: `Connected — ${n} destination${n !== 1 ? 's' : ''} active` });
      onRefreshAccounts();
    } catch (e: any) {
      setTestResult({ ok: false, msg: e.message || 'Could not connect' });
    } finally { setSaving(false); }
  };

  const handleSaveFb = async () => {
    if (!fbToken.trim()) { alert('Enter a Facebook token'); return; }
    setSavingFb(true); setFbResult(null);
    try {
      const res = await updateFacebookToken(fbToken.trim());
      setFbResult({ ok: true, msg: `Saved for "${res.page_name}"` });
      setFbToken(''); onRefreshAccounts();
    } catch (e: any) {
      setFbResult({ ok: false, msg: e.message || 'Failed to validate token' });
    } finally { setSavingFb(false); }
  };

  const handleSaveIg = async () => {
    if (!igSession.trim()) { alert('Enter a session ID'); return; }
    setSavingIg(true); setIgResult(null);
    try {
      const res = await updateInstagramSession(igSession.trim());
      setIgResult({ ok: true, msg: res.message || 'Instagram session saved' });
      setIgSession('');
    } catch (e: any) {
      setIgResult({ ok: false, msg: e.message || 'Failed to save session' });
    } finally { setSavingIg(false); }
  };

  const ytOk = accounts?.youtube.connected ?? false;
  const fbOk = accounts?.facebook.connected ?? false;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div>
        <h1 className="page-title">Settings</h1>
        <p className="page-sub">Accounts & server</p>
      </div>

      {/* Connected accounts */}
      <div>
        <p className="section-label">Destinations</p>
        <div className="list-group">
          <div className="list-row">
            <div className="settings-row" style={{ flex: 1 }}>
              <div className="settings-icon yt"><YoutubeIcon size={16} /></div>
              <div className="settings-info">
                <div className="settings-name">YouTube Shorts</div>
                <div className="settings-sub">{accounts?.youtube.channel_name || (ytOk ? 'Connected' : 'Not connected')}</div>
              </div>
            </div>
            <span className={`status-pill ${ytOk ? 'on' : 'off'}`}>{ytOk ? 'Connected' : 'Disconnected'}</span>
          </div>
          <div className="list-row">
            <div className="settings-row" style={{ flex: 1 }}>
              <div className="settings-icon fb"><FacebookIcon size={16} /></div>
              <div className="settings-info">
                <div className="settings-name">Facebook Reels</div>
                <div className="settings-sub">{accounts?.facebook.page_name || (fbOk ? 'Connected' : 'Not connected')}</div>
              </div>
            </div>
            <span className={`status-pill ${fbOk ? 'on' : 'off'}`}>{fbOk ? 'Connected' : 'Disconnected'}</span>
          </div>
        </div>
      </div>

      {/* Server */}
      <div>
        <p className="section-label">Backend server</p>
        <div className="form-card">
          <div className="field-row">
            <label className="field-label"><Server size={13} />API URL</label>
            <input className="text-input" type="url" value={apiUrl} onChange={e => setApiUrl(e.target.value)} placeholder="https://18.215.164.180.sslip.io" />
          </div>
          <button className="btn-full primary" onClick={handleSave} disabled={saving}>
            <Save size={15} />{saving ? 'Testing...' : 'Save & test connection'}
          </button>
          {testResult && (
            <div className={`result-banner ${testResult.ok ? 'ok' : 'err'}`}>
              {testResult.ok ? <Check size={14} /> : <AlertCircle size={14} />}
              {testResult.msg}
            </div>
          )}
        </div>
      </div>

      {/* Advanced */}
      <div style={{ textAlign: 'center' }}>
        <button className="btn-ghost" onClick={() => setShowAdvanced(!showAdvanced)}>
          {showAdvanced ? 'Hide advanced ▲' : 'Advanced token settings ▼'}
        </button>
      </div>

      {showAdvanced && (
        <>
          <div>
            <p className="section-label">Facebook token</p>
            <div className="form-card">
              <p style={{ fontSize: '0.75rem', color: 'var(--text2)', lineHeight: 1.4 }}>
                Only needed if the current token expired. Paste a fresh token from Graph API Explorer.
              </p>
              <div className="field-row">
                <label className="field-label"><KeyRound size={13} />Token</label>
                <input className="text-input" type="password" value={fbToken} onChange={e => setFbToken(e.target.value)} placeholder="EAA..." />
              </div>
              <button className="btn-full primary" onClick={handleSaveFb} disabled={savingFb || !fbToken.trim()}>
                <FacebookIcon size={14} />{savingFb ? 'Saving...' : 'Save token'}
              </button>
              {fbResult && (
                <div className={`result-banner ${fbResult.ok ? 'ok' : 'err'}`}>
                  {fbResult.ok ? <Check size={14} /> : <AlertCircle size={14} />}
                  {fbResult.msg}
                </div>
              )}
            </div>
          </div>

          <div>
            <p className="section-label">Instagram cookie</p>
            <div className="form-card">
              <p style={{ fontSize: '0.75rem', color: 'var(--text2)', lineHeight: 1.4 }}>
                If Instagram blocks the cloud download, add your sessionid cookie here.
              </p>
              <div className="field-row">
                <label className="field-label"><Cookie size={13} />Session ID</label>
                <input className="text-input" type="password" value={igSession} onChange={e => setIgSession(e.target.value)} placeholder="54321%3AB..." />
              </div>
              <button className="btn-full primary" onClick={handleSaveIg} disabled={savingIg || !igSession.trim()}>
                <Cookie size={14} />{savingIg ? 'Saving...' : 'Save session'}
              </button>
              {igResult && (
                <div className={`result-banner ${igResult.ok ? 'ok' : 'err'}`}>
                  {igResult.ok ? <Check size={14} /> : <AlertCircle size={14} />}
                  {igResult.msg}
                </div>
              )}
            </div>
          </div>
        </>
      )}

      <div className="about-footer">
        <p>ReelBridge v1.2.0</p>
        <p>YouTube Shorts · Facebook Reels · Instagram yt-dlp</p>
      </div>
    </div>
  );
};
