import React, { useState } from 'react';
import {
  Play, Clock, AlertCircle, RotateCcw, Zap,
  ExternalLink, Plus, CheckCircle2, Loader2, RefreshCw
} from 'lucide-react';
import { YoutubeIcon, FacebookIcon } from '../components/Icons';
import type { Job } from '../types';
import { runNowJob, retryJob } from '../services/api';

interface Props {
  jobs: Job[];
  activeJobId: string | null;
  onRefresh: () => void;
  onOpenManualModal: () => void;
  onNavigateToSettings?: () => void;
}

const ACTIVE = ['RECEIVED','DOWNLOADING','EXTRACTING_METADATA','VALIDATING_VIDEO','GENERATING_CAPTION','UPLOADING_X','UPLOADING_YOUTUBE','UPLOADING_FACEBOOK','CLEANUP'];

function progressFromStatus(s: string): number {
  const map: Record<string, number> = { RECEIVED: 10, DOWNLOADING: 25, EXTRACTING_METADATA: 35, VALIDATING_VIDEO: 50, GENERATING_CAPTION: 65, UPLOADING_YOUTUBE: 80, UPLOADING_FACEBOOK: 90, UPLOADING_X: 85, CLEANUP: 95 };
  return map[s] ?? 15;
}

function labelFromStatus(s: string): string {
  const map: Record<string, string> = { RECEIVED: 'Starting...', DOWNLOADING: 'Downloading reel...', EXTRACTING_METADATA: 'Reading metadata...', VALIDATING_VIDEO: 'Checking video format...', GENERATING_CAPTION: 'Generating captions...', UPLOADING_YOUTUBE: 'Uploading to YouTube...', UPLOADING_FACEBOOK: 'Uploading to Facebook...', UPLOADING_X: 'Posting to X...', CLEANUP: 'Finishing up...' };
  return map[s] ?? s.replace(/_/g, ' ');
}

export const HomeScreen: React.FC<Props> = ({ jobs, activeJobId, onRefresh, onOpenManualModal, onNavigateToSettings }) => {
  const [loading, setLoading] = useState<string | null>(null);
  const [dismissed, setDismissed] = useState<string | null>(null);

  const processingJob = jobs.find(j => ACTIVE.includes(j.status));
  const queuedJobs = jobs.filter(j => j.status === 'QUEUED');
  const spotlight = processingJob
    || (activeJobId && activeJobId !== dismissed ? jobs.find(j => j.id === activeJobId) : null)
    || queuedJobs[0]
    || jobs.filter(j => ['SUCCESS','PARTIAL_SUCCESS','FAILED'].includes(j.status) && j.id !== dismissed)[0];

  const handleRunNow = async (id: string) => {
    setLoading(id);
    try { await runNowJob(id); onRefresh(); } catch (e: any) { alert(e.message); } finally { setLoading(null); }
  };
  const handleRetry = async (id: string) => {
    setLoading(id);
    try { await retryJob(id); onRefresh(); } catch (e: any) { alert(e.message); } finally { setLoading(null); }
  };

  const Badge = ({ status }: { status: string }) => {
    if (status === 'SUCCESS')      return <span className="badge success"><CheckCircle2 size={11} />Published</span>;
    if (status === 'QUEUED')       return <span className="badge queued"><Clock size={11} />Queued</span>;
    if (status === 'FAILED')       return <span className="badge failed"><AlertCircle size={11} />Failed</span>;
    if (status === 'PARTIAL_SUCCESS') return <span className="badge queued">Partial</span>;
    return <span className="badge active"><Loader2 size={11} className="spin" />{status.replace(/_/g,' ')}</span>;
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Header */}
      <div className="screen-header">
        <div>
          <h1 className="page-title">Pipeline</h1>
          <p className="page-sub">
            {processingJob ? 'Processing a reel now' : queuedJobs.length > 0 ? `${queuedJobs.length} in queue` : 'Ready'}
          </p>
        </div>
        <div className="header-actions">
          <button className="btn-icon" onClick={onRefresh}><RefreshCw size={15} /></button>
          <button className="btn-pill" onClick={onOpenManualModal}><Plus size={14} />New Reel</button>
        </div>
      </div>

      {/* Spotlight */}
      {spotlight ? (
        <div className="active-card">
          <div className="active-card-header">
            <span className="active-label">
              {ACTIVE.includes(spotlight.status) ? 'Processing' : spotlight.status === 'QUEUED' ? 'Next up' : 'Latest'}
            </span>
            <Badge status={spotlight.status} />
          </div>

          <div className="source-row">
            <div className="ig-avatar">IG</div>
            <div className="source-info">
              <div className="source-name">Instagram Reel</div>
              <div className="source-url">{spotlight.source_url}</div>
            </div>
          </div>

          {ACTIVE.includes(spotlight.status) && (
            <div className="progress-row">
              <div className="progress-label">{labelFromStatus(spotlight.status)}</div>
              <div className="progress-bar-bg">
                <div className="progress-bar-fill" style={{ width: `${progressFromStatus(spotlight.status)}%` }} />
              </div>
            </div>
          )}

          <div className="platform-row">
            <div className="platform-item">
              <div className="platform-header">
                <div className="platform-icon yt"><YoutubeIcon size={12} /></div>
                <span className="platform-name">YouTube</span>
              </div>
              <div className="platform-status-row">
                <span className={`platform-status ${spotlight.youtube_status.toLowerCase()}`}>{spotlight.youtube_status}</span>
                {spotlight.youtube_video_url && (
                  <a href={spotlight.youtube_video_url} target="_blank" rel="noreferrer" className="platform-link">
                    Open <ExternalLink size={10} />
                  </a>
                )}
              </div>
            </div>
            <div className="platform-item">
              <div className="platform-header">
                <div className="platform-icon fb"><FacebookIcon size={12} /></div>
                <span className="platform-name">Facebook</span>
              </div>
              <div className="platform-status-row">
                <span className={`platform-status ${spotlight.facebook_status.toLowerCase()}`}>{spotlight.facebook_status}</span>
                {spotlight.facebook_post_url && (
                  <a href={spotlight.facebook_post_url} target="_blank" rel="noreferrer" className="platform-link">
                    Open <ExternalLink size={10} />
                  </a>
                )}
              </div>
            </div>
          </div>

          {spotlight.status === 'QUEUED' && (
            <div className="alert info">
              <div className="alert-body">
                <div className="alert-title"><Clock size={14} />Position {spotlight.queue_position ?? '—'} in queue</div>
                <p className="alert-desc">{spotlight.queue_reason || 'Will auto-start when current reel finishes.'}</p>
              </div>
              <button className="alert-btn runnow" onClick={() => handleRunNow(spotlight.id)} disabled={loading === spotlight.id}>
                <Zap size={12} />{loading === spotlight.id ? '...' : 'Run now'}
              </button>
            </div>
          )}

          {spotlight.status === 'FAILED' && (
            <div className="alert error">
              <div className="alert-body">
                <div className="alert-title"><AlertCircle size={14} />Publishing failed</div>
                <p className="alert-desc">{spotlight.error_message || 'Upload rejected by destination API.'}</p>
                {spotlight.error_message?.includes('sessionid') && onNavigateToSettings && (
                  <button className="alert-hint-btn" onClick={onNavigateToSettings}>Fix: add Instagram cookie in Settings →</button>
                )}
                <div className="alert-actions">
                  <button className="alert-btn retry" onClick={() => handleRetry(spotlight.id)} disabled={loading === spotlight.id}>
                    <RotateCcw size={12} />{loading === spotlight.id ? '...' : 'Retry'}
                  </button>
                  <button className="alert-btn dismiss" onClick={() => setDismissed(spotlight.id)}>Dismiss</button>
                </div>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="empty-hero">
          <div className="empty-hero-icon"><Play size={22} /></div>
          <h3>Ready to cross-post</h3>
          <p>Share any public Instagram Reel using the Share menu, or tap New Reel above.</p>
        </div>
      )}

      {/* Queue */}
      {queuedJobs.length > 0 && (
        <>
          <p className="section-label">Queue ({queuedJobs.length})</p>
          <div className="list-group">
            {queuedJobs.map((j, i) => (
              <div key={j.id} className="list-row">
                <div className="queue-num">#{j.queue_position ?? i + 1}</div>
                <div className="list-row-left" style={{ paddingLeft: 8 }}>
                  <div className="list-row-url">{j.source_url.replace(/^https?:\/\/(www\.)?instagram\.com\//, '')}</div>
                  <div className="list-row-meta">{j.queue_reason || 'Waiting...'}</div>
                </div>
                <button className="mini-btn runnow" onClick={() => handleRunNow(j.id)} disabled={loading === j.id}>
                  <Zap size={11} />Run
                </button>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Recent */}
      <p className="section-label">Recent</p>
      <div className="list-group">
        {jobs.length === 0 ? (
          <div className="empty-row">No jobs yet</div>
        ) : (
          jobs.slice(0, 8).map(j => (
            <div key={j.id} className="list-row">
              <div className="list-row-left">
                <div className="list-row-url">{j.source_url.replace(/^https?:\/\/(www\.)?instagram\.com\//, '')}</div>
                <div className="list-row-meta">
                  <span>{new Date(j.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                  <span className="sep">·</span>
                  <span>YT: {j.youtube_status}</span>
                  <span className="sep">·</span>
                  <span>FB: {j.facebook_status}</span>
                </div>
              </div>
              <div className="list-row-right">
                <Badge status={j.status} />
                {j.status === 'QUEUED' && (
                  <button className="mini-btn runnow" onClick={() => handleRunNow(j.id)} disabled={loading === j.id}><Zap size={11} /></button>
                )}
                {j.status === 'FAILED' && (
                  <button className="mini-btn retry" onClick={() => handleRetry(j.id)} disabled={loading === j.id}><RotateCcw size={11} /></button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
