import React, { useState, useRef, useEffect } from 'react';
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
  const [isCameraStarting, setIsCameraStarting] = useState(false);
  const [cameraError, setCameraError] = useState(null);
  const [availableCameras, setAvailableCameras] = useState([]);
  const [selectedCameraId, setSelectedCameraId] = useState('');
  const [isCheckingQuality, setIsCheckingQuality] = useState(false);
  const [activePreviewIndex, setActivePreviewIndex] = useState(0);

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const fileInputRef = useRef(null);

  // Attach stream to video element when camera becomes active
  useEffect(() => {
    if (isCameraActive && videoRef.current && streamRef.current) {
      const video = videoRef.current;
      video.srcObject = streamRef.current;
      video.muted = true;
      const playPromise = video.play();
      if (playPromise !== undefined) {
        playPromise.catch((err) => {
          console.warn('Video autoPlay prevented or pending user interaction:', err);
        });
      }
    }
  }, [isCameraActive]);

  // Clean unmount: release camera stream tracks
  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => {
          try {
            track.stop();
          } catch (e) {}
        });
        streamRef.current = null;
      }
    };
  }, []);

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

  // Start Camera with progressive constraints and robust macOS / iOS fallback
  const startCamera = async (deviceId = null) => {
    setCameraError(null);
    setIsCameraStarting(true);

    // 1. Verify Secure Context (HTTPS or localhost)
    if (
      typeof window !== 'undefined' &&
      !window.isSecureContext &&
      window.location.hostname !== 'localhost' &&
      window.location.hostname !== '127.0.0.1'
    ) {
      setCameraError('Camera access requires a secure HTTPS connection. Please select your photo from files below.');
      setIsCameraStarting(false);
      return;
    }

    // 2. Verify mediaDevices API support
    if (!navigator?.mediaDevices?.getUserMedia) {
      setCameraError('Camera API is not supported in this browser. Please select your photo using the file upload option below.');
      setIsCameraStarting(false);
      return;
    }

    // Stop any existing stream before starting a new one
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => {
        try { t.stop(); } catch (e) {}
      });
      streamRef.current = null;
    }

    // 3. Request camera stream with progressive fallback for macOS Safari / Chrome
    let stream = null;
    try {
      const videoConstraints = deviceId
        ? { deviceId: { exact: deviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }
        : { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } };

      stream = await navigator.mediaDevices.getUserMedia({
        video: videoConstraints,
        audio: false
      });
    } catch (primaryErr) {
      console.warn('Primary camera constraint failed, attempting basic video fallback for desktop/Mac:', primaryErr);
      try {
        // Fallback constraint: works on MacBooks (which lack an 'environment' rear camera)
        stream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: false
        });
      } catch (fallbackErr) {
        const err = fallbackErr || primaryErr;
        console.error('Camera access failed completely:', err);
        if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
          setCameraError('Camera permission was blocked or denied. Please grant camera permission in your browser address bar/system settings, or select a photo from files.');
        } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
          setCameraError('No camera hardware was detected on your computer. Please upload an image from your files.');
        } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
          setCameraError('Your camera is currently in use by another application (e.g. FaceTime, Zoom, or another browser tab). Please close other apps or upload a photo.');
        } else if (err.name === 'OverconstrainedError') {
          setCameraError('The requested camera settings are not supported by your hardware. Please upload an image file.');
        } else {
          setCameraError(`Unable to start camera (${err.message || err.name}). Please use the file upload option below.`);
        }
        setIsCameraStarting(false);
        return;
      }
    }

    if (stream) {
      streamRef.current = stream;
      setIsCameraActive(true);

      // Enumerate available video inputs if supported
      try {
        if (navigator.mediaDevices.enumerateDevices) {
          const devices = await navigator.mediaDevices.enumerateDevices();
          const videoDevs = devices.filter((d) => d.kind === 'videoinput');
          setAvailableCameras(videoDevs);
          if (!selectedCameraId && videoDevs.length > 0) {
            const activeTrack = stream.getVideoTracks()[0];
            const settings = activeTrack?.getSettings?.();
            if (settings?.deviceId) {
              setSelectedCameraId(settings.deviceId);
            }
          }
        }
      } catch (e) {
        console.warn('Could not enumerate video devices:', e);
      }
    }
    setIsCameraStarting(false);
  };

  const handleSwitchCamera = (newDeviceId) => {
    setSelectedCameraId(newDeviceId);
    startCamera(newDeviceId);
  };

  // Capture Snapshot from video stream
  const captureSnapshot = () => {
    if (videoRef.current && streamRef.current) {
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

  // Stop camera tracks cleanly
  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => {
        try { track.stop(); } catch (e) {}
      });
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsCameraActive(false);
  };

  const currentCheck = qualityChecks[activePreviewIndex];

  return (
    <div className="glass-panel" style={{ padding: '1.75rem', height: '100%' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 700 }}>1. Upload a Skin Photo</h2>
            <span className="badge badge-blue">{images.length}/3 Photos</span>
          </div>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Upload 1 to 3 clear photos of the skin spot or rash
          </p>
        </div>
      </div>

      {/* Photography Guidelines — Prominently Displayed Before Capture / Upload */}
      <div style={{
        background: '#f0f9ff',
        border: '1px solid #bae6fd',
        borderRadius: 'var(--radius-md)',
        padding: '0.85rem 1rem',
        marginBottom: '1.25rem',
        fontSize: '0.8rem'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontWeight: 700, color: '#0369a1', marginBottom: '0.35rem' }}>
          <Info size={15} />
          <span>How to Photograph the Skin Spot</span>
        </div>
        <ul style={{ paddingLeft: '1.25rem', color: 'var(--text-muted)', lineHeight: 1.5, margin: 0 }}>
          <li><strong>Close-up framing:</strong> Hold the camera about 10–15 cm (4–6 inches) away with the spot centered and in focus.</li>
          <li><strong>Even lighting:</strong> Use direct, natural daylight or good room lighting (avoid shadows and camera flash glare).</li>
          <li><strong>Skin spots only:</strong> Only close-up photos of skin spots are supported. Unrelated pictures (documents, objects, food, pets, scenery) will be rejected.</li>
        </ul>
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
            muted
            style={{ width: '100%', height: '280px', objectFit: 'cover' }}
          />

          {availableCameras.length > 1 && (
            <div style={{
              position: 'absolute',
              top: '0.75rem',
              left: '0.75rem',
              background: 'rgba(0,0,0,0.65)',
              backdropFilter: 'blur(4px)',
              borderRadius: '6px',
              padding: '0.25rem 0.5rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              zIndex: 10
            }}>
              <Camera size={14} color="#fff" />
              <select
                value={selectedCameraId}
                onChange={(e) => handleSwitchCamera(e.target.value)}
                style={{
                  background: 'transparent',
                  color: '#fff',
                  border: 'none',
                  fontSize: '0.75rem',
                  outline: 'none',
                  cursor: 'pointer'
                }}
              >
                {availableCameras.map((dev, idx) => (
                  <option key={dev.deviceId || idx} value={dev.deviceId} style={{ color: '#000' }}>
                    {dev.label || `Camera ${idx + 1}`}
                  </option>
                ))}
              </select>
            </div>
          )}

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
              ? '2px solid #ef4444'
              : '2px solid #bae6fd',
            height: '240px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            background: '#f8fafc',
            marginBottom: '0.75rem'
          }}>
            <img
              src={images[activePreviewIndex]?.previewUrl}
              alt={`Skin capture ${activePreviewIndex + 1}`}
              style={{ maxHeight: '240px', width: 'auto', objectFit: 'contain' }}
            />

            {/* Quality Precheck Floating Badge */}
            <div style={{
              position: 'absolute',
              top: '0.65rem',
              right: '0.65rem',
              background: 'rgba(255, 255, 255, 0.95)',
              backdropFilter: 'blur(6px)',
              padding: '0.35rem 0.65rem',
              borderRadius: '9999px',
              fontSize: '0.75rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              border: '1px solid #e2e8f0',
              boxShadow: '0 2px 6px rgba(0,0,0,0.06)'
            }}>
              {isCheckingQuality ? (
                <>
                  <Loader2 size={13} className="animate-spin" color="#0284c7" />
                  <span style={{ color: '#0284c7', fontWeight: 600 }}>Analyzing Image...</span>
                </>
              ) : currentCheck ? (
                currentCheck.quality_passed ? (
                  <>
                    <CheckCircle2 size={13} color="#16a34a" />
                    <span style={{ color: '#16a34a', fontWeight: 600 }}>Suitable Lesion Photo</span>
                  </>
                ) : currentCheck.failure_stage === 'lesion_content' ? (
                  <>
                    <AlertCircle size={13} color="#dc2626" />
                    <span style={{ color: '#dc2626', fontWeight: 600 }}>Invalid Image Type</span>
                  </>
                ) : currentCheck.failure_stage === 'domain_compatibility' ? (
                  <>
                    <AlertCircle size={13} color="#dc2626" />
                    <span style={{ color: '#dc2626', fontWeight: 600 }}>Unsupported Subject</span>
                  </>
                ) : (
                  <>
                    <AlertCircle size={13} color="#d97706" />
                    <span style={{ color: '#d97706', fontWeight: 600 }}>Photo Quality Warning</span>
                  </>
                )
              ) : (
                <>
                  <Sparkles size={13} color="#0284c7" />
                  <span style={{ color: '#0284c7', fontWeight: 600 }}>Photo Added</span>
                </>
              )}
            </div>
          </div>

          {/* Quality Metrics & Validation Details Bar */}
          {currentCheck && (
            <div style={{
              padding: '0.75rem 0.95rem',
              borderRadius: 'var(--radius-sm)',
              marginBottom: '0.75rem',
              fontSize: '0.8rem',
              background: currentCheck.quality_passed ? '#f0fdf4' : '#fef2f2',
              border: `1.5px solid ${currentCheck.quality_passed ? '#bbf7d0' : '#fecaca'}`,
              color: currentCheck.quality_passed ? '#15803d' : '#b91c1c'
            }}>
              <div style={{ fontWeight: 700, marginBottom: '0.35rem', lineHeight: 1.4 }}>
                {currentCheck.quality_notes}
              </div>
              <div style={{
                fontSize: '0.725rem',
                opacity: 0.95,
                display: 'flex',
                gap: '0.85rem',
                flexWrap: 'wrap',
                color: currentCheck.quality_passed ? '#166534' : '#991b1b',
                borderTop: `1px solid ${currentCheck.quality_passed ? '#dcfce7' : '#fee2e2'}`,
                paddingTop: '0.35rem'
              }}>
                <span>Clarity: <strong>{currentCheck.clarity_passed ? 'Passed' : 'Blurry/Poor Lighting'}</strong></span>
                <span>Skin Lesion: <strong>{currentCheck.lesion_detected ? 'Verified' : 'Not Detected'}</strong></span>
                <span>Domain Match: <strong>{currentCheck.domain_compatible ? 'Supported' : 'Out of Scope'}</strong></span>
                {currentCheck.blur_score !== undefined && (
                  <span>Sharpness: <strong>{currentCheck.blur_score}</strong></span>
                )}
              </div>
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
                      ? '2px solid #0284c7'
                      : check && !check.quality_passed
                      ? '2px solid #ef4444'
                      : '1px solid #cbd5e1',
                    background: '#f8fafc'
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
                      background: 'rgba(225, 29, 72, 0.9)',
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
                    background: 'rgba(15, 23, 42, 0.75)',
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
                  border: '1.5px dashed #cbd5e1',
                  background: '#f8fafc',
                  color: 'var(--text-muted)',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  cursor: 'pointer',
                  fontSize: '0.7rem'
                }}
              >
                <Upload size={16} color="#0284c7" />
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
              border: '2px dashed #cbd5e1',
              borderRadius: 'var(--radius-md)',
              padding: '2.5rem 1.5rem',
              textAlign: 'center',
              cursor: 'pointer',
              background: '#f8fafc',
              transition: 'all 0.2s ease'
            }}
          >
            <div style={{
              width: '56px',
              height: '56px',
              borderRadius: '50%',
              background: '#e0f2fe',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '1rem',
              color: '#0284c7'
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
              onClick={() => startCamera()}
              disabled={isCameraStarting}
              className="btn btn-secondary"
              style={{ width: '100%', fontSize: '0.875rem' }}
              type="button"
            >
              {isCameraStarting ? (
                <>
                  <Loader2 size={16} className="animate-spin" /> Opening Camera...
                </>
              ) : (
                <>
                  <Camera size={16} /> Open Device Camera
                </>
              )}
            </button>
          </div>

          {cameraError && (
            <div style={{
              marginTop: '0.75rem',
              padding: '0.75rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              background: '#fffbeb',
              border: '1px solid #fde68a',
              fontSize: '0.8rem',
              color: '#92400e',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.5rem'
            }}>
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
                <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
                <span>{cameraError}</span>
              </div>
              <button
                type="button"
                onClick={() => fileInputRef.current && fileInputRef.current.click()}
                className="btn btn-secondary"
                style={{ alignSelf: 'flex-start', padding: '0.35rem 0.75rem', fontSize: '0.75rem', background: '#fff' }}
              >
                <Upload size={13} /> Select Photo from Files
              </button>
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
    </div>
  );
}
