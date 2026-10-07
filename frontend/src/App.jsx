import React, { useState, useEffect } from 'react';
import Navbar from './components/Navbar.jsx';
import SafetyBanner from './components/SafetyBanner.jsx';
import ResearchStatusCard from './components/ResearchStatusCard.jsx';
import PatientDashboard from './components/PatientDashboard.jsx';
import SkinImageUploader from './components/SkinImageUploader.jsx';
import SymptomQuestionnaire from './components/SymptomQuestionnaire.jsx';
import AssessmentResultModal from './components/AssessmentResultModal.jsx';
import AssessmentHistory from './components/AssessmentHistory.jsx';
import DoctorPortal from './components/DoctorPortal.jsx';
import AdminPortalPreview from './components/AdminPortalPreview.jsx';
import AuthModal from './components/AuthModal.jsx';
import { apiUrl } from './apiConfig.js';

export default function App() {
  const [activeRole, setActiveRole] = useState('PATIENT');
  const [activePatientTab, setActivePatientTab] = useState('DASHBOARD');
  const [apiHealthy, setApiHealthy] = useState(false);

  // Authentication State
  const [authToken, setAuthToken] = useState(() => localStorage.getItem('ihas_token') || '');
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const saved = localStorage.getItem('ihas_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);

  // Phase 3 Images State (1 to 3 images)
  const [images, setImages] = useState([]);
  const [qualityChecks, setQualityChecks] = useState({});

  // Symptoms state matching backend TriStateAnswer schema.
  // SAFETY: All tri-state answers start as null (no pre-selection).
  // Patients MUST explicitly choose YES / NO / NOT_SURE before submitting.
  const [symptoms, setSymptoms] = useState({
    duration_weeks: null,
    duration_not_sure: false,
    itching: null,
    pain_score: 0,
    pain_not_sure: false,
    spontaneous_bleeding: null,
    rapid_growth_or_change: null,
    elevation_change: null,
    additional_notes: ''
  });

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [assessmentResult, setAssessmentResult] = useState(null);

  // Verify current user profile on mount if token exists
  useEffect(() => {
    const verifyUser = async () => {
      if (!authToken) {
        return;
      }

      try {
        const res = await fetch(apiUrl('/api/v1/auth/me'), {
          headers: { 'Authorization': `Bearer ${authToken}` }
        });
        if (res.ok) {
          const user = await res.json();
          setCurrentUser(user);
          localStorage.setItem('ihas_user', JSON.stringify(user));
        } else {
          // Token expired or invalid
          handleLogout();
        }
      } catch (err) {
        console.warn('Could not verify profile:', err);
      }
    };

    verifyUser();
  }, [authToken]);

  // Backend Health Ping
  useEffect(() => {
    const checkHealth = async () => {
      try {
        const response = await fetch(apiUrl('/api/v1/health'));
        if (response.ok) {
          const data = await response.json();
          if (data.status === 'healthy' || data.status === 'degraded') {
            setApiHealthy(true);
          }
        }
      } catch (err) {
        setApiHealthy(false);
      }
    };
    checkHealth();
    const interval = setInterval(checkHealth, 10000);
    return () => clearInterval(interval);
  }, []);

  const handleAuthSuccess = (tokenData) => {
    setAuthToken(tokenData.access_token);
    localStorage.setItem('ihas_token', tokenData.access_token);
    const userObj = {
      id: tokenData.user_id,
      email: tokenData.email,
      full_name: tokenData.full_name,
      role: tokenData.role
    };
    setCurrentUser(userObj);
    localStorage.setItem('ihas_user', JSON.stringify(userObj));

    // Automatically align active role with logged-in user role
    if (tokenData.role === 'DOCTOR') {
      setActiveRole('DOCTOR');
    } else if (tokenData.role === 'PATIENT') {
      setActiveRole('PATIENT');
    } else if (tokenData.role === 'ADMIN') {
      setActiveRole('ADMIN');
    }
  };

  const handleLogout = () => {
    setAuthToken('');
    setCurrentUser(null);
    localStorage.removeItem('ihas_token');
    localStorage.removeItem('ihas_user');
  };

  // Reset assessment form — same null-default policy as initial state.
  const resetForm = () => {
    setImages([]);
    setQualityChecks({});
    setSymptoms({
      duration_weeks: null,
      duration_not_sure: false,
      itching: null,
      pain_score: 0,
      pain_not_sure: false,
      spontaneous_bleeding: null,
      rapid_growth_or_change: null,
      elevation_change: null,
      additional_notes: ''
    });
  };

  // Check if any uploaded image failed optical check
  const hasQualityFailure = Object.values(qualityChecks).some(c => c && !c.quality_passed);

  // Safety-critical questions the patient MUST explicitly answer.
  const REQUIRED_SAFETY_FIELDS = [
    { key: 'spontaneous_bleeding',  label: 'Q1 — Does the lesion bleed actively or spontaneously?' },
    { key: 'rapid_growth_or_change', label: 'Q2 — Has the lesion rapidly enlarged, darkened, or changed shape?' },
    { key: 'elevation_change',      label: 'Q3 — Has the lesion become newly raised, thickened, or bumpy?' },
    { key: 'itching',               label: 'Q5 — Is the lesion causing itching or irritation?' },
  ];

  // Fields still unanswered (null) by the patient.
  const unansweredFields = REQUIRED_SAFETY_FIELDS
    .filter(f => symptoms[f.key] === null)
    .map(f => f.label);

  // Form Submission: Create Assessment (Phase 3 Backend Endpoint)
  const handleSubmitAssessment = async (e) => {
    e.preventDefault();
    if (!authToken) {
      setIsAuthModalOpen(true);
      return;
    }

    if (images.length === 0) {
      alert('Please upload at least 1 skin photograph.');
      return;
    }

    if (hasQualityFailure) {
      alert('One or more photos did not pass optical quality verification. Please replace blurry or poorly lit images.');
      return;
    }

    // SAFETY GATE: block submission when any required question has no answer selected.
    if (unansweredFields.length > 0) {
      alert(
        'Please answer all required safety questions before submitting:\n\n' +
        unansweredFields.map(l => '\u2022 ' + l).join('\n')
      );
      return;
    }

    setIsSubmitting(true);

    try {
      const formData = new FormData();
      if (symptoms.duration_weeks !== null && !symptoms.duration_not_sure) {
        formData.append('duration_weeks', symptoms.duration_weeks);
      }
      formData.append('duration_not_sure', symptoms.duration_not_sure);
      formData.append('itching', symptoms.itching);
      formData.append('pain_score', symptoms.pain_not_sure ? 0 : symptoms.pain_score);
      formData.append('pain_not_sure', symptoms.pain_not_sure);
      formData.append('spontaneous_bleeding', symptoms.spontaneous_bleeding);
      formData.append('rapid_growth_or_change', symptoms.rapid_growth_or_change);
      formData.append('elevation_change', symptoms.elevation_change);
      if (symptoms.additional_notes) {
        formData.append('additional_notes', symptoms.additional_notes);
      }

      // Append all uploaded image files
      images.forEach((imgObj) => {
        formData.append('images', imgObj.file);
      });

      const response = await fetch(apiUrl('/api/v1/assessments'), {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${authToken}`
        },
        body: formData,
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || 'Assessment creation failed on server.');
      }

      const result = await response.json();
      setAssessmentResult(result);
      resetForm();
    } catch (err) {
      alert(`Assessment Submission Note: ${err.message}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Navbar
        activeRole={activeRole}
        setActiveRole={setActiveRole}
        activePatientTab={activePatientTab}
        setActivePatientTab={setActivePatientTab}
        apiHealthy={apiHealthy}
        currentUser={currentUser}
        authToken={authToken}
        onOpenAuthModal={() => setIsAuthModalOpen(true)}
        onLogout={handleLogout}
      />
      <SafetyBanner />

      <main className="container" style={{ padding: '2rem 1.5rem', flex: 1 }}>
        <ResearchStatusCard />

        {/* ── PATIENT EXPERIENCE ── */}
        {activeRole === 'PATIENT' && (
          <div>
            {/* Dashboard View */}
            {activePatientTab === 'DASHBOARD' && (
              <PatientDashboard
                currentUser={currentUser}
                authToken={authToken}
                onStartNewAssessment={() => setActivePatientTab('NEW_ASSESSMENT')}
                onViewAllHistory={() => setActivePatientTab('HISTORY')}
                onShareWithDoctor={() => {
                  setActivePatientTab('HISTORY');
                }}
                onOpenAuthModal={() => setIsAuthModalOpen(true)}
              />
            )}

            {/* New Assessment Flow */}
            {activePatientTab === 'NEW_ASSESSMENT' && (
              <div>
                <div style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: '1.5rem',
                  flexWrap: 'wrap',
                  gap: '1rem'
                }}>
                  <div>
                    <h2 style={{ fontSize: '1.4rem', fontWeight: 800 }}>New Skin Health Assessment</h2>
                    <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                      Follow Step 1 (Upload Photos) and Step 2 (Symptom Questionnaire) to evaluate with the Safety Engine
                    </p>
                  </div>
                  <button
                    onClick={() => setActivePatientTab('DASHBOARD')}
                    className="btn btn-secondary"
                    style={{ fontSize: '0.85rem' }}
                    type="button"
                  >
                    ← Back to Dashboard
                  </button>
                </div>

                <div style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))',
                  gap: '2rem'
                }}>
                  <SkinImageUploader
                    images={images}
                    setImages={setImages}
                    authToken={authToken}
                    qualityChecks={qualityChecks}
                    setQualityChecks={setQualityChecks}
                  />

                  <SymptomQuestionnaire
                    symptoms={symptoms}
                    setSymptoms={setSymptoms}
                    onSubmit={handleSubmitAssessment}
                    isSubmitting={isSubmitting}
                    hasImage={images.length > 0}
                    hasQualityFailure={hasQualityFailure}
                    unansweredFields={unansweredFields}
                  />
                </div>
              </div>
            )}

            {/* History View */}
            {activePatientTab === 'HISTORY' && (
              <AssessmentHistory
                authToken={authToken}
                onStartNewAssessment={() => setActivePatientTab('NEW_ASSESSMENT')}
                onShareWithDoctor={() => {
                  setActivePatientTab('HISTORY');
                }}
              />
            )}
          </div>
        )}

        {/* ── DOCTOR PORTAL (PHASE 5B REAL IMPLEMENTATION) ── */}
        {activeRole === 'DOCTOR' && (
          <DoctorPortal
            currentUser={currentUser}
            authToken={authToken}
            onOpenAuthModal={() => setIsAuthModalOpen(true)}
            onDoctorAuthSuccess={handleAuthSuccess}
            onSwitchToPatientRole={() => setActiveRole('PATIENT')}
          />
        )}

        {/* ── ADMIN PORTAL PREVIEW ── */}
        {activeRole === 'ADMIN' && (
          <AdminPortalPreview />
        )}
      </main>

      {/* Assessment Outcome & Triage Modal */}
      {assessmentResult && (
        <AssessmentResultModal
          result={assessmentResult}
          authToken={authToken}
          onClose={() => {
            setAssessmentResult(null);
            setActivePatientTab('HISTORY');
          }}
          onShareWithDoctor={() => {
            setAssessmentResult(null);
            setActivePatientTab('HISTORY');
          }}
        />
      )}

      {/* Auth Modal */}
      <AuthModal
        isOpen={isAuthModalOpen}
        onClose={() => setIsAuthModalOpen(false)}
        onAuthSuccess={handleAuthSuccess}
      />

      {/* Footer */}
      <footer style={{
        borderTop: '1px solid var(--border-glass)',
        padding: '1.5rem 0',
        marginTop: '3rem',
        background: 'rgba(11, 15, 25, 0.9)',
        fontSize: '0.8rem',
        color: 'var(--text-dim)'
      }}>
        <div className="container" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
          <div>
            <strong>Project-Based Learning (PBL) Prototype</strong> — Phase 5B Doctor Portal & Clinical Decision Support
          </div>
          <div>
            Department of Computer Science & Engineering • Clinical Safety Oversight Active
          </div>
        </div>
      </footer>
    </div>
  );
}

