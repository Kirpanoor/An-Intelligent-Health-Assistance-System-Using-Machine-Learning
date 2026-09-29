import React, { useState, useRef } from 'react';
import { Camera, Upload, RefreshCw, CheckCircle2, AlertCircle, Eye, Info } from 'lucide-react';

export default function SkinAssessmentSection({ selectedImage, setSelectedImage, imagePreview, setImagePreview }) {
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState(null);
  const videoRef = useRef(null);
  const fileInputRef = useRef(null);

  // Start Camera Stream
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
      console.warn('Camera access denied or unavailable:', err);
      setCameraError('Camera access not permitted by browser or device unavailable. Please use file upload.');
    }
  };

  // Capture Snapshot from Camera
  const captureSnapshot = () => {
    if (videoRef.current) {
      const video = videoRef.current;
      const canvas = document.createElement('canvas');
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      
      canvas.toBlob((blob) => {
        if (blob) {
          const file = new File([blob], 'camera_capture.jpg', { type: 'image/jpeg' });
          setSelectedImage(file);
          setImagePreview(canvas.toDataURL('image/jpeg'));
          stopCamera();
        }
      }, 'image/jpeg', 0.92);
    }
  };

  // Stop Camera Stream
  const stopCamera = () => {
    if (videoRef.current && videoRef.current.srcObject) {
      const tracks = videoRef.current.srcObject.getTracks();
      tracks.forEach(track => track.stop());
      videoRef.current.srcObject = null;
    }
    setIsCameraActive(false);
  };

  // File Upload Handler
  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      if (!['image/jpeg', 'image/png', 'image/jpg'].includes(file.type)) {
        alert('Please select a JPG or PNG image.');
        return;
      }
      setSelectedImage(file);
      const reader = new FileReader();
      reader.onload = () => setImagePreview(reader.result);
      reader.readAsDataURL(file);
    }
  };

  const handleClearImage = () => {
    setSelectedImage(null);
    setImagePreview(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    stopCamera();
  };

  return (
    <div className="glass-panel" style={{ padding: '1.75rem', height: '100%' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700 }}>1. Skin Photograph Acquisition</h2>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Smartphone clinical capture (no dermatoscope required)
          </p>
        </div>
        <span className="badge badge-blue">Adaptive Pre-Check</span>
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
      ) : imagePreview ? (
        /* Image Preview View */
        <div style={{ marginBottom: '1.25rem' }}>
          <div style={{
            position: 'relative',
            borderRadius: 'var(--radius-md)',
            overflow: 'hidden',
            border: '2px solid rgba(2, 132, 199, 0.4)',
            maxHeight: '280px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            background: '#0f172a'
          }}>
            <img
              src={imagePreview}
              alt="Selected skin lesion preview"
              style={{ maxHeight: '280px', width: 'auto', objectFit: 'contain' }}
            />
            <div style={{
              position: 'absolute',
              top: '0.75rem',
              right: '0.75rem',
              background: 'rgba(15, 23, 42, 0.85)',
              padding: '0.35rem 0.65rem',
              borderRadius: '9999px',
              fontSize: '0.75rem',
              color: '#38bdf8',
              display: 'flex',
              alignItems: 'center',
              gap: '0.3rem'
            }}>
              <CheckCircle2 size={13} color="#10b981" />
              <span>Ready for Quality Gate</span>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.85rem' }}>
            <button
              onClick={handleClearImage}
              className="btn btn-secondary"
              style={{ fontSize: '0.85rem', flex: 1 }}
              type="button"
            >
              <RefreshCw size={15} /> Change / Retake Photo
            </button>
          </div>
        </div>
      ) : (
        /* Image Upload Drag & Drop Area */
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
              Upload Skin Photograph
            </h4>
            <p style={{ fontSize: '0.825rem', color: 'var(--text-muted)' }}>
              Click to browse from device, or drag image file here (JPG, JPEG, PNG)
            </p>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept="image/jpeg,image/png,image/jpg"
            onChange={handleFileChange}
            style={{ display: 'none' }}
          />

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

      {/* Clinical Capture Guidance Card */}
      <div style={{
        background: 'rgba(2, 132, 199, 0.08)',
        border: '1px solid rgba(2, 132, 199, 0.2)',
        borderRadius: 'var(--radius-md)',
        padding: '0.9rem',
        fontSize: '0.8rem'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 600, color: '#38bdf8', marginBottom: '0.4rem' }}>
          <Info size={14} />
          <span>Optimal Image Capture Guidance</span>
        </div>
        <ul style={{ paddingLeft: '1.25rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>
          <li>Hold phone steady approximately 10–15 cm from skin to ensure sharp focus.</li>
          <li>Ensure well-lit, natural indirect daylight without harsh flash reflections.</li>
          <li>Center the lesion cleanly within the frame. Avoid blurry or shadowy shots.</li>
        </ul>
      </div>
    </div>
  );
}
