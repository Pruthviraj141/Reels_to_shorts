import React, { useState } from 'react';
import { X, Check, Globe, Sparkles, Send, Link, ClipboardPaste } from 'lucide-react';
import { YoutubeIcon, FacebookIcon } from './Icons';
import type { AccountStatus } from '../types';

interface Props {
  initialUrl?: string;
  sharedCaption?: string;
  accounts: AccountStatus | null;
  onClose: () => void;
  onSubmit: (url: string, destination: 'youtube' | 'facebook' | 'all', instructions: string) => Promise<void>;
}

export const DestinationModal: React.FC<Props> = ({
  initialUrl = '',
  sharedCaption,
  accounts,
  onClose,
  onSubmit
}) => {
  const [url, setUrl] = useState(initialUrl);
  const [destination, setDestination] = useState<'youtube' | 'facebook' | 'all'>('all');
  const [instructions, setInstructions] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ytConnected = accounts?.youtube.connected ?? false;
  const fbConnected = accounts?.facebook.connected ?? false;

  const handlePaste = async () => {
    try {
      if (navigator.clipboard && navigator.clipboard.readText) {
        const text = await navigator.clipboard.readText();
        if (text) setUrl(text.trim());
      }
    } catch {
      // ignore
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanUrl = url.trim();
    if (!cleanUrl) {
      setError('Please enter an Instagram Reel URL');
      return;
    }
    if (!cleanUrl.includes('instagram.com/')) {
      setError('Only valid Instagram Reel or post URLs are supported (e.g. https://www.instagram.com/reel/...)');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      await onSubmit(cleanUrl, destination, instructions);
    } catch (err: any) {
      setError(err.message || 'Submission failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ios-sheet-backdrop" onClick={onClose}>
      <div className="ios-sheet-container" onClick={(e) => e.stopPropagation()}>
        {/* iOS Drag Handle */}
        <div className="ios-drag-handle" />

        <div className="ios-sheet-header">
          <div>
            <h2 className="ios-sheet-title">Publish Reel</h2>
            <p className="ios-sheet-subtitle">Cross-post to Shorts & Reels</p>
          </div>
          <button className="ios-close-btn" onClick={onClose} aria-label="Close">
            <X size={18} strokeWidth={2.5} />
          </button>
        </div>

        {error && (
          <div className="ios-error-callout">
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          {/* Reel URL Input Field */}
          <div className="ios-section-label">INSTAGRAM REEL URL</div>
          <div className="ios-url-input-box">
            <div className="ios-url-icon">
              <Link size={16} />
            </div>
            <input
              type="url"
              className="ios-url-text-field"
              placeholder="https://www.instagram.com/reel/..."
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              autoFocus={!initialUrl}
              required
            />
            <button type="button" className="ios-paste-btn" onClick={handlePaste} title="Paste from clipboard">
              <ClipboardPaste size={15} />
              <span>Paste</span>
            </button>
          </div>

          {sharedCaption && (
            <p className="ios-caption-snippet">"{sharedCaption.slice(0, 110)}..."</p>
          )}

          <div className="ios-section-label">DESTINATIONS</div>
          
          <div className="ios-dest-group">
            {/* Both YouTube & Facebook (Recommended) */}
            <div
              className={`ios-dest-row ${destination === 'all' ? 'selected' : ''} ${(!ytConnected && !fbConnected) ? 'disabled' : ''}`}
              onClick={() => (ytConnected || fbConnected) && setDestination('all')}
            >
              <div className="ios-dest-icon both">
                <Globe size={18} />
              </div>
              <div className="ios-dest-details">
                <div className="ios-dest-name">All Platforms</div>
                <div className="ios-dest-status">YouTube Shorts + Facebook Reels</div>
              </div>
              <div className={`ios-radio-circle ${destination === 'all' ? 'active' : ''}`}>
                {destination === 'all' && <Check size={14} strokeWidth={3} />}
              </div>
            </div>

            {/* YouTube Shorts */}
            <div
              className={`ios-dest-row ${destination === 'youtube' ? 'selected' : ''} ${!ytConnected ? 'disabled' : ''}`}
              onClick={() => ytConnected && setDestination('youtube')}
            >
              <div className="ios-dest-icon yt">
                <YoutubeIcon size={18} />
              </div>
              <div className="ios-dest-details">
                <div className="ios-dest-name">YouTube Shorts Only</div>
                <div className="ios-dest-status">
                  {ytConnected ? accounts?.youtube.channel_name || 'Connected' : 'Not Connected'}
                </div>
              </div>
              <div className={`ios-radio-circle ${destination === 'youtube' ? 'active' : ''}`}>
                {destination === 'youtube' && <Check size={14} strokeWidth={3} />}
              </div>
            </div>

            {/* Facebook Reels */}
            <div
              className={`ios-dest-row ${destination === 'facebook' ? 'selected' : ''} ${!fbConnected ? 'disabled' : ''}`}
              onClick={() => fbConnected && setDestination('facebook')}
            >
              <div className="ios-dest-icon fb">
                <FacebookIcon size={18} />
              </div>
              <div className="ios-dest-details">
                <div className="ios-dest-name">Facebook Reels Only</div>
                <div className="ios-dest-status">
                  {fbConnected ? accounts?.facebook.page_name || 'Connected' : 'Not Connected'}
                </div>
              </div>
              <div className={`ios-radio-circle ${destination === 'facebook' ? 'active' : ''}`}>
                {destination === 'facebook' && <Check size={14} strokeWidth={3} />}
              </div>
            </div>
          </div>

          {/* AI Instructions */}
          <div className="ios-section-label" style={{ marginTop: '1.25rem' }}>CUSTOM AI PROMPT (OPTIONAL)</div>
          <div className="ios-input-wrapper">
            <Sparkles size={16} className="ios-input-icon" />
            <input
              type="text"
              className="ios-text-input"
              placeholder="e.g. Add 3 viral tech hashtags and hype tone"
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
            />
          </div>

          <div className="ios-privacy-notice">
            <span className="ios-privacy-dot" />
            <span>Clean, auto-normalized 9:16 vertical video with zero storage leak.</span>
          </div>

          <div className="ios-sheet-actions">
            <button
              type="submit"
              className="ios-primary-btn"
              disabled={loading || (!ytConnected && !fbConnected) || !url.trim()}
            >
              <Send size={16} />
              <span>{loading ? 'Publishing...' : 'Start Cross-Post'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
