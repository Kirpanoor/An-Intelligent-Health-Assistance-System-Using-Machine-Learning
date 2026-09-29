import React, { useState, useEffect } from 'react';
import Navbar from './components/Navbar.jsx';
import SafetyBanner from './components/SafetyBanner.jsx';
import ResearchStatusCard from './components/ResearchStatusCard.jsx';
import SkinAssessmentSection from './components/SkinAssessmentSection.jsx';
import SymptomQuestionnaire from './components/SymptomQuestionnaire.jsx';
import AssessmentResultModal from './components/AssessmentResultModal.jsx';
import DoctorPortalPreview from './components/DoctorPortalPreview.jsx';
import AdminPortalPreview from './components/AdminPortalPreview.jsx';

export default function App() {
  const [activeRole, setActiveRole] = useState('PATIENT');
  const [apiHealthy, setApiHealthy] = useState(false);
  const [selectedImage, setSelectedImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [assessmentResult, setAssessmentResult] = useState(null);

  // Symptoms state matching backend TriStateAnswer schema
  const [symptoms, setSymptoms] = useState({
    duration_weeks: null,
    duration_not_sure: false,
    itching: 'NOT_SURE',
    pain_score: 0,
    pain_not_sure: false,
    spontaneous_bleeding: 'NOT_SURE',
    rapid_growth_or_change: 'NOT_SURE',
    elevation_change: 'NOT_SURE',
    additional_notes: ''
  });

  // Verify Backend API Health on Mount
  useEffect(() => {
    const checkHealth = async () => {
      try {
        const response = await fetch('/api/v1/health');
        if (response.ok) {
          const data = await response.json();
          if (data.status === 'healthy' || data.status === 'degraded') {
            setApiHealthy(true);
          }
        }
      } catch (err) {
        // Backend not yet running or proxying
        setApiHealthy(false);
      }
    };
    checkHealth();
    const interval = setInterval(checkHealth, 10000);
    return () => clearInterval(interval);
  }, []);

  // Form Submission to Safety Engine Endpoint
  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      const formData = new FormData();
      if (symptoms.duration_weeks !== null) formData.append('duration_weeks', symptoms.duration_weeks);
      formData.append('duration_not_sure', symptoms.duration_not_sure);
      formData.append('itching', symptoms.itching);
      formData.append('pain_score', symptoms.pain_score);
      formData.append('pain_not_sure', symptoms.pain_not_sure);
      formData.append('spontaneous_bleeding', symptoms.spontaneous_bleeding);
      formData.append('rapid_growth_or_change', symptoms.rapid_growth_or_change);
      formData.append('elevation_change', symptoms.elevation_change);
      if (symptoms.additional_notes) formData.append('additional_notes', symptoms.additional_notes);
      if (selectedImage) formData.append('image', selectedImage);

      const response = await fetch('/api/v1/assessments/evaluate-safety', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || 'Evaluation failed on server');
      }

      const result = await response.json();
      setAssessmentResult(result);
    } catch (err) {
      alert(`Safety Evaluation Note: ${err.message}. If backend is offline, please ensure uvicorn is started.`);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Navbar
        activeRole={activeRole}
        setActiveRole={setActiveRole}
        apiHealthy={apiHealthy}
      />
      <SafetyBanner />

      <main className="container" style={{ padding: '2rem 1.5rem', flex: 1 }}>
        <ResearchStatusCard />

        {activeRole === 'PATIENT' && (
          <div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '2rem' }}>
              <SkinAssessmentSection
                selectedImage={selectedImage}
                setSelectedImage={setSelectedImage}
                imagePreview={imagePreview}
                setImagePreview={setImagePreview}
              />

              <SymptomQuestionnaire
                symptoms={symptoms}
                setSymptoms={setSymptoms}
                onSubmit={handleSubmit}
                isSubmitting={isSubmitting}
                hasImage={!!selectedImage}
              />
            </div>
          </div>
        )}

        {activeRole === 'DOCTOR' && (
          <DoctorPortalPreview />
        )}

        {activeRole === 'ADMIN' && (
          <AdminPortalPreview />
        )}
      </main>

      {/* Triage & Safety Result Modal */}
      {assessmentResult && (
        <AssessmentResultModal
          result={assessmentResult}
          onClose={() => setAssessmentResult(null)}
          onShareWithDoctor={() => {
            setAssessmentResult(null);
            setActiveRole('DOCTOR');
          }}
        />
      )}

      {/* Footer with Compliance & Academic Metadata */}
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
            <strong>Project-Based Learning (PBL) Prototype</strong> — Department of Computer Science & Engineering
          </div>
          <div>
            Internal Research Standard • Strict Human-in-the-Loop Clinical Oversight
          </div>
        </div>
      </footer>
    </div>
  );
}
