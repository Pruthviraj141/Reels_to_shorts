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

export const DestinationModal: React.FC<Props> = ({ initialUrl = '', sharedCaption, accounts, onClose, onSubmit }) => {
  const [url, setUrl]         = useState(initialUrl);
  const [dest, setDest]       = useState<'youtube' | 'facebook' | 'all'>('all');
  const [note, setNote]       = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError]     = useState<string | null>(null);

  const ytOk = accounts?.youtube.connected ?? false;
  const fbOk = accounts?.facebook.connected ?? false;

  const handlePaste = async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) setUrl(text.trim());
    } catch {}
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = url.trim();
    if (!clean) { setError('Enter a Reel URL'); return; }
    if (!clean.includes('instagram.com/')) { setError('Must be an instagram.com URL (e.g. https://www.instagram.com/reel/...)'); return; }
    setLoading(true); setError(null);
    try { await onSubmit(clean, dest, note); }
    catch (e: any) { setError(e.message || 'Submission failed'); }
    finally { setLoading(false); }
  };

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" onClick={e => e.stopPropagation()}>
        <div className="drag-handle" />

        <div className="sheet-header">
          <span className="sheet-title">Publish Reel</span>
          <button className="close-btn" onClick={onClose} aria-label="Close"><X size={16} /></button>
        </div>

        {error && <div className="error-callout">{error}</div>}

        <form onSubmit={handleSubmit} className="sheet-gap">
          {/* URL */}
          <div>
            <p className="section-label">Reel URL</p>
            <div className="url-box">
              <Link size={15} className="url-box-icon" />
              <input
                className="url-field"
                type="url"
                placeholder="https://www.instagram.com/reel/..."
                value={url}
                onChange={e => setUrl(e.target.value)}
                autoFocus={!initialUrl}
                required
              />
              <button type="button" className="paste-btn" onClick={handlePaste}>
                <ClipboardPaste size={13} />Paste
              </button>
            </div>
            {sharedCaption && <p className="caption-snippet mt8">"{sharedCaption.slice(0, 100)}..."</p>}
          </div>

          {/* Destinations */}
          <div>
            <p className="section-label">Destination</p>
            <div className="dest-group">
              <div className={`dest-row ${dest === 'all' ? 'selected' : ''} ${!ytOk && !fbOk ? 'disabled' : ''}`}
                onClick={() => (ytOk || fbOk) && setDest('all')}>
                <div className="dest-icon all"><Globe size={18} color="var(--text2)" /></div>
                <div className="dest-info">
                  <div className="dest-name">All platforms</div>
                  <div className="dest-sub">YouTube Shorts + Facebook Reels</div>
                </div>
                <div className={`radio ${dest === 'all' ? 'on' : ''}`}>{dest === 'all' && <Check size={12} strokeWidth={3} color="#fff" />}</div>
              </div>

              <div className={`dest-row ${dest === 'youtube' ? 'selected' : ''} ${!ytOk ? 'disabled' : ''}`}
                onClick={() => ytOk && setDest('youtube')}>
                <div className="dest-icon yt"><YoutubeIcon size={18} /></div>
                <div className="dest-info">
                  <div className="dest-name">YouTube Shorts only</div>
                  <div className="dest-sub">{ytOk ? accounts?.youtube.channel_name || 'Connected' : 'Not connected'}</div>
                </div>
                <div className={`radio ${dest === 'youtube' ? 'on' : ''}`}>{dest === 'youtube' && <Check size={12} strokeWidth={3} color="#fff" />}</div>
              </div>

              <div className={`dest-row ${dest === 'facebook' ? 'selected' : ''} ${!fbOk ? 'disabled' : ''}`}
                onClick={() => fbOk && setDest('facebook')}>
                <div className="dest-icon fb"><FacebookIcon size={18} /></div>
                <div className="dest-info">
                  <div className="dest-name">Facebook Reels only</div>
                  <div className="dest-sub">{fbOk ? accounts?.facebook.page_name || 'Connected' : 'Not connected'}</div>
                </div>
                <div className={`radio ${dest === 'facebook' ? 'on' : ''}`}>{dest === 'facebook' && <Check size={12} strokeWidth={3} color="#fff" />}</div>
              </div>
            </div>
          </div>

          {/* Note */}
          <div>
            <p className="section-label">Caption note (optional)</p>
            <div className="url-box">
              <Sparkles size={15} className="url-box-icon" />
              <input className="url-field" type="text" placeholder="e.g. 3 hashtags, hype tone" value={note} onChange={e => setNote(e.target.value)} />
            </div>
          </div>

          <button type="submit" className="btn-full primary" disabled={loading || (!ytOk && !fbOk) || !url.trim()}>
            <Send size={15} />{loading ? 'Starting...' : 'Start cross-post'}
          </button>
        </form>
      </div>
    </div>
  );
};
