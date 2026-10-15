import React, { useState, useEffect } from 'react';
import { 
  User, 
  Activity, 
  ShieldCheck, 
  AlertTriangle, 
  History, 
  Plus, 
  Calendar, 
  ChevronRight, 
  ShieldAlert, 
  Sparkles, 
  FileCheck,
  Eye,
  Camera,
  HeartPulse,
  Info
} from 'lucide-react';
import AssessmentResultModal from './AssessmentResultModal.jsx';
import { apiUrl } from '../apiConfig.js';

export default function PatientDashboard({
  currentUser,
  authToken,
  onStartNewAssessment,
  onViewAllHistory,
  onShareWithDoctor,
  onOpenAuthModal
}) {
  const [recentAssessments, setRecentAssessments] = useState([]);
  const [referrals, setReferrals] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [selectedDetail, setSelectedDetail] = useState(null);

  useEffect(() => {
    if (!authToken) return;
    const loadRecentAndReferrals = async () => {
      setLoadingHistory(true);
      try {
        const [assessRes, refRes] = await Promise.all([
          fetch(apiUrl('/api/v1/assessments'), {
            headers: { 'Authorization': `Bearer ${authToken}` }
          }),
          fetch(apiUrl('/api/v1/reviews/my-requests'), {
            headers: { 'Authorization': `Bearer ${authToken}` }
          }).catch(() => ({ ok: false }))
        ]);

        if (assessRes.ok) {
          const data = await assessRes.json();
          setRecentAssessments(data.slice(0, 3));
        }

        if (refRes.ok) {
          const refData = await refRes.json();
          setReferrals(refData);
        }
      } catch (err) {
        console.warn('Failed to load dashboard data:', err);
      } finally {
        setLoadingHistory(false);
      }
    };
    loadRecentAndReferrals();
  }, [authToken]);

  const viewDetail = async (id) => {
    try {
      const res = await fetch(apiUrl(`/api/v1/assessments/${id}`), {
        headers: { 'Authorization': `Bearer ${authToken}` }
      });
      if (res.ok) {
        const detail = await res.json();
        setSelectedDetail(detail);
      }
    } catch (err) {
      alert('Error fetching assessment: ' + err.message);
    }
  };

  const totalCount = recentAssessments.length;
  const redFlagsCount = recentAssessments.filter(a => a.red_flag_triggered).length;
  const reviewedCount = referrals.filter(r => r.status === 'REVIEWED').length;
  const pendingRefCount = referrals.filter(r => r.status === 'PENDING' || r.status === 'IN_REVIEW').length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      {/* 1. Welcome & Patient Profile Banner */}
      <div className="glass-panel" style={{
        padding: '2rem',
        background: 'linear-gradient(135deg, #ffffff 0%, #f0f9ff 100%)',
        border: '1px solid #bae6fd',
        position: 'relative',
        overflow: 'hidden'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1.5rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
            <div style={{
              width: '64px',
              height: '64px',
              borderRadius: 'var(--radius-md)',
              background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              boxShadow: '0 4px 16px rgba(2, 132, 199, 0.25)'
            }}>
              <User size={32} />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.25rem' }}>
                <h1 style={{ fontSize: '1.6rem', fontWeight: 800 }}>
                  Welcome back, {currentUser?.full_name || 'Patient'}
                </h1>
                <span className="badge badge-emerald">Active Patient</span>
              </div>
              <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>
                {currentUser?.email ? `${currentUser.email} • ` : ''}Secure Patient Portal
              </p>
            </div>
          </div>

          <button
            onClick={onStartNewAssessment}
            className="btn btn-primary"
            style={{ padding: '0.85rem 1.5rem', fontSize: '1rem' }}
            type="button"
          >
            <Plus size={18} /> Start New Skin Check
          </button>
        </div>
      </div>

      {/* 2. Key Health & Safety Metrics */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1.25rem' }}>
        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Total Skin Checks</span>
            <FileCheck size={18} color="#0284c7" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800 }}>{recentAssessments.length}</div>
          <span style={{ fontSize: '0.75rem', color: '#059669' }}>Logged in Patient Profile</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Safety Checks</span>
            <ShieldCheck size={18} color="#10b981" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#059669' }}>Active</div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Protective safety checks enabled</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Warning Signs Noted</span>
            <ShieldAlert size={18} color="#e11d48" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: redFlagsCount > 0 ? '#e11d48' : 'var(--text-main)' }}>
            {redFlagsCount}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Urgent signs needing attention</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Doctor Referrals</span>
            <HeartPulse size={18} color="#7c3aed" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#7c3aed' }}>
            {referrals.length}
          </div>
          <span style={{ fontSize: '0.75rem', color: reviewedCount > 0 ? '#059669' : 'var(--text-dim)' }}>
            {reviewedCount > 0 ? `${reviewedCount} Reviewed` : pendingRefCount > 0 ? `${pendingRefCount} In Review` : 'Verified Doctors Ready'}
          </span>
        </div>
      </div>

      {/* 3. Skin Health Check Entry Point Card */}
      <div className="glass-panel" style={{
        padding: '2rem',
        border: '1.5px solid #bae6fd',
        background: '#ffffff'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.5rem' }}>
          <div>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Start a Skin Check</h2>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', maxWidth: '640px' }}>
              Take or upload photos of your skin concern and answer a few quick questions. We'll check for important warning signs and provide clear next-step guidance.
            </p>
          </div>
          <button onClick={onStartNewAssessment} className="btn btn-primary" type="button">
            <Camera size={18} /> Start Skin Check
          </button>
        </div>

        {/* 3 Steps Guide */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1rem' }}>
          <div style={{
            padding: '1.25rem',
            background: '#f8fafc',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.4rem' }}>
              <span style={{ width: '24px', height: '24px', borderRadius: '50%', background: 'var(--primary-600)', color: '#fff', fontSize: '0.8rem', fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>1</span>
              <h4 style={{ fontSize: '0.95rem', fontWeight: 700 }}>Upload 1–3 Skin Photos</h4>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Quality checks help make sure photos are clear and well lit before review.
            </p>
          </div>

          <div style={{
            padding: '1.25rem',
            background: '#f8fafc',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.4rem' }}>
              <span style={{ width: '24px', height: '24px', borderRadius: '50%', background: 'var(--primary-600)', color: '#fff', fontSize: '0.8rem', fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>2</span>
              <h4 style={{ fontSize: '0.95rem', fontWeight: 700 }}>Tell Us About Your Skin Concern</h4>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Answer a few straightforward questions about any pain, changes, or itching.
            </p>
          </div>

          <div style={{
            padding: '1.25rem',
            background: '#f8fafc',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.4rem' }}>
              <span style={{ width: '24px', height: '24px', borderRadius: '50%', background: 'var(--primary-600)', color: '#fff', fontSize: '0.8rem', fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>3</span>
              <h4 style={{ fontSize: '0.95rem', fontWeight: 700 }}>Safety Guidance & Next Steps</h4>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Receive immediate safety guidance, urgency level, and optional review by a doctor.
            </p>
          </div>
        </div>
      </div>

      {/* 4. Recent Assessment History Section */}
      <div className="glass-panel" style={{ padding: '1.75rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
          <div>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 700 }}>Recent Skin Checks</h3>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Your latest submitted skin checks</p>
          </div>
          <button
            onClick={onViewAllHistory}
            className="btn btn-secondary"
            style={{ fontSize: '0.85rem' }}
            type="button"
          >
            <History size={15} /> View Complete History
          </button>
        </div>

        {recentAssessments.length === 0 ? (
          <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.875rem' }}>
            No skin checks recorded yet. Click "Start New Skin Check" above to begin.
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {recentAssessments.map((a) => (
              <div
                key={a.id}
                onClick={() => viewDetail(a.id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '0.9rem 1.1rem',
                  background: '#f8fafc',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border-glass)',
                  cursor: 'pointer',
                  transition: 'all 0.2s ease'
                }}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.2rem', flexWrap: 'wrap' }}>
                    <span className={`badge ${a.red_flag_triggered ? 'badge-rose' : 'badge-blue'}`}>
                      {a.triage_status}
                    </span>
                    {a.model_prediction && (
                      <span className="badge badge-emerald" style={{ fontSize: '0.7rem' }}>
                        Pattern: {a.model_prediction}
                      </span>
                    )}
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                      {a.image_count} photo(s)
                    </span>
                  </div>
                  <div style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                    {a.summary || 'Routine skin check'}
                  </div>
                  <div style={{ fontSize: '0.725rem', color: 'var(--text-muted)', marginTop: '0.15rem' }}>
                    {new Date(a.created_at).toLocaleString()}
                  </div>
                </div>

                <button type="button" className="btn btn-secondary" style={{ fontSize: '0.75rem', padding: '0.35rem 0.75rem' }}>
                  <Eye size={13} /> View
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 5. Clear Healthcare Notice Banner */}
      <div style={{
        background: '#fffbeb',
        border: '1px solid #fde68a',
        borderRadius: 'var(--radius-md)',
        padding: '1.25rem',
        fontSize: '0.825rem',
        color: '#92400e',
        display: 'flex',
        alignItems: 'flex-start',
        gap: '0.85rem'
      }}>
        <Info size={22} style={{ flexShrink: 0, marginTop: '2px' }} />
        <div>
          <strong style={{ display: 'block', marginBottom: '0.25rem', fontSize: '0.9rem' }}>
            Important Healthcare Notice
          </strong>
          This tool provides support and guidance only. It does not provide medical diagnoses or replace an evaluation by a qualified doctor or healthcare professional. Always consult a doctor or dermatologist for medical advice. In an emergency, call 911 or your local emergency services immediately.
        </div>
      </div>

      {/* Detail Modal */}
      {selectedDetail && (
        <AssessmentResultModal
          result={selectedDetail}
          onClose={() => setSelectedDetail(null)}
          onShareWithDoctor={onShareWithDoctor}
          authToken={authToken}
        />
      )}
    </div>
  );
}
