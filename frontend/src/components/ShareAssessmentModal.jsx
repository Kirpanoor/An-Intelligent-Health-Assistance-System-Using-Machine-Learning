import React, { useState, useEffect } from 'react';
import {
  X,
  Share2,
  ShieldCheck,
  Stethoscope,
  Building2,
  MapPin,
  CheckCircle2,
  AlertCircle,
  Loader2,
  FileText,
  Lock,
  Sparkles
} from 'lucide-react';
import { apiUrl } from '../apiConfig.js';

export default function ShareAssessmentModal({
  isOpen,
  onClose,
  assessment,
  authToken,
  onShareSuccess
}) {
  const [doctors, setDoctors] = useState([]);
  const [loadingDoctors, setLoadingDoctors] = useState(true);
  const [doctorError, setDoctorError] = useState(null);

  const [selectedDoctorId, setSelectedDoctorId] = useState('');
  const [patientNotes, setPatientNotes] = useState('');
  // SAFETY: Consent is strictly false by default — never silently defaulted to true
  const [patientConsent, setPatientConsent] = useState(false);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [shareSuccessData, setShareSuccessData] = useState(null);

  useEffect(() => {
    if (!isOpen || !authToken) return;

    // Reset state when opening
    setSelectedDoctorId('');
    setPatientNotes('');
    setPatientConsent(false);
    setSubmitError(null);
    setShareSuccessData(null);

    const fetchDoctors = async () => {
      setLoadingDoctors(true);
      setDoctorError(null);
      try {
        const res = await fetch(apiUrl('/api/v1/reviews/doctors'), {
          headers: { 'Authorization': `Bearer ${authToken}` }
        });

        if (!res.ok) {
          throw new Error(`Failed to load doctors directory (HTTP ${res.status})`);
        }

        const data = await res.json();
        setDoctors(data);
        if (data.length > 0) {
          setSelectedDoctorId(data[0].id);
        }
      } catch (err) {
        setDoctorError(err.message || 'Error loading clinician directory.');
      } finally {
        setLoadingDoctors(false);
      }
    };

    fetchDoctors();
  }, [isOpen, authToken]);

  if (!isOpen || !assessment) return null;

  const assessmentId = assessment.id || assessment.assessment_id;
  const selectedDoctor = doctors.find(d => d.id === selectedDoctorId);

  const handleShareSubmit = async (e) => {
    e.preventDefault();

    if (!patientConsent) {
      setSubmitError('Explicit patient consent is required to share your health records with a doctor.');
      return;
    }

    if (!selectedDoctorId) {
      setSubmitError('Please select a verified doctor to share your record with.');
      return;
    }

    setIsSubmitting(true);
    setSubmitError(null);

    try {
      const payload = {
        assessment_id: assessmentId,
        doctor_id: selectedDoctorId,
        patient_consent: true,
        patient_notes: patientNotes.trim() ? patientNotes.trim() : null
      };

      const res = await fetch(apiUrl('/api/v1/reviews/share'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`
        },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        if (res.status === 409) {
          throw new Error('This assessment has already been shared and is currently awaiting review with this doctor.');
        }
        if (res.status === 403) {
          throw new Error(errData.detail || 'Access denied. You can only share assessments that you own.');
        }
        if (res.status === 400) {
          throw new Error(errData.detail || 'Explicit patient consent is required.');
        }
        throw new Error(errData.detail || `Sharing failed (HTTP ${res.status})`);
      }

      const data = await res.json();
      setShareSuccessData(data);
      if (onShareSuccess) {
        onShareSuccess(data);
      }
    } catch (err) {
      setSubmitError(err.message || 'Failed to submit referral share request.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div style={{
      position: 'fixed',
      top: 0, left: 0, right: 0, bottom: 0,
      backgroundColor: 'rgba(0, 0, 0, 0.85)',
      backdropFilter: 'blur(8px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1200,
      padding: '1.5rem'
    }}>
      <div className="glass-panel animate-fade-in" style={{
        maxWidth: '580px',
        width: '100%',
        maxHeight: '90vh',
        overflowY: 'auto',
        background: '#0f172a',
        border: '1.5px solid rgba(2, 132, 199, 0.4)',
        padding: '2rem',
        borderRadius: 'var(--radius-xl)'
      }}>
        {/* Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div style={{
              width: '42px',
              height: '42px',
              borderRadius: 'var(--radius-md)',
              background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              boxShadow: '0 4px 14px rgba(2, 132, 199, 0.4)'
            }}>
              <Share2 size={22} />
            </div>
            <div>
              <span className="badge badge-blue" style={{ fontSize: '0.65rem', marginBottom: '0.2rem' }}>
                Secure Clinical Referral
              </span>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800 }}>Share Record with Doctor</h3>
            </div>
          </div>
          <button
            onClick={onClose}
            style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: '0.4rem' }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Success State */}
        {shareSuccessData ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <div style={{
              background: 'rgba(16, 185, 129, 0.12)',
              border: '1px solid rgba(16, 185, 129, 0.35)',
              borderRadius: 'var(--radius-md)',
              padding: '1.25rem',
              textAlign: 'center'
            }}>
              <CheckCircle2 size={40} color="#34d399" style={{ margin: '0 auto 0.75rem auto' }} />
              <h4 style={{ fontSize: '1.15rem', fontWeight: 800, color: '#34d399', marginBottom: '0.4rem' }}>
                Assessment Shared Successfully
              </h4>
              <p style={{ fontSize: '0.85rem', color: 'var(--text-main)', lineHeight: 1.5 }}>
                Your assessment has been securely transferred to{' '}
                <strong>{shareSuccessData.doctor_name || selectedDoctor?.full_name || 'the physician'}</strong> for professional review.
              </p>
            </div>

            <div style={{
              background: 'rgba(15, 23, 42, 0.6)',
              border: '1px solid var(--border-glass)',
              borderRadius: 'var(--radius-md)',
              padding: '1rem',
              fontSize: '0.825rem'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                <span style={{ color: 'var(--text-muted)' }}>Referral Reference ID:</span>
                <code style={{ color: '#38bdf8' }}>{shareSuccessData.id.slice(0, 12)}...</code>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                <span style={{ color: 'var(--text-muted)' }}>Initial Status:</span>
                <span className="badge badge-amber" style={{ fontSize: '0.7rem' }}>
                  {shareSuccessData.status || 'PENDING'}
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-muted)' }}>Explicit Consent Granted:</span>
                <span className="badge badge-emerald" style={{ fontSize: '0.7rem' }}>
                  Recorded & Logged
                </span>
              </div>
            </div>

            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>
              You will receive updates in your Patient Dashboard and Assessment History as the clinician reviews your submission.
            </p>

            <button
              onClick={onClose}
              className="btn btn-primary"
              style={{ width: '100%', padding: '0.75rem' }}
              type="button"
            >
              Done
            </button>
          </div>
        ) : (
          /* Share Form */
          <form onSubmit={handleShareSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {/* Assessment Summary Pill */}
            <div style={{
              background: 'rgba(15, 23, 42, 0.7)',
              border: '1px solid var(--border-glass)',
              borderRadius: 'var(--radius-md)',
              padding: '0.85rem 1rem',
              fontSize: '0.825rem',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '0.5rem'
            }}>
              <div>
                <span style={{ color: 'var(--text-dim)', display: 'block', fontSize: '0.725rem' }}>ASSESSMENT RECORD</span>
                <strong style={{ color: 'var(--text-main)' }}>ID: {assessmentId.slice(0, 10)}...</strong>
              </div>
              <span className={`badge ${assessment.triage_status === 'URGENT_REFERRAL' ? 'badge-rose' : 'badge-blue'}`}>
                {assessment.triage_status || assessment.safety?.triage_level || 'ROUTINE'}
              </span>
            </div>

            {submitError && (
              <div style={{
                background: 'rgba(225, 29, 72, 0.12)',
                border: '1px solid rgba(225, 29, 72, 0.35)',
                borderRadius: 'var(--radius-md)',
                padding: '0.75rem 1rem',
                color: '#fda4af',
                fontSize: '0.825rem',
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem'
              }}>
                <AlertCircle size={16} style={{ flexShrink: 0 }} />
                <span>{submitError}</span>
              </div>
            )}

            {/* Doctor Selection */}
            <div>
              <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
                <Stethoscope size={15} color="#38bdf8" />
                <span>Select Verified Clinician / Dermatologist:</span>
              </label>

              {loadingDoctors ? (
                <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                  <Loader2 size={20} className="animate-spin" style={{ margin: '0 auto 0.5rem auto', color: '#38bdf8' }} />
                  <span>Loading registered clinicians...</span>
                </div>
              ) : doctorError ? (
                <div style={{ color: '#fda4af', fontSize: '0.825rem', padding: '0.5rem' }}>
                  {doctorError}
                </div>
              ) : doctors.length === 0 ? (
                <div style={{
                  padding: '1rem',
                  background: 'rgba(245, 158, 11, 0.1)',
                  border: '1px solid rgba(245, 158, 11, 0.3)',
                  borderRadius: 'var(--radius-md)',
                  fontSize: '0.825rem',
                  color: '#fbbf24'
                }}>
                  No active verified clinicians available in directory at this time.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                  {doctors.map((doc) => {
                    const isSelected = selectedDoctorId === doc.id;
                    return (
                      <div
                        key={doc.id}
                        onClick={() => setSelectedDoctorId(doc.id)}
                        style={{
                          padding: '0.85rem 1rem',
                          borderRadius: 'var(--radius-md)',
                          background: isSelected ? 'rgba(2, 132, 199, 0.15)' : 'rgba(15, 23, 42, 0.6)',
                          border: `1.5px solid ${isSelected ? '#0284c7' : 'var(--border-glass)'}`,
                          cursor: 'pointer',
                          transition: 'all 0.2s ease',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center'
                        }}
                      >
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <strong style={{ fontSize: '0.95rem', color: isSelected ? '#38bdf8' : 'var(--text-main)' }}>
                              {doc.full_name}
                            </strong>
                            <span className="badge badge-emerald" style={{ fontSize: '0.65rem' }}>
                              <ShieldCheck size={11} /> Verified
                            </span>
                          </div>
                          <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                            {doc.specialization} • {doc.clinic_name || 'Skin Health Clinic'}
                          </div>
                          {doc.clinic_address && (
                            <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', display: 'flex', alignItems: 'center', gap: '0.3rem', marginTop: '0.15rem' }}>
                              <MapPin size={11} /> {doc.clinic_address}
                            </div>
                          )}
                        </div>

                        <input
                          type="radio"
                          name="doctorSelection"
                          checked={isSelected}
                          onChange={() => setSelectedDoctorId(doc.id)}
                          style={{ cursor: 'pointer', accentColor: '#0284c7' }}
                        />
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Optional Patient Notes */}
            <div>
              <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
                <FileText size={15} color="#38bdf8" />
                <span>Message or Context for the Doctor (Optional):</span>
              </label>
              <textarea
                className="form-control"
                rows={3}
                placeholder="Describe when the lesion started, specific concerns, or any changes you have noticed..."
                value={patientNotes}
                onChange={(e) => setPatientNotes(e.target.value)}
                maxLength={1000}
                style={{ width: '100%', resize: 'vertical' }}
              />
              <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                Max 1,000 characters. Visible to the designated clinician.
              </span>
            </div>

            {/* MANDATORY EXPLICIT CONSENT GATEWAY */}
            <div style={{
              background: patientConsent ? 'rgba(16, 185, 129, 0.08)' : 'rgba(245, 158, 11, 0.08)',
              border: `1.5px solid ${patientConsent ? 'rgba(16, 185, 129, 0.4)' : 'rgba(245, 158, 11, 0.35)'}`,
              borderRadius: 'var(--radius-md)',
              padding: '1rem',
              display: 'flex',
              gap: '0.75rem',
              alignItems: 'flex-start',
              transition: 'all 0.2s ease'
            }}>
              <input
                type="checkbox"
                id="patientExplicitConsentCheck"
                checked={patientConsent}
                onChange={(e) => setPatientConsent(e.target.checked)}
                style={{
                  marginTop: '3px',
                  width: '18px',
                  height: '18px',
                  cursor: 'pointer',
                  accentColor: '#10b981'
                }}
              />
              <label
                htmlFor="patientExplicitConsentCheck"
                style={{ fontSize: '0.825rem', color: 'var(--text-main)', cursor: 'pointer', lineHeight: 1.5 }}
              >
                <strong style={{ color: patientConsent ? '#34d399' : '#fbbf24', display: 'block', marginBottom: '0.2rem' }}>
                  * Explicit Patient Data Sharing Consent (Mandatory)
                </strong>
                I explicitly grant permission to share this skin assessment record, attached photographs, symptom responses, and safety triage outputs with{' '}
                <strong>{selectedDoctor?.full_name || 'the selected clinician'}</strong> for clinical decision-support review. This action will be recorded in the system audit log.
              </label>
            </div>

            {/* Action Buttons */}
            <div style={{ display: 'flex', gap: '0.85rem', justifyContent: 'flex-end', marginTop: '0.5rem' }}>
              <button
                type="button"
                onClick={onClose}
                className="btn btn-secondary"
                disabled={isSubmitting}
              >
                Cancel
              </button>

              <button
                type="submit"
                disabled={isSubmitting || !patientConsent || !selectedDoctorId || doctors.length === 0}
                className="btn btn-primary"
                style={{
                  padding: '0.7rem 1.5rem',
                  opacity: (!patientConsent || !selectedDoctorId || doctors.length === 0) ? 0.6 : 1,
                  cursor: (!patientConsent || !selectedDoctorId || doctors.length === 0) ? 'not-allowed' : 'pointer'
                }}
              >
                {isSubmitting ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    <span>Sharing Record...</span>
                  </>
                ) : (
                  <>
                    <Share2 size={16} />
                    <span>Confirm & Share Record</span>
                  </>
                )}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
