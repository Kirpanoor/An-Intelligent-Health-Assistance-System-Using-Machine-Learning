import React from 'react';
import { ShieldAlert, Loader2, Info, AlertCircle } from 'lucide-react';

/**
 * SymptomQuestionnaire
 *
 * SAFETY CONTRACT:
 *   - All tri-state buttons (YES / NO / NOT_SURE) start with NO option selected (null).
 *   - The patient must explicitly tap one of the three options.
 *   - NOT_SURE is semantically distinct from NO (it triggers additional safety review).
 *   - Safety-critical fields passed in `unansweredFields` are highlighted with a red
 *     "Answer required" badge until the patient selects an answer.
 *   - The Submit button is disabled while any required field is unanswered.
 */
export default function SymptomQuestionnaire({
  symptoms,
  setSymptoms,
  onSubmit,
  isSubmitting,
  hasImage,
  hasQualityFailure,
  unansweredFields = []     // keys of safety-critical fields not yet answered
}) {
  const updateField = (field, value) => {
    setSymptoms(prev => ({ ...prev, [field]: value }));
  };

  // Is a given safety-critical field currently unanswered?
  const isUnanswered = (key) => symptoms[key] === null;

  // Helper: renders YES / NO / NOT SURE tri-state pill group.
  // `field`    — key in symptoms object
  // `label`    — question text
  // `required` — whether this is a safety-critical field
  const TriStateGroup = ({ field, label, required }) => {
    const unanswered = isUnanswered(field);

    return (
      <div
        className="form-group"
        style={required && unanswered
          ? { borderLeft: '3px solid #e11d48', paddingLeft: '0.85rem', marginLeft: '-0.85rem' }
          : {}}
      >
        <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.35rem' }}>
          <span>{label}</span>
          {required && (
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
              <span style={{ color: '#e11d48', fontSize: '0.75rem', fontWeight: 700 }}>*Required</span>
              {unanswered && (
                <span style={{
                  display: 'inline-flex', alignItems: 'center', gap: '0.25rem',
                  background: '#fff1f2',
                  border: '1px solid #fecdd3',
                  borderRadius: '9999px',
                  padding: '0.1rem 0.5rem',
                  fontSize: '0.7rem',
                  color: '#e11d48',
                  fontWeight: 600
                }}>
                  <AlertCircle size={10} />
                  Answer required
                </span>
              )}
            </span>
          )}
        </label>
        <div className="tristate-group">
          <button
            type="button"
            className={`tristate-pill ${symptoms[field] === 'YES' ? 'active-yes' : ''}`}
            onClick={() => updateField(field, 'YES')}
          >
            YES
          </button>
          <button
            type="button"
            className={`tristate-pill ${symptoms[field] === 'NO' ? 'active-no' : ''}`}
            onClick={() => updateField(field, 'NO')}
          >
            NO
          </button>
          <button
            type="button"
            className={`tristate-pill ${symptoms[field] === 'NOT_SURE' ? 'active-unsure' : ''}`}
            onClick={() => updateField(field, 'NOT_SURE')}
          >
            NOT SURE
          </button>
        </div>
      </div>
    );
  };

  const hasUnanswered = unansweredFields.length > 0;
  const isDisabled = isSubmitting || !hasImage || hasQualityFailure || hasUnanswered;

  return (
    <div className="glass-panel" style={{ padding: '1.75rem', height: '100%' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700 }}>2. Tell Us About Your Skin Concern</h2>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Answer a few quick questions to help our safety checks provide clear guidance
          </p>
        </div>
        <span className="badge badge-amber">Important Warning Signs</span>
      </div>

      <form onSubmit={onSubmit}>
        {/* Question 1 — Safety critical */}
        <TriStateGroup
          field="spontaneous_bleeding"
          label="1. Does the skin spot bleed on its own without injury or scratching?"
          required
        />

        {/* Question 2 — Safety critical */}
        <TriStateGroup
          field="rapid_growth_or_change"
          label="2. Has the spot grown quickly, become darker, or changed shape recently?"
          required
        />

        {/* Question 3 — Standard */}
        <TriStateGroup
          field="elevation_change"
          label="3. Has the spot recently become raised, thickened, or bumpy?"
          required
        />

        {/* Question 4: Pain Score */}
        <div className="form-group">
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
            <label className="form-label">4. How painful or tender is the spot? (0 to 10)</label>
            <span style={{
              fontWeight: 700,
              color: symptoms.pain_not_sure
                ? '#b45309'
                : symptoms.pain_score >= 8
                  ? '#e11d48'
                  : symptoms.pain_score >= 4
                    ? '#d97706'
                    : '#16a34a',
              fontSize: '0.9rem'
            }}>
              {symptoms.pain_not_sure
                ? 'Pain: Unsure'
                : `${symptoms.pain_score} / 10 ${symptoms.pain_score >= 8 ? '(Severe Pain)' : ''}`}
            </span>
          </div>

          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
            <input
              type="range"
              min="0"
              max="10"
              disabled={symptoms.pain_not_sure}
              value={symptoms.pain_score}
              onChange={(e) => updateField('pain_score', parseInt(e.target.value))}
              style={{
                flex: 1,
                opacity: symptoms.pain_not_sure ? 0.4 : 1,
                accentColor: symptoms.pain_score >= 8 ? '#f43f5e' : '#0284c7'
              }}
            />
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.825rem', color: 'var(--text-muted)', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={symptoms.pain_not_sure}
                onChange={(e) => {
                  updateField('pain_not_sure', e.target.checked);
                  if (e.target.checked) updateField('pain_score', 0);
                }}
              />
              <span>Not Sure</span>
            </label>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
            <span>0 (None)</span>
            <span>5 (Moderate)</span>
            <span>10 (Severe Pain)</span>
          </div>
        </div>

        {/* Question 5 — Safety critical */}
        <TriStateGroup
          field="itching"
          label="5. Does the spot itch, burn, or feel irritated?"
          required
        />

        {/* Question 6: Duration */}
        <div className="form-group">
          <label className="form-label">6. About how many weeks have you had this spot?</label>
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

        {/* Question 7: Additional Notes */}
        <div className="form-group">
          <label className="form-label">7. Any extra details or body location? (Optional):</label>
          <textarea
            rows="2"
            maxLength={1000}
            className="form-control"
            placeholder="e.g. On my left shoulder, noticed about a month ago..."
            value={symptoms.additional_notes || ''}
            onChange={(e) => updateField('additional_notes', e.target.value)}
          />
        </div>

        {/* Action Button */}
        <div style={{ marginTop: '1.25rem' }}>
          <button
            type="submit"
            disabled={isDisabled}
            className="btn btn-primary"
            style={{
              width: '100%',
              padding: '0.85rem 1.25rem',
              fontSize: '1rem',
              opacity: isDisabled ? 0.6 : 1
            }}
          >
            {isSubmitting ? (
              <>
                <Loader2 size={18} className="animate-spin" />
                <span>Checking Safety Signs &amp; Results...</span>
              </>
            ) : (
              <>
                <ShieldAlert size={18} />
                <span>Submit Skin Check</span>
              </>
            )}
          </button>

          {!hasImage && (
            <p style={{ fontSize: '0.75rem', color: '#b45309', textAlign: 'center', marginTop: '0.4rem' }}>
              Please upload at least 1 skin photo above before submitting.
            </p>
          )}

          {hasQualityFailure && (
            <p style={{ fontSize: '0.75rem', color: '#b91c1c', textAlign: 'center', marginTop: '0.4rem' }}>
              One or more photos may be blurry or dark. Please replace or retake them for a reliable check.
            </p>
          )}

          {hasUnanswered && (
            <div style={{
              marginTop: '0.65rem',
              padding: '0.6rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              background: '#fff1f2',
              border: '1px solid #fecdd3',
              fontSize: '0.78rem',
              color: '#9f1239',
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 700, marginBottom: '0.35rem' }}>
                <AlertCircle size={13} />
                Please answer all highlighted required questions:
              </div>
              <ul style={{ margin: 0, paddingLeft: '1.1rem', lineHeight: 1.6 }}>
                {unansweredFields.map((label, i) => (
                  <li key={i}>{label}</li>
                ))}
              </ul>
            </div>
          )}

          <p style={{
            fontSize: '0.75rem',
            color: 'var(--text-muted)',
            textAlign: 'center',
            marginTop: '0.85rem',
            marginBottom: '0.25rem',
            lineHeight: 1.45
          }}>
            <strong>Medical Notice:</strong> This AI-assisted check provides educational screening and safety guidance only. It is not a clinical diagnosis. Always consult a doctor for health concerns.
          </p>
        </div>
      </form>
    </div>
  );
}
