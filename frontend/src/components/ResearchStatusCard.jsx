import React from 'react';
import { BookOpen, Layers, CheckCircle2, ShieldCheck, Microscope } from 'lucide-react';

export default function ResearchStatusCard() {
  return (
    <div className="glass-panel" style={{ padding: '1.5rem', marginBottom: '2rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem', borderBottom: '1px solid var(--border-glass)', paddingBottom: '1rem', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            padding: '0.55rem',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(2, 132, 199, 0.15)',
            border: '1px solid rgba(2, 132, 199, 0.3)'
          }}>
            <Microscope size={22} color="#38bdf8" />
          </div>
          <div>
            <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#38bdf8', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              University Project-Based Learning (PBL) Research Track
            </span>
            <h1 style={{ fontSize: '1.25rem', fontWeight: 800 }}>
              “AN INTELLIGENT HEALTH ASSISTANCE SYSTEM USING MACHINE LEARNING”
            </h1>
          </div>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <span className="badge badge-blue">IEEE Paper Target</span>
          <span className="badge badge-emerald">Phase 1 Foundation Ready</span>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem', fontSize: '0.825rem' }}>
        <div style={{ background: 'rgba(15, 23, 42, 0.4)', padding: '0.85rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-glass)' }}>
          <div style={{ fontWeight: 700, color: 'var(--text-main)', marginBottom: '0.25rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <Layers size={14} color="#38bdf8" />
            <span>Candidate Dataset: PAD-UFES-20</span>
          </div>
          <p style={{ color: 'var(--text-muted)' }}>
            Real smartphone clinical images (Federal Univ. of Espírito Santo) matching accessibility goals. Biopsy histopathologically proven.
          </p>
        </div>

        <div style={{ background: 'rgba(15, 23, 42, 0.4)', padding: '0.85rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-glass)' }}>
          <div style={{ fontWeight: 700, color: 'var(--text-main)', marginBottom: '0.25rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <ShieldCheck size={14} color="#10b981" />
            <span>Deterministic Safety Decoupling</span>
          </div>
          <p style={{ color: 'var(--text-muted)' }}>
            Clinical red-flag rules operate independently of neural network probabilities to prevent false-negative triage omissions.
          </p>
        </div>

        <div style={{ background: 'rgba(15, 23, 42, 0.4)', padding: '0.85rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-glass)' }}>
          <div style={{ fontWeight: 700, color: 'var(--text-main)', marginBottom: '0.25rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <BookOpen size={14} color="#fbbf24" />
            <span>Uncertainty & Explicit Abstention</span>
          </div>
          <p style={{ color: 'var(--text-muted)' }}>
            "Not Sure" is treated as distinct from "No". Sub-threshold confidence outputs an Inconclusive status rather than a forced diagnosis.
          </p>
        </div>
      </div>
    </div>
  );
}
