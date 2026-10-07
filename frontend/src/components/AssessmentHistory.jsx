import React, { useState, useEffect } from 'react';
import { 
  History, 
  Calendar, 
  Image as ImageIcon, 
  AlertTriangle, 
  CheckCircle, 
  CheckCircle2,
  ChevronRight, 
  Loader2, 
  RefreshCw,
  Eye,
  ShieldCheck,
  AlertOctagon,
  HelpCircle,
  Plus,
  Share2,
  Stethoscope,
  Clock
} from 'lucide-react';
import AssessmentResultModal from './AssessmentResultModal.jsx';
import ShareAssessmentModal from './ShareAssessmentModal.jsx';
import { apiUrl } from '../apiConfig.js';

export default function AssessmentHistory({ authToken, onStartNewAssessment, onShareWithDoctor }) {
  const [history, setHistory] = useState([]);
  const [referrals, setReferrals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedAssessment, setSelectedAssessment] = useState(null);
  const [loadingDetailId, setLoadingDetailId] = useState(null);
  const [shareTargetAssessment, setShareTargetAssessment] = useState(null);

  const fetchHistoryAndReferrals = async () => {
    if (!authToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [histRes, refRes] = await Promise.all([
        fetch(apiUrl('/api/v1/assessments'), {
          headers: { 'Authorization': `Bearer ${authToken}` }
        }),
        fetch(apiUrl('/api/v1/reviews/my-requests'), {
          headers: { 'Authorization': `Bearer ${authToken}` }
        }).catch(() => ({ ok: false }))
      ]);

      if (!histRes.ok) {
        throw new Error('Could not load assessment history');
      }

      const histData = await histRes.json();
      setHistory(histData);

      if (refRes.ok) {
        const refData = await refRes.json();
        setReferrals(refData);
      }
    } catch (err) {
      setError(err.message || 'Error loading history');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistoryAndReferrals();
  }, [authToken]);

  const viewDetails = async (assessmentId) => {
    setLoadingDetailId(assessmentId);
    try {
      const res = await fetch(apiUrl(`/api/v1/assessments/${assessmentId}`), {
        headers: { 'Authorization': `Bearer ${authToken}` }
      });
      if (res.ok) {
        const detail = await res.json();
        setSelectedAssessment(detail);
      } else {
        alert('Failed to fetch assessment details');
      }
    } catch (err) {
      alert('Error fetching assessment details: ' + err.message);
    } finally {
      setLoadingDetailId(null);
    }
  };

  const getTriageBadge = (status) => {
    switch (status) {
      case 'EMERGENCY_IMMEDIATE':
        return <span className="badge badge-rose"><AlertOctagon size={12} /> Emergency</span>;
      case 'URGENT_REFERRAL':
        return <span className="badge badge-rose"><AlertTriangle size={12} /> Urgent Referral</span>;
      case 'INCONCLUSIVE_REVIEW':
        return <span className="badge badge-amber"><HelpCircle size={12} /> Inconclusive</span>;
      case 'MONITOR_AND_TRACK':
        return <span className="badge badge-emerald"><CheckCircle size={12} /> Low Risk</span>;
      default:
        return <span className="badge badge-blue"><ShieldCheck size={12} /> Routine</span>;
    }
  };

  const getReferralForAssessment = (assessmentId) => {
    return referrals.find(r => r.assessment_id === assessmentId);
  };

  return (
    <div className="glass-panel" style={{ padding: '2rem' }}>
      {/* Top Controls */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <History size={22} color="#38bdf8" />
            <h2 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Patient Assessment History</h2>
          </div>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Chronological records of all submitted skin assessments, triage recommendations, and clinician reviews
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem' }}>
          <button
            onClick={fetchHistoryAndReferrals}
            className="btn btn-secondary"
            style={{ fontSize: '0.85rem' }}
            type="button"
          >
            <RefreshCw size={15} /> Refresh
          </button>
          <button
            onClick={onStartNewAssessment}
            className="btn btn-primary"
            style={{ fontSize: '0.85rem' }}
            type="button"
          >
            <Plus size={16} /> New Skin Assessment
          </button>
        </div>
      </div>

      {loading ? (
        <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>
          <Loader2 size={32} className="animate-spin" style={{ margin: '0 auto 1rem auto', color: '#38bdf8' }} />
          <div>Loading your private assessment records...</div>
        </div>
      ) : error ? (
        <div style={{
          padding: '1.5rem',
          background: 'rgba(225, 29, 72, 0.1)',
          border: '1px solid rgba(225, 29, 72, 0.3)',
          borderRadius: 'var(--radius-md)',
          color: '#fda4af'
        }}>
          {error}
        </div>
      ) : history.length === 0 ? (
        <div style={{
          padding: '3rem 1.5rem',
          textAlign: 'center',
          background: 'rgba(15, 23, 42, 0.4)',
          borderRadius: 'var(--radius-md)',
          border: '1px dashed var(--border-glass)'
        }}>
          <History size={40} color="#64748b" style={{ margin: '0 auto 1rem auto' }} />
          <h4 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.4rem' }}>No Assessment Records Yet</h4>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', maxWidth: '440px', margin: '0 auto 1.5rem auto' }}>
            You have not submitted any skin health assessments. Start your first assessment to record clinical photos and symptoms.
          </p>
          <button onClick={onStartNewAssessment} className="btn btn-primary" type="button">
            Start First Skin Assessment
          </button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          {history.map((item) => {
            const referral = getReferralForAssessment(item.id);
            return (
              <div
                key={item.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '1.1rem 1.25rem',
                  background: 'rgba(15, 23, 42, 0.7)',
                  border: '1px solid var(--border-glass)',
                  borderRadius: 'var(--radius-md)',
                  transition: 'all 0.2s ease',
                  flexWrap: 'wrap',
                  gap: '1rem'
                }}
              >
                {/* Left Info */}
                <div
                  onClick={() => viewDetails(item.id)}
                  style={{ display: 'flex', alignItems: 'center', gap: '1rem', cursor: 'pointer', flex: 1 }}
                >
                  <div style={{
                    width: '44px',
                    height: '44px',
                    borderRadius: 'var(--radius-sm)',
                    background: 'rgba(2, 132, 199, 0.12)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: '#38bdf8'
                  }}>
                    <ImageIcon size={20} />
                  </div>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.2rem', flexWrap: 'wrap' }}>
                      {getTriageBadge(item.triage_status)}
                      {item.model_prediction && (
                        <span className="badge badge-blue" style={{ fontSize: '0.7rem' }}>
                          AI: {item.model_prediction} {item.calibrated_confidence ? `(${(item.calibrated_confidence * 100).toFixed(0)}%)` : ''}
                        </span>
                      )}
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                        {item.image_count} photo{item.image_count !== 1 ? 's' : ''}
                      </span>

                      {/* Doctor Referral Badge if Shared */}
                      {referral && (
                        <span className={`badge ${
                          referral.status === 'REVIEWED' ? 'badge-emerald' :
                          referral.status === 'IN_REVIEW' ? 'badge-blue' :
                          referral.status === 'FOLLOW_UP_REQUIRED' ? 'badge-amber' :
                          referral.status === 'CANCELLED' ? 'badge-rose' : 'badge-amber'
                        }`} style={{ fontSize: '0.68rem' }}>
                          <Stethoscope size={10} /> {referral.status === 'REVIEWED' ? 'Doctor Reviewed' : `Dr. ${referral.doctor_name || 'Review'}: ${referral.status}`}
                        </span>
                      )}
                    </div>
                    <div style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-main)' }}>
                      {item.summary || 'Routine clinical assessment'}
                    </div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.2rem' }}>
                      <Calendar size={12} />
                      <span>{new Date(item.created_at).toLocaleString()}</span>
                    </div>
                  </div>
                </div>

                {/* Right Buttons */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                  {!referral ? (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setShareTargetAssessment(item);
                      }}
                      className="btn btn-secondary"
                      style={{ fontSize: '0.78rem', padding: '0.35rem 0.75rem', color: '#38bdf8' }}
                      title="Share assessment with verified doctor"
                    >
                      <Share2 size={13} /> Share with Doctor
                    </button>
                  ) : (
                    <span style={{ fontSize: '0.725rem', color: '#34d399', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                      <CheckCircle2 size={13} /> Shared
                    </span>
                  )}

                  <button
                    type="button"
                    onClick={() => viewDetails(item.id)}
                    className="btn btn-primary"
                    style={{ fontSize: '0.78rem', padding: '0.35rem 0.75rem' }}
                    disabled={loadingDetailId === item.id}
                  >
                    {loadingDetailId === item.id ? (
                      <Loader2 size={13} className="animate-spin" />
                    ) : (
                      <>
                        <Eye size={13} />
                        <span>View</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Modal for viewing assessment detail */}
      {selectedAssessment && (
        <AssessmentResultModal
          result={selectedAssessment}
          onClose={() => {
            setSelectedAssessment(null);
            fetchHistoryAndReferrals();
          }}
          onShareWithDoctor={onShareWithDoctor}
          authToken={authToken}
        />
      )}

      {/* Modal for Sharing Assessment */}
      {shareTargetAssessment && (
        <ShareAssessmentModal
          isOpen={Boolean(shareTargetAssessment)}
          assessment={shareTargetAssessment}
          authToken={authToken}
          onClose={() => setShareTargetAssessment(null)}
          onShareSuccess={() => {
            fetchHistoryAndReferrals();
          }}
        />
      )}
    </div>
  );
}

