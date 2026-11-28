import React from 'react';
import { ExternalLink, RefreshCw, Film } from 'lucide-react';
import { YoutubeIcon, FacebookIcon } from '../components/Icons';
import type { Job } from '../types';

interface Props { jobs: Job[]; onRefresh: () => void; }

export const HistoryScreen: React.FC<Props> = ({ jobs, onRefresh }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
    <div className="screen-header">
      <div>
        <h1 className="page-title">History</h1>
        <p className="page-sub">{jobs.length} published reels</p>
      </div>
      <button className="btn-icon" onClick={onRefresh}><RefreshCw size={15} /></button>
    </div>

    {jobs.length === 0 ? (
      <div className="empty-hero">
        <div className="empty-hero-icon"><Film size={22} /></div>
        <h3>No history yet</h3>
        <p>Your cross-posted reels will appear here with live links.</p>
      </div>
    ) : (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {jobs.map(job => {
          const short = job.source_url.replace(/^https?:\/\/(www\.)?instagram\.com\//, '');
          const statusColor = job.status === 'SUCCESS' ? 'var(--green)' : job.status === 'FAILED' ? 'var(--red)' : 'var(--amber)';
          return (
            <div key={job.id} className="history-card">
              <div className="history-top">
                <span className="history-time">
                  {new Date(job.created_at).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                </span>
                <span style={{ fontSize: '0.68rem', fontWeight: 700, color: statusColor }}>{job.status}</span>
              </div>
              <div className="history-url">{short}</div>
              <div className="history-links">
                {job.youtube_video_url && (
                  <a href={job.youtube_video_url} target="_blank" rel="noreferrer" className="history-link yt">
                    <YoutubeIcon size={12} />YouTube Short<ExternalLink size={10} />
                  </a>
                )}
                {job.facebook_post_url && (
                  <a href={job.facebook_post_url} target="_blank" rel="noreferrer" className="history-link fb">
                    <FacebookIcon size={11} />Facebook Reel<ExternalLink size={10} />
                  </a>
                )}
                {!job.youtube_video_url && !job.facebook_post_url && (
                  <span className="history-no-link">
                    {job.status === 'QUEUED' ? 'Queued' : job.status === 'FAILED' ? 'Failed to publish' : 'Processing...'}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    )}
  </div>
);
