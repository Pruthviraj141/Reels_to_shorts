import { getStoredApiBase } from './nativeBridge';
import type { AccountStatus, Job } from '../types';

export const fetchAccounts = async (): Promise<AccountStatus> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/accounts`);
  if (!res.ok) throw new Error(`Failed to fetch accounts (${res.status})`);
  return res.json();
};

export const fetchJobs = async (): Promise<Job[]> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/jobs`);
  if (!res.ok) throw new Error(`Failed to fetch jobs (${res.status})`);
  return res.json();
};

export const fetchJobDetail = async (jobId: string): Promise<Job> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/jobs/${jobId}`);
  if (!res.ok) throw new Error(`Failed to fetch job ${jobId}`);
  return res.json();
};

export const submitJob = async (params: {
  source_url: string;
  destination: 'youtube' | 'facebook' | 'all';
  shared_text?: string;
  user_instructions?: string;
}): Promise<{ job_id: string; status: string }> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/jobs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.detail || 'Failed to submit publishing job');
  }
  return data;
};

export const runNowJob = async (jobId: string): Promise<void> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/jobs/${jobId}/run_now`, { method: 'POST' });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || 'Failed to trigger run now');
  }
};

export const retryJob = async (jobId: string): Promise<void> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/jobs/${jobId}/retry`, { method: 'POST' });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || 'Failed to retry job');
  }
};

export const updateFacebookToken = async (token: string): Promise<{ success: boolean; page_name: string; message: string }> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/facebook/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.detail || 'Failed to update Facebook token');
  }
  return data;
};

export const fetchInstagramStatus = async (): Promise<{ configured: boolean; has_session_id: boolean; has_cookies_file: boolean }> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/instagram/status`);
  if (!res.ok) throw new Error('Failed to fetch Instagram status');
  return res.json();
};

export const updateInstagramSession = async (sessionId: string): Promise<{ success: boolean; message: string }> => {
  const base = await getStoredApiBase();
  const res = await fetch(`${base}/api/v1/instagram/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.detail || 'Failed to update Instagram session ID');
  }
  return data;
};

