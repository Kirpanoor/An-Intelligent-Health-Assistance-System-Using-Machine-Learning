import React, { useState } from 'react';
import { X, Lock, Mail, User, Shield, AlertCircle, CheckCircle2, Loader2, Sparkles, Stethoscope } from 'lucide-react';
import { apiUrl } from '../apiConfig.js';

export default function AuthModal({ isOpen, onClose, onAuthSuccess, defaultRole = 'PATIENT' }) {
  const [isRegister, setIsRegister] = useState(false);
  const [role, setRole] = useState(defaultRole);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [licenseNumber, setLicenseNumber] = useState('');
  const [specialization, setSpecialization] = useState('Dermatology & Cutaneous Oncology');
  const [clinicName, setClinicName] = useState('Metro Dermatology & Skin Surgery Center');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  if (!isOpen) return null;

  const handleQuickDemoPatient = async () => {
    setLoading(true);
    setError(null);
    try {
      let loginRes = await fetch(apiUrl('/api/v1/auth/login'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: 'demo.patient@health.internal', password: 'Password123!' })
      });

      if (!loginRes.ok) {
        await fetch(apiUrl('/api/v1/auth/register'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: 'demo.patient@health.internal',
            password: 'Password123!',
            full_name: 'Alice Johnson (Demo Patient)',
            role: 'PATIENT'
          })
        });

        loginRes = await fetch(apiUrl('/api/v1/auth/login'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'demo.patient@health.internal', password: 'Password123!' })
        });
      }

      if (loginRes.ok) {
        const data = await loginRes.json();
        onAuthSuccess(data);
        onClose();
      } else {
        const err = await loginRes.json();
        setError(err.detail || 'Demo login failed.');
      }
    } catch (err) {
      setError(err.message || 'Network error.');
    } finally {
      setLoading(false);
    }
  };

  const DEMO_CLINICIANS = [
    {
      email: 'demo.doctor@health.internal',
      full_name: 'Dr. Sarah Mitchell, MD [DEMO]',
      license_number: 'MD-DERM-2026-991',
      specialization: 'Dermatology & Cutaneous Oncology',
      clinic_name: 'Metro Dermatology & Skin Surgery Center'
    },
    {
      email: 'demo.marcus@health.internal',
      full_name: 'Dr. Marcus Vance, MD [DEMO]',
      license_number: 'MD-DERM-2026-882',
      specialization: 'General Dermatology & Dermoscopy',
      clinic_name: 'University Medical Skin Clinic'
    },
    {
      email: 'demo.elena@health.internal',
      full_name: 'Dr. Elena Rostova, MD [DEMO]',
      license_number: 'MD-DERM-2026-773',
      specialization: 'Pediatric & Adolescent Dermatology',
      clinic_name: 'St. Jude Dermatology Associates'
    }
  ];

  const handleQuickDemoDoctor = async (targetEmail = 'demo.doctor@health.internal') => {
    setLoading(true);
    setError(null);
    try {
      let loginRes = await fetch(apiUrl('/api/v1/auth/login'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: targetEmail, password: 'Password123!' })
      });

      if (!loginRes.ok) {
        const docSpec = DEMO_CLINICIANS.find(d => d.email === targetEmail) || DEMO_CLINICIANS[0];
        await fetch(apiUrl('/api/v1/auth/register'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: docSpec.email,
            password: 'Password123!',
            full_name: docSpec.full_name,
            role: 'DOCTOR',
            license_number: docSpec.license_number,
            specialization: docSpec.specialization,
            clinic_name: docSpec.clinic_name
          })
        });

        loginRes = await fetch(apiUrl('/api/v1/auth/login'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: targetEmail, password: 'Password123!' })
        });
      }

      if (loginRes.ok) {
        const data = await loginRes.json();
        onAuthSuccess(data);
        onClose();
      } else {
        const err = await loginRes.json().catch(() => ({}));
        setError(err.detail || 'Demo clinician login failed.');
      }
    } catch (err) {
      setError(err.message || 'Network error.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      if (isRegister) {
        const regPayload = {
          email,
          password,
          full_name: fullName,
          role
        };
        if (role === 'DOCTOR') {
          regPayload.license_number = licenseNumber || 'DOC-LIC-2026';
          regPayload.specialization = specialization || 'Dermatology';
          regPayload.clinic_name = clinicName || 'Health Center';
        }

        const regRes = await fetch(apiUrl('/api/v1/auth/register'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(regPayload)
        });

        if (!regRes.ok) {
          const err = await regRes.json();
          throw new Error(err.detail || 'Registration failed');
        }
      }

      // Login
      const loginRes = await fetch(apiUrl('/api/v1/auth/login'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      });

      if (!loginRes.ok) {
        const err = await loginRes.json();
        throw new Error(err.detail || 'Login failed');
      }

      const tokenData = await loginRes.json();
      onAuthSuccess(tokenData);
      onClose();
    } catch (err) {
      setError(err.message || 'Authentication error.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      position: 'fixed',
      top: 0, left: 0, right: 0, bottom: 0,
      backgroundColor: 'rgba(15, 23, 42, 0.65)',
      backdropFilter: 'blur(8px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1100,
      padding: '1.5rem'
    }}>
      <div className="glass-panel animate-fade-in" style={{
        maxWidth: '480px',
        width: '100%',
        maxHeight: '90vh',
        overflowY: 'auto',
        background: '#ffffff',
        border: '1.5px solid #bae6fd',
        padding: '2rem',
        borderRadius: 'var(--radius-xl)',
        boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.05)'
      }}>
        {/* Modal Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.25rem' }}>
          <div>
            <span className="badge badge-blue" style={{ marginBottom: '0.4rem' }}>
              {isRegister ? 'Account Registration' : 'System Authentication'}
            </span>
            <h3 style={{ fontSize: '1.35rem', fontWeight: 800, color: 'var(--text-main)' }}>
              {isRegister ? 'Create New Account' : 'Sign in to Health Portal'}
            </h3>
          </div>
          <button
            onClick={onClose}
            style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Quick Demo Login Options */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '1.25rem' }}>
          <button
            onClick={handleQuickDemoPatient}
            disabled={loading}
            type="button"
            style={{
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '0.5rem',
              padding: '0.65rem 1rem',
              borderRadius: 'var(--radius-md)',
              background: '#f0f9ff',
              border: '1px solid #bae6fd',
              color: '#0284c7',
              fontWeight: 600,
              fontSize: '0.85rem',
              cursor: 'pointer',
              transition: 'all 0.2s ease',
              boxShadow: '0 1px 2px rgba(0,0,0,0.04)'
            }}
          >
            <Sparkles size={15} />
            <span>Instant Demo Patient Login</span>
          </button>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-muted)' }}>Instant Demo Clinician Login:</span>
              <span style={{ fontSize: '0.68rem', color: '#0d9488' }}>Pass: Password123!</span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.4rem' }}>
              {DEMO_CLINICIANS.map((doc) => (
                <button
                  key={doc.email}
                  onClick={() => handleQuickDemoDoctor(doc.email)}
                  disabled={loading}
                  type="button"
                  style={{
                    padding: '0.55rem 0.25rem',
                    borderRadius: 'var(--radius-sm)',
                    background: '#f0fdfa',
                    border: '1px solid #99f6e4',
                    color: '#0d9488',
                    fontWeight: 600,
                    fontSize: '0.75rem',
                    cursor: 'pointer',
                    transition: 'all 0.2s ease',
                    textAlign: 'center'
                  }}
                  title={`${doc.full_name} (${doc.specialization})`}
                >
                  <Stethoscope size={12} style={{ display: 'inline', marginRight: '3px' }} />
                  {doc.full_name.split(',')[0].replace('Dr. ', '')}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
          margin: '0.75rem 0 1.25rem 0',
          color: 'var(--text-dim)',
          fontSize: '0.75rem'
        }}>
          <div style={{ flex: 1, height: '1px', background: 'var(--border-glass)' }}></div>
          <span>or sign in with credentials</span>
          <div style={{ flex: 1, height: '1px', background: 'var(--border-glass)' }}></div>
        </div>

        {error && (
          <div style={{
            background: '#fff1f2',
            border: '1px solid #fecdd3',
            color: '#be123c',
            padding: '0.65rem 0.85rem',
            borderRadius: 'var(--radius-sm)',
            fontSize: '0.825rem',
            marginBottom: '1rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem'
          }}>
            <AlertCircle size={15} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          {isRegister && (
            <>
              <div className="form-group">
                <label className="form-label">Account Role</label>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                  <button
                    type="button"
                    onClick={() => setRole('PATIENT')}
                    style={{
                      padding: '0.5rem',
                      borderRadius: 'var(--radius-sm)',
                      border: `1.5px solid ${role === 'PATIENT' ? '#0284c7' : 'var(--border-glass)'}`,
                      background: role === 'PATIENT' ? '#f0f9ff' : '#ffffff',
                      color: role === 'PATIENT' ? '#0284c7' : 'var(--text-muted)',
                      fontWeight: 600,
                      fontSize: '0.825rem',
                      cursor: 'pointer'
                    }}
                  >
                    Patient
                  </button>
                  <button
                    type="button"
                    onClick={() => setRole('DOCTOR')}
                    style={{
                      padding: '0.5rem',
                      borderRadius: 'var(--radius-sm)',
                      border: `1.5px solid ${role === 'DOCTOR' ? '#0d9488' : 'var(--border-glass)'}`,
                      background: role === 'DOCTOR' ? '#f0fdfa' : '#ffffff',
                      color: role === 'DOCTOR' ? '#0d9488' : 'var(--text-muted)',
                      fontWeight: 600,
                      fontSize: '0.825rem',
                      cursor: 'pointer'
                    }}
                  >
                    Doctor / Clinician
                  </button>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input
                  type="text"
                  required
                  className="form-control"
                  placeholder={role === 'DOCTOR' ? "e.g. Dr. Sarah Mitchell, MD" : "e.g. Alice Johnson"}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>

              {role === 'DOCTOR' && (
                <>
                  <div className="form-group">
                    <label className="form-label">Medical License Number</label>
                    <input
                      type="text"
                      required
                      className="form-control"
                      placeholder="e.g. MD-DERM-2026-991"
                      value={licenseNumber}
                      onChange={(e) => setLicenseNumber(e.target.value)}
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Clinical Specialization</label>
                    <input
                      type="text"
                      className="form-control"
                      placeholder="e.g. Dermatology & Cutaneous Oncology"
                      value={specialization}
                      onChange={(e) => setSpecialization(e.target.value)}
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Clinic / Hospital Affiliation</label>
                    <input
                      type="text"
                      className="form-control"
                      placeholder="e.g. Metro Dermatology Center"
                      value={clinicName}
                      onChange={(e) => setClinicName(e.target.value)}
                    />
                  </div>
                </>
              )}
            </>
          )}

          <div className="form-group">
            <label className="form-label">Email Address</label>
            <input
              type="email"
              required
              className="form-control"
              placeholder={role === 'DOCTOR' ? "doctor@health.internal" : "patient@health.internal"}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Password</label>
            <input
              type="password"
              required
              className="form-control"
              placeholder="Min 8 chars, 1 uppercase, 1 digit"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            {isRegister && (
              <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                Requirement: ≥8 characters, uppercase, lowercase, and a number.
              </span>
            )}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="btn btn-primary"
            style={{ width: '100%', marginTop: '0.75rem', padding: '0.75rem' }}
          >
            {loading ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                <span>Authenticating...</span>
              </>
            ) : (
              <span>{isRegister ? 'Create Account & Sign In' : 'Sign In'}</span>
            )}
          </button>
        </form>

        <div style={{ marginTop: '1.25rem', textAlign: 'center', fontSize: '0.825rem', color: 'var(--text-muted)' }}>
          {isRegister ? (
            <span>
              Already have an account?{' '}
              <button
                type="button"
                onClick={() => setIsRegister(false)}
                style={{ background: 'transparent', border: 'none', color: '#0284c7', cursor: 'pointer', fontWeight: 600 }}
              >
                Sign In
              </button>
            </span>
          ) : (
            <span>
              New to IntelliHealth?{' '}
              <button
                type="button"
                onClick={() => setIsRegister(true)}
                style={{ background: 'transparent', border: 'none', color: '#0284c7', cursor: 'pointer', fontWeight: 600 }}
              >
                Create Account
              </button>
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

