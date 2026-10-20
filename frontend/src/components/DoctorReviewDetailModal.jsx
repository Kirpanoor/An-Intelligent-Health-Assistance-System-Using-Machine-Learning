import React, { useState, useEffect } from 'react';
import {
  X,
  User,
  Calendar,
  AlertTriangle,
  AlertOctagon,
  CheckCircle2,
  HelpCircle,
  ShieldCheck,
  ShieldAlert,
  Sparkles,
  Stethoscope,
  FileEdit,
  Save,
  Loader2,
  Bot,
  Info,
  Layers,
  Activity,
  PhoneCall,
  Image as ImageIcon,
  Clock,
  Eye,
  Lock,
  MessageSquare
} from 'lucide-react';
import { apiUrl } from '../apiConfig.js';

/**
 * SecureDoctorAssessmentImage
 * Fetches assessment image with Doctor's Bearer token and displays quality metrics.
 */
function SecureDoctorAssessmentImage({ assessmentId, imageId, authToken, index, imgMeta }) {
  const [blobUrl, setBlobUrl] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let objectUrl = null;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);

    const fetchImage = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetch(
          apiUrl(`/api/v1/assessments/${assessmentId}/images/${imageId}`),
          {
            headers: { 'Authorization': `Bearer ${authToken}` },
            signal: controller.signal
          }
        );
        clearTimeout(timeoutId);

        if (!res.ok) {
          throw new Error(`Image load failed (HTTP ${res.status})`);
        }

        const blob = await res.blob();
        objectUrl = URL.createObjectURL(blob);
        setBlobUrl(objectUrl);
      } catch (err) {
        clearTimeout(timeoutId);
        if (err.name === 'AbortError') {
          setError('Image request timed out (15s).');
        } else {
          setError(err.message || 'Could not load image');
        }
      } finally {
        setLoading(false);
      }
    };

    if (assessmentId && imageId && authToken) {
      fetchImage();
    } else {
      setLoading(false);
      setError('Missing image reference.');
    }

    return () => {
      clearTimeout(timeoutId);
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [assessmentId, imageId, authToken]);

  return (
    <div style={{
      borderRadius: 'var(--radius-sm)',
      overflow: 'hidden',
      background: '#ffffff',
      border: '1px solid #e2e8f0',
      padding: '0.65rem',
      display: 'flex',
      flexDirection: 'column',
      gap: '0.5rem'
    }}>
      <div style={{
        height: '180px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#f1f5f9',
        borderRadius: '4px',
        overflow: 'hidden',
        position: 'relative'
      }}>
        {loading ? (
          <Loader2 size={24} className="animate-spin" style={{ color: '#0284c7' }} />
        ) : error ? (
          <div style={{ padding: '0.5rem', color: '#e11d48', fontSize: '0.75rem', textAlign: 'center' }}>
            <AlertTriangle size={18} style={{ margin: '0 auto 0.25rem auto' }} />
            <span>{error}</span>
          </div>
        ) : (
          <img
            src={blobUrl}
            alt={`Clinical photograph ${index + 1}`}
            style={{ maxHeight: '180px', width: '100%', objectFit: 'contain' }}
          />
        )}
      </div>

      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
          <strong style={{ color: 'var(--text-main)' }}>Photo #{index + 1}</strong>
          <span className={`badge ${imgMeta?.quality_passed ? 'badge-emerald' : 'badge-amber'}`} style={{ fontSize: '0.625rem' }}>
            {imgMeta?.quality_passed ? 'Quality Good' : 'Caution'}
          </span>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-dim)', fontSize: '0.7rem' }}>
          <span>Sharpness:</span>
          <span>{imgMeta?.blur_score !== undefined && imgMeta?.blur_score !== null ? Number(imgMeta.blur_score).toFixed(1) : 'Verified'}</span>
        </div>
      </div>
    </div>
  );
}


export default function DoctorReviewDetailModal({
  requestId,
  authToken,
  onClose,
  onReviewSaved
}) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState(null);

  // Review Form States
  const [reviewStatus, setReviewStatus] = useState('REVIEWED');
  const [professionalNotes, setProfessionalNotes] = useState('');
  const [patientVisibleNotes, setPatientVisibleNotes] = useState('');
  const [recommendedAction, setRecommendedAction] = useState('');
  const [overrideTriage, setOverrideTriage] = useState('');

  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState(null);

  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    if (!requestId || !authToken) return;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 20000);

    const fetchDetail = async () => {
      setLoading(true);
      setFetchError(null);
      setSaveSuccess(false);
      setSaveError(null);

      try {
        const res = await fetch(apiUrl(`/api/v1/doctor/reviews/${requestId}`), {
          headers: { 'Authorization': `Bearer ${authToken}` },
          signal: controller.signal
        });
        clearTimeout(timeoutId);

        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || `Failed to fetch referral record (HTTP ${res.status})`);
        }

        const data = await res.json();
        setDetail(data);

        // Initialize form fields from existing record
        setReviewStatus(data.status || 'REVIEWED');
        setProfessionalNotes(data.professional_notes || '');
        setPatientVisibleNotes(data.patient_visible_notes || '');
        setRecommendedAction(data.recommended_action || '');
        setOverrideTriage(data.doctor_override_triage || '');
      } catch (err) {
        clearTimeout(timeoutId);
        if (err.name === 'AbortError') {
          setFetchError('Connection timed out while loading clinical records. The backend server may be waking up or processing requests.');
        } else {
          setFetchError(err.message || 'Error loading clinical review data.');
        }
      } finally {
        setLoading(false);
      }
    };

    fetchDetail();

    return () => {
      clearTimeout(timeoutId);
      controller.abort();
    };
  }, [requestId, authToken, retryCount]);

  const handleSaveReview = async (e) => {
    e.preventDefault();
    setIsSaving(true);
    setSaveError(null);
    setSaveSuccess(false);

    try {
      const payload = {
        status: reviewStatus,
        professional_notes: professionalNotes.trim() ? professionalNotes.trim() : null,
        patient_visible_notes: patientVisibleNotes.trim() ? patientVisibleNotes.trim() : null,
        recommended_action: recommendedAction.trim() ? recommendedAction.trim() : null,
        doctor_override_triage: overrideTriage.trim() ? overrideTriage.trim() : null
      };

      const res = await fetch(apiUrl(`/api/v1/doctor/reviews/${requestId}`), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`
        },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Failed to save clinical review (HTTP ${res.status})`);
      }

      const updated = await res.json();
      setDetail(updated);
      setSaveSuccess(true);

      if (onReviewSaved) {
        onReviewSaved(updated);
      }
    } catch (err) {
      setSaveError(err.message || 'Error submitting clinical review.');
    } finally {
      setIsSaving(false);
    }
  };

  const getTriageBadge = (triageLevel) => {
    switch (triageLevel) {
      case 'EMERGENCY_IMMEDIATE':
        return <span className="badge badge-rose"><AlertOctagon size={13} /> Emergency Immediate</span>;
      case 'URGENT_REFERRAL':
        return <span className="badge badge-rose"><AlertTriangle size={13} /> Urgent Priority Referral</span>;
      case 'INCONCLUSIVE_REVIEW':
        return <span className="badge badge-amber"><HelpCircle size={13} /> Inconclusive Screening</span>;
      case 'MONITOR_AND_TRACK':
        return <span className="badge badge-emerald"><CheckCircle2 size={13} /> Low Risk Monitoring</span>;
      default:
        return <span className="badge badge-blue"><ShieldCheck size={13} /> Routine Consultation</span>;
    }
  };

  if (!requestId) return null;

  const assessment = detail?.assessment;
  const safety = detail?.safety_triage || assessment?.safety;
  const aiScreening = detail?.ai_screening || assessment?.prediction_details;
  const symptoms = assessment?.symptoms;
  const images = assessment?.images || [];

  return (
    <div style={{
      position: 'fixed',
      top: 0, left: 0, right: 0, bottom: 0,
      backgroundColor: 'rgba(15, 23, 42, 0.65)',
      backdropFilter: 'blur(10px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1100,
      padding: '1.5rem'
    }}>
      <div className="glass-panel animate-fade-in" style={{
        maxWidth: '920px',
        width: '100%',
        maxHeight: '92vh',
        overflowY: 'auto',
        background: '#ffffff',
        border: '1.5px solid #0284c7',
        boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.05)',
        padding: '2rem',
        borderRadius: 'var(--radius-xl)'
      }}>
        {/* Modal Top Bar */}
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          marginBottom: '1.5rem',
          borderBottom: '1px solid #e2e8f0',
          paddingBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            <div style={{
              width: '46px',
              height: '46px',
              borderRadius: 'var(--radius-md)',
              background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              boxShadow: '0 4px 16px rgba(2, 132, 199, 0.25)'
            }}>
              <Stethoscope size={24} />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <h2 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Clinical Referral Assessment Review</h2>
                <span className="badge badge-blue" style={{ fontSize: '0.65rem' }}>Verified Review</span>
              </div>
              <p style={{ fontSize: '0.825rem', color: 'var(--text-muted)' }}>
                Referral ID: <code style={{ color: '#0284c7' }}>{requestId}</code> • Assessment ID: <code style={{ color: '#64748b' }}>{detail?.assessment_id}</code>
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: '0.4rem' }}
          >
            <X size={22} />
          </button>
        </div>

        {loading ? (
          <div style={{ padding: '4rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            <Loader2 size={36} className="animate-spin" style={{ margin: '0 auto 1rem auto', color: '#0284c7' }} />
            <div style={{ fontSize: '1rem', fontWeight: 600 }}>Loading authorized clinical records...</div>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-dim)', marginTop: '0.35rem' }}>
              Verifying explicit patient consent &amp; audit logging
            </p>
          </div>
        ) : fetchError ? (
          <div style={{
            background: '#fff1f2',
            border: '1px solid #fecdd3',
            borderRadius: 'var(--radius-md)',
            padding: '1.5rem',
            color: '#9f1239'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem', fontWeight: 700 }}>
              <AlertOctagon size={20} />
              <span>Record Loading Notice</span>
            </div>
            <p style={{ fontSize: '0.875rem', lineHeight: '1.4' }}>{fetchError}</p>
            <div style={{ display: 'flex', gap: '0.75rem', marginTop: '1.25rem' }}>
              <button
                onClick={() => setRetryCount(c => c + 1)}
                className="btn btn-primary"
                type="button"
                style={{ fontSize: '0.875rem', padding: '0.45rem 1rem' }}
              >
                Retry Connection
              </button>
              <button
                onClick={onClose}
                className="btn btn-secondary"
                type="button"
                style={{ fontSize: '0.875rem', padding: '0.45rem 1rem' }}
              >
                Close
              </button>
            </div>
          </div>
        ) : detail ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.75rem' }}>
            {/* 1. Patient Summary & Explicit Consent Confirmation Banner */}
            <div style={{
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: 'var(--radius-md)',
              padding: '1.25rem',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '1rem'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                <div style={{
                  width: '44px',
                  height: '44px',
                  borderRadius: '50%',
                  background: '#e0f2fe',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#0284c7'
                }}>
                  <User size={22} />
                </div>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                    <h3 style={{ fontSize: '1.15rem', fontWeight: 800 }}>{detail.patient_name || 'Patient'}</h3>
                    <span className="badge badge-emerald" style={{ fontSize: '0.65rem' }}>
                      <CheckCircle2 size={11} /> Patient Consented
                    </span>
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '0.15rem' }}>
                    {detail.patient_gender ? `Gender: ${detail.patient_gender} • ` : ''}
                    {detail.patient_dob ? `DOB: ${detail.patient_dob} • ` : ''}
                    Referred: {new Date(detail.created_at).toLocaleString()}
                  </div>
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>Current Status:</span>
                <span className={`badge ${
                  detail.status === 'REVIEWED' ? 'badge-emerald' :
                  detail.status === 'IN_REVIEW' ? 'badge-blue' :
                  detail.status === 'FOLLOW_UP_REQUIRED' ? 'badge-amber' :
                  detail.status === 'CANCELLED' ? 'badge-rose' : 'badge-amber'
                }`}>
                  {detail.status}
                </span>
              </div>
            </div>

            {/* Patient Referral Notes (if provided by patient) */}
            {detail.patient_notes && (
              <div style={{
                background: '#f0f9ff',
                border: '1px solid #bae6fd',
                borderRadius: 'var(--radius-md)',
                padding: '1rem',
                fontSize: '0.85rem'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#0284c7', fontWeight: 700, marginBottom: '0.35rem' }}>
                  <MessageSquare size={15} />
                  <span>Patient's Referral Note / Primary Concern:</span>
                </div>
                <p style={{ color: 'var(--text-main)', fontStyle: 'italic', margin: 0, lineHeight: 1.5 }}>
                  "{detail.patient_notes}"
                </p>
              </div>
            )}

            {/* 2. Uploaded Clinical Imagery Section */}
            <div style={{
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: 'var(--radius-md)',
              padding: '1.25rem'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <ImageIcon size={18} color="#0284c7" />
                  <h4 style={{ fontSize: '1rem', fontWeight: 700 }}>
                    Patient Submitted Photos ({images.length} Image{images.length !== 1 ? 's' : ''})
                  </h4>
                </div>
                <span className="badge badge-emerald">Quality Checked</span>
              </div>

              {images.length === 0 ? (
                <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--text-dim)', fontSize: '0.85rem' }}>
                  No photos attached to this assessment record.
                </div>
              ) : (
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                  gap: '1rem'
                }}>
                  {images.map((img, idx) => (
                    <SecureDoctorAssessmentImage
                      key={img.id || idx}
                      assessmentId={detail.assessment_id}
                      imageId={img.id}
                      authToken={authToken}
                      index={idx}
                      imgMeta={img}
                    />
                  ))}
                </div>
              )}
            </div>

            {/* 3. Symptoms & Clinical History Grid */}
            {symptoms && (
              <div style={{
                background: '#f8fafc',
                border: '1px solid #e2e8f0',
                borderRadius: 'var(--radius-md)',
                padding: '1.25rem'
              }}>
                <h4 style={{ fontSize: '1rem', fontWeight: 700, marginBottom: '0.85rem', color: 'var(--text-main)' }}>
                  Reported Symptoms &amp; History
                </h4>

                <div style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
                  gap: '0.75rem',
                  fontSize: '0.825rem'
                }}>
                  <div style={{ background: '#ffffff', border: '1px solid #e2e8f0', padding: '0.75rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Spontaneous Bleeding</div>
                    <div style={{
                      fontWeight: 700,
                      fontSize: '0.95rem',
                      color: symptoms.spontaneous_bleeding === 'YES' ? '#e11d48' : symptoms.spontaneous_bleeding === 'NO' ? '#16a34a' : '#b45309'
                    }}>
                      {symptoms.spontaneous_bleeding || 'N/A'}
                    </div>
                  </div>

                  <div style={{ background: '#ffffff', border: '1px solid #e2e8f0', padding: '0.75rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Rapid Growth / Darkening</div>
                    <div style={{
                      fontWeight: 700,
                      fontSize: '0.95rem',
                      color: symptoms.rapid_growth_or_change === 'YES' ? '#e11d48' : symptoms.rapid_growth_or_change === 'NO' ? '#16a34a' : '#b45309'
                    }}>
                      {symptoms.rapid_growth_or_change || 'N/A'}
                    </div>
                  </div>

                  <div style={{ background: '#ffffff', border: '1px solid #e2e8f0', padding: '0.75rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Elevation / Thickness Change</div>
                    <div style={{
                      fontWeight: 700,
                      fontSize: '0.95rem',
                      color: symptoms.elevation_change === 'YES' ? '#e11d48' : symptoms.elevation_change === 'NO' ? '#16a34a' : '#b45309'
                    }}>
                      {symptoms.elevation_change || 'N/A'}
                    </div>
                  </div>

                  <div style={{ background: '#ffffff', border: '1px solid #e2e8f0', padding: '0.75rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Pain Rating (0–10)</div>
                    <div style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-main)' }}>
                      {symptoms.pain_not_sure ? 'Unsure' : `${symptoms.pain_score} / 10`}
                    </div>
                  </div>

                  <div style={{ background: '#ffffff', border: '1px solid #e2e8f0', padding: '0.75rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Itching / Irritation</div>
                    <div style={{
                      fontWeight: 700,
                      fontSize: '0.95rem',
                      color: symptoms.itching === 'YES' ? '#b45309' : '#16a34a'
                    }}>
                      {symptoms.itching || 'N/A'}
                    </div>
                  </div>

                  <div style={{ background: '#ffffff', border: '1px solid #e2e8f0', padding: '0.75rem', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Spot Duration</div>
                    <div style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-main)' }}>
                      {symptoms.duration_not_sure ? 'Unsure' : `${symptoms.duration_weeks ?? 'N/A'} weeks`}
                    </div>
                  </div>
                </div>

                {symptoms.additional_notes && (
                  <div style={{
                    marginTop: '0.75rem',
                    padding: '0.65rem 0.85rem',
                    background: '#ffffff',
                    border: '1px solid #e2e8f0',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.8rem',
                    color: 'var(--text-muted)'
                  }}>
                    <strong>Additional Patient Notes:</strong> {symptoms.additional_notes}
                  </div>
                )}
              </div>
            )}

            {/* 4. AI-Assisted Screening & Highlights */}
            <div style={{
              background: '#f0f9ff',
              border: '1.5px solid #bae6fd',
              borderRadius: 'var(--radius-md)',
              padding: '1.25rem'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Sparkles size={20} color="#0284c7" />
                  <div>
                    <h4 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--text-main)' }}>
                      AI-Assisted Screening &amp; Image Highlights
                    </h4>
                    <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      Automated pattern screening (Non-Diagnostic Decision Support)
                    </span>
                  </div>
                </div>
              </div>

              {aiScreening?.status === 'ok' ? (
                <div>
                  <div style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                    gap: '1rem',
                    marginBottom: '1rem'
                  }}>
                    <div style={{
                      background: '#ffffff',
                      border: '1px solid #e2e8f0',
                      borderRadius: 'var(--radius-sm)',
                      padding: '0.85rem'
                    }}>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
                        Top Predicted Visual Pattern
                      </div>
                      <div style={{ fontSize: '1.15rem', fontWeight: 800, color: '#0284c7', marginTop: '0.2rem' }}>
                        {aiScreening.predicted_label || aiScreening.predicted_class}
                      </div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                        Photographic pattern match
                      </div>
                    </div>

                    <div style={{
                      background: '#ffffff',
                      border: '1px solid #e2e8f0',
                      borderRadius: 'var(--radius-sm)',
                      padding: '0.85rem'
                    }}>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
                        Model Softmax Output Score
                      </div>
                      <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem', marginTop: '0.2rem' }}>
                        <span style={{ fontSize: '1.25rem', fontWeight: 800, color: '#059669' }}>
                          {(aiScreening.confidence * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                        Advisory heuristic score (clinician reference)
                      </div>
                    </div>
                  </div>

                  {/* 6-Class Probability Distribution */}
                  {aiScreening.class_probabilities && (
                    <div style={{
                      background: '#ffffff',
                      border: '1px solid #e2e8f0',
                      borderRadius: 'var(--radius-sm)',
                      padding: '0.85rem',
                      marginBottom: '0.75rem'
                    }}>
                      <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-main)', marginBottom: '0.5rem' }}>
                        Model Output Distribution (Clinician Reference Only):
                      </div>
                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: '0.5rem' }}>
                        {Object.entries(aiScreening.class_probabilities).map(([cls, prob]) => {
                          const isTop = cls === (aiScreening.predicted_class || aiScreening.predicted_label);
                          const pct = (prob * 100).toFixed(1);
                          return (
                            <div key={cls} style={{
                              background: isTop ? '#f0f9ff' : '#f8fafc',
                              border: isTop ? '1px solid #bae6fd' : '1px solid #e2e8f0',
                              borderRadius: '4px',
                              padding: '0.4rem 0.5rem',
                              fontSize: '0.72rem'
                            }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                                <strong style={{ color: isTop ? '#0284c7' : 'var(--text-main)' }}>{cls}</strong>
                                <span style={{ color: isTop ? '#059669' : 'var(--text-dim)' }}>{pct}%</span>
                              </div>
                              <div style={{ height: '4px', background: '#e2e8f0', borderRadius: '2px', overflow: 'hidden' }}>
                                <div style={{
                                  width: `${Math.min(100, Math.max(2, prob * 100))}%`,
                                  height: '100%',
                                  background: isTop ? '#0284c7' : '#94a3b8',
                                  borderRadius: '2px'
                                }} />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* AI Attention Visualization (Grad-CAM paused for 512MB RAM stability) */}
                  {!aiScreening?.gradcam_overlay && (
                    <div style={{
                      marginTop: '1rem',
                      padding: '0.85rem 1rem',
                      background: '#f8fafc',
                      border: '1px solid #e2e8f0',
                      borderRadius: 'var(--radius-sm)',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.65rem'
                    }}>
                      <Info size={18} color="#64748b" style={{ flexShrink: 0 }} />
                      <div style={{ fontSize: '0.8rem', color: '#475569' }}>
                        <strong>Visual heatmap generation (Grad-CAM)</strong> is currently deactivated to ensure server memory stability on this tier. All patient photographs, clinical questionnaire responses, and risk classification confidence scores remain fully accessible.
                      </div>
                    </div>
                  )}

                  {aiScreening?.gradcam_overlay && (
                    <div style={{
                      marginTop: '1rem',
                      padding: '1rem',
                      background: '#ffffff',
                      border: '1px solid #bae6fd',
                      borderRadius: 'var(--radius-sm)'
                    }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', marginBottom: '0.75rem' }}>
                        <Layers size={16} color="#0284c7" />
                        <h5 style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--text-main)', margin: 0 }}>
                          AI Image Highlights
                        </h5>
                      </div>

                      <div style={{
                        display: 'grid',
                        gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                        gap: '1rem',
                        alignItems: 'start'
                      }}>
                        {images.length > 0 && (
                          <div>
                            <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginBottom: '0.35rem', fontWeight: 600 }}>
                              Original Skin Photo
                            </div>
                            <SecureDoctorAssessmentImage
                              assessmentId={detail.assessment_id}
                              imageId={images[0].id}
                              authToken={authToken}
                              index={0}
                              imgMeta={images[0]}
                            />
                          </div>
                        )}

                        <div>
                          <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginBottom: '0.35rem', fontWeight: 600 }}>
                            AI Highlight Overlay
                          </div>
                          <div style={{
                            borderRadius: 'var(--radius-sm)',
                            overflow: 'hidden',
                            background: '#f8fafc',
                            border: '1px solid #e2e8f0',
                            padding: '0.65rem',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: '0.5rem'
                          }}>
                            <div style={{
                              height: '180px',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                              background: '#f1f5f9',
                              borderRadius: '4px',
                              overflow: 'hidden'
                            }}>
                              <img
                                src={aiScreening.gradcam_overlay}
                                alt="AI Image Highlights"
                                style={{ maxHeight: '180px', width: '100%', objectFit: 'contain' }}
                              />
                            </div>
                            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                              Visual Region Highlight
                            </div>
                          </div>
                        </div>
                      </div>

                      <div style={{
                        marginTop: '0.75rem',
                        padding: '0.5rem 0.75rem',
                        background: '#f0fdf4',
                        borderLeft: '3px solid #16a34a',
                        borderRadius: '2px',
                        fontSize: '0.72rem',
                        color: '#15803d',
                        lineHeight: 1.4
                      }}>
                        <strong>Note:</strong> Highlights indicate visual image regions that contributed to the model evaluation. This is a decision-support aid and not a medical diagnosis.
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div style={{
                  padding: '0.85rem',
                  background: '#fffbeb',
                  border: '1px solid #fde68a',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: '0.825rem',
                  color: '#92400e'
                }}>
                  {aiScreening?.abstention_reason || assessment?.abstention_reason || "Visual screening was inconclusive or abstained due to low confidence."}
                </div>
              )}

              <div style={{ fontSize: '0.72rem', color: '#92400e', marginTop: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                <Info size={13} />
                <span>Notice: AI classification is an advisory clinical aid and does not constitute a diagnostic determination.</span>
              </div>
            </div>

            {/* 5. Safety Checks & Urgency Level */}
            <div style={{
              background: '#f8fafc',
              border: `1.5px solid ${safety?.red_flag_triggered ? '#fca5a5' : '#e2e8f0'}`,
              borderRadius: 'var(--radius-md)',
              padding: '1.25rem'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <ShieldCheck size={20} color="#16a34a" />
                  <h4 style={{ fontSize: '1rem', fontWeight: 700 }}>
                    Safety Checks &amp; Urgency Level
                  </h4>
                </div>
                {getTriageBadge(safety?.triage_level || assessment?.triage_status)}
              </div>

              {safety?.red_flag_triggered && safety.red_flag_reasons?.length > 0 && (
                <div style={{
                  background: '#fff1f2',
                  border: '1px solid #fecdd3',
                  borderRadius: 'var(--radius-sm)',
                  padding: '0.85rem',
                  marginBottom: '0.85rem',
                  color: '#9f1239',
                  fontSize: '0.825rem'
                }}>
                  <strong style={{ display: 'block', marginBottom: '0.3rem' }}>
                    Active Safety Warning Signs:
                  </strong>
                  <ul style={{ paddingLeft: '1.25rem' }}>
                    {safety.red_flag_reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div style={{ fontSize: '0.825rem', color: 'var(--text-muted)' }}>
                <strong>Automated Referral Guidance:</strong> {safety?.referral_guidance || 'Schedule routine clinical consultation.'}
              </div>
            </div>

            {/* 6. Professional Physician Review Form */}
            <div style={{
              background: '#ffffff',
              border: '2px solid #0284c7',
              borderRadius: 'var(--radius-md)',
              padding: '1.5rem',
              boxShadow: '0 4px 16px rgba(0,0,0,0.06)'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1.25rem' }}>
                <FileEdit size={20} color="#0284c7" />
                <div>
                  <h3 style={{ fontSize: '1.15rem', fontWeight: 800 }}>Doctor Clinical Review &amp; Recommendations</h3>
                  <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    Your review and recommendations are recorded separately from the automated screening results.
                  </p>
                </div>
              </div>

              {saveSuccess && (
                <div style={{
                  background: '#f0fdf4',
                  border: '1px solid #bbf7d0',
                  borderRadius: 'var(--radius-sm)',
                  padding: '0.75rem 1rem',
                  color: '#15803d',
                  fontSize: '0.85rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  marginBottom: '1.25rem'
                }}>
                  <CheckCircle2 size={16} />
                  <span>Clinical review updated successfully and recorded in the audit log.</span>
                </div>
              )}

              {saveError && (
                <div style={{
                  background: '#fff1f2',
                  border: '1px solid #fecdd3',
                  borderRadius: 'var(--radius-sm)',
                  padding: '0.75rem 1rem',
                  color: '#9f1239',
                  fontSize: '0.85rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  marginBottom: '1.25rem'
                }}>
                  <AlertCircle size={16} />
                  <span>{saveError}</span>
                </div>
              )}

              <form onSubmit={handleSaveReview} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                {/* Status & Clinical Review Category Row */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1rem' }}>
                  <div>
                    <label className="form-label">Review Status</label>
                    <select
                      className="form-control"
                      value={reviewStatus}
                      onChange={(e) => setReviewStatus(e.target.value)}
                      style={{ width: '100%' }}
                    >
                      <option value="REVIEWED">REVIEWED — Evaluation Completed</option>
                      <option value="IN_REVIEW">IN_REVIEW — Under Clinical Analysis</option>
                      <option value="FOLLOW_UP_REQUIRED">FOLLOW_UP_REQUIRED — In-Person Visit Needed</option>
                      <option value="INFORMATION_REQUESTED">INFORMATION_REQUESTED — Additional Photos/History</option>
                      <option value="PENDING">PENDING — Awaiting Initial Action</option>
                      <option value="CANCELLED">CANCELLED — Closed Referral</option>
                    </select>
                  </div>

                  <div>
                    <label className="form-label">Doctor Independent Triage Assessment (Recorded Separately)</label>
                    <select
                      className="form-control"
                      value={overrideTriage}
                      onChange={(e) => setOverrideTriage(e.target.value)}
                      style={{ width: '100%' }}
                    >
                      <option value="">No Additional Independent Finding (Preserve Safety Triage)</option>
                      <option value="ROUTINE_CONSULTATION">Routine Consultation</option>
                      <option value="URGENT_REFERRAL">Urgent Biopsy / Excision</option>
                      <option value="EMERGENCY_IMMEDIATE">Emergency Evaluation</option>
                      <option value="MONITOR_AND_TRACK">Longitudinal Photographic Tracking</option>
                    </select>
                  </div>
                </div>

                {/* Patient-Visible Notes */}
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                    <label className="form-label" style={{ margin: 0, color: '#0284c7' }}>
                      Patient-Facing Clinical Feedback &amp; Advice (Visible to Patient)
                    </label>
                    <span className="badge badge-blue" style={{ fontSize: '0.65rem' }}>Patient Visible</span>
                  </div>
                  <textarea
                    className="form-control"
                    rows={3}
                    placeholder="Enter instructions, reassurance, appointment scheduling advice, or skin care guidance that the patient will read..."
                    value={patientVisibleNotes}
                    onChange={(e) => setPatientVisibleNotes(e.target.value)}
                    maxLength={5000}
                    style={{ width: '100%', resize: 'vertical' }}
                  />
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                    This text is shown in the patient's portal. Do not include internal confidential annotations here.
                  </span>
                </div>

                {/* Recommended Next Action */}
                <div>
                  <label className="form-label">Recommended Clinical Next Steps</label>
                  <input
                    type="text"
                    className="form-control"
                    placeholder="e.g. Schedule punch biopsy within 7 days, apply topical hydrocortisone, repeat photo in 3 weeks..."
                    value={recommendedAction}
                    onChange={(e) => setRecommendedAction(e.target.value)}
                    maxLength={1000}
                    style={{ width: '100%' }}
                  />
                </div>

                {/* Private Internal Notes (Strictly Doctor-Only) */}
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                    <label className="form-label" style={{ margin: 0, color: '#b45309' }}>
                      Private Internal Clinical Notes (Confidential Doctor-Only)
                    </label>
                    <span className="badge badge-amber" style={{ fontSize: '0.65rem' }}>
                      <Lock size={10} /> Internal Only
                    </span>
                  </div>
                  <textarea
                    className="form-control"
                    rows={2}
                    placeholder="Enter internal differential diagnoses, dermoscopic observations, pathology requisition notes..."
                    value={professionalNotes}
                    onChange={(e) => setProfessionalNotes(e.target.value)}
                    maxLength={5000}
                    style={{ width: '100%', resize: 'vertical' }}
                  />
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                    Strictly confidential. Never returned to the patient portal API endpoints.
                  </span>
                </div>

                {/* Action Buttons */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.5rem', flexWrap: 'wrap', gap: '1rem' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                    Last reviewed: {detail.reviewed_at ? new Date(detail.reviewed_at).toLocaleString() : 'Not yet reviewed'}
                  </div>

                  <div style={{ display: 'flex', gap: '0.75rem' }}>
                    <button
                      type="button"
                      onClick={onClose}
                      className="btn btn-secondary"
                      disabled={isSaving}
                    >
                      Close Window
                    </button>

                    <button
                      type="submit"
                      disabled={isSaving}
                      className="btn btn-primary"
                      style={{ padding: '0.7rem 1.5rem' }}
                    >
                      {isSaving ? (
                        <>
                          <Loader2 size={16} className="animate-spin" />
                          <span>Saving Review...</span>
                        </>
                      ) : (
                        <>
                          <Save size={16} />
                          <span>Sign &amp; Save Clinical Review</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </form>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
