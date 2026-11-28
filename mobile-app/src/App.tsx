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

  // Incoming Share Intent state
  const [sharedUrl, setSharedUrl] = useState<string | null>(null);
  const [sharedText, setSharedText] = useState<string | null>(null);
  const [showDestinationModal, setShowDestinationModal] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [acc, jobList] = await Promise.all([
        fetchAccounts().catch(() => null),
        fetchJobs().catch(() => [])
      ]);
      if (acc) setAccounts(acc);
      if (jobList) setJobs(jobList);
    } catch (err) {
      console.error('Error refreshing data:', err);
    }
  }, []);

  // Check for native shared Intent on launch & periodically
  const checkPendingShares = useCallback(async () => {
    try {
      const share = await getPendingShare();
      if (share && share.url) {
        setSharedUrl(share.url);
        setSharedText(share.sharedText);
        setShowDestinationModal(true);
        await clearPendingShare();
      }
    } catch (err) {
      console.error('Error checking pending share:', err);
    }
  }, []);

  useEffect(() => {
    loadData();
    checkPendingShares();

    // Poll jobs and check shares
    const interval = setInterval(() => {
      loadData();
      checkPendingShares();
    }, 4000);

    return () => clearInterval(interval);
  }, [loadData, checkPendingShares]);

  const handleSubmitReel = async (url: string, destination: 'youtube' | 'facebook' | 'all', instructions: string) => {
    const finalUrl = url.trim();
    if (!finalUrl) return;
    const res = await submitJob({
      source_url: finalUrl,
      destination,
      shared_text: sharedText || undefined,
      user_instructions: instructions || undefined,
    });
    setActiveJobId(res.job_id);
    setActiveTab('home');
    setShowDestinationModal(false);
    setSharedUrl(null);
    setSharedText(null);
    loadData();
  };

  const handleOpenManualModal = () => {
    setSharedUrl('');
    setSharedText(null);
    setShowDestinationModal(true);
  };

  const isAnyConnected = accounts?.youtube.connected || accounts?.facebook.connected;

  return (
    <div className="ios-app-wrapper">
      {/* iOS Top Navigation Bar with Blur */}
      <header className="ios-nav-bar">
        <div className="ios-nav-brand">
          <span className="ios-brand-title">ReelBridge</span>
        </div>
        <div className="ios-nav-status">
          <span className={`ios-status-indicator ${isAnyConnected ? 'connected' : 'disconnected'}`} />
          <span className="ios-status-text">{isAnyConnected ? 'Online' : 'Offline'}</span>
        </div>
      </header>

      {/* Main View Area */}
      <main className="ios-main-content">
        {activeTab === 'home' && (
          <HomeScreen
            jobs={jobs}
            activeJobId={activeJobId}
            onRefresh={loadData}
            onOpenManualModal={handleOpenManualModal}
            onNavigateToSettings={() => setActiveTab('settings')}
          />
        )}
        {activeTab === 'history' && (
          <HistoryScreen jobs={jobs} onRefresh={loadData} />
        )}
        {activeTab === 'settings' && (
          <SettingsScreen accounts={accounts} onRefreshAccounts={loadData} />
        )}
      </main>

      {/* Destination Selection iOS Bottom Sheet */}
      {showDestinationModal && (
        <DestinationModal
          initialUrl={sharedUrl || ''}
          sharedCaption={sharedText || undefined}
          accounts={accounts}
          onClose={() => {
            setShowDestinationModal(false);
            setSharedUrl(null);
            setSharedText(null);
          }}
          onSubmit={handleSubmitReel}
        />
      )}

      {/* Native iOS Frosted Bottom Tab Bar */}
      <nav className="ios-tab-bar">
        <button
          className={`ios-tab-item ${activeTab === 'home' ? 'active' : ''}`}
          onClick={() => setActiveTab('home')}
        >
          <Layers size={21} strokeWidth={activeTab === 'home' ? 2.5 : 1.8} />
          <span>Pipeline</span>
        </button>

        <button
          className={`ios-tab-item ${activeTab === 'history' ? 'active' : ''}`}
          onClick={() => setActiveTab('history')}
        >
          <Clock size={21} strokeWidth={activeTab === 'history' ? 2.5 : 1.8} />
          <span>History</span>
        </button>

        <button
          className={`ios-tab-item ${activeTab === 'settings' ? 'active' : ''}`}
          onClick={() => setActiveTab('settings')}
        >
          <Settings size={21} strokeWidth={activeTab === 'settings' ? 2.5 : 1.8} />
          <span>Settings</span>
        </button>
      </nav>
    </div>
  );
};
