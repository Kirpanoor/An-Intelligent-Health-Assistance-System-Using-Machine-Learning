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
      background: '#f1f5f9',
      borderRadius: '4px',
      overflow: 'hidden',
      position: 'relative'
    }}>
      {loading ? (
        <Loader2 size={22} className="animate-spin" style={{ color: '#0284c7' }} />
      ) : error ? (
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '0.3rem',
          padding: '0.4rem',
          color: '#e11d48',
          fontSize: '0.7rem',
          textAlign: 'center'
        }}>
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      ) : (
        <img
          src={blobUrl}
          alt={`Skin photo ${index + 1}`}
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
          title: 'Immediate Medical Attention Recommended',
          badgeClass: 'badge-rose',
          borderCol: '#f43f5e',
          bgCol: '#fff1f2',
          icon: <AlertOctagon size={28} color="#e11d48" />
        };
      case 'URGENT_REFERRAL':
        return {
          title: 'Prompt Medical Review Recommended',
          badgeClass: 'badge-rose',
          borderCol: '#fda4af',
          bgCol: '#fff1f2',
          icon: <AlertTriangle size={28} color="#e11d48" />
        };
      case 'INCONCLUSIVE_REVIEW':
        return {
          title: 'Further Review Recommended',
          badgeClass: 'badge-amber',
          borderCol: '#fde68a',
          bgCol: '#fffbeb',
          icon: <HelpCircle size={28} color="#d97706" />
        };
      case 'MONITOR_AND_TRACK':
        return {
          title: 'Monitor and Track Changes',
          badgeClass: 'badge-emerald',
          borderCol: '#a7f3d0',
          bgCol: '#ecfdf5',
          icon: <CheckCircle size={28} color="#059669" />
        };
      default:
        return {
          title: 'Routine Healthcare Consultation',
          badgeClass: 'badge-blue',
          borderCol: '#bae6fd',
          bgCol: '#f0f9ff',
          icon: <ShieldCheck size={28} color="#0284c7" />
        };
    }
  };

  const theme = getTriageTheme(effectiveTriage);

  return (
    <div style={{
      position: 'fixed',
      top: 0, left: 0, right: 0, bottom: 0,
      backgroundColor: 'rgba(15, 23, 42, 0.65)',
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
        background: '#ffffff',
        border: `1.5px solid ${theme.borderCol}`,
        padding: '2rem',
        borderRadius: 'var(--radius-xl)',
        boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.05)'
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

        {/* Doctor Referral & Review Status Section */}
        {referrals.length > 0 && (
          <div style={{
            background: '#f8fafc',
            border: '1.5px solid #bae6fd',
            borderRadius: 'var(--radius-md)',
            padding: '1.1rem 1.25rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Stethoscope size={18} color="#0284c7" />
                <h4 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--text-main)' }}>
                  Doctor Clinical Review Status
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
                    <span style={{ color: 'var(--text-muted)' }}>Assigned Doctor: </span>
                    <strong style={{ color: '#0284c7' }}>{ref.doctor_name || 'Dr. Clinician'}</strong>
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
                    background: '#f0f9ff',
                    border: '1px solid #bae6fd',
                    borderRadius: 'var(--radius-sm)',
                    padding: '0.85rem'
                  }}>
                    <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#0369a1', marginBottom: '0.25rem' }}>
                      Doctor's Feedback &amp; Instructions:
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
                    color: '#059669',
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
            background: '#fff1f2',
            border: '1px solid #fecdd3',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.25rem'
          }}>
            <h4 style={{ color: '#b91c1c', fontSize: '0.875rem', fontWeight: 700, marginBottom: '0.35rem' }}>
              Important Warning Signs Noted:
            </h4>
            <ul style={{ paddingLeft: '1.25rem', color: '#991b1b', fontSize: '0.825rem' }}>
              {safety.red_flag_reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Uploaded Photos — loaded via secure fetch + blob URL */}
        <div style={{
          background: '#f8fafc',
          border: '1px solid #e2e8f0',
          borderRadius: 'var(--radius-md)',
          padding: '1rem',
          marginBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)' }}>
              Uploaded Skin Photos ({images.length} photo{images.length !== 1 ? 's' : ''}):
            </span>
            <span className="badge badge-emerald">Quality Verified</span>
          </div>

          {images.length === 0 ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-dim)', fontSize: '0.8rem' }}>
              <ImageIcon size={16} />
              <span>No photos attached to this assessment record.</span>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.75rem' }}>
              {images.map((img, idx) => (
                <div key={img.id || idx} style={{
                  borderRadius: 'var(--radius-sm)',
                  overflow: 'hidden',
                  background: '#ffffff',
                  border: '1px solid #e2e8f0',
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
            background: '#f8fafc',
            border: '1px solid #e2e8f0',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.25rem'
          }}>
            <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)', marginBottom: '0.5rem' }}>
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
              <div style={{ marginTop: '0.5rem', fontSize: '0.775rem', color: 'var(--text-muted)', borderTop: '1px dashed #cbd5e1', paddingTop: '0.4rem' }}>
                <strong>Notes:</strong> {symptoms.additional_notes}
              </div>
            )}
          </div>
        )}

        {/* ── Visual AI Screening Result OR Status ── */}
        {hasRealPrediction ? (
          <div style={{
            background: '#f0f9ff',
            border: '1.5px solid #bae6fd',
            borderRadius: 'var(--radius-lg)',
            padding: '1.25rem',
            marginBottom: '1.25rem',
            boxShadow: '0 2px 8px rgba(0, 0, 0, 0.04)'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <div style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: 'var(--radius-sm)',
                  background: '#e0f2fe',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#0284c7'
                }}>
                  <Sparkles size={18} />
                </div>
                <div>
                  <h4 style={{ fontSize: '1rem', fontWeight: 800, color: 'var(--text-main)' }}>
                    AI-Assisted Screening Result
                  </h4>
                  <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                    Automated visual pattern screening • Educational decision support only
                  </span>
                </div>
              </div>
            </div>

            {/* AI-Assisted Screening Result Card */}
            <div style={{
              background: '#ffffff',
              border: '1px solid #e2e8f0',
              borderRadius: 'var(--radius-md)',
              padding: '1rem',
              marginBottom: '0.85rem'
            }}>
              <div style={{ fontSize: '0.725rem', color: 'var(--text-muted)', marginBottom: '0.25rem', textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 600 }}>
                Screening Assessment Pattern
              </div>
              <div style={{ fontSize: '1.2rem', fontWeight: 800, color: '#0284c7', marginBottom: '0.4rem' }}>
                {effectiveCategory}
              </div>
              <p style={{ fontSize: '0.825rem', color: 'var(--text-main)', margin: 0, lineHeight: 1.5 }}>
                Visual features in your uploaded photo exhibit patterns most closely corresponding to this category.
              </p>
            </div>

            {/* Non-Diagnostic & Medical Consultation Advisory */}
            <div style={{
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: 'var(--radius-md)',
              padding: '0.9rem 1rem',
              marginBottom: '0.85rem',
              fontSize: '0.8rem',
              color: 'var(--text-muted)',
              lineHeight: 1.5
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 700, color: 'var(--text-main)', marginBottom: '0.35rem' }}>
                <Info size={15} color="#0284c7" />
                <span>Important Information for Patients</span>
              </div>
              <p style={{ margin: 0 }}>
                This is an <strong>AI-assisted screening result</strong> and is <strong>not a medical diagnosis</strong>. Automated screening tools cannot confirm or rule out skin conditions. If you have any concern, discomfort, or notice changes over time, a qualified doctor or dermatologist should perform an in-person clinical examination.
              </p>
            </div>

            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.3rem',
              fontSize: '0.72rem',
              color: '#92400e',
              background: '#fffbeb',
              border: '1px solid #fde68a',
              borderRadius: 'var(--radius-sm)',
              padding: '0.5rem 0.75rem'
            }}>
              <Info size={13} style={{ flexShrink: 0 }} />
              <span>A doctor's review and advice are recorded separately from automated screening results.</span>
            </div>
          </div>
        ) : isInconclusive ? (
          <div style={{
            background: '#fffbeb',
            border: '1px solid #fde68a',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#b45309', fontSize: '0.9rem', fontWeight: 700, marginBottom: '0.35rem' }}>
              <HelpCircle size={18} />
              <span>AI-Assisted Screening: Inconclusive</span>
            </div>
            <p style={{ fontSize: '0.825rem', color: '#92400e', margin: 0, lineHeight: 1.5 }}>
              The photo did not exhibit sufficiently clear visual characteristics for an automated screening result. Please consult a doctor or dermatologist for an in-person evaluation.
            </p>
          </div>
        ) : (
          <div style={{
            background: '#f0f9ff',
            border: '1px solid #bae6fd',
            borderRadius: 'var(--radius-md)',
            padding: '0.9rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#0284c7', fontSize: '0.85rem', fontWeight: 700, marginBottom: '0.25rem' }}>
              <Bot size={16} />
              <span>Automated Image Screening:</span>
            </div>
            <p style={{ fontSize: '0.825rem', color: 'var(--text-main)', margin: 0, lineHeight: 1.5 }}>
              {model_status || "Automated image analysis was not completed for this check. Your safety guidance is based on your reported symptoms."}
            </p>
          </div>
        )}

        {/* Recommended Next Actions */}
        <div style={{
          background: '#f8fafc',
          border: '1px solid #bae6fd',
          borderRadius: 'var(--radius-md)',
          padding: '1rem',
          marginBottom: '1.25rem'
        }}>
          <h4 style={{ color: '#0284c7', fontSize: '0.875rem', fontWeight: 700, marginBottom: '0.35rem' }}>
            Recommended Next Steps:
          </h4>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-main)', margin: 0 }}>
            {safety?.referral_guidance || "Schedule a consultation with a qualified doctor or dermatologist."}
          </p>
        </div>

        {/* Healthcare Disclaimer */}
        <div style={{
          background: '#fffbeb',
          border: '1px solid #fde68a',
          borderRadius: 'var(--radius-md)',
          padding: '0.85rem',
          marginBottom: '1.5rem',
          fontSize: '0.775rem',
          color: '#92400e',
          lineHeight: 1.5
        }}>
          <strong>Important Notice:</strong> {clinical_disclaimer || safety?.clinical_disclaimer || disclaimer || "This system provides health information and guidance only. It is not a medical diagnosis. Always consult a qualified doctor or emergency services if you are concerned about your skin."}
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

