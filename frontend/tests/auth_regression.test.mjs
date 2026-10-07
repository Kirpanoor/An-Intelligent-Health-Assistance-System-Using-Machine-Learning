import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const appJsxPath = path.resolve(__dirname, '../src/App.jsx');
const authModalJsxPath = path.resolve(__dirname, '../src/components/AuthModal.jsx');

test('App.jsx - Auto-login regression checks', async (t) => {
  const appContent = fs.readFileSync(appJsxPath, 'utf8');

  await t.test('App.jsx must NOT automatically provision or login demo patient when authToken is empty', () => {
    // Ensure demo.patient auto-login string is not in App.jsx
    assert.strictEqual(
      appContent.includes('demo.patient@health.internal'),
      false,
      'App.jsx must not contain hardcoded demo.patient auto-login credentials'
    );
    assert.strictEqual(
      appContent.includes('Alice Johnson (Demo Patient)'),
      false,
      'App.jsx must not contain automatic Alice Johnson auto-provisioning'
    );
  });

  await t.test('App.jsx verifyUser effect returns immediately when !authToken', () => {
    // Check that when authToken is falsy, verifyUser returns without calling login/register endpoints
    const verifyUserMatch = appContent.match(/const verifyUser = async \(\) =>\s*\{([\s\S]*?)\};/);
    assert.ok(verifyUserMatch, 'verifyUser function must exist in App.jsx');
    const verifyUserBody = verifyUserMatch[1];
    assert.ok(
      verifyUserBody.includes('if (!authToken)') && verifyUserBody.includes('return;'),
      'verifyUser must exit early when authToken is falsy'
    );
    assert.strictEqual(
      verifyUserBody.includes('/api/v1/auth/login'),
      false,
      'verifyUser must not call /api/v1/auth/login when token is missing'
    );
    assert.strictEqual(
      verifyUserBody.includes('/api/v1/auth/register'),
      false,
      'verifyUser must not call /api/v1/auth/register when token is missing'
    );
  });

  await t.test('App.jsx handleLogout properly clears token and user from localStorage and state', () => {
    assert.ok(appContent.includes("setAuthToken('')"), 'handleLogout must reset authToken state to empty');
    assert.ok(appContent.includes("setCurrentUser(null)"), 'handleLogout must reset currentUser state to null');
    assert.ok(appContent.includes("localStorage.removeItem('ihas_token')"), 'handleLogout must remove ihas_token from storage');
    assert.ok(appContent.includes("localStorage.removeItem('ihas_user')"), 'handleLogout must remove ihas_user from storage');
  });

  await t.test('App.jsx preserves normal session restoration when token exists', () => {
    assert.ok(appContent.includes("localStorage.getItem('ihas_token')"), 'App initializes token from localStorage');
    assert.ok(appContent.includes('/api/v1/auth/me'), 'App verifies active session via /api/v1/auth/me');
    assert.ok(appContent.includes("'Authorization': `Bearer ${authToken}`"), 'App attaches Bearer token header');
  });
});

test('AuthModal.jsx - Manual Demo Login retention checks', async (t) => {
  const modalContent = fs.readFileSync(authModalJsxPath, 'utf8');

  await t.test('AuthModal retains Instant Demo Patient Login button and handler', () => {
    assert.ok(modalContent.includes('handleQuickDemoPatient'), 'handleQuickDemoPatient function must exist');
    assert.ok(modalContent.includes('Instant Demo Patient Login'), 'Instant Demo Patient Login button must exist');
    assert.ok(modalContent.includes('demo.patient@health.internal'), 'Demo patient email must be present in AuthModal');
  });

  await t.test('AuthModal retains Instant Demo Clinician Login button and handler', () => {
    assert.ok(modalContent.includes('handleQuickDemoDoctor'), 'handleQuickDemoDoctor function must exist');
    assert.ok(modalContent.includes('Instant Demo Clinician Login'), 'Instant Demo Clinician Login button must exist');
    assert.ok(modalContent.includes('demo.doctor@health.internal'), 'Demo doctor email must be present in AuthModal');
  });
});
