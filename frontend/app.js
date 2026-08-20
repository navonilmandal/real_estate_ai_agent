document.addEventListener('DOMContentLoaded', () => {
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

  // Session ID Management
  function getSessionId() {
    let sid = localStorage.getItem('northstar_session_id');
    if (!sid) {
      sid = 'session-' + Math.random().toString(36).substring(2, 9);
      localStorage.setItem('northstar_session_id', sid);
    }
    return sid;
  }

  let sessionId = getSessionId();
  sessionIdVal.textContent = sessionId;

  // Append user message bubble
  function appendUserMessage(text) {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message user-message';
    msgDiv.innerHTML = `
      <div class="avatar">👤</div>
      <div class="bubble"><p>${escapeHtml(text)}</p></div>
    `;
    chatBox.appendChild(msgDiv);
    scrollToBottom();
  }

  // Append agent message bubble
  function appendAgentMessage(text, actions = []) {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message agent-message';

    let formattedText = escapeHtml(text).replace(/\n/g, '<br>');
    let badgesHtml = '';

    // Render action badges if present
    if (actions && actions.length > 0) {
      actions.forEach(act => {
        if (act.result) {
          try {
            const resObj = typeof act.result === 'string' ? JSON.parse(act.result) : act.result;
            if (resObj.booking_id) {
              badgesHtml += `<div class="action-badge">🎟️ Booking Token: <strong>${resObj.booking_id}</strong> (${resObj.date} at ${resObj.time})</div>`;
            }
            if (resObj.callback_id) {
              badgesHtml += `<div class="action-badge">📞 Escalation Ticket: <strong>${resObj.callback_id}</strong></div>`;
            }
            if (resObj.log_path || resObj.to) {
              badgesHtml += `<div class="action-badge">✉️ Email Notification Sent</div>`;
            }
          } catch (e) {}
        }
      });
    }

    msgDiv.innerHTML = `
      <div class="avatar">🤖</div>
      <div class="bubble">
        <p>${formattedText}</p>
        ${badgesHtml}
      </div>
    `;
    chatBox.appendChild(msgDiv);
    scrollToBottom();
  }

  function scrollToBottom() {
    chatBox.scrollTop = chatBox.scrollHeight;
  }

  function escapeHtml(str) {
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  // Fetch lead updates
  async function updateLeadCard(leadId) {
    if (!leadId) return;
    try {
      const res = await fetch(`/api/lead/${leadId}`);
      if (res.ok) {
        const lead = await res.json();
        currentLeadId = lead.lead_id;
        leadIdVal.textContent = lead.lead_id;
        configVal.textContent = lead.configuration || 'Not set';
        budgetVal.textContent = lead.budget || 'Not set';
        
        if (lead.site_visit_status === 'confirmed') {
          siteVisitVal.textContent = 'Confirmed';
          siteVisitVal.className = 'val badge-confirmed';
        } else {
          siteVisitVal.textContent = lead.site_visit_status || 'None';
          siteVisitVal.className = 'val badge-none';
        }

        humanVal.textContent = lead.human_requested ? 'YES' : 'No';
      }
    } catch (err) {
      console.warn("Could not fetch lead status:", err);
    }
  }

  // Send message API call
  async function sendMessage(messageText) {
    if (!messageText.trim()) return;

    appendUserMessage(messageText);
    userInput.value = '';
    typingIndicator.style.display = 'flex';

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          message: messageText
        })
      });

      typingIndicator.style.display = 'none';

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
      typingIndicator.style.display = 'none';
      appendAgentMessage("Error connecting to server. Please check your backend connection.");
    }
  }

  // Event Listeners
  chatForm.addEventListener('submit', (e) => {
    e.preventDefault();
    sendMessage(userInput.value);
  });

  // Quick Chips
  document.querySelectorAll('.chip').forEach(chip => {
    chip.addEventListener('click', () => {
      const prompt = chip.getAttribute('data-prompt');
      sendMessage(prompt);
    });
  });

  // Reset Session
  btnNewChat.addEventListener('click', () => {
    sessionId = 'session-' + Math.random().toString(36).substring(2, 9);
    localStorage.setItem('northstar_session_id', sessionId);
    sessionIdVal.textContent = sessionId;
    leadIdVal.textContent = 'NS-L-NEW';
    configVal.textContent = 'Not set';
    budgetVal.textContent = 'Not set';
    siteVisitVal.textContent = 'None';
    humanVal.textContent = 'No';

    chatBox.innerHTML = `
      <div class="message agent-message">
        <div class="avatar">🤖</div>
        <div class="bubble">
          <p>Session reset! I am ready for a fresh conversation regarding <strong>Northstar One</strong>.</p>
        </div>
      </div>
    `;
  });

  btnRefreshLead.addEventListener('click', () => {
    if (currentLeadId) {
      updateLeadCard(currentLeadId);
    }
  });
});
