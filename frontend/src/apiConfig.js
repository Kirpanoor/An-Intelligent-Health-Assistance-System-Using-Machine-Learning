/**
 * apiConfig.js
 * Centralized API base URL configuration for Cloud Deployment (Render) and Local Development.
 *
 * In Production on Render:
 *   Configure VITE_API_BASE_URL (e.g. "https://ihas-backend.onrender.com")
 *
 * In Local Development:
 *   Defaults to empty string ("") so calls use Vite's local dev proxy to http://127.0.0.1:8000
 */
let rawBase = (import.meta.env?.VITE_API_BASE_URL || '').trim();
if (!rawBase && typeof window !== 'undefined' && window.location.hostname.endsWith('onrender.com')) {
  rawBase = 'https://ihas-backend.onrender.com';
}
if (rawBase && !rawBase.startsWith('http://') && !rawBase.startsWith('https://')) {
  rawBase = `https://${rawBase}`;
}
export const API_BASE_URL = rawBase.replace(/\/+$/, '');

export function apiUrl(path) {
  if (!path) return API_BASE_URL;
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${cleanPath}`;
}
