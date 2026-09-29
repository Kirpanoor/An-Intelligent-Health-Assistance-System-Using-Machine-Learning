import React from 'react';
import { 
  AlertOctagon, 
  AlertTriangle, 
  CheckCircle, 
  HelpCircle, 
  X, 
  Share2, 
  ShieldCheck, 
  Eye, 
  PhoneCall 
} from 'lucide-react';

export default function AssessmentResultModal({ result, onClose, onShareWithDoctor }) {
  if (!result) return null;

  const { safety, assessment_id, timestamp, disclaimer, is_uncertain, abstention_reason } = result;

  const getTriageTheme = (level) => {
    switch (level) {
      case 'EMERGENCY_IMMEDIATE':
        return {
          title: 'Immediate Emergency Care Indicated',
          badgeClass: 'badge-rose',
          borderCol: '#e11d48',
          bgCol: 'rgba(225, 29, 72, 0.15)',
          icon: <AlertOctagon size={28} color="#f43f5e" />
        };
      case 'URGENT_REFERRAL':
        return {
          title: 'Priority Clinical Referral Recommended',
          badgeClass: 'badge-rose',
          borderCol: '#f43f5e',
          bgCol: 'rgba(244, 63, 94, 0.12)',
          icon: <AlertTriangle size={28} color="#fb7185" />
        };
      case 'INCONCLUSIVE_REVIEW':
        return {
          title: 'Inconclusive Assessment - Clinical Review Required',
          badgeClass: 'badge-amber',
          borderCol: '#f59e0b',
          bgCol: 'rgba(245, 158, 11, 0.12)',
          icon: <HelpCircle size={28} color="#fbbf24" />
        };
      case 'MONITOR_AND_TRACK':
        return {
          title: 'Low Risk Pattern - Longitudinal Monitoring',
          badgeClass: 'badge-emerald',
          borderCol: '#10b981',
          bgCol: 'rgba(16, 185, 129, 0.12)',
          icon: <CheckCircle size={28} color="#34d399" />
        };
      default:
        return {
          title: 'Routine Healthcare Consultation',
          badgeClass: 'badge-blue',
          borderCol: '#0284c7',
          bgCol: 'rgba(2, 132, 199, 0.12)',
          icon: <ShieldCheck size={28} color="#38bdf8" />
        };
    }
  };

  const theme = getTriageTheme(safety.triage_level);

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: 'rgba(0, 0, 0, 0.8)',
      backdropFilter: 'blur(8px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1000,
      padding: '1.5rem'
    }}>
      <div className="glass-panel animate-fade-in" style={{
        maxWidth: '680px',
        width: '100%',
        maxHeight: '90vh',
        overflowY: 'auto',
        background: '#0f172a',
        border: `1.5px solid ${theme.borderCol}`,
        padding: '2rem',
        borderRadius: 'var(--radius-xl)'
      }}>
        {/* Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.5rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            <div style={{
              padding: '0.65rem',
              borderRadius: 'var(--radius-md)',
              background: theme.bgCol,
              border: `1px solid ${theme.borderCol}`
            }}>
              {theme.icon}
            </div>
            <div>
              <span className={`badge ${theme.badgeClass}`}>{safety.triage_level}</span>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800, marginTop: '0.25rem' }}>{theme.title}</h3>
            </div>
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              padding: '0.4rem'
            }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Red Flag Alerts */}
        {safety.red_flag_triggered && (
          <div style={{
            background: 'rgba(225, 29, 72, 0.15)',
            border: '1px solid rgba(225, 29, 72, 0.35)',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.25rem'
          }}>
            <h4 style={{ color: '#fda4af', fontSize: '0.9rem', fontWeight: 700, marginBottom: '0.4rem' }}>
              Clinical Red Flags Triggered by Safety Engine:
            </h4>
            <ul style={{ paddingLeft: '1.25rem', color: '#fecdd3', fontSize: '0.85rem' }}>
              {safety.red_flag_reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Quality Gate Status */}
        <div style={{
          background: 'rgba(15, 23, 42, 0.6)',
          border: '1px solid var(--border-glass)',
          borderRadius: 'var(--radius-md)',
          padding: '1rem',
          marginBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
            <span style={{ fontSize: '0.825rem', fontWeight: 600, color: 'var(--text-muted)' }}>Image Quality Pre-Check:</span>
            <span className={`badge ${safety.quality_passed ? 'badge-emerald' : 'badge-amber'}`}>
              {safety.quality_passed ? 'Quality Gate Passed' : 'Quality Insufficient'}
            </span>
          </div>
          <p style={{ fontSize: '0.825rem', color: 'var(--text-main)' }}>
            {safety.quality_notes}
          </p>
        </div>

        {/* Referral Guidance */}
        <div style={{
          background: 'rgba(2, 132, 199, 0.1)',
          border: '1px solid rgba(2, 132, 199, 0.3)',
          borderRadius: 'var(--radius-md)',
          padding: '1rem',
          marginBottom: '1.25rem'
        }}>
          <h4 style={{ color: '#38bdf8', fontSize: '0.875rem', fontWeight: 700, marginBottom: '0.35rem' }}>
            Recommended Next Actions:
          </h4>
          <p style={{ fontSize: '0.85rem', color: '#e0f2fe' }}>
            {safety.referral_guidance}
          </p>
        </div>

        {/* Mandatory Research / Non-Diagnosis Disclaimer */}
        <div style={{
          background: 'rgba(245, 158, 11, 0.08)',
          border: '1px solid rgba(245, 158, 11, 0.25)',
          borderRadius: 'var(--radius-md)',
          padding: '0.85rem',
          marginBottom: '1.5rem',
          fontSize: '0.775rem',
          color: '#fbbf24'
        }}>
          <strong>CRITICAL LEGAL & CLINICAL DISCLAIMER:</strong> {safety.clinical_disclaimer} {disclaimer}
        </div>

        {/* Action Controls */}
        <div style={{ display: 'flex', gap: '0.85rem', justifyContent: 'flex-end' }}>
          <button onClick={onClose} className="btn btn-secondary" type="button">
            Close Summary
          </button>
          <button
            onClick={() => {
              alert('Assessment reference saved. In Phase 6, this creates a patient-consented referral queue entry for the doctor.');
              if (onShareWithDoctor) onShareWithDoctor();
            }}
            className="btn btn-primary"
            type="button"
          >
            <Share2 size={16} /> Share with Doctor (Consent Required)
          </button>
        </div>
      </div>
    </div>
  );
}
