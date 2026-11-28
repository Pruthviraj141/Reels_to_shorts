import React, { useState } from 'react';
import { 
  Play, 
  Clock, 
  AlertCircle, 
  RotateCcw, 
  Zap, 
  ExternalLink, 
  Plus, 
  CheckCircle2, 
  Loader2, 
  RefreshCw,
  Download,
  FileCheck2,
  Sparkles,
  Share2,
  ListOrdered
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

const ACTIVE_STATUSES = [
  'RECEIVED', 
  'DOWNLOADING', 
  'EXTRACTING_METADATA', 
  'VALIDATING_VIDEO', 
  'GENERATING_CAPTION', 
  'UPLOADING_X', 
  'UPLOADING_YOUTUBE', 
  'UPLOADING_FACEBOOK', 
  'CLEANUP'
];

export const HomeScreen: React.FC<Props> = ({
  jobs,
  activeJobId,
  onRefresh,
  onOpenManualModal,
  onNavigateToSettings
}) => {
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [dismissedFailedId, setDismissedFailedId] = useState<string | null>(null);

  // Group jobs intelligently
  const processingJob = jobs.find(j => ACTIVE_STATUSES.includes(j.status));
  const queuedJobs = jobs.filter(j => j.status === 'QUEUED');
  const recentCompletedJobs = jobs.filter(j => 
    ['SUCCESS', 'PARTIAL_SUCCESS', 'FAILED'].includes(j.status) && j.id !== dismissedFailedId
  );

  // Spotlight card priority: processing job > user-focused activeJobId > first queued > latest completed
  const spotlightJob = processingJob || (activeJobId && activeJobId !== dismissedFailedId ? jobs.find(j => j.id === activeJobId) : null) || queuedJobs[0] || recentCompletedJobs[0];

  const handleRunNow = async (jobId: string) => {
    setActionLoading(jobId);
    try {
      await runNowJob(jobId);
      onRefresh();
    } catch (err: any) {
      alert(err.message || 'Failed to trigger run now');
    } finally {
      setActionLoading(null);
    }
  };

  const handleRetry = async (jobId: string) => {
    setActionLoading(jobId);
    try {
      await retryJob(jobId);
      onRefresh();
    } catch (err: any) {
      alert(err.message || 'Failed to retry job');
    } finally {
      setActionLoading(null);
    }
  };

  const renderStatusBadge = (status: string) => {
    switch (status) {
      case 'SUCCESS':
        return (
          <span className="ios-badge success">
            <CheckCircle2 size={12} strokeWidth={2.5} />
            <span>Published</span>
          </span>
        );
      case 'QUEUED':
        return (
          <span className="ios-badge queued">
            <Clock size={12} strokeWidth={2.5} />
            <span>In Queue</span>
          </span>
        );
      case 'FAILED':
        return (
          <span className="ios-badge failed">
            <AlertCircle size={12} strokeWidth={2.5} />
            <span>Failed</span>
          </span>
        );
      default:
        return (
          <span className="ios-badge processing">
            <Loader2 size={12} className="spin" strokeWidth={2.5} />
            <span>{status.replace(/_/g, ' ')}</span>
          </span>
        );
    }
  };

  // Helper to determine stage status for active job
  const getStageState = (currentStatus: string, stage: 'download' | 'validate' | 'caption' | 'upload') => {
    const statusOrder: Record<string, number> = {
      'RECEIVED': 0,
      'DOWNLOADING': 1,
      'EXTRACTING_METADATA': 1,
      'VALIDATING_VIDEO': 2,
      'GENERATING_CAPTION': 3,
      'UPLOADING_YOUTUBE': 4,
      'UPLOADING_FACEBOOK': 4,
      'CLEANUP': 4,
      'SUCCESS': 5,
      'PARTIAL_SUCCESS': 5,
    };
    const currentLevel = statusOrder[currentStatus] ?? 0;
    const stageLevels = { download: 1, validate: 2, caption: 3, upload: 4 };
    const targetLevel = stageLevels[stage];

    if (currentLevel > targetLevel) return 'done';
    if (currentLevel === targetLevel) return 'active';
    return 'pending';
  };

  return (
    <div className="ios-screen-body">
      {/* Top Banner Action */}
      <div className="ios-screen-top-bar">
        <div>
          <h1 className="ios-large-title">Pipeline</h1>
          <p className="ios-headline-sub">
            {processingJob ? '1 Reel actively cross-posting' : queuedJobs.length > 0 ? `${queuedJobs.length} Reels in Queue` : 'Ready to cross-post'}
          </p>
        </div>
        <div className="ios-top-actions">
          <button className="ios-icon-button" onClick={onRefresh} title="Refresh jobs">
            <RefreshCw size={17} strokeWidth={2.2} />
          </button>
          <button className="ios-action-pill" onClick={onOpenManualModal}>
            <Plus size={15} strokeWidth={2.5} />
            <span>New Reel</span>
          </button>
        </div>
      </div>

      {/* Spotlight Card: Active Job or Latest Completed */}
      {spotlightJob ? (
        <div className={`ios-card ios-spotlight-card ${ACTIVE_STATUSES.includes(spotlightJob.status) ? 'is-active-pipeline' : ''}`}>
          <div className="ios-card-top-meta">
            <span className="ios-caption-label">
              {ACTIVE_STATUSES.includes(spotlightJob.status) 
                ? '⚡ ACTIVE WORKFLOW IN PROGRESS' 
                : spotlightJob.status === 'QUEUED' 
                ? '⏳ WAITING IN QUEUE'
                : 'LATEST COMPLETED WORKFLOW'}
            </span>
            {renderStatusBadge(spotlightJob.status)}
          </div>

          <div className="ios-reel-source-display">
            <div className="ios-source-icon">IG</div>
            <div className="ios-source-text">
              <span className="ios-source-title">Instagram Reel</span>
              <span className="ios-source-url-small">{spotlightJob.source_url}</span>
            </div>
          </div>

          {/* Active 4-Step Pipeline Flow (Only shown when job is active) */}
          {ACTIVE_STATUSES.includes(spotlightJob.status) && (
            <div className="ios-pipeline-stages">
              <div className={`ios-stage-pill ${getStageState(spotlightJob.status, 'download')}`}>
                <Download size={12} />
                <span>1. Download</span>
              </div>
              <div className={`ios-stage-pill ${getStageState(spotlightJob.status, 'validate')}`}>
                <FileCheck2 size={12} />
                <span>2. Inspect</span>
              </div>
              <div className={`ios-stage-pill ${getStageState(spotlightJob.status, 'caption')}`}>
                <Sparkles size={12} />
                <span>3. AI Caption</span>
              </div>
              <div className={`ios-stage-pill ${getStageState(spotlightJob.status, 'upload')}`}>
                <Share2 size={12} />
                <span>4. Publish</span>
              </div>
            </div>
          )}

          {/* Destinations Output Grid */}
          <div className="ios-platform-grid">
            {/* YouTube Shorts Box */}
            <div className="ios-platform-item">
              <div className="ios-p-header">
                <div className="ios-p-brand yt">
                  <YoutubeIcon size={14} />
                </div>
                <span className="ios-p-name">YouTube Short</span>
              </div>
              <div className="ios-p-status-row">
                <span className={`ios-mini-status ${spotlightJob.youtube_status.toLowerCase()}`}>
                  {spotlightJob.youtube_status}
                </span>
                {spotlightJob.youtube_video_url && (
                  <a
                    href={spotlightJob.youtube_video_url}
                    target="_blank"
                    rel="noreferrer"
                    className="ios-p-open-link"
                  >
                    <span>Open</span>
                    <ExternalLink size={12} />
                  </a>
                )}
              </div>
            </div>

            {/* Facebook Reels Box */}
            <div className="ios-platform-item">
              <div className="ios-p-header">
                <div className="ios-p-brand fb">
                  <FacebookIcon size={14} />
                </div>
                <span className="ios-p-name">Facebook Reel</span>
              </div>
              <div className="ios-p-status-row">
                <span className={`ios-mini-status ${spotlightJob.facebook_status.toLowerCase()}`}>
                  {spotlightJob.facebook_status}
                </span>
                {spotlightJob.facebook_post_url && (
                  <a
                    href={spotlightJob.facebook_post_url}
                    target="_blank"
                    rel="noreferrer"
                    className="ios-p-open-link"
                  >
                    <span>Open</span>
                    <ExternalLink size={12} />
                  </a>
                )}
              </div>
            </div>
          </div>

          {/* Queued Waiting Notice (Clean, non-alarming) */}
          {spotlightJob.status === 'QUEUED' && (
            <div className="ios-notice-banner info">
              <div className="ios-notice-content">
                <div className="ios-notice-title">
                  <Clock size={15} strokeWidth={2.5} />
                  <span>
                    {spotlightJob.queue_position 
                      ? `Position #${spotlightJob.queue_position} in Queue` 
                      : 'Queued & Ready'}
                  </span>
                </div>
                <p className="ios-notice-desc">
                  {spotlightJob.queue_reason || 'Waiting for previous Reel workflow to finish. Auto-executes next.'}
                </p>
                {spotlightJob.scheduled_for && (
                  <span className="ios-notice-time">
                    Scheduled For: {new Date(spotlightJob.scheduled_for).toLocaleString([], { hour: '2-digit', minute: '2-digit', month: 'short', day: 'numeric' })}
                  </span>
                )}
              </div>
              <button
                className="ios-banner-btn run-now"
                onClick={() => handleRunNow(spotlightJob.id)}
                disabled={actionLoading === spotlightJob.id}
                title="Prioritize this Reel to run next"
              >
                <Zap size={14} strokeWidth={2.5} />
                <span>{actionLoading === spotlightJob.id ? 'Starting...' : 'Run Now'}</span>
              </button>
            </div>
          )}

          {/* Failed Notice with Retry and Dismiss */}
          {spotlightJob.status === 'FAILED' && (
            <div className="ios-notice-banner error">
              <div className="ios-notice-content">
                <div className="ios-notice-title">
                  <AlertCircle size={15} strokeWidth={2.5} />
                  <span>Publishing Failed</span>
                </div>
                <p className="ios-notice-desc">{spotlightJob.error_message || 'Destination API rejected upload.'}</p>
                {spotlightJob.error_message?.includes('sessionid') && onNavigateToSettings && (
                  <button 
                    className="ios-fix-hint-btn" 
                    onClick={onNavigateToSettings}
                    type="button"
                  >
                    <span>Tap to Add Instagram Cookie in Settings &rarr;</span>
                  </button>
                )}
              </div>
              <div className="ios-banner-actions">
                <button
                  className="ios-banner-btn retry"
                  onClick={() => handleRetry(spotlightJob.id)}
                  disabled={actionLoading === spotlightJob.id}
                >
                  <RotateCcw size={14} strokeWidth={2.5} />
                  <span>{actionLoading === spotlightJob.id ? 'Retrying...' : 'Retry'}</span>
                </button>
                <button
                  className="ios-banner-btn dismiss"
                  onClick={() => setDismissedFailedId(spotlightJob.id)}
                  title="Dismiss this error card"
                  type="button"
                >
                  <span>Dismiss</span>
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="ios-card ios-empty-hero">
          <div className="ios-empty-icon">
            <Play size={24} />
          </div>
          <h3>Ready to Cross-Post</h3>
          <p>Share any Instagram Reel using the native Share menu or tap New Reel above.</p>
        </div>
      )}

      {/* Dedicated Up Next In Queue Section */}
      {queuedJobs.length > 0 && (
        <>
          <div className="ios-section-header">
            <span>UP NEXT IN QUEUE ({queuedJobs.length})</span>
          </div>

          <div className="ios-queue-list">
            {queuedJobs.map((qJob, idx) => (
              <div key={qJob.id} className="ios-card ios-queue-item-card">
                <div className="ios-queue-item-left">
                  <div className="ios-queue-badge">
                    <span>#{qJob.queue_position || idx + 1}</span>
                  </div>
                  <div className="ios-queue-info">
                    <span className="ios-queue-url">
                      {qJob.source_url.replace(/^https?:\/\/(www\.)?instagram\.com\//, '')}
                    </span>
                    <span className="ios-queue-subtext">
                      {qJob.queue_reason || 'Waiting in line — will auto-start'}
                    </span>
                  </div>
                </div>

                <div className="ios-queue-item-right">
                  <button
                    className="ios-mini-action-btn"
                    onClick={() => handleRunNow(qJob.id)}
                    disabled={actionLoading === qJob.id}
                    title="Prioritize to run immediately"
                  >
                    <Zap size={13} strokeWidth={2.5} />
                    <span>Run Now</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Recent Activity Section */}
      <div className="ios-section-header">
        <span>RECENT ACTIVITY</span>
      </div>

      <div className="ios-grouped-list">
        {jobs.length === 0 ? (
          <div className="ios-empty-row">No jobs in queue</div>
        ) : (
          jobs.slice(0, 8).map((job) => (
            <div key={job.id} className="ios-list-row">
              <div className="ios-row-main">
                <div className="ios-row-url">
                  {job.source_url.replace(/^https?:\/\/(www\.)?instagram\.com\//, '')}
                </div>
                <div className="ios-row-meta">
                  <span>{new Date(job.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                  <span className="ios-dot-separator">&bull;</span>
                  <span>YT: {job.youtube_status}</span>
                  <span className="ios-dot-separator">&bull;</span>
                  <span>FB: {job.facebook_status}</span>
                </div>
              </div>
              <div className="ios-row-end">
                {renderStatusBadge(job.status)}
                {job.status === 'QUEUED' && (
                  <button
                    className="ios-mini-action-btn"
                    onClick={() => handleRunNow(job.id)}
                    disabled={actionLoading === job.id}
                    title="Run Now"
                  >
                    <Zap size={13} strokeWidth={2.5} />
                  </button>
                )}
                {job.status === 'FAILED' && (
                  <button
                    className="ios-mini-action-btn retry"
                    onClick={() => handleRetry(job.id)}
                    disabled={actionLoading === job.id}
                    title="Retry"
                  >
                    <RotateCcw size={13} strokeWidth={2.5} />
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
