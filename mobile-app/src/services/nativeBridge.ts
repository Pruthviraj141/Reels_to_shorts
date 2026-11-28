import { registerPlugin } from '@capacitor/core';
import type { PendingShare } from '../types';

export interface NativeBridgePlugin {
  getPendingShare(): Promise<PendingShare>;
  clearPendingShare(): Promise<void>;
  getApiBaseUrl(): Promise<{ url: string }>;
  setApiBaseUrl(options: { url: string }): Promise<void>;
}

const NativeBridge = registerPlugin<NativeBridgePlugin>('NativeBridge');

export const getPendingShare = async (): Promise<PendingShare> => {
  try {
    return await NativeBridge.getPendingShare();
  } catch {
    // In web dev mode fallback to sessionStorage
    const url = sessionStorage.getItem('pending_share_url');
    const sharedText = sessionStorage.getItem('pending_share_text');
    return { url, sharedText };
  }
};

export const clearPendingShare = async (): Promise<void> => {
  try {
    await NativeBridge.clearPendingShare();
  } catch {
    sessionStorage.removeItem('pending_share_url');
    sessionStorage.removeItem('pending_share_text');
  }
};

export const getStoredApiBase = async (): Promise<string> => {
  try {
    const res = await NativeBridge.getApiBaseUrl();
    if (res && res.url) return res.url;
  } catch {}
  return localStorage.getItem('api_base_url') || 'https://18.215.164.180.sslip.io';
};

export const setStoredApiBase = async (url: string): Promise<void> => {
  localStorage.setItem('api_base_url', url);
  try {
    await NativeBridge.setApiBaseUrl({ url });
  } catch {}
};

