document.addEventListener('DOMContentLoaded', () => {
  // =========================================================================
  // 1. Sales Chat & Lead Tracking Core
  // =========================================================================
  const chatForm = document.getElementById('chat-form');
  const userInput = document.getElementById('user-input');
  const chatBox = document.getElementById('chat-box');
  const typingIndicator = document.getElementById('typing-indicator');
  const btnNewChat = document.getElementById('btn-new-chat');
  const btnRefreshLead = document.getElementById('btn-refresh-lead');

  // Lead Card Elements
  const leadIdVal = document.getElementById('lead-id-val');
  const sessionIdVal = document.getElementById('session-id-val');
  const configVal = document.getElementById('config-val');
  const budgetVal = document.getElementById('budget-val');
  const siteVisitVal = document.getElementById('site-visit-val');
  const humanVal = document.getElementById('human-val');

  let currentLeadId = null;

  function getSessionId() {
    let sid = localStorage.getItem('northstar_session_id');
    if (!sid) {
      sid = 'session-' + Math.random().toString(36).substring(2, 9);
      localStorage.setItem('northstar_session_id', sid);
    }
    return sid;
  }

  let sessionId = getSessionId();
  if (sessionIdVal) sessionIdVal.textContent = sessionId;

  function showToast(message, type = 'info', duration = 3200) {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
      <span>${escapeHtml(message)}</span>
      <button type="button" class="toast-close" style="background:none;border:none;color:var(--text-muted);cursor:pointer;font-size:16px;line-height:1;margin-left:auto;padding:0 2px;" aria-label="Dismiss">&times;</button>
    `;

    const closeBtn = toast.querySelector('.toast-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => toast.remove());
    }

    container.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(8px)';
      toast.style.transition = 'all 0.25s ease';
      setTimeout(() => toast.remove(), 260);
    }, duration);
  }

  function renderMarkdown(rawText) {
    if (!rawText) return '';
    let text = escapeHtml(rawText);

    // Headings
    text = text.replace(/^### (.*$)/gim, '<h4>$1</h4>');
    text = text.replace(/^## (.*$)/gim, '<h4>$1</h4>');
    text = text.replace(/^# (.*$)/gim, '<h4>$1</h4>');

    // Bold
    text = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__(.*?)__/g, '<strong>$1</strong>');

    // Inline code
    text = text.replace(/`([^`]+)`/g, '<code>$1</code>');

    // Links
    text = text.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

    // Lists and paragraphs
    const lines = text.split('\n');
    let result = [];
    let inUl = false;
    let inOl = false;

    for (let line of lines) {
      const trimmed = line.trim();
      const ulMatch = trimmed.match(/^(?:•|\-|\*)\s+(.*)/);
      const olMatch = trimmed.match(/^\d+\.\s+(.*)/);

      if (ulMatch) {
        if (inOl) { result.push('</ol>'); inOl = false; }
        if (!inUl) { result.push('<ul>'); inUl = true; }
        result.push(`<li>${ulMatch[1]}</li>`);
      } else if (olMatch) {
        if (inUl) { result.push('</ul>'); inUl = false; }
        if (!inOl) { result.push('<ol>'); inOl = true; }
        result.push(`<li>${olMatch[1]}</li>`);
      } else {
        if (inUl) { result.push('</ul>'); inUl = false; }
        if (inOl) { result.push('</ol>'); inOl = false; }
        if (trimmed.length > 0) {
          if (trimmed.startsWith('<h4>') || trimmed.startsWith('<h3>') || trimmed.startsWith('<h2>')) {
            result.push(trimmed);
          } else {
            result.push(`<p>${trimmed}</p>`);
          }
        }
      }
    }

    if (inUl) result.push('</ul>');
    if (inOl) result.push('</ol>');

    return result.join('');
  }

  function appendUserMessage(text) {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message user-message';
    msgDiv.innerHTML = `
      <div class="avatar avatar-user" aria-hidden="true">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
          <circle cx="12" cy="7" r="4"></circle>
        </svg>
      </div>
      <div class="bubble"><p>${escapeHtml(text)}</p></div>
    `;
    chatBox.appendChild(msgDiv);
    scrollToBottom();
  }

  function appendAgentMessage(text, actions = []) {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message agent-message';

    let badgesHtml = '';

    if (actions && actions.length > 0) {
      actions.forEach(act => {
        if (act.result) {
          try {
            const resObj = typeof act.result === 'string' ? JSON.parse(act.result) : act.result;
            if (resObj.booking_token || resObj.booking_id) {
              const tok = resObj.booking_token || resObj.booking_id;
              const agent = resObj.assigned_agent || "Sales Executive";
              badgesHtml += `<div class="action-badge">🎟️ Token: <strong>${tok}</strong> (${resObj.date || ''} ${resObj.time || ''}) • Executive: <strong>${agent}</strong></div>`;
            }
            if (resObj.callback_id) {
              badgesHtml += `<div class="action-badge">📞 Escalation Ticket: <strong>${resObj.callback_id}</strong></div>`;
            }
            if (resObj.log_path || resObj.to) {
              badgesHtml += `<div class="action-badge">✉️ Email Notification Dispatched</div>`;
            }
          } catch (e) {}
        }
      });
    }

    const renderedBody = renderMarkdown(text);

    const alreadyBooked = Array.isArray(actions) && actions.some(act => {
      if (!act || !act.result) return false;
      try {
        const resObj = typeof act.result === 'string' ? JSON.parse(act.result) : act.result;
        return Boolean(resObj && (resObj.booking_token || resObj.booking_id));
      } catch (e) {
        return false;
      }
    });

    const asksForBookingForm = !alreadyBooked && /site visit/i.test(text || '') &&
      /(full name|email address|phone|preferred date|time slot|please provide.*name)/i.test(text || '');

    const bookingBtnHtml = asksForBookingForm ? `
          <button type="button" class="btn-msg-action btn-open-booking-inline" title="Open Site Visit Booking Form">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
              <line x1="16" y1="2" x2="16" y2="6"></line>
              <line x1="8" y1="2" x2="8" y2="6"></line>
              <line x1="3" y1="10" x2="21" y2="10"></line>
            </svg>
            <span>Open Site Visit Form</span>
          </button>` : '';

    msgDiv.innerHTML = `
      <div class="avatar avatar-brand" aria-hidden="true">
        <span class="brand-monogram">N</span>
      </div>
      <div class="bubble">
        <div class="bubble-body">${renderedBody}</div>
        ${badgesHtml}
        <div class="msg-toolbar">
          <button type="button" class="btn-msg-action btn-copy-msg" title="Copy response">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
            </svg>
            <span>Copy</span>
          </button>
          ${bookingBtnHtml}
        </div>
      </div>
    `;

    const copyBtn = msgDiv.querySelector('.btn-copy-msg');
    if (copyBtn) {
      copyBtn.addEventListener('click', () => {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(() => {
            showToast('✓ Response copied to clipboard', 'info');
          }).catch(() => {
            showToast('Could not copy to clipboard', 'error');
          });
        }
      });
    }

    const inlineBookBtn = msgDiv.querySelector('.btn-open-booking-inline');
    if (inlineBookBtn) {
      inlineBookBtn.addEventListener('click', openBookingModal);
    }

    chatBox.appendChild(msgDiv);
    scrollToBottom();

    if (asksForBookingForm) {
      setTimeout(() => {
        if (modalBooking && modalBooking.style.display !== 'flex') {
          openBookingModal();
        }
      }, 450);
    }
  }

  function scrollToBottom() {
    if (chatBox) chatBox.scrollTop = chatBox.scrollHeight;
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  async function updateLeadCard(leadId) {
    if (!leadId) return;
    try {
      const res = await fetch(`/api/lead/${leadId}`);
      if (res.ok) {
        const lead = await res.json();
        currentLeadId = lead.lead_id;
        if (leadIdVal) leadIdVal.textContent = lead.lead_id;
        if (configVal) configVal.textContent = lead.configuration || 'Not set';
        if (budgetVal) budgetVal.textContent = lead.budget || 'Not set';

        const emailVal = document.getElementById('email-val');
        const btnTriggerEmail = document.getElementById('btn-trigger-email');
        const customerEmailInput = document.getElementById('customer-email-input');
        const bookEmailInput = document.getElementById('book-email');

        if (lead.email) {
          if (emailVal) emailVal.textContent = lead.email;
          if (btnTriggerEmail) btnTriggerEmail.textContent = 'Edit';
          if (customerEmailInput && !customerEmailInput.value) {
            customerEmailInput.value = lead.email;
          }
          if (bookEmailInput && !bookEmailInput.value) {
            bookEmailInput.value = lead.email;
          }
        }
        
        if (siteVisitVal) {
          if (lead.site_visit_status === 'confirmed') {
            siteVisitVal.textContent = 'Confirmed';
            siteVisitVal.className = 'badge-status badge-confirmed';
          } else {
            siteVisitVal.textContent = lead.site_visit_status || 'None';
            siteVisitVal.className = 'badge-status badge-neutral';
          }
        }

        if (humanVal) humanVal.textContent = lead.human_requested ? 'YES' : 'No';
      }
    } catch (err) {
      console.warn("Could not fetch lead status:", err);
    }
  }

  async function sendMessage(messageText) {
    if (!messageText || !messageText.trim()) return;
    stopAudioPlayback();

    appendUserMessage(messageText);
    if (userInput) userInput.value = '';
    if (typingIndicator) typingIndicator.style.display = 'flex';

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          message: messageText
        })
      });

      if (typingIndicator) typingIndicator.style.display = 'none';

      if (!res.ok) {
        const errData = await res.json();
        appendAgentMessage(`Error: ${errData.detail || 'Could not connect to server'}`);
        return;
      }

      const data = await res.json();
      appendAgentMessage(data.message, data.actions);

      if (data.lead_id) {
        updateLeadCard(data.lead_id);
      }
    } catch (err) {
      if (typingIndicator) typingIndicator.style.display = 'none';
      appendAgentMessage("Error connecting to server. Please check your backend connection.");
    }
  }

  if (chatForm) {
    chatForm.addEventListener('submit', (e) => {
      e.preventDefault();
      sendMessage(userInput.value);
    });
  }

  document.querySelectorAll('.chip').forEach(chip => {
    chip.addEventListener('click', () => {
      const prompt = chip.getAttribute('data-prompt');
      sendMessage(prompt);
    });
  });

  if (btnNewChat) {
    btnNewChat.addEventListener('click', () => {
      stopAudioPlayback();
      sessionId = 'session-' + Math.random().toString(36).substring(2, 9);
      localStorage.setItem('northstar_session_id', sessionId);
      if (sessionIdVal) sessionIdVal.textContent = sessionId;
      if (leadIdVal) leadIdVal.textContent = 'NS-L-INITIALIZING';
      if (configVal) configVal.textContent = 'Not set';
      if (budgetVal) budgetVal.textContent = 'Not set';
      if (siteVisitVal) {
        siteVisitVal.textContent = 'None';
        siteVisitVal.className = 'badge-status badge-neutral';
      }
      if (humanVal) humanVal.textContent = 'No';

      const emailVal = document.getElementById('email-val');
      const btnTriggerEmail = document.getElementById('btn-trigger-email');
      const customerEmailInput = document.getElementById('customer-email-input');
      const emailFeedback = document.getElementById('email-feedback');
      if (emailVal) emailVal.textContent = 'Not provided';
      if (btnTriggerEmail) btnTriggerEmail.textContent = '+ Add';
      if (customerEmailInput) customerEmailInput.value = '';
      if (emailFeedback) emailFeedback.style.display = 'none';

      if (chatBox) {
        chatBox.innerHTML = `
          <div class="message agent-message">
            <div class="avatar avatar-brand" aria-hidden="true">
              <span class="brand-monogram">N</span>
            </div>
            <div class="bubble">
              <p>Welcome to <strong>Northstar Homes</strong>. I am your property sales assistant for <strong>Northstar One</strong> in Sector 79, Gurugram.</p>
              <p>Feel free to inquire about unit configurations, current pricing, floor layouts, or schedule a personalized on-site visit. How may I assist you today?</p>
            </div>
          </div>
        `;
      }
      showToast('Session reset. Ready for a new consultation.', 'info');
    });
  }

  if (btnRefreshLead) {
    btnRefreshLead.addEventListener('click', () => {
      if (currentLeadId) {
        updateLeadCard(currentLeadId);
      }
    });
  }

  // =========================================================================
  // 1B. Voice Ecosystem (STT & TTS)
  // =========================================================================
  const btnMic = document.getElementById('btn-mic');
  const voiceStatusBar = document.getElementById('voice-status-bar');
  const voiceStatusDot = document.getElementById('voice-status-dot');
  const voiceStatusText = document.getElementById('voice-status-text');
  const btnCancelVoice = document.getElementById('btn-cancel-voice');
  const btnStopAudio = document.getElementById('btn-stop-audio');

  let mediaRecorder = null;
  let audioChunks = [];
  let mediaStream = null;
  let isRecording = false;
  let isCancelled = false;
  let activeAudio = null;
  let audioCtx = null;
  let analyserNode = null;
  let levelMonitorId = null;
  let maxAudioPeak = 0;
  let audioMonitorActive = false;
  let recordingStartTime = 0;

  function stopAudioPlayback() {
    if (activeAudio) {
      try {
        activeAudio.pause();
        activeAudio.currentTime = 0;
      } catch (e) {}
      activeAudio = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch (e) {}
    }
    if (btnStopAudio) btnStopAudio.style.display = 'none';
    if (!isRecording && voiceStatusBar) {
      voiceStatusBar.style.display = 'none';
    }
  }

  function getSupportedAudioMimeType() {
    const types = [
      'audio/webm;codecs=opus',
      'audio/webm',
      'audio/ogg;codecs=opus',
      'audio/ogg',
      'audio/mp4',
      'audio/wav'
    ];
    for (const type of types) {
      if (typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(type)) {
        return type;
      }
    }
    return '';
  }

  async function startRecording() {
    // 1. Verify browser support
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      alert("Microphone recording is not supported in this browser. Please use Google Chrome, Edge, or Firefox.");
      return;
    }

    // Stop any current audio playback
    stopAudioPlayback();

    try {
      // 2. Explicit permission request ONLY upon user click
      mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true
        }
      });
    } catch (err) {
      console.warn("Microphone access denied or error:", err);
      alert("Microphone permission was denied or no microphone found. Please allow microphone access to use voice search.");
      resetVoiceUI();
      return;
    }

    // Monitor live microphone input energy to detect muted/silent mics
    maxAudioPeak = 0;
    audioMonitorActive = false;
    recordingStartTime = Date.now();
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        audioCtx = new AudioCtx();
        if (audioCtx.state === 'suspended') {
          audioCtx.resume().catch(() => {});
        }
        const source = audioCtx.createMediaStreamSource(mediaStream);
        analyserNode = audioCtx.createAnalyser();
        analyserNode.fftSize = 1024;
        source.connect(analyserNode);
        const timeData = new Uint8Array(analyserNode.fftSize);
        const waveBars = document.querySelectorAll('#voice-wave-anim span');

        const pollLevel = () => {
          if (!isRecording || !analyserNode) return;
          if (audioCtx && audioCtx.state === 'running') {
            audioMonitorActive = true;
          }
          analyserNode.getByteTimeDomainData(timeData);
          let peak = 0;
          for (let i = 0; i < timeData.length; i++) {
            const dev = Math.abs(timeData[i] - 128) / 128;
            if (dev > peak) peak = dev;
          }
          if (peak > maxAudioPeak) maxAudioPeak = peak;
          waveBars.forEach((bar, idx) => {
            const h = Math.min(16, Math.max(3, Math.round(3 + peak * 36 * (0.7 + (idx % 3) * 0.25))));
            bar.style.height = `${h}px`;
          });
          levelMonitorId = requestAnimationFrame(pollLevel);
        };
        levelMonitorId = requestAnimationFrame(pollLevel);
      }
    } catch (e) {
      console.warn("Audio level monitor unavailable:", e);
      maxAudioPeak = 1; // Do not block upload if Web Audio API unavailable
    }

    // 3. Configure MediaRecorder
    audioChunks = [];
    isCancelled = false;
    const mimeType = getSupportedAudioMimeType();
    const options = mimeType ? { mimeType } : {};

    try {
      mediaRecorder = new MediaRecorder(mediaStream, options);
    } catch (e) {
      console.warn("MediaRecorder init with options failed, fallback without options:", e);
      mediaRecorder = new MediaRecorder(mediaStream);
    }

    mediaRecorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        audioChunks.push(event.data);
      }
    };

    mediaRecorder.onstop = handleRecordingStopped;

    // 4. Start recording and update UI
    mediaRecorder.start(250);
    isRecording = true;

    if (btnMic) {
      btnMic.classList.add('recording');
      btnMic.title = 'Click to stop recording';
    }
    if (voiceStatusBar) {
      voiceStatusBar.style.display = 'flex';
      voiceStatusBar.classList.add('recording-active');
    }
    if (voiceStatusDot) {
      voiceStatusDot.className = 'voice-status-dot recording';
    }
    if (voiceStatusText) {
      voiceStatusText.textContent = 'Listening... (Speak now in English / Hindi / Hinglish)';
    }
    if (btnCancelVoice) btnCancelVoice.style.display = 'inline-block';
    if (btnStopAudio) btnStopAudio.style.display = 'none';
  }

  function releaseMediaStream() {
    if (levelMonitorId) {
      cancelAnimationFrame(levelMonitorId);
      levelMonitorId = null;
    }
    if (audioCtx) {
      try { audioCtx.close(); } catch (e) {}
      audioCtx = null;
      analyserNode = null;
    }
    if (mediaStream) {
      mediaStream.getTracks().forEach(track => track.stop());
      mediaStream = null;
    }
  }

  function stopRecording() {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      mediaRecorder.stop();
    } else {
      releaseMediaStream();
    }
  }

  function cancelRecording() {
    isCancelled = true;
    stopRecording();
    releaseMediaStream();
    resetVoiceUI();
  }

  function resetVoiceUI() {
    isRecording = false;
    if (btnMic) {
      btnMic.classList.remove('recording');
      btnMic.title = 'Click to speak (English / Hindi / Hinglish)';
      btnMic.disabled = false;
    }
    if (voiceStatusBar) {
      voiceStatusBar.style.display = 'none';
      voiceStatusBar.classList.remove('recording-active');
    }
    if (voiceStatusDot) {
      voiceStatusDot.className = 'voice-status-dot';
    }
    if (btnCancelVoice) btnCancelVoice.style.display = 'none';
    if (btnStopAudio) btnStopAudio.style.display = 'none';
  }

  async function handleRecordingStopped() {
    isRecording = false;
    releaseMediaStream();
    if (btnMic) {
      btnMic.classList.remove('recording');
      btnMic.title = 'Click to speak (English / Hindi / Hinglish)';
    }

    // If cancelled by user, discard chunks
    if (isCancelled) {
      audioChunks = [];
      resetVoiceUI();
      return;
    }

    const recordedMimeType = mediaRecorder ? mediaRecorder.mimeType : 'audio/webm';
    const cleanMimeType = (recordedMimeType || 'audio/webm').split(';')[0].trim();
    const audioBlob = new Blob(audioChunks, { type: cleanMimeType });
    const durationMs = Date.now() - recordingStartTime;

    if (audioBlob.size < 1000 || durationMs < 450) {
      console.warn("Audio recording was too short or empty:", audioBlob.size, durationMs);
      showToast('Recording too short. Click mic, speak clearly, then click again to send.', 'error');
      resetVoiceUI();
      return;
    }

    if (audioMonitorActive && maxAudioPeak < 0.004) {
      console.warn("No microphone signal detected (maxPeak):", maxAudioPeak);
      showToast('Microphone captured silence. Check your Windows mic input or mute switch.', 'error');
      resetVoiceUI();
      return;
    }

    // Transition to processing state
    if (voiceStatusBar) {
      voiceStatusBar.style.display = 'flex';
      voiceStatusBar.classList.remove('recording-active');
    }
    if (voiceStatusDot) {
      voiceStatusDot.className = 'voice-status-dot';
    }
    if (voiceStatusText) {
      voiceStatusText.textContent = 'Transcribing speech & consulting agent...';
    }
    if (btnCancelVoice) btnCancelVoice.style.display = 'none';
    if (typingIndicator) typingIndicator.style.display = 'flex';
    if (btnMic) btnMic.disabled = true;

    // Determine filename extension
    let ext = 'webm';
    if (recordedMimeType.includes('ogg')) ext = 'ogg';
    else if (recordedMimeType.includes('mp4') || recordedMimeType.includes('m4a')) ext = 'mp4';
    else if (recordedMimeType.includes('wav')) ext = 'wav';

    const formData = new FormData();
    formData.append('file', audioBlob, `voice_input.${ext}`);
    formData.append('session_id', sessionId);

    try {
      const res = await fetch('/api/voice/conversation', {
        method: 'POST',
        body: formData
      });

      if (typingIndicator) typingIndicator.style.display = 'none';
      if (btnMic) btnMic.disabled = false;

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Voice server error' }));
        appendAgentMessage(`Voice error: ${err.detail || 'Could not process audio'}`);
        resetVoiceUI();
        return;
      }

      const data = await res.json();

      // 1. Render transcribed user speech in chat
      if (data.transcript && data.transcript.trim()) {
        appendUserMessage(`🎙️ ${data.transcript}`);
      } else {
        appendUserMessage("🎙️ (Voice Message)");
      }

      // 2. Render AI Agent response in chat
      const agentMsg = data.message || data.agent_response || "";
      appendAgentMessage(agentMsg, data.actions || []);

      // 3. Update lead tracking card if applicable
      if (data.lead_id) {
        updateLeadCard(data.lead_id);
      }

      // 4. Play synthesized speech if available; fallback to browser TTS if OpenRouter HeyGen is unavailable
      if (data.audio_base64) {
        playSynthesizedAudio(data.audio_base64, 'wav');
      } else {
        if (data.tts_error || data.audio_error) {
          console.warn("TTS warning (using browser speech fallback):", data.tts_error || data.audio_error);
          showToast('HeyGen TTS quota reached — speaking with browser voice fallback.', 'info');
        }
        if (!speakBrowserFallback(agentMsg)) {
          resetVoiceUI();
        }
      }

    } catch (err) {
      console.error("Voice processing error:", err);
      if (typingIndicator) typingIndicator.style.display = 'none';
      if (btnMic) btnMic.disabled = false;
      appendAgentMessage("Network error during voice processing. Please try again or use text chat.");
      resetVoiceUI();
    }
  }

  function cleanTextForSpeech(text) {
    if (!text) return '';
    return text
      .replace(/\*\*([^*]+)\*\*/g, '$1')
      .replace(/\*([^*]+)\*/g, '$1')
      .replace(/`([^`]+)`/g, '$1')
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
      .replace(/[#~|]/g, '')
      .replace(/₹/g, 'Rupees ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function speakBrowserFallback(text) {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
      resetVoiceUI();
      return false;
    }
    const spoken = cleanTextForSpeech(text);
    if (!spoken) {
      resetVoiceUI();
      return false;
    }

    stopAudioPlayback();

    const utterance = new SpeechSynthesisUtterance(spoken);
    utterance.lang = 'en-IN';
    utterance.rate = 1.0;

    if (voiceStatusBar) voiceStatusBar.style.display = 'flex';
    if (voiceStatusDot) voiceStatusDot.className = 'voice-status-dot playing';
    if (voiceStatusText) voiceStatusText.textContent = 'Northstar Agent speaking (Browser Voice)...';
    if (btnStopAudio) btnStopAudio.style.display = 'inline-block';
    if (btnCancelVoice) btnCancelVoice.style.display = 'none';

    utterance.onend = () => stopAudioPlayback();
    utterance.onerror = () => stopAudioPlayback();

    window.speechSynthesis.speak(utterance);
    return true;
  }

  function playSynthesizedAudio(base64Data, format = 'wav') {
    stopAudioPlayback();

    const audioUrl = `data:audio/${format};base64,${base64Data}`;
    activeAudio = new Audio(audioUrl);

    if (voiceStatusBar) voiceStatusBar.style.display = 'flex';
    if (voiceStatusDot) voiceStatusDot.className = 'voice-status-dot playing';
    if (voiceStatusText) voiceStatusText.textContent = 'Northstar Agent speaking...';
    if (btnStopAudio) btnStopAudio.style.display = 'inline-block';
    if (btnCancelVoice) btnCancelVoice.style.display = 'none';

    activeAudio.onended = () => {
      stopAudioPlayback();
    };

    activeAudio.onerror = (e) => {
      console.warn("Audio playback error:", e);
      stopAudioPlayback();
    };

    activeAudio.play().catch(e => {
      console.warn("Browser autoplay policy prevented audio playback:", e);
      stopAudioPlayback();
    });
  }

  // Hook up Voice UI events
  if (btnMic) {
    btnMic.addEventListener('click', () => {
      if (isRecording) {
        stopRecording();
      } else {
        startRecording();
      }
    });
  }

  if (btnCancelVoice) {
    btnCancelVoice.addEventListener('click', cancelRecording);
  }

  if (btnStopAudio) {
    btnStopAudio.addEventListener('click', stopAudioPlayback);
  }

  // =========================================================================
  // 1C. Dedicated Customer Email Submission Modal
  // =========================================================================
  const formCustomerEmail = document.getElementById('form-customer-email');
  const customerEmailInput = document.getElementById('customer-email-input');
  const emailFeedback = document.getElementById('email-feedback');
  const emailVal = document.getElementById('email-val');
  const btnTriggerEmail = document.getElementById('btn-trigger-email');
  const modalEmailDialog = document.getElementById('modal-email-dialog');
  const btnCloseEmailDialog = document.getElementById('btn-close-email-dialog');
  const btnCancelEmailDialog = document.getElementById('btn-cancel-email-dialog');

  function isValidEmail(email) {
    return /^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$/.test(email);
  }

  function showEmailFeedback(text, type) {
    if (!emailFeedback) return;
    emailFeedback.textContent = text;
    emailFeedback.className = `feedback-msg ${type}`;
    emailFeedback.style.display = 'block';
  }

  function openEmailDialog() {
    if (!modalEmailDialog) return;
    if (emailFeedback) emailFeedback.style.display = 'none';
    const curVal = (emailVal && emailVal.textContent !== 'Not provided' && emailVal.textContent !== 'Not set') ? emailVal.textContent.trim() : '';
    if (customerEmailInput) customerEmailInput.value = curVal;
    modalEmailDialog.style.display = 'flex';
    if (customerEmailInput) customerEmailInput.focus();
  }

  function closeEmailDialog() {
    if (modalEmailDialog) modalEmailDialog.style.display = 'none';
    if (emailFeedback) emailFeedback.style.display = 'none';
  }

  if (btnTriggerEmail) btnTriggerEmail.addEventListener('click', openEmailDialog);
  if (btnCloseEmailDialog) btnCloseEmailDialog.addEventListener('click', closeEmailDialog);
  if (btnCancelEmailDialog) btnCancelEmailDialog.addEventListener('click', closeEmailDialog);

  if (formCustomerEmail) {
    formCustomerEmail.addEventListener('submit', async (e) => {
      e.preventDefault();
      const rawEmail = customerEmailInput ? customerEmailInput.value : '';
      const email = rawEmail.trim();

      if (!email) {
        showEmailFeedback('Please enter an email address.', 'error');
        return;
      }
      if (!isValidEmail(email)) {
        showEmailFeedback('Invalid format. Please use name@example.com.', 'error');
        return;
      }

      try {
        const res = await fetch('/api/lead/email', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_id: sessionId, email })
        });

        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          showEmailFeedback(errData.detail || 'Failed to save email.', 'error');
          return;
        }

        const data = await res.json();
        if (emailVal) emailVal.textContent = data.email;
        if (btnTriggerEmail) btnTriggerEmail.textContent = 'Edit';

        // Auto-fill into Booking Modal email if empty
        const bookEmailInput = document.getElementById('book-email');
        if (bookEmailInput && !bookEmailInput.value) {
          bookEmailInput.value = data.email;
        }

        closeEmailDialog();
        showToast(`✓ Confirmation email set to ${data.email}`, 'success');

        if (data.lead_id) updateLeadCard(data.lead_id);
      } catch (err) {
        showEmailFeedback('Network error. Please try again.', 'error');
      }
    });
  }

  // =========================================================================
  // 1D. Customer Site Visit Booking Modal, Calendar & Time Slot Selector
  // =========================================================================
  const btnOpenBooking = document.getElementById('btn-open-booking');
  const modalBooking = document.getElementById('modal-booking');
  const btnCloseBooking = document.getElementById('btn-close-booking');
  const btnCancelBooking = document.getElementById('btn-cancel-booking');
  const btnDoneBooking = document.getElementById('btn-done-booking');
  const formSiteVisit = document.getElementById('form-site-visit');
  const bookingSuccessView = document.getElementById('booking-success-view');
  const bookingFormAlert = document.getElementById('booking-form-alert');
  const btnSubmitBooking = document.getElementById('btn-submit-booking');

  // Form Fields
  const bookName = document.getElementById('book-name');
  const bookEmail = document.getElementById('book-email');
  const bookPhone = document.getElementById('book-phone');
  const bookConfig = document.getElementById('book-config');
  const bookNotes = document.getElementById('book-notes');
  const bookDate = document.getElementById('book-date');
  const bookTime = document.getElementById('book-time');

  // Error spans
  const errBookName = document.getElementById('err-book-name');
  const errBookEmail = document.getElementById('err-book-email');
  const errBookPhone = document.getElementById('err-book-phone');
  const errBookDate = document.getElementById('err-book-date');
  const errBookTime = document.getElementById('err-book-time');

  // Calendar Elements
  const calPrev = document.getElementById('cal-prev');
  const calNext = document.getElementById('cal-next');
  const calMonthYear = document.getElementById('cal-month-year');
  const calDays = document.getElementById('cal-days');
  const calSelectedDisplay = document.getElementById('cal-selected-display');
  const btnClearDate = document.getElementById('btn-clear-date');

  // Time Slots Container
  const slotsContainer = document.getElementById('slots-container');

  // Calendar State
  let currentCalDate = new Date();
  let selectedDate = '';
  let selectedSlot = '';

  const monthNames = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];

  function getKolkataToday() {
    try {
      const formatter = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Kolkata',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit'
      });
      return formatter.format(new Date()); // YYYY-MM-DD
    } catch (e) {
      const d = new Date();
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    }
  }

  function renderCalendar() {
    if (!calDays || !calMonthYear) return;

    const year = currentCalDate.getFullYear();
    const month = currentCalDate.getMonth();
    calMonthYear.textContent = `${monthNames[month]} ${year}`;

    calDays.innerHTML = '';

    const firstDayIndex = new Date(year, month, 1).getDay();
    const totalDays = new Date(year, month + 1, 0).getDate();
    const todayStr = getKolkataToday();

    // Leading empty filler days
    for (let i = 0; i < firstDayIndex; i++) {
      const emptyDiv = document.createElement('div');
      emptyDiv.className = 'cal-day disabled';
      calDays.appendChild(emptyDiv);
    }

    // Days in current month
    for (let day = 1; day <= totalDays; day++) {
      const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      const dayBtn = document.createElement('div');
      dayBtn.textContent = day;
      dayBtn.className = 'cal-day';

      const isPast = dateStr < todayStr;
      const isToday = dateStr === todayStr;
      const isSelected = dateStr === selectedDate;

      if (isPast) {
        dayBtn.classList.add('disabled');
        dayBtn.title = 'Past dates cannot be scheduled';
      } else {
        dayBtn.classList.add('selectable');
        if (isToday) dayBtn.classList.add('today');
        if (isSelected) dayBtn.classList.add('selected');

        dayBtn.addEventListener('click', () => {
          selectCalendarDate(dateStr);
        });
      }

      calDays.appendChild(dayBtn);
    }
  }

  function selectCalendarDate(dateStr) {
    selectedDate = dateStr;
    if (bookDate) bookDate.value = dateStr;
    if (calSelectedDisplay) calSelectedDisplay.textContent = dateStr;
    if (btnClearDate) btnClearDate.style.display = 'inline-block';
    if (errBookDate) errBookDate.textContent = '';

    // Re-render calendar to show active selection
    renderCalendar();

    // Query live available slots from backend
    loadAvailableSlots(dateStr);
  }

  function clearSelectedDate() {
    selectedDate = '';
    selectedSlot = '';
    if (bookDate) bookDate.value = '';
    if (bookTime) bookTime.value = '';
    if (calSelectedDisplay) calSelectedDisplay.textContent = 'None';
    if (btnClearDate) btnClearDate.style.display = 'none';

    renderCalendar();

    if (slotsContainer) {
      slotsContainer.innerHTML = '<div class="slots-placeholder">Please select a date on the calendar above to view available executive slots.</div>';
    }
  }

  function formatSlot12Hr(slotStr) {
    if (!slotStr) return '';
    const [h, m] = slotStr.split(':').map(Number);
    const ampm = h >= 12 ? 'PM' : 'AM';
    const h12 = h % 12 || 12;
    const endH = h + 1;
    const endAmpm = endH >= 12 ? 'PM' : 'AM';
    const endH12 = endH % 12 || 12;
    return `${String(h12).padStart(2, '0')}:${String(m).padStart(2, '0')} ${ampm} – ${String(endH12).padStart(2, '0')}:${String(m).padStart(2, '0')} ${endAmpm}`;
  }

  async function loadAvailableSlots(dateStr) {
    if (!slotsContainer) return;
    selectedSlot = '';
    if (bookTime) bookTime.value = '';

    slotsContainer.innerHTML = `<div class="slots-placeholder">⏳ Checking executive availability for ${dateStr}...</div>`;

    try {
      const res = await fetch(`/api/booking/available-slots?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) {
        slotsContainer.innerHTML = '<div class="slots-placeholder" style="color:var(--error);">Failed to load slots for this date.</div>';
        return;
      }

      const slots = await res.json();
      if (!slots || slots.length === 0) {
        slotsContainer.innerHTML = '<div class="slots-placeholder">No slots configured for this date.</div>';
        return;
      }

      slotsContainer.innerHTML = '';
      let anyAvailable = false;

      slots.forEach(s => {
        const card = document.createElement('div');
        card.className = `slot-card ${s.is_available ? 'available' : 'unavailable'}`;

        const timeLabel = formatSlot12Hr(s.slot);
        let statusBadge = '';

        if (s.is_available) {
          anyAvailable = true;
          statusBadge = `<span class="slot-status-text">● Available (${s.available_workers_count} Execs)</span>`;
          card.addEventListener('click', () => {
            // Deselect other slots
            document.querySelectorAll('.slot-card').forEach(c => c.classList.remove('selected'));
            card.classList.add('selected');
            selectedSlot = s.slot;
            if (bookTime) bookTime.value = s.slot;
            if (errBookTime) errBookTime.textContent = '';
          });
        } else {
          statusBadge = `<span class="slot-status-text">✖ Unavailable (${s.reason || 'Full'})</span>`;
        }

        card.innerHTML = `
          <span class="slot-time-text">${timeLabel}</span>
          ${statusBadge}
        `;

        slotsContainer.appendChild(card);
      });

      if (!anyAvailable) {
        const notice = document.createElement('div');
        notice.className = 'slots-placeholder';
        notice.style.color = 'var(--warning)';
        notice.textContent = `All executives are fully booked or slots have passed for ${dateStr}. Please select another date on the calendar.`;
        slotsContainer.prepend(notice);
      }

    } catch (err) {
      slotsContainer.innerHTML = '<div class="slots-placeholder" style="color:var(--error);">Network error loading slots.</div>';
    }
  }

  // Calendar Navigation
  if (calPrev) {
    calPrev.addEventListener('click', () => {
      currentCalDate.setMonth(currentCalDate.getMonth() - 1);
      renderCalendar();
    });
  }

  if (calNext) {
    calNext.addEventListener('click', () => {
      currentCalDate.setMonth(currentCalDate.getMonth() + 1);
      renderCalendar();
    });
  }

  if (btnClearDate) {
    btnClearDate.addEventListener('click', clearSelectedDate);
  }

  // Open & Close Booking Modal
  function openBookingModal() {
    if (!modalBooking) return;
    
    // Reset view
    if (formSiteVisit) formSiteVisit.style.display = 'block';
    if (bookingSuccessView) bookingSuccessView.style.display = 'none';
    if (bookingFormAlert) bookingFormAlert.style.display = 'none';

    // Clear errors
    [errBookName, errBookEmail, errBookPhone, errBookDate, errBookTime].forEach(el => {
      if (el) el.textContent = '';
    });

    // Auto-fill existing email from session if valid
    const rawEmail = emailVal ? emailVal.textContent.trim() : '';
    const existingEmail = (rawEmail && rawEmail !== 'Not set' && rawEmail !== 'Not provided' && rawEmail.includes('@')) ? rawEmail : '';
    if (bookEmail) {
      if (bookEmail.value === 'Not provided' || bookEmail.value === 'Not set') {
        bookEmail.value = '';
      }
      if (!bookEmail.value && existingEmail) {
        bookEmail.value = existingEmail;
      }
    }

    // Sync configuration preference from Lead Overview if set
    const curConfig = configVal ? configVal.textContent.trim() : '';
    if (bookConfig && ['2 BHK', '3 BHK', '4 BHK'].includes(curConfig)) {
      bookConfig.value = curConfig;
    }

    // Default calendar to today in Kolkata
    currentCalDate = new Date();
    renderCalendar();

    modalBooking.style.display = 'flex';
    setTimeout(() => {
      if (bookName && !bookName.value.trim()) {
        bookName.focus();
      } else if (bookEmail && !bookEmail.value.trim()) {
        bookEmail.focus();
      }
    }, 60);
  }

  function closeBookingModal() {
    if (modalBooking) modalBooking.style.display = 'none';
  }

  if (btnOpenBooking) {
    btnOpenBooking.addEventListener('click', openBookingModal);
  }
  if (btnCloseBooking) {
    btnCloseBooking.addEventListener('click', closeBookingModal);
  }
  if (btnCancelBooking) {
    btnCancelBooking.addEventListener('click', closeBookingModal);
  }
  if (btnDoneBooking) {
    btnDoneBooking.addEventListener('click', closeBookingModal);
  }

  // Handle Booking Form Submit
  if (formSiteVisit) {
    formSiteVisit.addEventListener('submit', async (e) => {
      e.preventDefault();

      // Clear previous alerts and errors
      if (bookingFormAlert) bookingFormAlert.style.display = 'none';
      [errBookName, errBookEmail, errBookPhone, errBookDate, errBookTime].forEach(el => {
        if (el) el.textContent = '';
      });

      let hasError = false;

      const name = bookName ? bookName.value.trim() : '';
      const email = bookEmail ? bookEmail.value.trim() : '';
      const phone = bookPhone ? bookPhone.value.trim() : '';
      const date = bookDate ? bookDate.value.trim() : '';
      const time = bookTime ? bookTime.value.trim() : '';
      const config = bookConfig ? bookConfig.value : '3 BHK';
      const notes = bookNotes ? bookNotes.value.trim() : '';

      if (!name) {
        if (errBookName) errBookName.textContent = 'Full name is required.';
        hasError = true;
      }
      if (!email) {
        if (errBookEmail) errBookEmail.textContent = 'Email address is required.';
        hasError = true;
      } else if (!isValidEmail(email)) {
        if (errBookEmail) errBookEmail.textContent = 'Please enter a valid email address.';
        hasError = true;
      }
      if (!phone) {
        if (errBookPhone) errBookPhone.textContent = '10-digit mobile number is required.';
        hasError = true;
      } else if (!/^\d{10}$/.test(phone)) {
        if (errBookPhone) errBookPhone.textContent = 'Phone number must be exactly 10 digits.';
        hasError = true;
      }
      if (!date) {
        if (errBookDate) errBookDate.textContent = 'Please select a date on the calendar.';
        hasError = true;
      }
      if (!time) {
        if (errBookTime) errBookTime.textContent = 'Please select an available 60-minute time slot.';
        hasError = true;
      }

      if (hasError) return;

      // Submit to backend
      if (btnSubmitBooking) {
        btnSubmitBooking.disabled = true;
        btnSubmitBooking.innerHTML = '<span>⏳ Booking Executive...</span>';
      }

      try {
        const res = await fetch('/api/booking/create', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            session_id: sessionId,
            name,
            email,
            phone,
            visit_date: date,
            visit_time: time,
            configuration: config
          })
        });

        if (btnSubmitBooking) {
          btnSubmitBooking.disabled = false;
          btnSubmitBooking.innerHTML = '<span>Confirm Site Visit</span>';
        }

        const data = await res.json();

        if (!data.success) {
          if (bookingFormAlert) {
            let altMsg = '';
            if (data.alternative_slots && data.alternative_slots.length > 0) {
              const alts = data.alternative_slots.map(s => `${s.date} at ${s.time}`).join(', ');
              altMsg = ` Alternative available slots: ${alts}.`;
            }
            bookingFormAlert.textContent = (data.reason || data.message || 'Could not confirm booking.') + altMsg;
            bookingFormAlert.style.display = 'block';
          }
          return;
        }

        // Show Success Screen
        document.getElementById('succ-token').textContent = data.booking_token || data.booking_id;
        document.getElementById('succ-id').textContent = data.booking_id;
        document.getElementById('succ-datetime').textContent = `${data.visit_date} from ${data.start_time} to ${data.end_time}`;
        document.getElementById('succ-agent').textContent = data.assigned_agent || 'Sales Executive';

        const succEmailStatus = document.getElementById('succ-email-status');
        if (succEmailStatus) {
          if (data.email_dispatched) {
            succEmailStatus.textContent = `✓ Confirmation & .ics invite sent to ${email}`;
            succEmailStatus.style.color = 'var(--success)';
          } else if (data.email_error) {
            succEmailStatus.textContent = `⚠️ Booking confirmed, but email notice: ${data.email_error}`;
            succEmailStatus.style.color = 'var(--warning)';
          } else {
            succEmailStatus.textContent = `Confirmation email logged for ${email}`;
          }
        }

        if (formSiteVisit) formSiteVisit.style.display = 'none';
        if (bookingSuccessView) bookingSuccessView.style.display = 'block';
        showToast(`✓ Site visit confirmed! Token: ${data.booking_token || data.booking_id}`, 'success');

        // Add confirmation to chat feed
        appendAgentMessage(
          `🎉 **Site Visit Confirmed!**\n` +
          `• **Date & Time:** ${data.visit_date} from ${data.start_time} to ${data.end_time}\n` +
          `• **Assigned Executive:** ${data.assigned_agent}\n` +
          `• **Unique Token:** \`${data.booking_token}\`\n` +
          `• **Location:** Northstar One Experience Centre, Sector 79, Gurugram.`,
          [{
            result: {
              booking_id: data.booking_id,
              booking_token: data.booking_token,
              date: data.visit_date,
              time: `${data.start_time} - ${data.end_time}`,
              assigned_agent: data.assigned_agent
            }
          }]
        );

        // Update lead intelligence sidebar
        updateLeadCard(data.lead_id || sessionId);

      } catch (err) {
        if (btnSubmitBooking) {
          btnSubmitBooking.disabled = false;
          btnSubmitBooking.innerHTML = '<span>Confirm Site Visit</span>';
        }
        if (bookingFormAlert) {
          bookingFormAlert.textContent = 'Server communication error. Please try again.';
          bookingFormAlert.style.display = 'block';
        }
      }
    });
  }

  // =========================================================================
  // 2. View Switcher & Admin Authentication
  // =========================================================================
  const btnNavChat = document.getElementById('btn-nav-chat');
  const btnNavAdmin = document.getElementById('btn-nav-admin');
  const btnHeaderAdmin = document.getElementById('btn-header-admin');
  const chatView = document.getElementById('chat-view');
  const adminView = document.getElementById('admin-view');
  const sidebarLeadCard = document.getElementById('sidebar-lead-card');
  const sidebarScenarios = document.getElementById('sidebar-scenarios');

  // Modals
  const modalLogin = document.getElementById('modal-login');
  const formLogin = document.getElementById('form-login');
  const loginError = document.getElementById('login-error');
  const btnCloseLogin = document.getElementById('btn-close-login');
  const btnCancelLogin = document.getElementById('btn-cancel-login');
  const btnAdminLogout = document.getElementById('btn-admin-logout');

  function getAdminToken() {
    return sessionStorage.getItem('northstar_admin_token');
  }

  function setAdminToken(token) {
    sessionStorage.setItem('northstar_admin_token', token);
  }

  function removeAdminToken() {
    sessionStorage.removeItem('northstar_admin_token');
  }

  function showChatView() {
    btnNavChat.classList.add('active');
    btnNavAdmin.classList.remove('active');
    chatView.style.display = 'flex';
    adminView.style.display = 'none';
    if (sidebarLeadCard) sidebarLeadCard.style.display = 'block';
    if (sidebarScenarios) sidebarScenarios.style.display = 'block';
  }

  function showAdminView() {
    const token = getAdminToken();
    if (!token) {
      showLoginModal();
      return;
    }
    btnNavChat.classList.remove('active');
    btnNavAdmin.classList.add('active');
    chatView.style.display = 'none';
    adminView.style.display = 'flex';
    if (sidebarLeadCard) sidebarLeadCard.style.display = 'none';
    if (sidebarScenarios) sidebarScenarios.style.display = 'none';
    loadAdminOverview();
  }

  function showLoginModal() {
    modalLogin.style.display = 'flex';
    loginError.style.display = 'none';
  }

  function hideLoginModal() {
    modalLogin.style.display = 'none';
  }

  if (btnNavChat) btnNavChat.addEventListener('click', showChatView);
  if (btnNavAdmin) btnNavAdmin.addEventListener('click', showAdminView);
  if (btnHeaderAdmin) btnHeaderAdmin.addEventListener('click', showAdminView);
  if (btnCloseLogin) btnCloseLogin.addEventListener('click', hideLoginModal);
  if (btnCancelLogin) btnCancelLogin.addEventListener('click', hideLoginModal);

  if (btnAdminLogout) {
    btnAdminLogout.addEventListener('click', () => {
      removeAdminToken();
      showChatView();
    });
  }

  // Handle Login submission
  if (formLogin) {
    formLogin.addEventListener('submit', async (e) => {
      e.preventDefault();
      const username = document.getElementById('login-username').value.trim();
      const password = document.getElementById('login-password').value;

      try {
        const res = await fetch('/api/admin/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username, password })
        });
        if (!res.ok) {
          const err = await res.json();
          loginError.textContent = err.detail || 'Authentication failed.';
          loginError.style.display = 'block';
          return;
        }
        const data = await res.json();
        setAdminToken(data.access_token);
        hideLoginModal();
        showAdminView();
      } catch (err) {
        loginError.textContent = 'Server connection error during login.';
        loginError.style.display = 'block';
      }
    });
  }

  // Authenticated fetch wrapper
  async function adminFetch(url, options = {}) {
    const token = getAdminToken();
    if (!token) {
      showLoginModal();
      throw new Error("Admin authentication required.");
    }
    options.headers = options.headers || {};
    options.headers['Authorization'] = `Bearer ${token}`;
    
    const res = await fetch(url, options);
    if (res.status === 401 || res.status === 403) {
      removeAdminToken();
      showLoginModal();
      throw new Error("Session expired. Please log in again.");
    }
    return res;
  }

  // =========================================================================
  // 3. Admin Sub-Tabs Management
  // =========================================================================
  const subnavBtns = document.querySelectorAll('.subnav-btn');
  const tabPanes = document.querySelectorAll('.admin-tab-pane');

  // Stage 3 Lead Conversion Intelligence Controller
  const leadIntelController = (window.NorthstarLeadIntelligence)
    ? window.NorthstarLeadIntelligence.createLeadIntelligenceController({
        adminFetch,
        escapeHtml,
        showToast,
        doc: document
      })
    : null;

  subnavBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const targetSubtab = btn.getAttribute('data-subtab');
      subnavBtns.forEach(b => b.classList.remove('active'));
      tabPanes.forEach(p => p.classList.remove('active'));

      btn.classList.add('active');
      const pane = document.getElementById(`pane-${targetSubtab}`);
      if (pane) pane.classList.add('active');

      if (targetSubtab === 'overview') loadAdminOverview();
      else if (targetSubtab === 'workers') loadWorkers();
      else if (targetSubtab === 'calendar') loadCalendar();
      else if (targetSubtab === 'leaves') loadLeaves();
      else if (targetSubtab === 'bookings') loadBookings();
      else if (targetSubtab === 'analytics') loadWorkloadAnalytics();
      else if (targetSubtab === 'lead-intelligence' && leadIntelController) leadIntelController.loadPanel();
    });
  });

  // Cached workers for dropdowns
  let cachedWorkers = [];

  // 1. Overview Loader
  async function loadAdminOverview() {
    try {
      const res = await adminFetch('/api/admin/overview');
      if (res.ok) {
        const stats = await res.json();
        document.getElementById('stat-total-workers').textContent = stats.total_workers;
        document.getElementById('stat-active-workers').textContent = stats.active_workers;
        document.getElementById('stat-leave-workers').textContent = stats.workers_on_leave;
        document.getElementById('stat-avail-today').textContent = stats.available_workers_today;
      }
    } catch (e) {
      console.warn(e);
    }
  }

  // 2. Workers Loader
  async function loadWorkers() {
    const tbody = document.getElementById('tbody-workers');
    try {
      const res = await adminFetch('/api/admin/workers');
      if (res.ok) {
        cachedWorkers = await res.json();
        if (cachedWorkers.length === 0) {
          tbody.innerHTML = `<tr><td colspan="6" class="text-center">No executives recorded.</td></tr>`;
          return;
        }
        tbody.innerHTML = cachedWorkers.map(w => `
          <tr>
            <td><strong>#${w.id}</strong></td>
            <td><strong>${escapeHtml(w.name)}</strong></td>
            <td>${escapeHtml(w.email)}</td>
            <td>${escapeHtml(w.phone)}</td>
            <td>
              <span class="badge-tag ${w.is_active ? 'badge-active' : 'badge-inactive'}">
                ${w.is_active ? 'Active' : 'Inactive'}
              </span>
            </td>
            <td>
              <button class="btn-sm btn-outline" onclick="window.editWorker(${w.id})">Edit</button>
              <button class="btn-sm btn-secondary" onclick="window.toggleWorkerStatus(${w.id}, ${!w.is_active})">
                ${w.is_active ? 'Deactivate' : 'Activate'}
              </button>
            </td>
          </tr>
        `).join('');

        populateWorkerDropdowns();
      }
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-warning">Could not load workers.</td></tr>`;
    }
  }

  function populateWorkerDropdowns() {
    const calFilter = document.getElementById('calendar-worker-filter');
    const leaveWorkerSelect = document.getElementById('leave-worker-id');
    const reassignWorkerSelect = document.getElementById('reassign-worker-id');

    if (calFilter) {
      calFilter.innerHTML = `<option value="">All Executives</option>` + cachedWorkers.map(w => `
        <option value="${w.id}">${escapeHtml(w.name)} (#${w.id})</option>
      `).join('');
    }
    if (leaveWorkerSelect) {
      leaveWorkerSelect.innerHTML = cachedWorkers.map(w => `
        <option value="${w.id}">${escapeHtml(w.name)} (${escapeHtml(w.email)})</option>
      `).join('');
    }
    if (reassignWorkerSelect) {
      reassignWorkerSelect.innerHTML = `<option value="">Auto-Assign (Least Loaded)</option>` + cachedWorkers.map(w => `
        <option value="${w.id}">${escapeHtml(w.name)} (#${w.id})</option>
      `).join('');
    }
  }

  window.toggleWorkerStatus = async function(workerId, newStatus) {
    try {
      const res = await adminFetch(`/api/admin/workers/${workerId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_active: newStatus })
      });
      if (res.ok) {
        loadWorkers();
        loadAdminOverview();
      }
    } catch (e) {
      alert("Error updating executive status.");
    }
  };

  // 3. Team Calendar Loader
  const calDatePicker = document.getElementById('calendar-date-picker');
  const calWorkerFilter = document.getElementById('calendar-worker-filter');
  const btnRefreshCalendar = document.getElementById('btn-refresh-calendar');
  const calendarTimeline = document.getElementById('calendar-timeline');

  // Set default date to today
  if (calDatePicker && !calDatePicker.value) {
    calDatePicker.value = new Date().toISOString().split('T')[0];
  }

  async function loadCalendar() {
    const selectedDate = calDatePicker.value || new Date().toISOString().split('T')[0];
    const workerFilter = calWorkerFilter.value;
    calendarTimeline.innerHTML = '<p class="text-center">Loading schedule timeline...</p>';

    try {
      // 1. Fetch available slots for the date
      const slotsRes = await fetch(`/api/booking/available-slots?date=${selectedDate}`);
      const slotsData = slotsRes.ok ? await slotsRes.json() : [];

      // 2. Fetch bookings for the date
      let bookingsUrl = `/api/admin/bookings?visit_date=${selectedDate}`;
      if (workerFilter) bookingsUrl += `&worker_id=${workerFilter}`;
      const bookRes = await adminFetch(bookingsUrl);
      const bookingsData = bookRes.ok ? await bookRes.json() : [];

      // Group bookings by slot
      const bookingsBySlot = {};
      bookingsData.forEach(b => {
        const slotKey = b.start_time || b.visit_time;
        if (!bookingsBySlot[slotKey]) bookingsBySlot[slotKey] = [];
        bookingsBySlot[slotKey].push(b);
      });

      // Render timeline
      calendarTimeline.innerHTML = slotsData.map(slot => {
        const slotBookings = bookingsBySlot[slot.slot] || [];
        const bookedHtml = slotBookings.map(b => `
          <div class="slot-pill">
            <div class="slot-pill-header">
              <strong>${escapeHtml(b.customer_name || 'Valued Client')}</strong>
              <span class="badge-tag badge-${b.status.toLowerCase()}">${b.status}</span>
            </div>
            <div>Agent: <strong>${escapeHtml(b.worker_name || 'Garry')}</strong></div>
            <div>Token: <span class="badge">${escapeHtml(b.booking_token || b.booking_id)}</span></div>
            <div style="font-size: 11px; color: var(--text-muted); margin-top: 4px;">Phone: ${escapeHtml(b.phone)}</div>
          </div>
        `).join('');

        return `
          <div class="timeline-slot">
            <div class="slot-time">${slot.slot} - ${slot.end_time}</div>
            <div class="slot-bookings">
              ${bookedHtml || '<span style="color: var(--text-muted); font-size: 13px; font-style: italic;">No appointments booked yet.</span>'}
              <div style="align-self: center; margin-left: auto; font-size: 12px; color: var(--text-muted);">
                Available Capacity: <strong style="color: var(--accent-gold);">${slot.available_workers_count}</strong>/${slot.total_active_workers} Executives
              </div>
            </div>
          </div>
        `;
      }).join('');

    } catch (e) {
      calendarTimeline.innerHTML = '<p class="text-center text-warning">Error loading calendar data.</p>';
    }
  }

  if (calDatePicker) calDatePicker.addEventListener('change', loadCalendar);
  if (calWorkerFilter) calWorkerFilter.addEventListener('change', loadCalendar);
  if (btnRefreshCalendar) btnRefreshCalendar.addEventListener('click', loadCalendar);

  // 4. Leave Management Loader
  const tbodyLeaves = document.getElementById('tbody-leaves');
  const btnOpenAddLeave = document.getElementById('btn-open-add-leave');
  const modalLeave = document.getElementById('modal-leave');
  const btnCloseLeave = document.getElementById('btn-close-leave');
  const btnCancelLeave = document.getElementById('btn-cancel-leave');
  const formLeave = document.getElementById('form-leave');

  async function loadLeaves() {
    try {
      const res = await adminFetch('/api/admin/leaves');
      if (res.ok) {
        const leaves = await res.json();
        if (leaves.length === 0) {
          tbodyLeaves.innerHTML = `<tr><td colspan="7" class="text-center">No leave requests recorded.</td></tr>`;
          return;
        }
        tbodyLeaves.innerHTML = leaves.map(l => {
          const sDate = new Date(l.start_at).toLocaleString();
          const eDate = new Date(l.end_at).toLocaleString();
          const isPending = l.status === 'pending';
          return `
            <tr>
              <td><strong>#${l.id}</strong></td>
              <td>Executive #${l.worker_id}</td>
              <td>${sDate}</td>
              <td>${eDate}</td>
              <td>${escapeHtml(l.reason || 'Not specified')}</td>
              <td><span class="badge-tag badge-${l.status}">${l.status}</span></td>
              <td>
                ${isPending ? `
                  <button class="btn-sm btn-primary" onclick="window.updateLeaveStatus(${l.id}, 'approved')">Approve</button>
                  <button class="btn-sm btn-outline" onclick="window.updateLeaveStatus(${l.id}, 'rejected')">Reject</button>
                ` : `<span style="color: var(--text-muted); font-size: 12px;">Completed</span>`}
              </td>
            </tr>
          `;
        }).join('');
      }
    } catch (e) {
      tbodyLeaves.innerHTML = `<tr><td colspan="7" class="text-center text-warning">Error loading leaves.</td></tr>`;
    }
  }

  window.updateLeaveStatus = async function(leaveId, newStatus) {
    try {
      const res = await adminFetch(`/api/admin/leave/${leaveId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus })
      });
      if (res.ok) {
        loadLeaves();
        loadAdminOverview();
      }
    } catch (e) {
      alert("Error updating leave status.");
    }
  };

  if (btnOpenAddLeave) {
    btnOpenAddLeave.addEventListener('click', () => {
      populateWorkerDropdowns();
      modalLeave.style.display = 'flex';
    });
  }
  if (btnCloseLeave) btnCloseLeave.addEventListener('click', () => modalLeave.style.display = 'none');
  if (btnCancelLeave) btnCancelLeave.addEventListener('click', () => modalLeave.style.display = 'none');

  if (formLeave) {
    formLeave.addEventListener('submit', async (e) => {
      e.preventDefault();
      const workerId = document.getElementById('leave-worker-id').value;
      const startAt = document.getElementById('leave-start').value;
      const endAt = document.getElementById('leave-end').value;
      const reason = document.getElementById('leave-reason').value;
      const status = document.getElementById('leave-status').value;

      try {
        const res = await adminFetch(`/api/admin/workers/${workerId}/leave`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            start_at: new Date(startAt).toISOString(),
            end_at: new Date(endAt).toISOString(),
            reason,
            status
          })
        });
        if (!res.ok) {
          const err = await res.json();
          alert(err.detail || "Failed to submit leave request.");
          return;
        }
        modalLeave.style.display = 'none';
        formLeave.reset();
        loadLeaves();
        loadAdminOverview();
      } catch (err) {
        alert("Error submitting leave request.");
      }
    });
  }

  // 5. Booking Management Loader
  const tbodyBookings = document.getElementById('tbody-bookings');
  const bookingSearch = document.getElementById('booking-search');
  const bookingStatusFilter = document.getElementById('booking-status-filter');
  const btnRefreshBookings = document.getElementById('btn-refresh-bookings');

  // Reassign Modal
  const modalReassign = document.getElementById('modal-reassign');
  const formReassign = document.getElementById('form-reassign');
  const btnCloseReassign = document.getElementById('btn-close-reassign');
  const btnCancelReassign = document.getElementById('btn-cancel-reassign');
  const reassignBookingIdInput = document.getElementById('reassign-booking-id');
  const reassignDesc = document.getElementById('reassign-booking-desc');

  let allBookingsCache = [];

  async function loadBookings() {
    try {
      const res = await adminFetch('/api/admin/bookings?limit=200');
      if (res.ok) {
        allBookingsCache = await res.json();
        renderBookingsTable();
      }
    } catch (e) {
      tbodyBookings.innerHTML = `<tr><td colspan="9" class="text-center text-warning">Error loading bookings.</td></tr>`;
    }
  }

  function renderBookingsTable() {
    const q = (bookingSearch ? bookingSearch.value : '').toLowerCase().trim();
    const stFilter = (bookingStatusFilter ? bookingStatusFilter.value : '');

    let filtered = allBookingsCache.filter(b => {
      if (stFilter && b.status.toLowerCase() !== stFilter.toLowerCase()) return false;
      if (q) {
        const hay = `${b.customer_name || ''} ${b.phone || ''} ${b.email || ''} ${b.booking_token || ''} ${b.booking_id || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (filtered.length === 0) {
      tbodyBookings.innerHTML = `<tr><td colspan="9" class="text-center">No bookings match the filter criteria.</td></tr>`;
      return;
    }

    tbodyBookings.innerHTML = filtered.map(b => {
      const canAction = b.status === 'confirmed' || b.status === 'rescheduled';
      return `
        <tr>
          <td><span class="badge">${escapeHtml(b.booking_token || b.booking_id)}</span></td>
          <td><code>${escapeHtml(b.booking_id)}</code></td>
          <td><strong>${escapeHtml(b.customer_name || 'Valued Client')}</strong></td>
          <td>${escapeHtml(b.phone)}<br><small style="color:var(--text-muted);">${escapeHtml(b.email || 'No email')}</small></td>
          <td>${escapeHtml(b.visit_date)}</td>
          <td>${escapeHtml(b.start_time || b.visit_time)} - ${escapeHtml(b.end_time || '')}</td>
          <td><strong style="color: var(--accent-gold);">${escapeHtml(b.worker_name || 'Garry')}</strong></td>
          <td><span class="badge-tag badge-${b.status.toLowerCase()}">${b.status}</span></td>
          <td>
            ${canAction ? `
              <button class="btn-sm btn-outline" onclick="window.openReassign('${b.booking_id}', '${escapeHtml(b.customer_name || '')}', '${b.visit_date}', '${b.start_time || b.visit_time}')">Reassign</button>
              <button class="btn-sm btn-secondary" onclick="window.cancelBooking('${b.booking_id}')">Cancel</button>
            ` : `<span style="color: var(--text-muted); font-size: 11px;">Closed</span>`}
          </td>
        </tr>
      `;
    }).join('');
  }

  if (bookingSearch) bookingSearch.addEventListener('input', renderBookingsTable);
  if (bookingStatusFilter) bookingStatusFilter.addEventListener('change', renderBookingsTable);
  if (btnRefreshBookings) btnRefreshBookings.addEventListener('click', loadBookings);

  window.openReassign = function(bookingId, customerName, date, time) {
    populateWorkerDropdowns();
    reassignBookingIdInput.value = bookingId;
    reassignDesc.textContent = `Reassigning appointment for ${customerName || 'Client'} on ${date} at ${time}.`;
    modalReassign.style.display = 'flex';
  };

  if (btnCloseReassign) btnCloseReassign.addEventListener('click', () => modalReassign.style.display = 'none');
  if (btnCancelReassign) btnCancelReassign.addEventListener('click', () => modalReassign.style.display = 'none');

  if (formReassign) {
    formReassign.addEventListener('submit', async (e) => {
      e.preventDefault();
      const bookingId = reassignBookingIdInput.value;
      const workerVal = document.getElementById('reassign-worker-id').value;
      const newWorkerId = workerVal ? parseInt(workerVal) : null;

      try {
        const res = await adminFetch(`/api/admin/bookings/${bookingId}/reassign`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ new_worker_id: newWorkerId })
        });
        if (!res.ok) {
          const err = await res.json();
          alert(err.detail || "Reassign failed.");
          return;
        }
        modalReassign.style.display = 'none';
        loadBookings();
        loadCalendar();
      } catch (err) {
        alert("Error reassigning booking.");
      }
    });
  }

  window.cancelBooking = async function(bookingId) {
    if (!confirm(`Are you sure you want to cancel booking ${bookingId}?`)) return;
    try {
      const res = await adminFetch(`/api/admin/bookings/${bookingId}/cancel`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: "Admin cancelled" })
      });
      if (res.ok) {
        loadBookings();
        loadCalendar();
      }
    } catch (e) {
      alert("Error cancelling booking.");
    }
  };

  // 6. Workload Analytics Loader
  const tbodyWorkload = document.getElementById('tbody-workload');
  const btnRefreshAnalytics = document.getElementById('btn-refresh-analytics');

  async function loadWorkloadAnalytics() {
    try {
      const res = await adminFetch('/api/admin/workload');
      if (res.ok) {
        const data = await res.json();
        const total = data.summary.total_confirmed || 1;
        tbodyWorkload.innerHTML = data.workers.map(w => {
          const share = Math.round((w.confirmed / total) * 100);
          return `
            <tr>
              <td><strong>${escapeHtml(w.worker_name)}</strong> (#${w.worker_id})</td>
              <td><span class="badge-tag ${w.is_active ? 'badge-active' : 'badge-inactive'}">${w.is_active ? 'Active' : 'Inactive'}</span></td>
              <td><strong>${w.total_bookings}</strong></td>
              <td>${w.upcoming}</td>
              <td>${w.completed}</td>
              <td>${w.cancelled}</td>
              <td>
                <div style="display: flex; align-items: center; gap: 8px;">
                  <div style="flex: 1; background: rgba(255,255,255,0.1); height: 6px; border-radius: 3px; overflow: hidden;">
                    <div style="width: ${share}%; background: var(--accent-gold); height: 100%;"></div>
                  </div>
                  <span style="font-size: 11px; min-width: 32px;">${share}%</span>
                </div>
              </td>
            </tr>
          `;
        }).join('');
      }
    } catch (e) {
      tbodyWorkload.innerHTML = `<tr><td colspan="7" class="text-center text-warning">Error loading workload data.</td></tr>`;
    }
  }

  if (btnRefreshAnalytics) btnRefreshAnalytics.addEventListener('click', loadWorkloadAnalytics);

  // Add/Edit Worker Modal Logic
  const modalWorker = document.getElementById('modal-worker');
  const btnOpenAddWorker = document.getElementById('btn-open-add-worker');
  const btnCloseWorker = document.getElementById('btn-close-worker');
  const btnCancelWorker = document.getElementById('btn-cancel-worker');
  const formWorker = document.getElementById('form-worker');
  const workerEditIdInput = document.getElementById('worker-edit-id');
  const modalWorkerTitle = document.getElementById('modal-worker-title');

  if (btnOpenAddWorker) {
    btnOpenAddWorker.addEventListener('click', () => {
      workerEditIdInput.value = '';
      modalWorkerTitle.textContent = 'Add Sales Executive';
      formWorker.reset();
      document.getElementById('worker-active').checked = true;
      modalWorker.style.display = 'flex';
    });
  }

  window.editWorker = function(workerId) {
    const worker = cachedWorkers.find(w => w.id === workerId);
    if (!worker) return;
    workerEditIdInput.value = worker.id;
    modalWorkerTitle.textContent = `Edit Executive #${worker.id}`;
    document.getElementById('worker-name').value = worker.name;
    document.getElementById('worker-email').value = worker.email;
    document.getElementById('worker-phone').value = worker.phone;
    document.getElementById('worker-active').checked = worker.is_active;
    modalWorker.style.display = 'flex';
  };

  if (btnCloseWorker) btnCloseWorker.addEventListener('click', () => modalWorker.style.display = 'none');
  if (btnCancelWorker) btnCancelWorker.addEventListener('click', () => modalWorker.style.display = 'none');

  if (formWorker) {
    formWorker.addEventListener('submit', async (e) => {
      e.preventDefault();
      const editId = workerEditIdInput.value;
      const name = document.getElementById('worker-name').value.trim();
      const email = document.getElementById('worker-email').value.trim();
      const phone = document.getElementById('worker-phone').value.trim();
      const isActive = document.getElementById('worker-active').checked;

      try {
        let res;
        if (editId) {
          res = await adminFetch(`/api/admin/workers/${editId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, phone, is_active: isActive })
          });
        } else {
          res = await adminFetch('/api/admin/workers', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, phone, is_active: isActive })
          });
        }

        if (!res.ok) {
          const err = await res.json();
          alert(err.detail || "Failed to save executive.");
          return;
        }

        modalWorker.style.display = 'none';
        formWorker.reset();
        loadWorkers();
        loadAdminOverview();
      } catch (err) {
        alert("Error saving executive.");
      }
    });
  }

  // Close modals on overlay backdrop click
  [
    document.getElementById('modal-email-dialog'),
    document.getElementById('modal-booking'),
    document.getElementById('modal-login'),
    document.getElementById('modal-worker'),
    document.getElementById('modal-leave'),
    document.getElementById('modal-reassign'),
    document.getElementById('modal-lead-intelligence')
  ].forEach(modal => {
    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) {
          modal.style.display = 'none';
        }
      });
    }
  });
});
