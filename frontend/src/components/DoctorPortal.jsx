import React, { useState, useEffect } from 'react';
import {
  Stethoscope,
  CheckCircle2,
  AlertCircle,
  AlertOctagon,
  AlertTriangle,
  HelpCircle,
  Clock,
  Sparkles,
  UserCheck,
  ShieldCheck,
  ShieldAlert,
  FileCheck,
  Filter,
  RefreshCw,
  Eye,
  LogIn,
  Search,
  ChevronRight,
  Info,
  Loader2,
  Calendar,
  Lock
} from 'lucide-react';
import DoctorReviewDetailModal from './DoctorReviewDetailModal.jsx';
import { apiUrl } from '../apiConfig.js';

export default function DoctorPortal({
  currentUser,
  authToken,
  onOpenAuthModal,
  onSwitchToPatientRole,
  onDoctorAuthSuccess
}) {
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeFilter, setActiveFilter] = useState('ALL');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedRequestId, setSelectedRequestId] = useState(null);
  const [isDemoLoggingIn, setIsDemoLoggingIn] = useState(false);

  const isDoctor = currentUser?.role === 'DOCTOR';

  const fetchDoctorReviews = async () => {
    if (!authToken || !isDoctor) {
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const res = await fetch(apiUrl('/api/v1/doctor/reviews'), {
        headers: { 'Authorization': `Bearer ${authToken}` }
      });

      if (!res.ok) {
        if (res.status === 403) {
          throw new Error('Access denied. You must be authenticated with a verified DOCTOR account to view this queue.');
        }
        if (res.status === 401) {
          throw new Error('Session expired or unauthorized. Please sign in to your clinician account.');
        }
        throw new Error(`Failed to load review queue (HTTP ${res.status})`);
      }

      const data = await res.json();
      setReviews(data);
    } catch (err) {
      setError(err.message || 'Error loading clinical review queue.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDoctorReviews();
  }, [authToken, isDoctor]);

  // Quick Demo Doctor Login Handler
  const handleQuickDemoDoctor = async () => {
    setIsDemoLoggingIn(true);
    setError(null);
    try {
      // 1. Try to login demo doctor
      let loginRes = await fetch(apiUrl('/api/v1/auth/login'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: 'demo.doctor@health.internal', password: 'Password123!' })
      });

      if (!loginRes.ok) {
        // 2. Register demo doctor if not present
        await fetch(apiUrl('/api/v1/auth/register'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: 'demo.doctor@health.internal',
            password: 'Password123!',
            full_name: 'Dr. Sarah Mitchell, MD',
            role: 'DOCTOR',
            license_number: 'MD-DERM-2026-991',
            specialization: 'Dermatology & Cutaneous Oncology',
            clinic_name: 'Metro Dermatology & Skin Surgery Center'
          })
        });

        loginRes = await fetch(apiUrl('/api/v1/auth/login'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'demo.doctor@health.internal', password: 'Password123!' })
        });
      }

      if (loginRes.ok) {
        const tokenData = await loginRes.json();
        if (onDoctorAuthSuccess) {
          onDoctorAuthSuccess(tokenData);
        }
      } else {
        const err = await loginRes.json();
        setError(err.detail || 'Demo doctor login failed.');
      }
    } catch (err) {
      setError(err.message || 'Network error during demo doctor login.');
    } finally {
      setIsDemoLoggingIn(false);
    }
  };

  // Metrics calculation
  const totalReviews = reviews.length;
  const pendingCount = reviews.filter(r => r.status === 'PENDING' || r.status === 'IN_REVIEW').length;
  const urgentCount = reviews.filter(r => r.is_urgent || r.triage_status === 'URGENT_REFERRAL' || r.triage_status === 'EMERGENCY_IMMEDIATE').length;
  const completedCount = reviews.filter(r => r.status === 'REVIEWED' || r.status === 'FOLLOW_UP_REQUIRED').length;

  // Filtered reviews
  const filteredReviews = reviews.filter(r => {
    // Search match
    const matchesSearch = !searchTerm ||
      (r.patient_name && r.patient_name.toLowerCase().includes(searchTerm.toLowerCase())) ||
      (r.id && r.id.toLowerCase().includes(searchTerm.toLowerCase())) ||
      (r.ai_prediction && r.ai_prediction.toLowerCase().includes(searchTerm.toLowerCase()));

    if (!matchesSearch) return false;

    if (activeFilter === 'PENDING') {
      return r.status === 'PENDING' || r.status === 'IN_REVIEW';
    }
    if (activeFilter === 'URGENT') {
      return r.is_urgent || r.triage_status === 'URGENT_REFERRAL' || r.triage_status === 'EMERGENCY_IMMEDIATE';
    }
    if (activeFilter === 'COMPLETED') {
      return r.status === 'REVIEWED' || r.status === 'FOLLOW_UP_REQUIRED' || r.status === 'CANCELLED';
    }
    return true;
  });

  const getStatusBadge = (status) => {
    switch (status) {
      case 'REVIEWED':
        return <span className="badge badge-emerald"><CheckCircle2 size={11} /> Reviewed</span>;
      case 'IN_REVIEW':
        return <span className="badge badge-blue"><Clock size={11} /> In Review</span>;
      case 'FOLLOW_UP_REQUIRED':
        return <span className="badge badge-amber"><AlertTriangle size={11} /> Follow-Up Req</span>;
      case 'INFORMATION_REQUESTED':
        return <span className="badge badge-amber"><HelpCircle size={11} /> Info Req</span>;
      case 'CANCELLED':
        return <span className="badge badge-rose">Cancelled</span>;
      default:
        return <span className="badge badge-amber"><Clock size={11} /> Pending Review</span>;
    }
  };

  const getTriageBadge = (status) => {
    switch (status) {
      case 'EMERGENCY_IMMEDIATE':
        return <span className="badge badge-rose"><AlertOctagon size={11} /> Emergency</span>;
      case 'URGENT_REFERRAL':
        return <span className="badge badge-rose"><AlertTriangle size={11} /> Urgent</span>;
      case 'INCONCLUSIVE_REVIEW':
        return <span className="badge badge-amber"><HelpCircle size={11} /> Inconclusive</span>;
      case 'MONITOR_AND_TRACK':
        return <span className="badge badge-emerald"><CheckCircle2 size={11} /> Low Risk</span>;
      default:
        return <span className="badge badge-blue"><ShieldCheck size={11} /> Routine</span>;
    }
  };

  // If user is not logged in as a doctor, show clinical access gate
  if (!authToken || !isDoctor) {
    return (
      <div className="glass-panel animate-fade-in" style={{ padding: '2.5rem 2rem', textAlign: 'center' }}>
        <div style={{
          width: '72px',
          height: '72px',
          borderRadius: 'var(--radius-lg)',
          background: 'linear-gradient(135deg, rgba(2, 132, 199, 0.12) 0%, rgba(13, 148, 136, 0.12) 100%)',
          border: '1px solid rgba(2, 132, 199, 0.3)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          margin: '0 auto 1.25rem auto',
          color: '#0284c7'
        }}>
          <Stethoscope size={36} />
        </div>

        <span className="badge badge-blue" style={{ marginBottom: '0.5rem' }}>
          Role-Based Clinical Access Control
        </span>
        <h2 style={{ fontSize: '1.6rem', fontWeight: 800, marginBottom: '0.5rem', color: 'var(--text-main)' }}>
          Doctor & Clinician Portal
        </h2>
        <p style={{ fontSize: '0.9rem', color: 'var(--text-muted)', maxWidth: '540px', margin: '0 auto 1.75rem auto', lineHeight: 1.6 }}>
          {currentUser && currentUser.role === 'PATIENT'
            ? `You are currently authenticated as a Patient (${currentUser.full_name}). The Doctor Review Queue is restricted to verified clinician accounts.`
            : 'Access to the Clinical Review Queue requires authenticated healthcare provider credentials.'}
        </p>

        {error && (
          <div style={{
            background: '#fff1f2',
            border: '1px solid #fecdd3',
            borderRadius: 'var(--radius-md)',
            padding: '0.75rem 1rem',
            color: '#be123c',
            fontSize: '0.85rem',
            maxWidth: '500px',
            margin: '0 auto 1.5rem auto'
          }}>
            {error}
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'center', gap: '1rem', flexWrap: 'wrap' }}>
          <button
            onClick={handleQuickDemoDoctor}
            disabled={isDemoLoggingIn}
            className="btn btn-primary"
            style={{ padding: '0.85rem 1.75rem', fontSize: '0.95rem' }}
            type="button"
          >
            {isDemoLoggingIn ? (
              <>
                <Loader2 size={18} className="animate-spin" />
                <span>Signing in as Verified Clinician...</span>
              </>
            ) : (
              <>
                <Sparkles size={18} />
                <span>One-Click Clinician Demo Login</span>
              </>
            )}
          </button>

          <button
            onClick={onOpenAuthModal}
            className="btn btn-secondary"
            style={{ padding: '0.85rem 1.5rem' }}
            type="button"
          >
            <LogIn size={16} /> Sign In with Credentials
          </button>
        </div>

        <div style={{
          marginTop: '2rem',
          padding: '1rem',
          background: '#f8fafc',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border-glass)',
          maxWidth: '560px',
          margin: '2rem auto 0 auto',
          fontSize: '0.78rem',
          color: 'var(--text-dim)',
          textAlign: 'left'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#0284c7', fontWeight: 600, marginBottom: '0.3rem' }}>
            <Lock size={14} />
            <span>Clinical Data Privacy & Isolation Policy</span>
          </div>
          Doctors can strictly access assessments explicitly shared with their clinical profile by consenting patients. Unshared patient records remain completely isolated.
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.75rem' }}>
      {/* 1. Doctor Profile & Identity Banner */}
      <div className="glass-panel" style={{
        padding: '2rem',
        background: 'linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%)',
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
              <Stethoscope size={32} />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.25rem' }}>
                <h1 style={{ fontSize: '1.55rem', fontWeight: 800, color: '#0f172a' }}>
                  {currentUser.full_name || 'Dr. Clinician'}
                </h1>
                <span className="badge badge-emerald">
                  <UserCheck size={12} /> Verified License
                </span>
              </div>
              <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>
                {currentUser.email} • Clinical Review & Decision Support Console
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.75rem' }}>
            <button
              onClick={fetchDoctorReviews}
              className="btn btn-secondary"
              style={{ fontSize: '0.85rem' }}
              type="button"
            >
              <RefreshCw size={15} /> Refresh Queue
            </button>
          </div>
        </div>
      </div>

      {/* 2. KPI Summary Stats */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1.25rem' }}>
        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Assigned Referrals</span>
            <FileCheck size={18} color="#0284c7" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--text-main)' }}>{totalReviews}</div>
          <span style={{ fontSize: '0.75rem', color: '#0284c7' }}>Consented by Patient</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Pending Action</span>
            <Clock size={18} color="#d97706" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: pendingCount > 0 ? '#d97706' : 'var(--text-main)' }}>
            {pendingCount}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Awaiting Physician Notes</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Priority Urgent</span>
            <ShieldAlert size={18} color="#e11d48" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: urgentCount > 0 ? '#e11d48' : 'var(--text-main)' }}>
            {urgentCount}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Warning Sign Triggered</span>
        </div>

        <div className="glass-panel" style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>Completed Reviews</span>
            <CheckCircle2 size={18} color="#059669" />
          </div>
          <div style={{ fontSize: '1.75rem', fontWeight: 800, color: '#059669' }}>{completedCount}</div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Notes Sent to Patient</span>
        </div>
      </div>

      {/* 3. Clinical Decision Support Notice */}
      <div style={{
        background: '#f0f9ff',
        border: '1px solid #bae6fd',
        borderRadius: 'var(--radius-md)',
        padding: '1.1rem 1.25rem',
        fontSize: '0.825rem',
        color: '#0f172a',
        display: 'flex',
        alignItems: 'flex-start',
        gap: '0.85rem'
      }}>
        <Info size={20} color="#0284c7" style={{ flexShrink: 0, marginTop: '2px' }} />
        <div>
          <strong style={{ color: '#0369a1', display: 'block', marginBottom: '0.2rem', fontSize: '0.875rem' }}>
            Clinical Decision Support Advisory
          </strong>
          The AI-assisted visual analysis and safety check outputs are advisory clinical-decision-support aids. They do not replace your comprehensive independent clinical evaluation, dermoscopy, or biopsy recommendations.
        </div>
      </div>

      {/* 4. Doctor Review Queue */}
      <div className="glass-panel" style={{ padding: '1.75rem' }}>
        {/* Queue Header & Filters */}
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '1.25rem',
          flexWrap: 'wrap',
          gap: '1rem'
        }}>
          <div>
            <h3 style={{ fontSize: '1.2rem', fontWeight: 800 }}>Consented Patient Review Queue</h3>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Showing records explicitly authorized and shared with your clinical profile
            </p>
          </div>

          {/* Search Input */}
          <div style={{ position: 'relative', minWidth: '220px' }}>
            <Search size={14} style={{ position: 'absolute', left: '0.75rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input
              type="text"
              placeholder="Search patient, ID, or visual feature..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="form-control"
              style={{ paddingLeft: '2.25rem', fontSize: '0.825rem' }}
            />
          </div>
        </div>

        {/* Filter Tabs */}
        <div style={{
          display: 'flex',
          gap: '0.5rem',
          marginBottom: '1.25rem',
          borderBottom: '1px solid var(--border-glass)',
          paddingBottom: '0.75rem',
          flexWrap: 'wrap'
        }}>
          <button
            onClick={() => setActiveFilter('ALL')}
            style={{
              padding: '0.4rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              border: activeFilter === 'ALL' ? '1px solid var(--primary-600)' : '1px solid var(--border-glass)',
              cursor: 'pointer',
              fontSize: '0.8rem',
              fontWeight: 600,
              background: activeFilter === 'ALL' ? 'var(--primary-600)' : '#f8fafc',
              color: activeFilter === 'ALL' ? '#fff' : '#475569'
            }}
          >
            All Referrals ({totalReviews})
          </button>

          <button
            onClick={() => setActiveFilter('PENDING')}
            style={{
              padding: '0.4rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              border: activeFilter === 'PENDING' ? '1px solid var(--primary-600)' : '1px solid var(--border-glass)',
              cursor: 'pointer',
              fontSize: '0.8rem',
              fontWeight: 600,
              background: activeFilter === 'PENDING' ? 'var(--primary-600)' : '#f8fafc',
              color: activeFilter === 'PENDING' ? '#fff' : '#475569'
            }}
          >
            Pending Action ({pendingCount})
          </button>

          <button
            onClick={() => setActiveFilter('URGENT')}
            style={{
              padding: '0.4rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              border: activeFilter === 'URGENT' ? '1px solid #e11d48' : '1px solid var(--border-glass)',
              cursor: 'pointer',
              fontSize: '0.8rem',
              fontWeight: 600,
              background: activeFilter === 'URGENT' ? '#e11d48' : '#f8fafc',
              color: activeFilter === 'URGENT' ? '#fff' : '#475569'
            }}
          >
            Priority Urgent ({urgentCount})
          </button>

          <button
            onClick={() => setActiveFilter('COMPLETED')}
            style={{
              padding: '0.4rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              border: activeFilter === 'COMPLETED' ? '1px solid #0d9488' : '1px solid var(--border-glass)',
              cursor: 'pointer',
              fontSize: '0.8rem',
              fontWeight: 600,
              background: activeFilter === 'COMPLETED' ? '#0d9488' : '#f8fafc',
              color: activeFilter === 'COMPLETED' ? '#fff' : '#475569'
            }}
          >
            Reviewed & Completed ({completedCount})
          </button>
        </div>

        {/* Queue Items List */}
        {loading ? (
          <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            <Loader2 size={32} className="animate-spin" style={{ margin: '0 auto 1rem auto', color: '#0284c7' }} />
            <div>Loading clinician review queue...</div>
          </div>
        ) : error ? (
          <div style={{
            padding: '1.5rem',
            background: '#fff1f2',
            border: '1px solid #fecdd3',
            borderRadius: 'var(--radius-md)',
            color: '#be123c'
          }}>
            {error}
          </div>
        ) : filteredReviews.length === 0 ? (
          <div style={{
            padding: '3rem 1.5rem',
            textAlign: 'center',
            background: '#f8fafc',
            borderRadius: 'var(--radius-md)',
            border: '1px dashed var(--border-glass)'
          }}>
            <FileCheck size={40} color="#94a3b8" style={{ margin: '0 auto 1rem auto' }} />
            <h4 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '0.35rem', color: 'var(--text-main)' }}>
              {activeFilter === 'ALL' ? 'No Referrals in Queue' : `No ${activeFilter.toLowerCase()} referrals match your filter`}
            </h4>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', maxWidth: '440px', margin: '0 auto' }}>
              {activeFilter === 'ALL'
                ? 'When patients complete a skin assessment and select your profile with explicit sharing consent, they will appear here.'
                : 'Try adjusting your search query or selecting a different filter tab.'}
            </p>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            {filteredReviews.map((item) => (
              <div
                key={item.id}
                onClick={() => setSelectedRequestId(item.id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '1.1rem 1.25rem',
                  background: '#ffffff',
                  border: `1.5px solid ${item.is_urgent ? '#fecdd3' : 'var(--border-glass)'}`,
                  borderRadius: 'var(--radius-md)',
                  cursor: 'pointer',
                  transition: 'all 0.2s ease',
                  flexWrap: 'wrap',
                  gap: '1rem',
                  boxShadow: '0 1px 3px rgba(0,0,0,0.04)'
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.borderColor = item.is_urgent ? '#e11d48' : '#0284c7';
                  e.currentTarget.style.background = '#f8fafc';
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.borderColor = item.is_urgent ? '#fecdd3' : 'var(--border-glass)';
                  e.currentTarget.style.background = '#ffffff';
                }}
              >
                {/* Left Patient & Assessment Details */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                  <div style={{
                    width: '46px',
                    height: '46px',
                    borderRadius: 'var(--radius-sm)',
                    background: item.is_urgent ? '#fff1f2' : '#f0f9ff',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: item.is_urgent ? '#e11d48' : '#0284c7'
                  }}>
                    <Stethoscope size={22} />
                  </div>

                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem', flexWrap: 'wrap' }}>
                      <strong style={{ fontSize: '1rem', color: 'var(--text-main)' }}>
                        {item.patient_name || 'Patient'}
                      </strong>
                      {getStatusBadge(item.status)}
                      {getTriageBadge(item.triage_status)}
                      {item.red_flag_triggered && (
                        <span className="badge badge-rose" style={{ fontSize: '0.65rem' }}>
                          Warning Sign
                        </span>
                      )}
                    </div>

                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                      <span>Ref ID: <code style={{ color: '#0284c7' }}>{item.id.slice(0, 8)}...</code></span>
                      <span>•</span>
                      <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                        <Calendar size={12} /> {new Date(item.created_at).toLocaleString()}
                      </span>
                    </div>

                    {/* AI Preview */}
                    {item.ai_prediction && (
                      <div style={{ marginTop: '0.35rem', fontSize: '0.75rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <Sparkles size={13} color="#0284c7" />
                        <span>AI Visual Feature Match: <strong style={{ color: '#0284c7' }}>{item.ai_prediction}</strong></span>
                        {item.ai_confidence && (
                          <span style={{ color: '#059669', fontWeight: 600 }}>({(item.ai_confidence * 100).toFixed(0)}% match)</span>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                {/* Right Action Button */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{ fontSize: '0.825rem', padding: '0.45rem 0.95rem' }}
                  >
                    <Eye size={14} />
                    <span>Open Clinical Review</span>
                  </button>
                  <ChevronRight size={18} color="var(--text-dim)" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 5. Doctor Review Detail Modal */}
      {selectedRequestId && (
        <DoctorReviewDetailModal
          requestId={selectedRequestId}
          authToken={authToken}
          onClose={() => setSelectedRequestId(null)}
          onReviewSaved={() => {
            fetchDoctorReviews();
          }}
        />
      )}
    </div>
  );
}
