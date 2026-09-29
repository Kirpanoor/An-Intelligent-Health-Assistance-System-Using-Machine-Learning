import React from 'react';
import { ShieldAlert, HelpCircle, FileText, Send, Loader2 } from 'lucide-react';

export default function SymptomQuestionnaire({
  symptoms,
  setSymptoms,
  onSubmit,
  isSubmitting,
  hasImage
}) {
  const updateField = (field, value) => {
    setSymptoms(prev => ({ ...prev, [field]: value }));
  };

  return (
    <div className="glass-panel" style={{ padding: '1.75rem', height: '100%' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700 }}>2. Adaptive Clinical Symptoms</h2>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Structured metadata fed into the Deterministic Safety Engine
          </p>
        </div>
        <span className="badge badge-amber">Red-Flag Aware</span>
      </div>

      <form onSubmit={onSubmit}>
        {/* Question 1: Spontaneous Bleeding (Red Flag Indicator) */}
        <div className="form-group">
          <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Does the lesion bleed actively or spontaneously without trauma?</span>
            <span style={{ color: '#fb7185', fontSize: '0.75rem' }}>*Safety Critical</span>
          </label>
          <div className="tristate-group">
            <button
              type="button"
              className={`tristate-pill ${symptoms.spontaneous_bleeding === 'YES' ? 'active-yes' : ''}`}
              onClick={() => updateField('spontaneous_bleeding', 'YES')}
            >
              YES
            </button>
            <button
              type="button"
              className={`tristate-pill ${symptoms.spontaneous_bleeding === 'NO' ? 'active-no' : ''}`}
              onClick={() => updateField('spontaneous_bleeding', 'NO')}
            >
              NO
            </button>
            <button
              type="button"
              className={`tristate-pill ${symptoms.spontaneous_bleeding === 'NOT_SURE' ? 'active-unsure' : ''}`}
              onClick={() => updateField('spontaneous_bleeding', 'NOT_SURE')}
            >
              NOT SURE
            </button>
          </div>
        </div>

        {/* Question 2: Rapid Enlargement or Morphological Change */}
        <div className="form-group">
          <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Has the lesion rapidly enlarged, darkened, or changed shape?</span>
            <span style={{ color: '#fb7185', fontSize: '0.75rem' }}>*Safety Critical</span>
          </label>
          <div className="tristate-group">
            <button
              type="button"
              className={`tristate-pill ${symptoms.rapid_growth_or_change === 'YES' ? 'active-yes' : ''}`}
              onClick={() => updateField('rapid_growth_or_change', 'YES')}
            >
              YES
            </button>
            <button
              type="button"
              className={`tristate-pill ${symptoms.rapid_growth_or_change === 'NO' ? 'active-no' : ''}`}
              onClick={() => updateField('rapid_growth_or_change', 'NO')}
            >
              NO
            </button>
            <button
              type="button"
              className={`tristate-pill ${symptoms.rapid_growth_or_change === 'NOT_SURE' ? 'active-unsure' : ''}`}
              onClick={() => updateField('rapid_growth_or_change', 'NOT_SURE')}
            >
              NOT SURE
            </button>
          </div>
        </div>

        {/* Question 3: Localized Pain Severity (0 to 10) */}
        <div className="form-group">
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
            <label className="form-label">Pain or Tenderness Level (0 to 10):</label>
            <span style={{
              fontWeight: 700,
              color: symptoms.pain_score >= 8 ? '#f43f5e' : symptoms.pain_score >= 4 ? '#fbbf24' : '#34d399',
              fontSize: '0.9rem'
            }}>
              {symptoms.pain_score} / 10 {symptoms.pain_score >= 8 ? '(Severe Alert)' : ''}
            </span>
          </div>
          <input
            type="range"
            min="0"
            max="10"
            value={symptoms.pain_score}
            onChange={(e) => updateField('pain_score', parseInt(e.target.value))}
            style={{ width: '100%', accentColor: symptoms.pain_score >= 8 ? '#f43f5e' : '#0284c7' }}
          />
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--text-dim)' }}>
            <span>0 (No Pain)</span>
            <span>5 (Moderate)</span>
            <span>10 (Unbearable)</span>
          </div>
        </div>

        {/* Question 4: Itching Sensation */}
        <div className="form-group">
          <label className="form-label">Is the lesion experiencing significant itching?</label>
          <div className="tristate-group">
            <button
              type="button"
              className={`tristate-pill ${symptoms.itching === 'YES' ? 'active-yes' : ''}`}
              onClick={() => updateField('itching', 'YES')}
            >
              YES
            </button>
            <button
              type="button"
              className={`tristate-pill ${symptoms.itching === 'NO' ? 'active-no' : ''}`}
              onClick={() => updateField('itching', 'NO')}
            >
              NO
            </button>
            <button
              type="button"
              className={`tristate-pill ${symptoms.itching === 'NOT_SURE' ? 'active-unsure' : ''}`}
              onClick={() => updateField('itching', 'NOT_SURE')}
            >
              NOT SURE
            </button>
          </div>
        </div>

        {/* Question 5: Duration in Weeks */}
        <div className="form-group">
          <label className="form-label">Approximate Duration (Weeks):</label>
          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
            <input
              type="number"
              min="0"
              disabled={symptoms.duration_not_sure}
              value={symptoms.duration_weeks ?? ''}
              onChange={(e) => updateField('duration_weeks', e.target.value ? parseInt(e.target.value) : null)}
              placeholder="e.g. 4"
              className="form-control"
              style={{ flex: 1, opacity: symptoms.duration_not_sure ? 0.4 : 1 }}
            />
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.825rem', color: 'var(--text-muted)', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={symptoms.duration_not_sure}
                onChange={(e) => {
                  updateField('duration_not_sure', e.target.checked);
                  if (e.target.checked) updateField('duration_weeks', null);
                }}
              />
              <span>Not Sure</span>
            </label>
          </div>
        </div>

        {/* Action Button */}
        <div style={{ marginTop: '1.5rem' }}>
          <button
            type="submit"
            disabled={isSubmitting}
            className="btn btn-primary"
            style={{ width: '100%', padding: '0.85rem 1.25rem', fontSize: '1rem' }}
          >
            {isSubmitting ? (
              <>
                <Loader2 size={18} className="animate-spin" />
                <span>Evaluating Safety Engine...</span>
              </>
            ) : (
              <>
                <ShieldAlert size={18} />
                <span>Run Safety & Triage Evaluation</span>
              </>
            )}
          </button>
          <p style={{ fontSize: '0.725rem', color: 'var(--text-dim)', textAlign: 'center', marginTop: '0.5rem' }}>
            Submits image & symptoms to the deterministic rule engine. No definitive diagnosis will be claimed.
          </p>
        </div>
      </form>
    </div>
  );
}
