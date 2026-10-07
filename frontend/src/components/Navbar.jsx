import React from 'react';
import { 
  Activity, 
  ShieldAlert, 
  Stethoscope, 
  User, 
  ShieldCheck, 
  LogOut, 
  LogIn, 
  History, 
  PlusCircle, 
  LayoutDashboard 
} from 'lucide-react';

export default function Navbar({
  activeRole,
  setActiveRole,
  activePatientTab,
  setActivePatientTab,
  apiHealthy,
  currentUser,
  authToken,
  onOpenAuthModal,
  onLogout
}) {
  return (
    <header style={{
      borderBottom: '1px solid var(--border-glass)',
      background: 'rgba(11, 15, 25, 0.85)',
      backdropFilter: 'blur(12px)',
      position: 'sticky',
      top: 0,
      zIndex: 100
    }}>
      <div className="container" style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        height: '72px',
        gap: '1rem',
        flexWrap: 'wrap'
      }}>
        {/* Brand Identity */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div style={{
            width: '40px',
            height: '40px',
            borderRadius: '10px',
            background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 4px 12px rgba(2, 132, 199, 0.4)'
          }}>
            <Activity size={22} color="#fff" />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <span style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.05rem', letterSpacing: '-0.02em' }}>
                INTELLI<span style={{ color: '#38bdf8' }}>HEALTH</span>
              </span>
              <span className="badge badge-blue" style={{ fontSize: '0.625rem' }}>Phase 3</span>
            </div>
            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
              Skin Health Assessment & Safety Engine
            </div>
          </div>
        </div>

        {/* Patient Sub-navigation (Visible when in PATIENT role) */}
        {activeRole === 'PATIENT' && (
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.35rem',
            background: 'rgba(15, 23, 42, 0.6)',
            padding: '0.25rem',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <button
              onClick={() => setActivePatientTab('DASHBOARD')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                cursor: 'pointer',
                fontSize: '0.8rem',
                fontWeight: 600,
                background: activePatientTab === 'DASHBOARD' ? 'var(--primary-600)' : 'transparent',
                color: activePatientTab === 'DASHBOARD' ? '#fff' : 'var(--text-muted)'
              }}
            >
              <LayoutDashboard size={14} />
              <span>Dashboard</span>
            </button>

            <button
              onClick={() => setActivePatientTab('NEW_ASSESSMENT')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                cursor: 'pointer',
                fontSize: '0.8rem',
                fontWeight: 600,
                background: activePatientTab === 'NEW_ASSESSMENT' ? 'var(--primary-600)' : 'transparent',
                color: activePatientTab === 'NEW_ASSESSMENT' ? '#fff' : 'var(--text-muted)'
              }}
            >
              <PlusCircle size={14} />
              <span>New Assessment</span>
            </button>

            <button
              onClick={() => setActivePatientTab('HISTORY')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                cursor: 'pointer',
                fontSize: '0.8rem',
                fontWeight: 600,
                background: activePatientTab === 'HISTORY' ? 'var(--primary-600)' : 'transparent',
                color: activePatientTab === 'HISTORY' ? '#fff' : 'var(--text-muted)'
              }}
            >
              <History size={14} />
              <span>History</span>
            </button>
          </div>
        )}

        {/* Multi-Role Switcher & User Profile */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            display: 'flex',
            alignItems: 'center',
            background: 'rgba(15, 23, 42, 0.7)',
            padding: '0.25rem',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-glass)'
          }}>
            <button
              onClick={() => setActiveRole('PATIENT')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                cursor: 'pointer',
                fontSize: '0.8rem',
                fontWeight: 600,
                background: activeRole === 'PATIENT' ? 'var(--primary-600)' : 'transparent',
                color: activeRole === 'PATIENT' ? '#fff' : 'var(--text-muted)'
              }}
            >
              <User size={14} />
              <span>Patient</span>
            </button>

            <button
              onClick={() => setActiveRole('DOCTOR')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                cursor: 'pointer',
                fontSize: '0.8rem',
                fontWeight: 600,
                background: activeRole === 'DOCTOR' ? 'var(--primary-600)' : 'transparent',
                color: activeRole === 'DOCTOR' ? '#fff' : 'var(--text-muted)'
              }}
            >
              <Stethoscope size={14} />
              <span>Doctor</span>
            </button>

            <button
              onClick={() => setActiveRole('ADMIN')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                cursor: 'pointer',
                fontSize: '0.8rem',
                fontWeight: 600,
                background: activeRole === 'ADMIN' ? 'var(--primary-600)' : 'transparent',
                color: activeRole === 'ADMIN' ? '#fff' : 'var(--text-muted)'
              }}
            >
              <ShieldCheck size={14} />
              <span>Admin</span>
            </button>
          </div>

          {/* User Auth Info / Button */}
          {authToken && currentUser ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-main)', fontWeight: 600 }}>
                {currentUser.full_name?.split(' ')[0] || 'User'}
              </span>
              <button
                onClick={onLogout}
                title="Sign Out"
                style={{
                  background: 'rgba(255, 255, 255, 0.06)',
                  border: '1px solid var(--border-glass)',
                  color: 'var(--text-muted)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '0.35rem 0.65rem',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.3rem',
                  fontSize: '0.75rem'
                }}
              >
                <LogOut size={13} />
                <span>Exit</span>
              </button>
            </div>
          ) : (
            <button
              onClick={onOpenAuthModal}
              className="btn btn-primary"
              style={{ fontSize: '0.8rem', padding: '0.45rem 0.85rem' }}
            >
              <LogIn size={14} />
              <span>Sign In</span>
            </button>
          )}

          {/* API Health Pill */}
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.35rem',
            padding: '0.3rem 0.6rem',
            borderRadius: '9999px',
            fontSize: '0.7rem',
            background: apiHealthy ? 'rgba(16, 185, 129, 0.1)' : 'rgba(245, 158, 11, 0.1)',
            border: `1px solid ${apiHealthy ? 'rgba(16, 185, 129, 0.3)' : 'rgba(245, 158, 11, 0.3)'}`,
            color: apiHealthy ? '#34d399' : '#fbbf24'
          }}>
            <span style={{
              width: '6px',
              height: '6px',
              borderRadius: '50%',
              backgroundColor: apiHealthy ? '#10b981' : '#f59e0b',
              display: 'inline-block'
            }}></span>
            <span>{apiHealthy ? 'API Active' : 'Offline'}</span>
          </div>
        </div>
      </div>
    </header>
  );
}
