import React from 'react';
import { ExternalLink, RefreshCw, Film } from 'lucide-react';
import { YoutubeIcon, FacebookIcon } from '../components/Icons';
import type { Job } from '../types';

interface Props {
  jobs: Job[];
  onRefresh: () => void;
}

export const HistoryScreen: React.FC<Props> = ({ jobs, onRefresh }) => {
  return (
    <div className="ios-screen-body">
      <div className="ios-screen-top-bar">
        <div>
          <h1 className="ios-large-title">History</h1>
          <p className="ios-headline-sub">All processed and published Reels</p>
        </div>
        <button className="ios-icon-button" onClick={onRefresh} title="Refresh history">
          <RefreshCw size={17} strokeWidth={2.2} />
        </button>
      </div>

      <div className="ios-section-header">
        <span>ALL JOBS ({jobs.length})</span>
      </div>

      <div className="ios-history-stream">
        {jobs.length === 0 ? (
          <div className="ios-card ios-empty-hero">
            <div className="ios-empty-icon">
              <Film size={24} />
            </div>
            <h3>No Publishing History</h3>
            <p>Your cross-posted Reels will appear here with live links.</p>
          </div>
        ) : (
          jobs.map((job) => {
            const shortUrl = job.source_url.replace(/^https?:\/\/(www\.)?instagram\.com\//, '');
            return (
              <div key={job.id} className="ios-card ios-history-item">
                <div className="ios-card-top-meta">
                  <span className="ios-timestamp">
                    {new Date(job.created_at).toLocaleString([], {
                      month: 'short',
                      day: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit'
                    })}
                  </span>
                  <span className={`ios-mini-status ${job.status.toLowerCase()}`}>
                    {job.status}
                  </span>
                </div>

                <div className="ios-history-url-row">
                  <span className="ios-history-url">{shortUrl}</span>
                </div>

                <div className="ios-history-links-bar">
                  {job.youtube_video_url ? (
                    <a
                      href={job.youtube_video_url}
                      target="_blank"
                      rel="noreferrer"
                      className="ios-history-link-btn yt"
                    >
                      <YoutubeIcon size={13} />
                      <span>YouTube Short</span>
                      <ExternalLink size={11} />
                    </a>
                  ) : null}

                  {job.facebook_post_url ? (
                    <a
                      href={job.facebook_post_url}
                      target="_blank"
                      rel="noreferrer"
                      className="ios-history-link-btn fb"
                    >
                      <FacebookIcon size={12} />
                      <span>Facebook Reel</span>
                      <ExternalLink size={11} />
                    </a>
                  ) : null}

                  {!job.youtube_video_url && !job.facebook_post_url && (
                    <span className="ios-no-links-text">
                      {job.status === 'QUEUED'
                        ? 'Queued for reset'
                        : job.status === 'FAILED'
                        ? 'Publishing unsuccessful'
                        : 'Processing...'}
                    </span>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
