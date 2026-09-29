import React from 'react';
import { ShieldCheck, History, Sliders, Database, AlertCircle } from 'lucide-react';

export default function AdminPortalPreview() {
  const auditLogs = [
    { id: 'LOG-881', timestamp: '2026-09-29 11:22:10 UTC', user: 'patient_049', action: 'ASSESSMENT_SAFETY_EVAL', result: 'PASSED' },
    { id: 'LOG-880', timestamp: '2026-09-29 11:20:04 UTC', user: 'patient_049', action: 'CONSENT_GRANTED', result: 'SUCCESS' },
    { id: 'LOG-879', timestamp: '2026-09-29 10:45:12 UTC', user: 'dr_sarah_md', action: 'DOCTOR_ANNOTATION_SAVED', result: 'SUCCESS' },
    { id: 'LOG-878', timestamp: '2026-09-29 09:12:00 UTC', user: 'system_monitor', action: 'DB_HEALTH_CHECK', result: 'HEALTHY' }
  ];

  return (
    <div className="glass-panel" style={{ padding: '2rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            padding: '0.65rem',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(16, 185, 129, 0.15)',
            border: '1px solid rgba(16, 185, 129, 0.3)'
          }}>
            <ShieldCheck size={24} color="#34d399" />
          </div>
          <div>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Administrator & Compliance Dashboard</h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
              Audit Logging, Model Registry & Safety Gate Governance
            </p>
          </div>
        </div>
        <span className="badge badge-emerald">Governance Mode</span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem', marginBottom: '1.5rem' }}>
        <div style={{ background: 'rgba(15, 23, 42, 0.5)', padding: '1rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-glass)' }}>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>ACTIVE ML BACKBONE</div>
          <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#38bdf8', marginTop: '0.25rem' }}>
            v0.1.0-baseline
          </div>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>Candidate: PAD-UFES-20</div>
        </div>

        <div style={{ background: 'rgba(15, 23, 42, 0.5)', padding: '1rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-glass)' }}>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>UNSURE ABSTENTION THRESHOLD</div>
          <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#fbbf24', marginTop: '0.25rem' }}>
            τ = 0.60
          </div>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>Forces Inconclusive state</div>
        </div>

        <div style={{ background: 'rgba(15, 23, 42, 0.5)', padding: '1rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-glass)' }}>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>BLUR REJECTION BOUND</div>
          <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#34d399', marginTop: '0.25rem' }}>
            σ² ≥ 80.0
          </div>
          <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>Laplacian edge variance</div>
        </div>
      </div>

      {/* Audit Log Stream Table */}
      <div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
          <History size={16} color="#94a3b8" />
          <h3 style={{ fontSize: '1rem', fontWeight: 700 }}>Immutable System Audit Log Stream</h3>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-glass)', color: 'var(--text-muted)' }}>
                <th style={{ padding: '0.6rem' }}>LOG ID</th>
                <th style={{ padding: '0.6rem' }}>TIMESTAMP</th>
                <th style={{ padding: '0.6rem' }}>ACTOR</th>
                <th style={{ padding: '0.6rem' }}>ACTION</th>
                <th style={{ padding: '0.6rem' }}>STATUS</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.map((log) => (
                <tr key={log.id} style={{ borderBottom: '1px solid rgba(255, 255, 255, 0.04)' }}>
                  <td style={{ padding: '0.6rem', fontFamily: 'monospace', color: '#38bdf8' }}>{log.id}</td>
                  <td style={{ padding: '0.6rem', color: 'var(--text-dim)' }}>{log.timestamp}</td>
                  <td style={{ padding: '0.6rem', fontWeight: 600 }}>{log.user}</td>
                  <td style={{ padding: '0.6rem', color: 'var(--text-muted)' }}>{log.action}</td>
                  <td style={{ padding: '0.6rem' }}>
                    <span className="badge badge-emerald" style={{ fontSize: '0.65rem' }}>{log.result}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
