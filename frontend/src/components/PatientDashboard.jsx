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
        background: 'linear-gradient(135deg, rgba(15, 23, 42, 0.9) 0%, rgba(2, 132, 199, 0.15) 100%)',
        border: '1px solid rgba(2, 132, 199, 0.3)',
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
              boxShadow: '0 4px 16px rgba(2, 132, 199, 0.4)'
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
                {currentUser?.email || 'patient@health.internal'} • Secure Patient Portal
              </p>
            </div>
          </div>

          <button
            onClick={onStartNewAssessment}
            className="btn btn-primary"
            style={{ padding: '0.85rem 1.5rem', fontSize: '1rem' }}
            type="button"
          >
            <Plus size={18} /> Start New Assessment
          </button>
        </div>
      </div>

      {/* 2. Key Health & Safety Metrics */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1.25rem' }}>
        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Total Assessments</span>
            <FileCheck size={18} color="#38bdf8" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800 }}>{recentAssessments.length}</div>
          <span style={{ fontSize: '0.75rem', color: '#34d399' }}>Logged in Patient Profile</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Safety Engine Status</span>
            <ShieldCheck size={18} color="#10b981" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#34d399' }}>Active</div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Deterministic Red-Flag Gate</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Red Flags Noted</span>
            <ShieldAlert size={18} color="#f43f5e" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: redFlagsCount > 0 ? '#fb7185' : 'var(--text-main)' }}>
            {redFlagsCount}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Urgent or Emergency Indicators</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Doctor Referrals</span>
            <HeartPulse size={18} color="#a855f7" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#c084fc' }}>
            {referrals.length}
          </div>
          <span style={{ fontSize: '0.75rem', color: reviewedCount > 0 ? '#34d399' : 'var(--text-dim)' }}>
            {reviewedCount > 0 ? `${reviewedCount} Reviewed` : pendingRefCount > 0 ? `${pendingRefCount} In Review` : 'Verified Doctors Ready'}
          </span>
        </div>
      </div>

      {/* 3. Skin Health Assessment Entry Point Card */}
      <div className="glass-panel" style={{
        padding: '2rem',
        border: '1.5px solid rgba(2, 132, 199, 0.4)',
        background: 'rgba(15, 23, 42, 0.8)'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.5rem' }}>
          <div>
            <span className="badge badge-blue" style={{ marginBottom: '0.4rem' }}>Phase 3 Active Feature</span>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Skin Health Assessment Workflow</h2>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', maxWidth: '640px' }}>
              Capture clinical smartphone photos and report structured symptoms. Our Deterministic Safety Engine screens for red flags and provides cautious clinical triage.
            </p>
          </div>
          <button onClick={onStartNewAssessment} className="btn btn-primary" type="button">
            <Camera size={18} /> Launch Assessment Workflow
          </button>
        </div>

        {/* 3 Steps Guide */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1rem' }}>
          <div style={{
            padding: '1.25rem',
            background: 'rgba(11, 15, 25, 0.6)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.4rem' }}>
              <span style={{ width: '24px', height: '24px', borderRadius: '50%', background: 'var(--primary-600)', color: '#fff', fontSize: '0.8rem', fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>1</span>
              <h4 style={{ fontSize: '0.95rem', fontWeight: 700 }}>Upload 1–3 Skin Photos</h4>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Optical pre-validation ensures adequate lighting and sharp focus before clinical triage.
            </p>
          </div>

          <div style={{
            padding: '1.25rem',
            background: 'rgba(11, 15, 25, 0.6)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.4rem' }}>
              <span style={{ width: '24px', height: '24px', borderRadius: '50%', background: 'var(--primary-600)', color: '#fff', fontSize: '0.8rem', fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>2</span>
              <h4 style={{ fontSize: '0.95rem', fontWeight: 700 }}>Adaptive Symptoms</h4>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Answer structured questions on pain, bleeding, growth, and itching with explicit uncertainty handling.
            </p>
          </div>

          <div style={{
            padding: '1.25rem',
            background: 'rgba(11, 15, 25, 0.6)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.4rem' }}>
              <span style={{ width: '24px', height: '24px', borderRadius: '50%', background: 'var(--primary-600)', color: '#fff', fontSize: '0.8rem', fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>3</span>
              <h4 style={{ fontSize: '0.95rem', fontWeight: 700 }}>Safety Triage & Next Steps</h4>
            </div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Receive deterministic safety guidance, urgency level, and optional referral sharing with a clinician.
            </p>
          </div>
        </div>
      </div>

      {/* 4. Recent Assessment History Section */}
      <div className="glass-panel" style={{ padding: '1.75rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
          <div>
            <h3 style={{ fontSize: '1.15rem', fontWeight: 700 }}>Recent Assessments</h3>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Your latest submitted assessments</p>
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
            No skin assessments recorded yet. Click "Start New Assessment" above to record your first session.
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
                  background: 'rgba(11, 15, 25, 0.7)',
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
                        AI: {a.model_prediction}
                      </span>
                    )}
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                      {a.image_count} photo(s)
                    </span>
                  </div>
                  <div style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                    {a.summary || 'Clinical skin assessment'}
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

      {/* 5. Clear Healthcare & Research Disclaimer Banner */}
      <div style={{
        background: 'rgba(245, 158, 11, 0.08)',
        border: '1px solid rgba(245, 158, 11, 0.25)',
        borderRadius: 'var(--radius-md)',
        padding: '1.25rem',
        fontSize: '0.825rem',
        color: '#fbbf24',
        display: 'flex',
        alignItems: 'flex-start',
        gap: '0.85rem'
      }}>
        <Info size={22} style={{ flexShrink: 0, marginTop: '2px' }} />
        <div>
          <strong style={{ display: 'block', marginBottom: '0.25rem', fontSize: '0.9rem' }}>
            Academic Research Prototype Healthcare Disclaimer
          </strong>
          This platform is an educational and research prototype. It does NOT provide definitive medical diagnoses, prescriptions, or autonomous emergency dispatch. Always seek direct clinical evaluation from a certified doctor or dermatologist. In case of acute or severe symptoms, call local emergency medical services immediately.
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
