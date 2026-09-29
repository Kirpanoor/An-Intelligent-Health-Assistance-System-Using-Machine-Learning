import React from 'react';
import { Activity, ShieldAlert, Stethoscope, User, ShieldCheck } from 'lucide-react';

export default function Navbar({ activeRole, setActiveRole, apiHealthy }) {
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
        height: '72px'
      }}>
        {/* Brand & Project Identity */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div style={{
            width: '42px',
            height: '42px',
            borderRadius: '12px',
            background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 4px 12px rgba(2, 132, 199, 0.4)'
          }}>
            <Activity size={24} color="#fff" />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.1rem', letterSpacing: '-0.02em' }}>
                INTELLI<span style={{ color: '#38bdf8' }}>HEALTH</span>
              </span>
              <span className="badge badge-blue" style={{ fontSize: '0.65rem' }}>Research v0.1</span>
            </div>
            <div style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
              Intelligent Health Assistance System Using ML
            </div>
          </div>
        </div>

        {/* Multi-Role Switcher */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          background: 'rgba(15, 23, 42, 0.7)',
          padding: '0.3rem',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border-glass)'
        }}>
          <button
            onClick={() => setActiveRole('PATIENT')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              padding: '0.45rem 0.9rem',
              borderRadius: 'var(--radius-sm)',
              border: 'none',
              cursor: 'pointer',
              fontSize: '0.85rem',
              fontWeight: 600,
              background: activeRole === 'PATIENT' ? 'var(--primary-600)' : 'transparent',
              color: activeRole === 'PATIENT' ? '#fff' : 'var(--text-muted)',
              transition: 'all 0.2s ease'
            }}
          >
            <User size={15} />
            <span>Patient</span>
          </button>

          <button
            onClick={() => setActiveRole('DOCTOR')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              padding: '0.45rem 0.9rem',
              borderRadius: 'var(--radius-sm)',
              border: 'none',
              cursor: 'pointer',
              fontSize: '0.85rem',
              fontWeight: 600,
              background: activeRole === 'DOCTOR' ? 'var(--primary-600)' : 'transparent',
              color: activeRole === 'DOCTOR' ? '#fff' : 'var(--text-muted)',
              transition: 'all 0.2s ease'
            }}
          >
            <Stethoscope size={15} />
            <span>Doctor Portal</span>
          </button>

          <button
            onClick={() => setActiveRole('ADMIN')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              padding: '0.45rem 0.9rem',
              borderRadius: 'var(--radius-sm)',
              border: 'none',
              cursor: 'pointer',
              fontSize: '0.85rem',
              fontWeight: 600,
              background: activeRole === 'ADMIN' ? 'var(--primary-600)' : 'transparent',
              color: activeRole === 'ADMIN' ? '#fff' : 'var(--text-muted)',
              transition: 'all 0.2s ease'
            }}
          >
            <ShieldCheck size={15} />
            <span>Admin</span>
          </button>
        </div>

        {/* System Connectivity Status */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.45rem',
            padding: '0.35rem 0.75rem',
            borderRadius: '9999px',
            fontSize: '0.75rem',
            background: apiHealthy ? 'rgba(16, 185, 129, 0.1)' : 'rgba(245, 158, 11, 0.1)',
            border: `1px solid ${apiHealthy ? 'rgba(16, 185, 129, 0.3)' : 'rgba(245, 158, 11, 0.3)'}`,
            color: apiHealthy ? '#34d399' : '#fbbf24'
          }}>
            <span style={{
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              backgroundColor: apiHealthy ? '#10b981' : '#f59e0b',
              display: 'inline-block'
            }}></span>
            <span>{apiHealthy ? 'FastAPI API Connected' : 'Checking Backend'}</span>
          </div>
        </div>
      </div>
    </header>
  );
}
