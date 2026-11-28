import React, { useState, useEffect, useCallback } from 'react';
import { Layers, Clock, Settings } from 'lucide-react';
import type { AccountStatus, Job } from './types';
import { fetchAccounts, fetchJobs, submitJob } from './services/api';
import { getPendingShare, clearPendingShare } from './services/nativeBridge';
import { DestinationModal } from './components/DestinationModal';
import { HomeScreen } from './screens/HomeScreen';
import { HistoryScreen } from './screens/HistoryScreen';
import { SettingsScreen } from './screens/SettingsScreen';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'home' | 'history' | 'settings'>('home');
  const [accounts, setAccounts] = useState<AccountStatus | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [sharedUrl, setSharedUrl] = useState<string | null>(null);
  const [sharedText, setSharedText] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [acc, jobList] = await Promise.all([
        fetchAccounts().catch(() => null),
        fetchJobs().catch(() => [])
      ]);
      if (acc) setAccounts(acc);
      if (jobList) setJobs(jobList);
    } catch {}
  }, []);

  const checkPendingShares = useCallback(async () => {
    try {
      const share = await getPendingShare();
      if (share?.url) {
        setSharedUrl(share.url);
        setSharedText(share.sharedText);
        setShowModal(true);
        await clearPendingShare();
      }
    } catch {}
  }, []);

  useEffect(() => {
    loadData();
    checkPendingShares();
    const id = setInterval(() => { loadData(); checkPendingShares(); }, 4000);
    return () => clearInterval(id);
  }, [loadData, checkPendingShares]);

  const handleSubmitReel = async (url: string, destination: 'youtube' | 'facebook' | 'all', instructions: string) => {
    const finalUrl = url.trim();
    if (!finalUrl) return;
    const res = await submitJob({ source_url: finalUrl, destination, shared_text: sharedText || undefined, user_instructions: instructions || undefined });
    setActiveJobId(res.job_id);
    setActiveTab('home');
    setShowModal(false);
    setSharedUrl(null);
    setSharedText(null);
    loadData();
  };

  const isConnected = accounts?.youtube.connected || accounts?.facebook.connected;

  return (
    <div className="app">
      <header className="topbar">
        <span className="topbar-brand">ReelBridge</span>
        <div className="topbar-pill">
          <span className={`dot ${isConnected ? 'on' : 'off'}`} />
          <span>{isConnected ? 'Online' : 'Offline'}</span>
        </div>
      </header>

      <main className="main">
        {activeTab === 'home' && (
          <HomeScreen
            jobs={jobs}
            activeJobId={activeJobId}
            onRefresh={loadData}
            onOpenManualModal={() => { setSharedUrl(''); setSharedText(null); setShowModal(true); }}
            onNavigateToSettings={() => setActiveTab('settings')}
          />
        )}
        {activeTab === 'history' && <HistoryScreen jobs={jobs} onRefresh={loadData} />}
        {activeTab === 'settings' && <SettingsScreen accounts={accounts} onRefreshAccounts={loadData} />}
      </main>

      {showModal && (
        <DestinationModal
          initialUrl={sharedUrl || ''}
          sharedCaption={sharedText || undefined}
          accounts={accounts}
          onClose={() => { setShowModal(false); setSharedUrl(null); setSharedText(null); }}
          onSubmit={handleSubmitReel}
        />
      )}

      <nav className="tabbar">
        <button className={`tab ${activeTab === 'home' ? 'active' : ''}`} onClick={() => setActiveTab('home')}>
          <Layers size={20} strokeWidth={activeTab === 'home' ? 2.5 : 1.8} />
          <span>Pipeline</span>
        </button>
        <button className={`tab ${activeTab === 'history' ? 'active' : ''}`} onClick={() => setActiveTab('history')}>
          <Clock size={20} strokeWidth={activeTab === 'history' ? 2.5 : 1.8} />
          <span>History</span>
        </button>
        <button className={`tab ${activeTab === 'settings' ? 'active' : ''}`} onClick={() => setActiveTab('settings')}>
          <Settings size={20} strokeWidth={activeTab === 'settings' ? 2.5 : 1.8} />
          <span>Settings</span>
        </button>
      </nav>
    </div>
  );
};
