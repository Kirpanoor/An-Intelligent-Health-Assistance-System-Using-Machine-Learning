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
  Image as ImageIcon,
  Loader2,
  Bot,
  AlertCircle,
  Sparkles,
  Info,
  Stethoscope,
  FileCheck,
  ShieldAlert,
  ClipboardList,
  Eye,
  ChevronDown,
  ChevronUp
} from 'lucide-react';
import ShareAssessmentModal from './ShareAssessmentModal.jsx';
import { apiUrl } from '../apiConfig.js';

/**
 * SecureAssessmentImage
 *
 * Fetches an assessment image via the authenticated API endpoint
 * (plain <img> cannot send Bearer headers, so we fetch -> blob URL).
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

// Curated pattern explanations (used if not already populated by backend)
const DEFAULT_CLASS_EXPLANATIONS = {
  BCC: "Visual features in the image exhibit patterns associated with Basal Cell Carcinoma. This is an automated visual finding from MobileNetV3-Small, NOT a confirmed medical diagnosis or biopsy result. Basal cell patterns typically develop slowly on sun-exposed skin. A qualified dermatologist should examine this spot in person.",
  SCC: "Visual features in the image exhibit patterns associated with Squamous Cell Carcinoma. This is an automated visual finding from MobileNetV3-Small, NOT a confirmed medical diagnosis. Squamous cell patterns often present as scaly, rough, or persistent crusted areas. Clinical evaluation by a physician or dermatologist is recommended.",
  ACK: "Visual features in the image resemble Actinic Keratosis (rough, scaly patches commonly resulting from cumulative sun exposure). This is an educational visual estimate, NOT a confirmed clinical diagnosis. An in-person dermatological evaluation is advised to determine appropriate observation or management.",
  SEK: "Visual features in the image resemble Seborrheic Keratosis (common, typically benign non-cancerous skin growths). While this pattern is generally low-risk, automated screening cannot confirm benign status or rule out co-existing changes. Have any new, irritated, or changing spots verified by a doctor.",
  MEL: "Visual features in the image show atypical characteristics that correspond to a Melanoma pattern. This automated screening is NOT a definitive diagnosis, but early clinical detection is vital. Prompt in-person evaluation by a dermatologist with professional dermoscopy is strongly recommended.",
  NEV: "Visual features in the image resemble a common melanocytic Nevus (mole). Most moles are benign and harmless, but regular self-monitoring for any changes in size, shape, or color (ABCDE criteria) remains recommended.",
  INCONCLUSIVE: "The automated screening model was unable to classify the image into a specific pattern with sufficient confidence (threshold 60%). Skin imagery can be inconclusive due to lighting, angle, or subtle visual contrast. An in-person clinical examination is recommended if you have any concern about the spot."
};

export default function AssessmentResultModal({ result, onClose, onShareWithDoctor, authToken }) {
  const [isShareModalOpen, setIsShareModalOpen] = useState(false);
  const [referrals, setReferrals] = useState([]);
  const [loadingReferrals, setLoadingReferrals] = useState(false);
  const [showPhotos, setShowPhotos] = useState(false);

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
    prediction_details,
    pattern_explanation,
    symptoms_considered = [],
    structured_guidance = [],
    precautions = [],
    recommended_next_step
  } = result;

  const effectiveTriage = triage_status || safety?.triage_level || 'ROUTINE_CONSULTATION';
  const effectiveId = id || assessment_id || 'N/A';
  const effectiveTime = created_at || timestamp || new Date().toISOString();

  // Fetch patient's referral requests for this assessment (displayed in optional doctor section)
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

  const isModelOk = (
    model_status === 'AI-assisted screening completed' ||
    prediction_details?.status === 'ok'
  );
  const hasRealPrediction = isModelOk && Boolean(effectiveCategory);
  const isInconclusive = (
    model_status?.toLowerCase().includes('inconclusive') ||
    prediction_details?.status === 'inconclusive'
  );

  // Extract raw class code e.g. "BCC", "MEL", etc.
  const rawClassCode = (
    prediction_details?.predicted_class ||
    (hasRealPrediction ? effectiveCategory.split(' ')[0] : 'INCONCLUSIVE')
  ).toUpperCase();

  const effectiveExplanation = (
    pattern_explanation ||
    DEFAULT_CLASS_EXPLANATIONS[rawClassCode] ||
    DEFAULT_CLASS_EXPLANATIONS.INCONCLUSIVE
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

  // Fallback precautions if not provided by backend
  const displayPrecautions = precautions.length > 0 ? precautions : [
    'Self-Monitoring: Perform regular self-checks using ABCDE criteria (Asymmetry, Border irregularity, Color variegation, Diameter > 6mm, Evolving size/shape).',
    'Photo Tracking: Take clear, well-lit reference photos once a month under identical lighting to detect any subtle changes.',
    'Avoid Irritation: Do not scratch, pick, or attempt to remove the spot with unprescribed home remedies, acids, or over-the-counter chemical removers.',
    'Sun Protection: Apply broad-spectrum sunscreen (SPF 30+) daily to exposed skin and avoid direct peak sun exposure.',
    'When to Seek Immediate Care: Seek prompt medical attention if you observe active bleeding, rapid growth, spreading redness, ulceration, or increasing pain.'
  ];

  // Fallback recommended next step
  const displayNextStep = (
    recommended_next_step ||
    safety?.referral_guidance ||
    'Schedule a consultation with a qualified doctor or dermatologist for in-person evaluation.'
  );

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
        maxWidth: '780px',
        width: '100%',
        maxHeight: '92vh',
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
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <span className={`badge ${theme.badgeClass}`}>{effectiveTriage}</span>
                <span className="badge badge-blue" style={{ fontSize: '0.7rem' }}>
                  MobileNetV3-Small
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                  ID: {effectiveId.slice(0, 8)}...
                </span>
              </div>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800, marginTop: '0.25rem' }}>
                AI-Assisted Skin Screening Analysis
              </h3>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close modal"
            style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: '0.4rem' }}
          >
            <X size={20} />
          </button>
        </div>

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* 1. PRIMARY: AI SCREENING RESULT & PATTERN IDENTIFICATION           */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        <div style={{
          background: '#f0f9ff',
          border: '2px solid #38bdf8',
          borderRadius: 'var(--radius-lg)',
          padding: '1.35rem',
          marginBottom: '1.25rem',
          boxShadow: '0 4px 12px rgba(2, 132, 199, 0.08)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <div style={{
                width: '32px',
                height: '32px',
                borderRadius: 'var(--radius-sm)',
                background: '#0284c7',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#ffffff'
              }}>
                <Sparkles size={18} />
              </div>
              <div>
                <h4 style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--text-main)', margin: 0 }}>
                  1. AI Screening Result
                </h4>
                <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                  Visual pattern screening by MobileNetV3-Small • Educational triage support
                </span>
              </div>
            </div>

            {effectiveConfidence !== null && (
              <span className="badge badge-blue" style={{ fontSize: '0.75rem' }}>
                Visual Pattern Confidence: {(effectiveConfidence * 100).toFixed(1)}%
              </span>
            )}
          </div>

          {/* Predicted Class Card */}
          <div style={{
            background: '#ffffff',
            border: '1px solid #bae6fd',
            borderRadius: 'var(--radius-md)',
            padding: '1.1rem 1.25rem',
            marginBottom: '0.85rem'
          }}>
            <div style={{ fontSize: '0.725rem', color: 'var(--text-muted)', marginBottom: '0.25rem', textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 700 }}>
              Identified Visual Pattern
            </div>
            <div style={{
              fontSize: '1.3rem',
              fontWeight: 800,
              color: hasRealPrediction ? '#0284c7' : isInconclusive ? '#d97706' : '#64748b',
              marginBottom: '0.5rem'
            }}>
              {hasRealPrediction ? effectiveCategory : isInconclusive ? 'Inconclusive Visual Screening' : (model_status || 'Analysis Not Completed')}
            </div>

            {/* What It Means: Curated Explanation */}
            <div style={{
              background: '#f8fafc',
              borderLeft: '3px solid #0284c7',
              padding: '0.75rem 0.9rem',
              borderRadius: '0 4px 4px 0',
              marginTop: '0.5rem'
            }}>
              <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#0369a1', marginBottom: '0.2rem' }}>
                What This Result Means:
              </div>
              <p style={{ fontSize: '0.85rem', color: 'var(--text-main)', margin: 0, lineHeight: 1.55 }}>
                {effectiveExplanation}
              </p>
            </div>
          </div>

          {/* Non-Diagnostic Disclaimer Note */}
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.4rem',
            fontSize: '0.75rem',
            color: '#0369a1',
            background: '#e0f2fe',
            border: '1px solid #bae6fd',
            borderRadius: 'var(--radius-sm)',
            padding: '0.5rem 0.75rem'
          }}>
            <Info size={14} style={{ flexShrink: 0 }} />
            <span>
              <strong>Non-Diagnostic Advisory:</strong> This prediction is an automated visual estimate of surface patterns and does <strong>not</strong> constitute a confirmed medical diagnosis or biopsy finding.
            </span>
          </div>
        </div>

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* 2. SYMPTOMS CONSIDERED IN ANALYSIS                                  */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        {symptoms && (
          <div style={{
            background: '#ffffff',
            border: '1px solid #e2e8f0',
            borderRadius: 'var(--radius-md)',
            padding: '1.1rem 1.25rem',
            marginBottom: '1.25rem'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.65rem', flexWrap: 'wrap', gap: '0.4rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <ClipboardList size={17} color="#0284c7" />
                <h4 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--text-main)', margin: 0 }}>
                  2. Reported Symptoms Considered
                </h4>
              </div>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                Evaluated alongside image by clinical safety rules
              </span>
            </div>

            {/* Structured Symptoms Grid */}
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
              gap: '0.5rem',
              fontSize: '0.825rem'
            }}>
              <div style={{ padding: '0.4rem 0.6rem', background: '#f8fafc', borderRadius: '4px' }}>
                <span style={{ color: 'var(--text-muted)' }}>Bleeding: </span>
                <strong style={{ color: symptoms.spontaneous_bleeding === 'YES' ? '#e11d48' : 'var(--text-main)' }}>
                  {symptoms.spontaneous_bleeding === 'YES' ? 'YES (Warning Sign)' : symptoms.spontaneous_bleeding}
                </strong>
              </div>

              <div style={{ padding: '0.4rem 0.6rem', background: '#f8fafc', borderRadius: '4px' }}>
                <span style={{ color: 'var(--text-muted)' }}>Pain Score: </span>
                <strong style={{ color: symptoms.pain_score >= 5 ? '#e11d48' : 'var(--text-main)' }}>
                  {symptoms.pain_not_sure ? 'Unsure' : `${symptoms.pain_score}/10`}
                </strong>
              </div>

              <div style={{ padding: '0.4rem 0.6rem', background: '#f8fafc', borderRadius: '4px' }}>
                <span style={{ color: 'var(--text-muted)' }}>Rapid Growth / Change: </span>
                <strong style={{ color: symptoms.rapid_growth_or_change === 'YES' ? '#e11d48' : 'var(--text-main)' }}>
                  {symptoms.rapid_growth_or_change === 'YES' ? 'YES (Warning Sign)' : symptoms.rapid_growth_or_change}
                </strong>
              </div>

              <div style={{ padding: '0.4rem 0.6rem', background: '#f8fafc', borderRadius: '4px' }}>
                <span style={{ color: 'var(--text-muted)' }}>Elevation Change: </span>
                <strong>{symptoms.elevation_change}</strong>
              </div>

              <div style={{ padding: '0.4rem 0.6rem', background: '#f8fafc', borderRadius: '4px' }}>
                <span style={{ color: 'var(--text-muted)' }}>Itching: </span>
                <strong>{symptoms.itching}</strong>
              </div>

              <div style={{ padding: '0.4rem 0.6rem', background: '#f8fafc', borderRadius: '4px' }}>
                <span style={{ color: 'var(--text-muted)' }}>Duration: </span>
                <strong>{symptoms.duration_not_sure ? 'Unsure' : `${symptoms.duration_weeks ?? 'N/A'} week(s)`}</strong>
              </div>
            </div>

            {symptoms.additional_notes && (
              <div style={{ marginTop: '0.65rem', fontSize: '0.8rem', color: 'var(--text-muted)', borderTop: '1px dashed #cbd5e1', paddingTop: '0.5rem' }}>
                <strong>Patient Notes:</strong> {symptoms.additional_notes}
              </div>
            )}
          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* 3. SYMPTOM-AWARE GUIDANCE & SAFETY OVERRIDE                         */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        <div style={{
          background: '#ffffff',
          border: '1px solid #e2e8f0',
          borderRadius: 'var(--radius-md)',
          padding: '1.1rem 1.25rem',
          marginBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
            <ShieldAlert size={17} color="#0284c7" />
            <h4 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--text-main)', margin: 0 }}>
              3. Symptom-Aware Screening Guidance
            </h4>
          </div>

          {/* Red Flag Warning Box (if triggered) */}
          {safety?.red_flag_triggered && safety.red_flag_reasons?.length > 0 && (
            <div style={{
              background: '#fff1f2',
              border: '1.5px solid #fecdd3',
              borderRadius: 'var(--radius-md)',
              padding: '0.9rem 1rem',
              marginBottom: '0.85rem'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#b91c1c', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.35rem' }}>
                <AlertTriangle size={16} />
                <span>Clinical Symptom Warning Signs Detected:</span>
              </div>
              <ul style={{ paddingLeft: '1.25rem', color: '#991b1b', fontSize: '0.825rem', margin: '0 0 0.5rem 0' }}>
                {safety.red_flag_reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
              <div style={{ fontSize: '0.775rem', color: '#9f1239', fontWeight: 600 }}>
                Safety Rule: Active symptoms (bleeding, rapid growth, acute pain) strictly override image appearance. A lower-risk image pattern does NOT rule out conditions when active warning symptoms are present.
              </div>
            </div>
          )}

          {/* Structured Guidance Points */}
          {structured_guidance.length > 0 ? (
            <ul style={{ paddingLeft: '1.25rem', margin: 0, fontSize: '0.85rem', color: 'var(--text-main)', lineHeight: 1.6 }}>
              {structured_guidance.map((g, idx) => (
                <li key={idx} style={{ marginBottom: '0.35rem' }}>{g}</li>
              ))}
            </ul>
          ) : (
            <p style={{ fontSize: '0.85rem', color: 'var(--text-main)', margin: 0, lineHeight: 1.55 }}>
              Your screening combines image visual pattern analysis with reported symptom assessment. In-person clinical evaluation is recommended for definitive inspection.
            </p>
          )}
        </div>

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* 4. PRECAUTIONS & EVIDENCE-BASED GUIDANCE                           */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        <div style={{
          background: '#f8fafc',
          border: '1px solid #e2e8f0',
          borderRadius: 'var(--radius-md)',
          padding: '1.1rem 1.25rem',
          marginBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.65rem' }}>
            <ShieldCheck size={17} color="#059669" />
            <h4 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--text-main)', margin: 0 }}>
              4. Evidence-Based Precautions &amp; Observation
            </h4>
          </div>
          <ul style={{ paddingLeft: '1.25rem', margin: 0, fontSize: '0.825rem', color: 'var(--text-main)', lineHeight: 1.65 }}>
            {displayPrecautions.map((p, idx) => (
              <li key={idx} style={{ marginBottom: '0.35rem' }}>{p}</li>
            ))}
          </ul>
        </div>

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* 5. RECOMMENDED NEXT STEP & MEDICAL DISCLAIMER                       */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        <div style={{
          background: theme.bgCol,
          border: `1.5px solid ${theme.borderCol}`,
          borderRadius: 'var(--radius-md)',
          padding: '1.1rem 1.25rem',
          marginBottom: '1.25rem'
        }}>
          <h4 style={{ color: '#0284c7', fontSize: '0.9rem', fontWeight: 800, marginBottom: '0.35rem' }}>
            5. Recommended Next Step:
          </h4>
          <p style={{ fontSize: '0.875rem', color: 'var(--text-main)', margin: 0, lineHeight: 1.5, fontWeight: 600 }}>
            {displayNextStep}
          </p>
        </div>

        {/* Formal Healthcare Disclaimer */}
        <div style={{
          background: '#fffbeb',
          border: '1px solid #fde68a',
          borderRadius: 'var(--radius-md)',
          padding: '0.85rem 1rem',
          marginBottom: '1.25rem',
          fontSize: '0.775rem',
          color: '#92400e',
          lineHeight: 1.5
        }}>
          <strong>Important Clinical Notice:</strong> {clinical_disclaimer || safety?.clinical_disclaimer || disclaimer || "This system is an educational research screening prototype and does NOT constitute a medical diagnosis. Visual classification models evaluate photographic features only and cannot replace direct dermoscopy, biopsy, or clinical judgment. Always consult a qualified physician or dermatologist."}
        </div>

        {/* Collapsible Uploaded Photos Section */}
        <div style={{
          background: '#f8fafc',
          border: '1px solid #e2e8f0',
          borderRadius: 'var(--radius-md)',
          padding: '0.85rem 1rem',
          marginBottom: '1.5rem'
        }}>
          <div
            onClick={() => setShowPhotos(!showPhotos)}
            style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', cursor: 'pointer' }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem', fontWeight: 600 }}>
              <ImageIcon size={16} color="#0284c7" />
              <span>Uploaded Photos ({images.length} verified capture{images.length !== 1 ? 's' : ''})</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              <span>{showPhotos ? 'Hide' : 'View'}</span>
              {showPhotos ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </div>
          </div>

          {showPhotos && (
            <div style={{ marginTop: '0.75rem', borderTop: '1px solid #e2e8f0', paddingTop: '0.75rem' }}>
              {images.length === 0 ? (
                <div style={{ color: 'var(--text-dim)', fontSize: '0.8rem' }}>No photos attached.</div>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: '0.75rem' }}>
                  {images.map((img, idx) => (
                    <div key={img.id || idx} style={{
                      borderRadius: 'var(--radius-sm)',
                      overflow: 'hidden',
                      background: '#ffffff',
                      border: '1px solid #e2e8f0',
                      padding: '0.4rem'
                    }}>
                      <SecureAssessmentImage
                        assessmentId={effectiveId}
                        imageId={img.id}
                        authToken={authToken}
                        index={idx}
                      />
                      <div style={{ marginTop: '0.3rem', fontSize: '0.68rem', color: 'var(--text-dim)', textAlign: 'center' }}>
                        Photo #{idx + 1} • {img.blur_score ? `Sharpness: ${img.blur_score}` : 'Quality Passed'}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* 6. OPTIONAL SECONDARY ACTION: DOCTOR CONNECTION                     */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        <div style={{
          background: '#f8fafc',
          border: '1.5px dashed #93c5fd',
          borderRadius: 'var(--radius-lg)',
          padding: '1.25rem',
          marginBottom: '1.5rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Stethoscope size={18} color="#0284c7" />
              <h4 style={{ fontSize: '0.95rem', fontWeight: 800, color: 'var(--text-main)', margin: 0 }}>
                Next Step: Connect With a Doctor (Optional Referral)
              </h4>
            </div>
            <span className="badge badge-blue" style={{ fontSize: '0.68rem' }}>
              Secondary Action
            </span>
          </div>

          <p style={{ fontSize: '0.825rem', color: 'var(--text-muted)', margin: '0 0 0.85rem 0', lineHeight: 1.5 }}>
            Your automated AI screening analysis is complete above. If you would like a verified doctor or dermatologist to personally examine your photos, verify the visual pattern, and provide clinical review notes, you can optionally request a doctor review.
          </p>

          {/* Existing Referral Status (if already referred) */}
          {referrals.length > 0 && (
            <div style={{
              background: '#ffffff',
              border: '1px solid #bae6fd',
              borderRadius: 'var(--radius-md)',
              padding: '0.9rem 1rem',
              marginBottom: '0.85rem'
            }}>
              {referrals.map((ref) => (
                <div key={ref.id} style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.825rem', flexWrap: 'wrap', gap: '0.4rem' }}>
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

                  {ref.patient_visible_notes && (
                    <div style={{
                      marginTop: '0.4rem',
                      background: '#f0f9ff',
                      border: '1px solid #bae6fd',
                      borderRadius: 'var(--radius-sm)',
                      padding: '0.75rem'
                    }}>
                      <div style={{ fontSize: '0.725rem', fontWeight: 700, color: '#0369a1', marginBottom: '0.2rem' }}>
                        Doctor's Instructions:
                      </div>
                      <p style={{ fontSize: '0.825rem', color: 'var(--text-main)', margin: 0, lineHeight: 1.45 }}>
                        {ref.patient_visible_notes}
                      </p>
                    </div>
                  )}

                  {ref.recommended_action && (
                    <div style={{ fontSize: '0.78rem', color: '#059669', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <FileCheck size={13} />
                      <span><strong>Recommended Action:</strong> {ref.recommended_action}</span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-start' }}>
            <button
              onClick={() => setIsShareModalOpen(true)}
              className="btn btn-secondary"
              type="button"
              style={{ fontSize: '0.85rem' }}
            >
              <Share2 size={15} /> {referrals.length > 0 ? 'Request Another Doctor Review' : 'Share Record with a Doctor'}
            </button>
          </div>
        </div>

        {/* Modal Bottom Actions */}
        <div style={{ display: 'flex', gap: '0.85rem', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', borderTop: '1px solid #e2e8f0', paddingTop: '1.25rem' }}>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            Completed on {new Date(effectiveTime).toLocaleDateString()}
          </span>

          <div style={{ display: 'flex', gap: '0.75rem' }}>
            <button onClick={onClose} className="btn btn-primary" type="button">
              Done • Back to Dashboard
            </button>
          </div>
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
            if (onShareWithDoctor) {
              onShareWithDoctor(sharedData);
            }
          }}
        />
      )}
    </div>
  );
}
