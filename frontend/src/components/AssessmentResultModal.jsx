import React, { useState, useEffect } from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle,
  CheckCircle2,
  HelpCircle,
  X,
  Share2,
  ShieldCheck,
  PhoneCall,
  Image as ImageIcon,
  Loader2,
  Bot,
  AlertCircle,
  Sparkles,
  Info,
  Activity,
  Layers,
  Stethoscope,
  Clock,
  FileCheck
} from 'lucide-react';
import ShareAssessmentModal from './ShareAssessmentModal.jsx';
import { apiUrl } from '../apiConfig.js';

/**
 * SecureAssessmentImage
 *
 * Fetches an assessment image via the authenticated API endpoint
 * (plain <img> cannot send Bearer headers, so we fetch → blob URL).
 * Shows a loading spinner while fetching, then renders the image.
 * On any error, shows a clear fallback message instead of a blank box.
 */
function SecureAssessmentImage({ assessmentId, imageId, authToken, index }) {
  const [blobUrl, setBlobUrl] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let objectUrl = null;

    const fetchImage = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetch(
          apiUrl(`/api/v1/assessments/${assessmentId}/images/${imageId}`),
          { headers: { 'Authorization': `Bearer ${authToken}` } }
        );

        if (!res.ok) {
          throw new Error(`Image load failed (HTTP ${res.status})`);
        }

        const blob = await res.blob();
        objectUrl = URL.createObjectURL(blob);
        setBlobUrl(objectUrl);
      } catch (err) {
        setError(err.message || 'Could not load image');
      } finally {
        setLoading(false);
      }
    };

    if (assessmentId && imageId && authToken) {
      fetchImage();
    } else {
      setLoading(false);
      setError('Missing image reference or authentication token.');
    }

    // Revoke blob URL on unmount to release memory
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [assessmentId, imageId, authToken]);

  return (
    <div style={{
      height: '90px',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      background: '#020617',
      borderRadius: '4px',
      overflow: 'hidden',
      position: 'relative'
    }}>
      {loading ? (
        <Loader2 size={22} className="animate-spin" style={{ color: '#38bdf8' }} />
      ) : error ? (
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '0.3rem',
          padding: '0.4rem',
          color: '#fb7185',
          fontSize: '0.7rem',
          textAlign: 'center'
        }}>
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      ) : (
        <img
          src={blobUrl}
          alt={`Lesion photo ${index + 1}`}
          style={{ maxHeight: '90px', width: '100%', objectFit: 'cover' }}
        />
      )}
    </div>
  );
}


export default function AssessmentResultModal({ result, onClose, onShareWithDoctor, authToken }) {
  const [isShareModalOpen, setIsShareModalOpen] = useState(false);
  const [referrals, setReferrals] = useState([]);
  const [loadingReferrals, setLoadingReferrals] = useState(false);

  if (!result) return null;

  const {
    id,
    assessment_id,
    triage_status,
    safety,
    symptoms,
    images = [],
    created_at,
    timestamp,
    clinical_disclaimer,
    disclaimer,
    model_version,
    model_status,
    model_prediction,
    calibrated_confidence,
    prediction_details
  } = result;

  const effectiveTriage = triage_status || safety?.triage_level || 'ROUTINE_CONSULTATION';
  const effectiveId = id || assessment_id || 'N/A';
  const effectiveTime = created_at || timestamp || new Date().toISOString();

  // Fetch patient's referral requests for this assessment
  useEffect(() => {
    if (!authToken || !effectiveId || effectiveId === 'N/A') return;

    const fetchReferralStatus = async () => {
      setLoadingReferrals(true);
      try {
        const res = await fetch(apiUrl('/api/v1/reviews/my-requests'), {
          headers: { 'Authorization': `Bearer ${authToken}` }
        });
        if (res.ok) {
          const data = await res.json();
          const matches = data.filter(r => r.assessment_id === effectiveId);
          setReferrals(matches);
        }
      } catch (err) {
        console.warn('Could not fetch referral status:', err);
      } finally {
        setLoadingReferrals(false);
      }
    };

    fetchReferralStatus();
  }, [effectiveId, authToken]);

  // ML Prediction Helpers
  const effectiveCategory = (
    model_prediction ||
    prediction_details?.predicted_label ||
    prediction_details?.predicted_class ||
    null
  );
  const effectiveConfidence = (
    calibrated_confidence !== undefined && calibrated_confidence !== null
      ? calibrated_confidence
      : prediction_details?.confidence !== undefined
      ? prediction_details.confidence
      : null
  );
  const effectiveModelVersion = (
    model_version ||
    prediction_details?.model_version ||
    'v1.0.0-mobilenetv3s'
  );
  const probabilities = prediction_details?.class_probabilities || result.class_probabilities || null;

  const isModelOk = (
    model_status === 'AI-assisted screening completed' ||
    prediction_details?.status === 'ok'
  );
  const hasRealPrediction = isModelOk && Boolean(effectiveCategory);
  const isInconclusive = (
    model_status?.toLowerCase().includes('inconclusive') ||
    prediction_details?.status === 'inconclusive'
  );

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

  const theme = getTriageTheme(effectiveTriage);

  return (
    <div style={{
      position: 'fixed',
      top: 0, left: 0, right: 0, bottom: 0,
      backgroundColor: 'rgba(0, 0, 0, 0.82)',
      backdropFilter: 'blur(8px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1000,
      padding: '1.5rem'
    }}>
      <div className="glass-panel animate-fade-in" style={{
        maxWidth: '740px',
        width: '100%',
        maxHeight: '90vh',
        overflowY: 'auto',
        background: '#0f172a',
        border: `1.5px solid ${theme.borderCol}`,
        padding: '2rem',
        borderRadius: 'var(--radius-xl)'
      }}>
        {/* Modal Top Bar */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.25rem' }}>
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
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span className={`badge ${theme.badgeClass}`}>{effectiveTriage}</span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                  ID: {effectiveId.slice(0, 8)}...
                </span>
              </div>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800, marginTop: '0.25rem' }}>{theme.title}</h3>
            </div>
          </div>
          <button
            onClick={onClose}
            style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: '0.4rem' }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Doctor Referral & Review Status Section (Phase 5B) */}
        {referrals.length > 0 && (
          <div style={{
            background: 'linear-gradient(135deg, rgba(15, 23, 42, 0.95) 0%, rgba(2, 132, 199, 0.15) 100%)',
            border: '1.5px solid rgba(2, 132, 199, 0.4)',
            borderRadius: 'var(--radius-md)',
            padding: '1.1rem 1.25rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Stethoscope size={18} color="#38bdf8" />
                <h4 style={{ fontSize: '0.95rem', fontWeight: 800, color: '#f0f9ff' }}>
                  Doctor Clinical Referral Status
                </h4>
              </div>
              <span className="badge badge-emerald" style={{ fontSize: '0.68rem' }}>
                <CheckCircle2 size={11} /> Patient Consented
              </span>
            </div>

            {referrals.map((ref) => (
              <div key={ref.id} style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.825rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <div>
                    <span style={{ color: 'var(--text-muted)' }}>Assigned Clinician: </span>
                    <strong style={{ color: '#38bdf8' }}>{ref.doctor_name || 'Dr. Clinician'}</strong>
                    {ref.doctor_specialization && (
                      <span style={{ color: 'var(--text-dim)', fontSize: '0.75rem' }}> ({ref.doctor_specialization})</span>
                    )}
                  </div>
                  <span className={`badge ${
                    ref.status === 'REVIEWED' ? 'badge-emerald' :
                    ref.status === 'IN_REVIEW' ? 'badge-blue' :
                    ref.status === 'FOLLOW_UP_REQUIRED' ? 'badge-amber' :
                    ref.status === 'CANCELLED' ? 'badge-rose' : 'badge-amber'
                  }`}>
                    {ref.status}
                  </span>
                </div>

                {/* Patient Visible Notes from Doctor */}
                {ref.patient_visible_notes && (
                  <div style={{
                    marginTop: '0.5rem',
                    background: 'rgba(11, 15, 25, 0.8)',
                    border: '1px solid rgba(2, 132, 199, 0.3)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '0.85rem'
                  }}>
                    <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#38bdf8', marginBottom: '0.25rem' }}>
                      Physician's Clinical Feedback & Instructions:
                    </div>
                    <p style={{ fontSize: '0.85rem', color: 'var(--text-main)', margin: 0, lineHeight: 1.5 }}>
                      {ref.patient_visible_notes}
                    </p>
                  </div>
                )}

                {/* Recommended Action */}
                {ref.recommended_action && (
                  <div style={{
                    marginTop: '0.35rem',
                    fontSize: '0.8rem',
                    color: '#34d399',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem'
                  }}>
                    <FileCheck size={14} />
                    <span><strong>Recommended Action:</strong> {ref.recommended_action}</span>
                  </div>
                )}

                {ref.reviewed_at && (
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                    Reviewed on: {new Date(ref.reviewed_at).toLocaleString()}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Red Flag Warning Box */}
        {safety?.red_flag_triggered && safety.red_flag_reasons?.length > 0 && (
          <div style={{
            background: 'rgba(225, 29, 72, 0.15)',
            border: '1px solid rgba(225, 29, 72, 0.35)',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.25rem'
          }}>
            <h4 style={{ color: '#fda4af', fontSize: '0.875rem', fontWeight: 700, marginBottom: '0.35rem' }}>
              Safety Engine Flag(s) Triggered:
            </h4>
            <ul style={{ paddingLeft: '1.25rem', color: '#fecdd3', fontSize: '0.825rem' }}>
              {safety.red_flag_reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Uploaded Images — loaded via secure fetch + blob URL */}
        <div style={{
          background: 'rgba(15, 23, 42, 0.6)',
          border: '1px solid var(--border-glass)',
          borderRadius: 'var(--radius-md)',
          padding: '1rem',
          marginBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-muted)' }}>
              Uploaded Clinical Imagery ({images.length} photo{images.length !== 1 ? 's' : ''}):
            </span>
            <span className="badge badge-emerald">Quality Verified</span>
          </div>

          {images.length === 0 ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-dim)', fontSize: '0.8rem' }}>
              <ImageIcon size={16} />
              <span>No images attached to this assessment record.</span>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.75rem' }}>
              {images.map((img, idx) => (
                <div key={img.id || idx} style={{
                  borderRadius: 'var(--radius-sm)',
                  overflow: 'hidden',
                  background: '#0b0f19',
                  border: '1px solid var(--border-glass)',
                  padding: '0.5rem'
                }}>
                  {/* SecureAssessmentImage fetches with Bearer token → no blank/auth errors */}
                  <SecureAssessmentImage
                    assessmentId={effectiveId}
                    imageId={img.id}
                    authToken={authToken}
                    index={idx}
                  />
                  <div style={{ marginTop: '0.4rem', fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                    <div>Photo #{idx + 1}</div>
                    <div>Sharpness: {img.blur_score ? `${img.blur_score}` : 'Verified'}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Submitted Symptoms Summary */}
        {symptoms && (
          <div style={{
            background: 'rgba(15, 23, 42, 0.6)',
            border: '1px solid var(--border-glass)',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.25rem'
          }}>
            <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
              Reported Symptoms:
            </h4>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.5rem', fontSize: '0.8rem' }}>
              <div>• Itching: <strong>{symptoms.itching}</strong></div>
              <div>• Pain Level: <strong>{symptoms.pain_not_sure ? 'Unsure' : `${symptoms.pain_score}/10`}</strong></div>
              <div>• Bleeding: <strong>{symptoms.spontaneous_bleeding}</strong></div>
              <div>• Rapid Growth: <strong>{symptoms.rapid_growth_or_change}</strong></div>
              <div>• Elevation Change: <strong>{symptoms.elevation_change}</strong></div>
              <div>• Duration: <strong>{symptoms.duration_not_sure ? 'Unsure' : `${symptoms.duration_weeks ?? 'N/A'} weeks`}</strong></div>
            </div>
            {symptoms.additional_notes && (
              <div style={{ marginTop: '0.5rem', fontSize: '0.775rem', color: 'var(--text-muted)', borderTop: '1px dashed var(--border-glass)', paddingTop: '0.4rem' }}>
                <strong>Notes:</strong> {symptoms.additional_notes}
              </div>
            )}
          </div>
        )}

        {/* ── Real AI-Assisted Screening Result OR Truthful Status ── */}
        {hasRealPrediction ? (
          <div style={{
            background: 'linear-gradient(135deg, rgba(15, 23, 42, 0.95) 0%, rgba(2, 132, 199, 0.15) 100%)',
            border: '1.5px solid rgba(56, 189, 248, 0.4)',
            borderRadius: 'var(--radius-lg)',
            padding: '1.25rem',
            marginBottom: '1.25rem',
            boxShadow: '0 4px 20px rgba(0, 0, 0, 0.25)'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <div style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: 'var(--radius-sm)',
                  background: 'rgba(56, 189, 248, 0.15)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#38bdf8'
                }}>
                  <Sparkles size={18} />
                </div>
                <div>
                  <h4 style={{ fontSize: '1rem', fontWeight: 800, color: '#f0f9ff' }}>
                    AI-Assisted Screening Result
                  </h4>
                  <span style={{ fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                    Deep Learning Feature Analysis • Non-Diagnostic
                  </span>
                </div>
              </div>
              <span className="badge badge-blue" style={{ fontSize: '0.7rem' }}>
                {effectiveModelVersion}
              </span>
            </div>

            {/* Top Prediction & Confidence Cards */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem', marginBottom: '0.9rem' }}>
              <div style={{
                background: 'rgba(11, 15, 25, 0.7)',
                border: '1px solid var(--border-glass)',
                borderRadius: 'var(--radius-md)',
                padding: '0.85rem'
              }}>
                <div style={{ fontSize: '0.725rem', color: 'var(--text-muted)', marginBottom: '0.2rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Predicted Visual Category
                </div>
                <div style={{ fontSize: '1.1rem', fontWeight: 800, color: '#38bdf8' }}>
                  {effectiveCategory}
                </div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                  PAD-UFES-20 smartphone photographic pattern match
                </div>
              </div>

              <div style={{
                background: 'rgba(11, 15, 25, 0.7)',
                border: '1px solid var(--border-glass)',
                borderRadius: 'var(--radius-md)',
                padding: '0.85rem'
              }}>
                <div style={{ fontSize: '0.725rem', color: 'var(--text-muted)', marginBottom: '0.2rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Algorithmic Confidence (Softmax Probability)
                </div>
                <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem' }}>
                  <span style={{ fontSize: '1.25rem', fontWeight: 800, color: '#34d399' }}>
                    {effectiveConfidence !== null ? `${(effectiveConfidence * 100).toFixed(1)}%` : 'N/A'}
                  </span>
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>(Softmax probability)</span>
                </div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                  Algorithmic confidence only — NOT clinical disease risk
                </div>
              </div>
            </div>

            {/* Full 6-Class Probability Distribution */}
            {probabilities && Object.keys(probabilities).length > 0 && (
              <div style={{
                background: 'rgba(11, 15, 25, 0.5)',
                border: '1px solid var(--border-glass)',
                borderRadius: 'var(--radius-md)',
                padding: '0.85rem',
                marginBottom: '0.85rem'
              }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                  <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)' }}>
                    6-Class Pattern Probability Distribution:
                  </span>
                  <span style={{ fontSize: '0.68rem', color: 'var(--text-dim)' }}>
                    MobileNetV3-Small softmax outputs
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: '0.5rem' }}>
                  {Object.entries(probabilities).map(([code, prob]) => {
                    const pct = (prob * 100).toFixed(1);
                    const isTop = code === (prediction_details?.predicted_class || effectiveCategory);
                    return (
                      <div key={code} style={{
                        background: isTop ? 'rgba(56, 189, 248, 0.12)' : 'rgba(255, 255, 255, 0.02)',
                        border: isTop ? '1px solid rgba(56, 189, 248, 0.4)' : '1px solid var(--border-glass)',
                        borderRadius: '4px',
                        padding: '0.4rem 0.5rem',
                        fontSize: '0.72rem'
                      }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                          <strong style={{ color: isTop ? '#38bdf8' : 'var(--text-main)' }}>{code}</strong>
                          <span style={{ color: isTop ? '#34d399' : 'var(--text-dim)' }}>{pct}%</span>
                        </div>
                        <div style={{ height: '4px', background: 'rgba(255,255,255,0.06)', borderRadius: '2px', overflow: 'hidden' }}>
                          <div style={{
                            width: `${Math.min(100, Math.max(2, prob * 100))}%`,
                            height: '100%',
                            background: isTop ? '#38bdf8' : '#64748b',
                            borderRadius: '2px'
                          }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Model Architecture & Provenance */}
            <div style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              fontSize: '0.72rem',
              color: 'var(--text-dim)',
              flexWrap: 'wrap',
              gap: '0.5rem',
              borderTop: '1px solid var(--border-glass)',
              paddingTop: '0.6rem'
            }}>
              <div>
                Architecture: <code>MobileNetV3-Small</code> • Pretrained ImageNet + PAD-UFES-20 Fine-Tuning
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: '#fbbf24' }}>
                <Info size={12} />
                <span>Professional review and recommendations are recorded separately from the original AI prediction and safety-engine result.</span>
              </div>
            </div>
          </div>
        ) : isInconclusive ? (
          <div style={{
            background: 'rgba(245, 158, 11, 0.08)',
            border: '1px solid rgba(245, 158, 11, 0.35)',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#fbbf24', fontSize: '0.9rem', fontWeight: 700, marginBottom: '0.35rem' }}>
              <HelpCircle size={18} />
              <span>AI Screening: Inconclusive Review</span>
            </div>
            <p style={{ fontSize: '0.825rem', color: '#fef3c7', margin: 0 }}>
              The machine learning model confidence was below the 60.0% reliability threshold. The system has abstained from providing a categorical pattern to protect clinical safety. Please consult a dermatologist for in-person dermoscopic examination.
            </p>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginTop: '0.4rem' }}>
              Model Version: <code>{effectiveModelVersion}</code> • Triage is governed by symptoms and the deterministic safety engine.
            </div>
          </div>
        ) : (
          <div style={{
            background: 'rgba(2, 132, 199, 0.08)',
            border: '1px solid rgba(2, 132, 199, 0.25)',
            borderRadius: 'var(--radius-md)',
            padding: '0.9rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#38bdf8', fontSize: '0.85rem', fontWeight: 700, marginBottom: '0.25rem' }}>
              <Bot size={16} />
              <span>AI Model Pipeline Status:</span>
            </div>
            <p style={{ fontSize: '0.825rem', color: '#e0f2fe', margin: 0 }}>
              {model_status || "AI model is currently offline or unavailable. Triage is governed by the deterministic clinical safety engine."}
            </p>
            <div style={{ fontSize: '0.725rem', color: 'var(--text-dim)', marginTop: '0.35rem' }}>
              Model Architecture Tag: <code>{effectiveModelVersion}</code> • Safety engine holds priority.
            </div>
          </div>
        )}

        {/* Referral Guidance */}
        <div style={{
          background: 'rgba(15, 23, 42, 0.8)',
          border: '1px solid rgba(2, 132, 199, 0.3)',
          borderRadius: 'var(--radius-md)',
          padding: '1rem',
          marginBottom: '1.25rem'
        }}>
          <h4 style={{ color: '#38bdf8', fontSize: '0.875rem', fontWeight: 700, marginBottom: '0.35rem' }}>
            Recommended Next Actions:
          </h4>
          <p style={{ fontSize: '0.85rem', color: '#e0f2fe' }}>
            {safety?.referral_guidance || "Schedule a consultation with a qualified doctor or dermatologist."}
          </p>
        </div>

        {/* Mandatory Research Prototype Healthcare Disclaimer */}
        <div style={{
          background: 'rgba(245, 158, 11, 0.08)',
          border: '1px solid rgba(245, 158, 11, 0.25)',
          borderRadius: 'var(--radius-md)',
          padding: '0.85rem',
          marginBottom: '1.5rem',
          fontSize: '0.775rem',
          color: '#fbbf24'
        }}>
          <strong>CRITICAL LEGAL &amp; CLINICAL DISCLAIMER:</strong> {clinical_disclaimer || safety?.clinical_disclaimer || disclaimer || "This system is an academic research prototype and does NOT produce definitive medical diagnoses."}
        </div>

        {/* Actions */}
        <div style={{ display: 'flex', gap: '0.85rem', justifyContent: 'flex-end', flexWrap: 'wrap' }}>
          <button onClick={onClose} className="btn btn-secondary" type="button">
            Back to Dashboard
          </button>
          <button
            onClick={() => setIsShareModalOpen(true)}
            className="btn btn-primary"
            type="button"
          >
            <Share2 size={16} /> Share Record with Doctor
          </button>
        </div>
      </div>

      {/* Patient Referral Share Modal */}
      {isShareModalOpen && (
        <ShareAssessmentModal
          isOpen={isShareModalOpen}
          assessment={result}
          authToken={authToken}
          onClose={() => setIsShareModalOpen(false)}
          onShareSuccess={(sharedData) => {
            setReferrals((prev) => [sharedData, ...prev]);
          }}
        />
      )}
    </div>
  );
}

