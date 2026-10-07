import React, { useState, useRef } from 'react';
import { 
  Camera, 
  Upload, 
  Trash2, 
  RefreshCw, 
  CheckCircle2, 
  AlertCircle, 
  Info, 
  Loader2, 
  Sparkles, 
  Image as ImageIcon,
  Sun,
  Focus
} from 'lucide-react';
import { apiUrl } from '../apiConfig.js';

export default function SkinImageUploader({
  images,
  setImages,
  authToken,
  qualityChecks,
  setQualityChecks
}) {
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState(null);
  const [isCheckingQuality, setIsCheckingQuality] = useState(false);
  const [activePreviewIndex, setActivePreviewIndex] = useState(0);

  const videoRef = useRef(null);
  const fileInputRef = useRef(null);

  // Optical pre-check API call
  const runPrecheck = async (file, index) => {
    if (!authToken) {
      // Local preview check only if not authenticated
      setQualityChecks(prev => ({
        ...prev,
        [index]: { quality_passed: true, quality_notes: 'Image staged (Pre-check runs on submission).' }
      }));
      return;
    }

    setIsCheckingQuality(true);
    try {
      const formData = new FormData();
      formData.append('image', file);

      const res = await fetch(apiUrl('/api/v1/assessments/precheck-image'), {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${authToken}` },
        body: formData
      });

      if (res.ok) {
        const data = await res.json();
        setQualityChecks(prev => ({
          ...prev,
          [index]: data
        }));
      } else {
        const err = await res.json().catch(() => ({}));
        setQualityChecks(prev => ({
          ...prev,
          [index]: { quality_passed: false, quality_notes: err.detail || 'Quality pre-check failed.' }
        }));
      }
    } catch (err) {
      console.warn('Pre-check network issue:', err);
    } finally {
      setIsCheckingQuality(false);
    }
  };

  // Handle file addition
  const handleFilesAdded = async (fileList) => {
    const validFiles = [];
    for (let i = 0; i < fileList.length; i++) {
      const f = fileList[i];
      if (!['image/jpeg', 'image/png', 'image/jpg'].includes(f.type)) {
        alert(`File "${f.name}" is not a supported image format. Please use JPG, JPEG, or PNG.`);
        continue;
      }
      if (f.size > 15 * 1024 * 1024) {
        alert(`File "${f.name}" exceeds the 15MB size limit.`);
        continue;
      }
      validFiles.push(f);
    }

    if (images.length + validFiles.length > 3) {
      alert('You can upload a maximum of 3 skin images per assessment session.');
      return;
    }

    const newImages = [...images];
    for (const file of validFiles) {
      const reader = new FileReader();
      const previewPromise = new Promise((resolve) => {
        reader.onload = () => resolve(reader.result);
      });
      reader.readAsDataURL(file);
      const previewUrl = await previewPromise;
      const newIdx = newImages.length;
      newImages.push({ file, previewUrl });
      runPrecheck(file, newIdx);
    }

    setImages(newImages);
    if (newImages.length > 0) {
      setActivePreviewIndex(newImages.length - 1);
    }
  };

  const handleFileInputChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFilesAdded(e.target.files);
    }
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeImage = (indexToRemove) => {
    const updated = images.filter((_, idx) => idx !== indexToRemove);
    setImages(updated);
    // Reindex quality checks
    const updatedChecks = {};
    updated.forEach((_, i) => {
      if (qualityChecks[i >= indexToRemove ? i + 1 : i]) {
        updatedChecks[i] = qualityChecks[i >= indexToRemove ? i + 1 : i];
      }
    });
    setQualityChecks(updatedChecks);
    if (activePreviewIndex >= updated.length) {
      setActivePreviewIndex(Math.max(0, updated.length - 1));
    }
  };

  // Start Camera
  const startCamera = async () => {
    setCameraError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } }
      });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        setIsCameraActive(true);
      }
    } catch (err) {
      setCameraError('Camera access not permitted by browser or device unavailable. Please use file upload.');
    }
  };

  // Capture Snapshot
  const captureSnapshot = () => {
    if (videoRef.current) {
      const video = videoRef.current;
      const canvas = document.createElement('canvas');
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

      canvas.toBlob(async (blob) => {
        if (blob) {
          const file = new File([blob], `camera_capture_${Date.now()}.jpg`, { type: 'image/jpeg' });
          const previewUrl = canvas.toDataURL('image/jpeg');
          const newImages = [...images, { file, previewUrl }];
          if (newImages.length > 3) {
            alert('Maximum 3 images allowed.');
            return;
          }
          const newIdx = images.length;
          setImages(newImages);
          setActivePreviewIndex(newIdx);
          runPrecheck(file, newIdx);
          stopCamera();
        }
      }, 'image/jpeg', 0.95);
    }
  };

  const stopCamera = () => {
    if (videoRef.current && videoRef.current.srcObject) {
      const tracks = videoRef.current.srcObject.getTracks();
      tracks.forEach(track => track.stop());
      videoRef.current.srcObject = null;
    }
    setIsCameraActive(false);
  };

  const currentCheck = qualityChecks[activePreviewIndex];

  return (
    <div className="glass-panel" style={{ padding: '1.75rem', height: '100%' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 700 }}>1. Skin Photo Acquisition</h2>
            <span className="badge badge-blue">{images.length}/3 Photos</span>
          </div>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Upload 1 to 3 clear clinical photos of the affected lesion
          </p>
        </div>
      </div>

      {/* Camera Stream View */}
      {isCameraActive ? (
        <div style={{
          position: 'relative',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden',
          background: '#000',
          marginBottom: '1rem'
        }}>
          <video
            ref={videoRef}
            autoPlay
            playsInline
            style={{ width: '100%', height: '280px', objectFit: 'cover' }}
          />
          <div style={{
            position: 'absolute',
            bottom: '1rem',
            left: 0,
            right: 0,
            display: 'flex',
            justifyContent: 'center',
            gap: '1rem'
          }}>
            <button onClick={captureSnapshot} className="btn btn-primary" type="button">
              <Camera size={18} /> Capture Photo
            </button>
            <button onClick={stopCamera} className="btn btn-secondary" type="button">
              Cancel
            </button>
          </div>
        </div>
      ) : images.length > 0 ? (
        /* Image Preview with Gallery */
        <div style={{ marginBottom: '1.25rem' }}>
          {/* Main Selected Image Preview */}
          <div style={{
            position: 'relative',
            borderRadius: 'var(--radius-md)',
            overflow: 'hidden',
            border: currentCheck && !currentCheck.quality_passed
              ? '2px solid rgba(225, 29, 72, 0.6)'
              : '2px solid rgba(2, 132, 199, 0.4)',
            height: '240px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            background: '#0f172a',
            marginBottom: '0.75rem'
          }}>
            <img
              src={images[activePreviewIndex]?.previewUrl}
              alt={`Lesion capture ${activePreviewIndex + 1}`}
              style={{ maxHeight: '240px', width: 'auto', objectFit: 'contain' }}
            />

            {/* Quality Precheck Floating Badge */}
            <div style={{
              position: 'absolute',
              top: '0.65rem',
              right: '0.65rem',
              background: 'rgba(15, 23, 42, 0.9)',
              backdropFilter: 'blur(6px)',
              padding: '0.35rem 0.65rem',
              borderRadius: '9999px',
              fontSize: '0.75rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              border: '1px solid var(--border-glass)'
            }}>
              {isCheckingQuality ? (
                <>
                  <Loader2 size={13} className="animate-spin" color="#38bdf8" />
                  <span style={{ color: '#38bdf8' }}>Analyzing Quality...</span>
                </>
              ) : currentCheck ? (
                currentCheck.quality_passed ? (
                  <>
                    <CheckCircle2 size={13} color="#10b981" />
                    <span style={{ color: '#34d399', fontWeight: 600 }}>Optical Gate Passed</span>
                  </>
                ) : (
                  <>
                    <AlertCircle size={13} color="#fb7185" />
                    <span style={{ color: '#fb7185', fontWeight: 600 }}>Quality Check Failed</span>
                  </>
                )
              ) : (
                <>
                  <Sparkles size={13} color="#38bdf8" />
                  <span style={{ color: '#38bdf8' }}>Photo Staged</span>
                </>
              )}
            </div>
          </div>

          {/* Optical Metrics Bar */}
          {currentCheck && (
            <div style={{
              padding: '0.65rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              marginBottom: '0.75rem',
              fontSize: '0.8rem',
              background: currentCheck.quality_passed ? 'rgba(16, 185, 129, 0.08)' : 'rgba(225, 29, 72, 0.12)',
              border: `1px solid ${currentCheck.quality_passed ? 'rgba(16, 185, 129, 0.25)' : 'rgba(225, 29, 72, 0.35)'}`,
              color: currentCheck.quality_passed ? '#34d399' : '#fecdd3'
            }}>
              <div style={{ fontWeight: 600, marginBottom: '0.2rem' }}>
                {currentCheck.quality_notes}
              </div>
              {currentCheck.blur_score !== undefined && (
                <div style={{ fontSize: '0.725rem', opacity: 0.85, display: 'flex', gap: '1rem' }}>
                  <span>Sharpness Score: <strong>{currentCheck.blur_score}</strong></span>
                  <span>Brightness: <strong>{currentCheck.illumination_mean ?? 'N/A'}</strong></span>
                </div>
              )}
            </div>
          )}

          {/* Thumbnail Gallery & Selector */}
          <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'center', marginBottom: '0.75rem' }}>
            {images.map((item, idx) => {
              const check = qualityChecks[idx];
              const isSelected = idx === activePreviewIndex;
              return (
                <div
                  key={idx}
                  onClick={() => setActivePreviewIndex(idx)}
                  style={{
                    position: 'relative',
                    width: '64px',
                    height: '64px',
                    borderRadius: 'var(--radius-sm)',
                    overflow: 'hidden',
                    cursor: 'pointer',
                    border: isSelected
                      ? '2px solid #38bdf8'
                      : check && !check.quality_passed
                      ? '2px solid #e11d48'
                      : '1px solid var(--border-glass)',
                    background: '#0b0f19'
                  }}
                >
                  <img
                    src={item.previewUrl}
                    alt={`Thumb ${idx + 1}`}
                    style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                  />
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      removeImage(idx);
                    }}
                    style={{
                      position: 'absolute',
                      top: '2px',
                      right: '2px',
                      background: 'rgba(225, 29, 72, 0.85)',
                      border: 'none',
                      borderRadius: '50%',
                      width: '18px',
                      height: '18px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: '#fff',
                      cursor: 'pointer'
                    }}
                    title="Remove Photo"
                  >
                    <Trash2 size={10} />
                  </button>
                  <span style={{
                    position: 'absolute',
                    bottom: '2px',
                    left: '2px',
                    background: 'rgba(0,0,0,0.7)',
                    color: '#fff',
                    fontSize: '0.65rem',
                    padding: '0 4px',
                    borderRadius: '3px'
                  }}>
                    #{idx + 1}
                  </span>
                </div>
              );
            })}

            {/* Add More Photo Button if < 3 */}
            {images.length < 3 && (
              <button
                type="button"
                onClick={() => fileInputRef.current && fileInputRef.current.click()}
                style={{
                  width: '64px',
                  height: '64px',
                  borderRadius: 'var(--radius-sm)',
                  border: '1.5px dashed rgba(255, 255, 255, 0.25)',
                  background: 'rgba(15, 23, 42, 0.4)',
                  color: 'var(--text-muted)',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  cursor: 'pointer',
                  fontSize: '0.7rem'
                }}
              >
                <Upload size={16} color="#38bdf8" />
                <span>Add +</span>
              </button>
            )}
          </div>
        </div>
      ) : (
        /* Empty Upload Dropzone */
        <div style={{ marginBottom: '1.25rem' }}>
          <div
            onClick={() => fileInputRef.current && fileInputRef.current.click()}
            style={{
              border: '2px dashed rgba(255, 255, 255, 0.15)',
              borderRadius: 'var(--radius-md)',
              padding: '2.5rem 1.5rem',
              textAlign: 'center',
              cursor: 'pointer',
              background: 'rgba(15, 23, 42, 0.4)',
              transition: 'all 0.2s ease'
            }}
          >
            <div style={{
              width: '56px',
              height: '56px',
              borderRadius: '50%',
              background: 'rgba(2, 132, 199, 0.15)',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '1rem',
              color: '#38bdf8'
            }}>
              <Upload size={28} />
            </div>
            <h4 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '0.3rem' }}>
              Upload Skin Photos (Up to 3)
            </h4>
            <p style={{ fontSize: '0.825rem', color: 'var(--text-muted)' }}>
              Select 1 to 3 images from your device (JPG, JPEG, PNG, max 15MB each)
            </p>
          </div>

          <div style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '1rem',
            marginTop: '1rem'
          }}>
            <button
              onClick={startCamera}
              className="btn btn-secondary"
              style={{ width: '100%', fontSize: '0.875rem' }}
              type="button"
            >
              <Camera size={16} /> Open Device Camera
            </button>
          </div>

          {cameraError && (
            <div style={{
              marginTop: '0.75rem',
              padding: '0.6rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              background: 'rgba(245, 158, 11, 0.15)',
              border: '1px solid rgba(245, 158, 11, 0.3)',
              fontSize: '0.8rem',
              color: '#fbbf24',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem'
            }}>
              <AlertCircle size={15} />
              <span>{cameraError}</span>
            </div>
          )}
        </div>
      )}

      {/* Hidden File Input supporting multiple files */}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept="image/jpeg,image/png,image/jpg"
        onChange={handleFileInputChange}
        style={{ display: 'none' }}
      />

      {/* Clinical Photography Guidelines */}
      <div style={{
        background: 'rgba(2, 132, 199, 0.08)',
        border: '1px solid rgba(2, 132, 199, 0.2)',
        borderRadius: 'var(--radius-md)',
        padding: '0.9rem',
        fontSize: '0.8rem'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 600, color: '#38bdf8', marginBottom: '0.4rem' }}>
          <Info size={14} />
          <span>Optimal Clinical Image Guidance</span>
        </div>
        <ul style={{ paddingLeft: '1.25rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>
          <li>Hold camera steady 10–15 cm from the skin to achieve sharp focus.</li>
          <li>Ensure bright, indirect daylight (avoid harsh glare or dark shadows).</li>
          <li>Upload different angles or a close-up and wide shot for best triage coverage.</li>
        </ul>
      </div>
    </div>
  );
}
