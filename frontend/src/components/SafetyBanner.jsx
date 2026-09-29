import React from 'react';
import { AlertTriangle, PhoneCall } from 'lucide-react';

export default function SafetyBanner() {
  return (
    <div style={{
      background: 'linear-gradient(90deg, rgba(225, 29, 72, 0.12) 0%, rgba(245, 158, 11, 0.12) 100%)',
      borderBottom: '1px solid rgba(225, 29, 72, 0.25)',
      padding: '0.65rem 0',
      fontSize: '0.825rem'
    }}>
      <div className="container" style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '0.75rem'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#fca5a5' }}>
          <AlertTriangle size={16} />
          <span>
            <strong>RESEARCH & CLINICAL DECISION SUPPORT PROTOTYPE:</strong> Not clinically validated or certified.
            Do not use as a substitute for professional medical diagnosis or prescription.
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#fbbf24', fontWeight: 600 }}>
          <PhoneCall size={14} />
          <span>Emergency? Dial 911 / Local Emergency Services immediately</span>
        </div>
      </div>
    </div>
  );
}
