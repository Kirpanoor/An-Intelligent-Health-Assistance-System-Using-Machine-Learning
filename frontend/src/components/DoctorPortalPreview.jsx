import React, { useState } from 'react';
import { Stethoscope, CheckCircle, AlertCircle, FileEdit, UserCheck, ShieldAlert, Sparkles } from 'lucide-react';

export default function DoctorPortalPreview() {
  const [selectedReferral, setSelectedReferral] = useState(0);
  const [doctorNotes, setDoctorNotes] = useState('');
  const [overrideTriage, setOverrideTriage] = useState('ROUTINE');

  // Synthetic demo referral items (explicitly marked as synthetic demonstration)
  const referrals = [
    {
      id: 'REF-2026-081',
      patientName: 'Demo Patient A (Synthetic)',
      age: 48,
      consentStatus: 'CONSENT_GRANTED_ACTIVE',
      date: '2026-09-29 09:30 UTC',
      triageLevel: 'URGENT_REFERRAL',
      redFlags: ['Spontaneous bleeding reported', 'Lesion doubled in size over 3 weeks'],
      qualityStatus: 'Passed (Laplacian: 142.6)',
      preliminaryClass: 'Pending Phase 4 ML Model',
      symptoms: {
        itching: 'YES',
        pain: '6 / 10',
        duration: '3 weeks',
        bleeding: 'YES'
      }
    },
    {
      id: 'REF-2026-082',
      patientName: 'Demo Patient B (Synthetic)',
      age: 32,
      consentStatus: 'CONSENT_GRANTED_ACTIVE',
      date: '2026-09-29 11:15 UTC',
      triageLevel: 'INCONCLUSIVE_REVIEW',
      redFlags: ['Patient unsure of bleeding/growth rates'],
      qualityStatus: 'Passed (Laplacian: 94.2)',
      preliminaryClass: 'Uncertain Boundary',
      symptoms: {
        itching: 'NOT SURE',
        pain: '1 / 10',
        duration: 'Not Sure',
        bleeding: 'NOT SURE'
      }
    }
  ];

  const current = referrals[selectedReferral];

  return (
    <div className="glass-panel" style={{ padding: '2rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            padding: '0.65rem',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(2, 132, 199, 0.15)',
            border: '1px solid rgba(2, 132, 199, 0.3)'
          }}>
            <Stethoscope size={24} color="#38bdf8" />
          </div>
          <div>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Doctor Clinical Review Portal</h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
              Patient-Consented Triage Inspection, Explainability & Clinical Annotation
            </p>
          </div>
        </div>
        <div className="badge badge-emerald" style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
          <UserCheck size={14} />
          <span>Doctor License Verified</span>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        {/* Referral Queue Column */}
        <div>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, marginBottom: '0.75rem', color: 'var(--text-muted)' }}>
            Active Consented Referrals ({referrals.length})
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {referrals.map((ref, idx) => (
              <div
                key={ref.id}
                onClick={() => setSelectedReferral(idx)}
                style={{
                  padding: '1rem',
                  borderRadius: 'var(--radius-md)',
                  background: selectedReferral === idx ? 'rgba(2, 132, 199, 0.15)' : 'rgba(15, 23, 42, 0.5)',
                  border: `1px solid ${selectedReferral === idx ? 'rgba(2, 132, 199, 0.5)' : 'var(--border-glass)'}`,
                  cursor: 'pointer',
                  transition: 'all 0.2s ease'
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' }}>
                  <span style={{ fontWeight: 700, fontSize: '0.9rem' }}>{ref.patientName}</span>
                  <span className={`badge ${ref.triageLevel === 'URGENT_REFERRAL' ? 'badge-rose' : 'badge-amber'}`} style={{ fontSize: '0.65rem' }}>
                    {ref.triageLevel}
                  </span>
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  Ref: {ref.id} • {ref.date}
                </div>
              </div>
            ))}
          </div>

          <div style={{ marginTop: '1rem', padding: '0.75rem', borderRadius: 'var(--radius-sm)', background: 'rgba(255, 255, 255, 0.03)', fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            *Note: Only patients with explicit active data-sharing consent appear in this doctor queue.
          </div>
        </div>

        {/* Detailed Inspection Column */}
        <div style={{ background: 'rgba(15, 23, 42, 0.4)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-glass)', padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', borderBottom: '1px solid var(--border-glass)', paddingBottom: '0.75rem' }}>
            <div>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 800 }}>{current.patientName}</h3>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                Age: {current.age} • Consent Verified: <strong style={{ color: '#34d399' }}>Active</strong>
              </p>
            </div>
            <span className="badge badge-rose">{current.triageLevel}</span>
          </div>

          {/* Clinical Findings Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem', marginBottom: '1.25rem' }}>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.6rem', borderRadius: 'var(--radius-sm)' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>BLEEDING</div>
              <div style={{ fontWeight: 700, color: current.symptoms.bleeding === 'YES' ? '#f43f5e' : '#34d399', fontSize: '0.9rem' }}>
                {current.symptoms.bleeding}
              </div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.6rem', borderRadius: 'var(--radius-sm)' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>PAIN SCORE</div>
              <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>{current.symptoms.pain}</div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.6rem', borderRadius: 'var(--radius-sm)' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>DURATION</div>
              <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>{current.symptoms.duration}</div>
            </div>
            <div style={{ background: 'rgba(0,0,0,0.2)', padding: '0.6rem', borderRadius: 'var(--radius-sm)' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>QUALITY GATE</div>
              <div style={{ fontWeight: 700, fontSize: '0.75rem', color: '#38bdf8' }}>{current.qualityStatus}</div>
            </div>
          </div>

          {/* AI Assistance for Doctor (Summary with human-in-the-loop requirement) */}
          <div style={{
            background: 'rgba(2, 132, 199, 0.08)',
            border: '1px solid rgba(2, 132, 199, 0.25)',
            borderRadius: 'var(--radius-md)',
            padding: '0.9rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#38bdf8', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.35rem' }}>
              <Sparkles size={16} />
              <span>AI Clinical Assistant Summary (For Doctor Review Only)</span>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-main)', lineHeight: 1.5 }}>
              Patient reports acute progression over 3 weeks accompanied by bleeding. Image quality metrics verify sharp focus without saturation.
              Deterministic safety engine has elevated this to <strong>Priority Urgent Referral</strong> based on reported spontaneous bleeding.
            </p>
          </div>

          {/* Doctor Annotation & Independent Review Form */}
          <div>
            <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <FileEdit size={14} />
              <span>Clinical Evaluation & Recommendation Notes:</span>
            </label>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
              Professional review and recommendations are recorded separately from the original AI prediction and safety-engine result.
            </p>
            <textarea
              className="form-control"
              rows={3}
              placeholder="Enter official physician review notes, recommendations, or biopsy scheduling..."
              value={doctorNotes}
              onChange={(e) => setDoctorNotes(e.target.value)}
              style={{ width: '100%', marginBottom: '0.75rem' }}
            />

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
                <span style={{ color: 'var(--text-muted)' }}>Doctor Independent Assessment:</span>
                <select
                  value={overrideTriage}
                  onChange={(e) => setOverrideTriage(e.target.value)}
                  className="form-control"
                  style={{ padding: '0.3rem 0.6rem', fontSize: '0.8rem' }}
                >
                  <option value="ROUTINE">Routine Follow-up</option>
                  <option value="URGENT">Confirm Urgent Biopsy</option>
                  <option value="TELEMEDICINE">Schedule Telemedicine</option>
                </select>
              </div>

              <button
                className="btn btn-primary"
                type="button"
                onClick={() => alert(`Review saved for ${current.patientName}. Professional review and recommendations are recorded separately from the original AI prediction and safety-engine result.`)}
              >
                Sign & Save Clinical Review
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
