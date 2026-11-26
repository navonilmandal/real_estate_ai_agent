/**
 * Stage 3: Lead Conversion Intelligence UI Controller
 * Renders prototype propensity scores, on-demand SHAP explanations, prediction history,
 * and automotive CRM model evaluation status inside Team & Scheduling.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.NorthstarLeadIntelligence = factory();
  }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const HUMAN_FEATURE_LABELS = {
    'Rating_Hot': 'Interest Rating: Hot',
    'Rating_Warm': 'Interest Rating: Warm',
    'Rating_Cold': 'Interest Rating: Cold',
    'Rating_Missing': 'Interest Rating: Not Provided',
    'has_rating_specified': 'Interest Rating Specified',
    'LeadSource_Website': 'Intake Channel: Website Assistant',
    'LeadSource_Walk-In': 'Not an Auto Dealership Walk-In',
    'LeadSource_Phone Inquiry': 'Intake Channel: Phone Inquiry',
    'LeadSource_Third-Party Marketplace': 'Intake Channel: Third-Party Marketplace',
    'LeadSource_Social Media': 'Intake Channel: Social Media',
    'Purchase_Timeline__c_Immediately': 'Urgency: Immediate / Site Visit Intent',
    'Purchase_Timeline__c_1-3 Months': 'Urgency: 1–3 Months',
    'Purchase_Timeline__c_3-6 Months': 'Urgency: 3–6 Months',
    'Purchase_Timeline__c_Just Browsing': 'Urgency: Just Browsing',
    'timeline_urgency_ord': 'Purchase Timeline Urgency Score',
    'has_timeline_specified': 'Purchase Timeline Specified',
    'Preferred_Contact_Method__c_Phone': 'Preferred Contact: Phone Callback',
    'Preferred_Contact_Method__c_Email': 'Preferred Contact: Email',
    'Preferred_Contact_Method__c_Missing': 'Preferred Contact: Not Specified',
    'prequalified_flag': 'Financial Prequalification Flag',
    'opted_out_email_flag': 'Email Opt-Out Flag',
    'is_prequalified_urgent': 'Prequalified & Urgent Intent',
    'created_hour': 'Inquiry Hour (UTC)',
    'created_dayofweek': 'Inquiry Day of Week',
    'created_is_weekend': 'Weekend Inquiry',
    'created_month': 'Inquiry Month',
    'distance_miles': 'Distance Proxy (Median Imputed)',
    'profile_completeness_count': 'Qualification Completeness Count',
  };

  function formatFeatureLabel(rawFeature) {
    if (!rawFeature) return 'Unknown Feature';
    if (HUMAN_FEATURE_LABELS[rawFeature]) {
      return HUMAN_FEATURE_LABELS[rawFeature];
    }
    return String(rawFeature)
      .replace(/__c_/g, ': ')
      .replace(/__c/g, '')
      .replace(/_/g, ' ');
  }

  function formatScoreDisplay(scorePct, score) {
    if (typeof scorePct === 'number' && !Number.isNaN(scorePct)) {
      return `${scorePct.toFixed(1)} / 100`;
    }
    if (typeof score === 'number' && !Number.isNaN(score)) {
      return `${(score * 100).toFixed(1)} / 100`;
    }
    return 'Prediction not available';
  }

  function getExperimentalTier(scorePct) {
    if (typeof scorePct !== 'number' || Number.isNaN(scorePct)) {
      return { label: 'Unavailable', tierClass: 'li-tier-low', fillClass: 'li-fill-low' };
    }
    if (scorePct >= 65) {
      return { label: 'Experimental: High', tierClass: 'li-tier-high', fillClass: 'li-fill-high' };
    }
    if (scorePct >= 35) {
      return { label: 'Experimental: Medium', tierClass: 'li-tier-medium', fillClass: 'li-fill-medium' };
    }
    return { label: 'Experimental: Low', tierClass: 'li-tier-low', fillClass: 'li-fill-low' };
  }

  function formatTimestamp(isoStr) {
    if (!isoStr) return 'Unavailable';
    try {
      const dt = new Date(isoStr);
      if (Number.isNaN(dt.getTime())) return String(isoStr);
      return dt.toLocaleString();
    } catch (e) {
      return String(isoStr);
    }
  }

  function createLeadIntelligenceController(deps) {
    const adminFetch = deps.adminFetch;
    const escapeHtml = deps.escapeHtml || (s => String(s || '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])));
    const showToast = deps.showToast || (() => {});
    const doc = deps.doc || (typeof document !== 'undefined' ? document : null);

    const state = {
      limit: 20,
      offset: 0,
      total: 0,
      search: '',
      statusFilter: 'all',
      sortBy: 'updated_desc',
      items: [],
      isLoadingList: false,
      isLoadingModal: false,
      activeLeadId: null,
      activeLeadName: null,
      searchTimer: null,
    };

    function el(id) {
      return doc ? doc.getElementById(id) : null;
    }

    async function fetchWithTimeout(url, options = {}, timeoutMs = 12000) {
      const hasAbort = typeof AbortController !== 'undefined';
      const controller = hasAbort ? new AbortController() : null;
      const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
      try {
        const merged = controller ? Object.assign({}, options, { signal: controller.signal }) : options;
        return await adminFetch(url, merged);
      } catch (err) {
        if (err && err.name === 'AbortError') {
          throw new Error('Request timed out. Please try again.');
        }
        throw err;
      } finally {
        if (timer) clearTimeout(timer);
      }
    }

    function renderLeadRows(items) {
      const tbody = el('tbody-lead-intelligence');
      if (!tbody) return;

      if (!items || items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted">No leads match the selected filter criteria.</td></tr>`;
        return;
      }

      tbody.innerHTML = items.map(item => {
        const leadId = escapeHtml(item.lead_id);
        const leadName = escapeHtml(item.lead_name || 'Anonymous Inquiry');
        const leadStatus = escapeHtml(item.lead_status || 'Exploring');
        const execName = escapeHtml(item.assigned_executive || 'Unassigned');
        const hasPred = item.prediction_status === 'available' && typeof item.score_percentage === 'number';

        const followupHtml = item.needs_followup
          ? `<span class="li-followup-pill">Needs Follow-up</span>`
          : '';
        const configHtml = item.configuration
          ? `<span class="badge-tag badge-neutral">${escapeHtml(item.configuration)}</span>`
          : '';

        let scoreCellHtml = '';
        if (hasPred) {
          const scoreText = formatScoreDisplay(item.score_percentage, item.score);
          const pct = Math.max(0, Math.min(100, Number(item.score_percentage)));
          const tier = getExperimentalTier(pct);
          scoreCellHtml = `
            <button
              type="button"
              class="li-score-btn"
              data-action="explain"
              data-lead-id="${leadId}"
              data-lead-name="${leadName}"
              title="Click to inspect SHAP factors and prediction history"
              aria-label="Inspect prototype propensity score ${scoreText} for ${leadName}"
            >
              <div class="li-score-top">
                <span class="li-score-val">${scoreText}</span>
                <span class="li-tier-pill ${tier.tierClass}">${tier.label}</span>
              </div>
              <div class="li-score-bar-track" aria-hidden="true">
                <div class="li-score-bar-fill ${tier.fillClass}" style="width: ${pct}%;"></div>
              </div>
            </button>
          `;
        } else {
          scoreCellHtml = `<span class="li-score-unavail">Prediction not available</span>`;
        }

        const predStatusBadge = hasPred
          ? `<span class="badge-tag badge-active">Available</span>`
          : `<span class="badge-tag badge-inactive">Unavailable</span>`;
        const verText = item.model_version ? `<code>${escapeHtml(item.model_version)}</code>` : '<span class="text-muted">--</span>';
        const tsText = item.prediction_timestamp ? formatTimestamp(item.prediction_timestamp) : 'Not scored yet';

        return `
          <tr data-lead-row="${leadId}">
            <td>
              <div class="li-lead-cell">
                <strong>${leadName}</strong>
                <span class="li-lead-ref">${leadId}</span>
              </div>
            </td>
            <td>
              <div class="li-status-stack">
                <span class="badge-tag badge-neutral">${leadStatus}</span>
                ${configHtml}
                ${followupHtml}
              </div>
            </td>
            <td><strong>${execName}</strong></td>
            <td>${scoreCellHtml}</td>
            <td>
              <div style="display:flex;flex-direction:column;gap:3px;">
                <div>${predStatusBadge} ${verText}</div>
                <small style="color:var(--text-muted);">${escapeHtml(tsText)}</small>
              </div>
            </td>
            <td>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <button type="button" class="btn-sm btn-outline" data-action="refresh" data-lead-id="${leadId}">Refresh</button>
                <button type="button" class="btn-sm btn-secondary" data-action="explain" data-lead-id="${leadId}" data-lead-name="${leadName}">Details</button>
              </div>
            </td>
          </tr>
        `;
      }).join('');
    }

    function updatePaginationControls() {
      const infoEl = el('li-pagination-info');
      const prevBtn = el('btn-li-prev');
      const nextBtn = el('btn-li-next');

      if (infoEl) {
        if (state.total === 0) {
          infoEl.textContent = 'Showing 0 of 0 leads';
        } else {
          const start = state.offset + 1;
          const end = Math.min(state.offset + state.items.length, state.total);
          infoEl.textContent = `Showing ${start}–${end} of ${state.total} leads`;
        }
      }
      if (prevBtn) prevBtn.disabled = state.offset <= 0 || state.isLoadingList;
      if (nextBtn) nextBtn.disabled = (state.offset + state.limit >= state.total) || state.isLoadingList;
    }

    async function loadPredictionsList() {
      if (state.isLoadingList) return;
      state.isLoadingList = true;

      const tbody = el('tbody-lead-intelligence');
      const alertBox = el('li-list-alert');
      if (alertBox) alertBox.style.display = 'none';
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted">Loading lead propensity predictions...</td></tr>`;
      }
      updatePaginationControls();

      try {
        const params = new URLSearchParams({
          latest_only: 'true',
          status_filter: state.statusFilter,
          sort_by: state.sortBy,
          limit: String(state.limit),
          offset: String(state.offset),
        });
        if (state.search.trim()) {
          params.set('search', state.search.trim());
        }

        const res = await fetchWithTimeout(`/api/admin/leads/predictions?${params.toString()}`);
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || `Failed to load lead predictions (HTTP ${res.status}).`);
        }

        const data = await res.json();
        state.items = Array.isArray(data.items) ? data.items : [];
        state.total = typeof data.total === 'number' ? data.total : state.items.length;
        renderLeadRows(state.items);
      } catch (err) {
        state.items = [];
        state.total = 0;
        if (tbody) {
          tbody.innerHTML = `<tr><td colspan="6" class="text-center text-warning">Could not load lead intelligence records.</td></tr>`;
        }
        if (alertBox) {
          alertBox.textContent = err.message || 'Error loading lead predictions.';
          alertBox.style.display = 'block';
        }
      } finally {
        state.isLoadingList = false;
        updatePaginationControls();
      }
    }

    async function loadModelStatusAndMetrics() {
      const badgeEl = el('li-model-avail-badge');
      const unavailMsg = el('li-model-unavailable-msg');
      const metaGrid = el('li-model-meta-grid');
      const metricsGrid = el('li-metrics-grid');

      if (unavailMsg) unavailMsg.style.display = 'none';

      try {
        const statusRes = await fetchWithTimeout('/api/admin/ml/status');
        if (!statusRes.ok) {
          throw new Error(`Model status check failed (HTTP ${statusRes.status}).`);
        }
        const statusData = await statusRes.json();

        const isLoaded = Boolean(statusData.model_loaded);
        if (badgeEl) {
          badgeEl.textContent = isLoaded ? 'Prototype Model Available' : 'Model Unavailable';
          badgeEl.className = `badge-tag ${isLoaded ? 'badge-active' : 'badge-inactive'}`;
        }
        if (el('li-model-version')) el('li-model-version').textContent = statusData.active_model_version || 'Unavailable';
        if (el('li-model-dataset')) el('li-model-dataset').textContent = statusData.dataset_origin || 'Quillon Auto Group CRM';
        if (el('li-model-coverage') && statusData.feature_mapping_availability) {
          const cov = statusData.feature_mapping_availability;
          el('li-model-coverage').textContent = `${cov.available_and_valid} / ${cov.total_stage1_features} raw features`;
        }
        if (el('li-model-pred-count')) {
          el('li-model-pred-count').textContent = `${statusData.prediction_count || 0} / ${statusData.prediction_failure_count || 0}`;
        }

        if (!isLoaded) {
          if (unavailMsg) {
            unavailMsg.textContent = statusData.load_error || 'Stage 1 ML model artifacts are unavailable. Scheduling and chat remain unaffected.';
            unavailMsg.style.display = 'block';
          }
          if (metricsGrid) metricsGrid.style.display = 'none';
          return;
        }

        if (metaGrid) metaGrid.style.display = 'grid';
        if (metricsGrid) metricsGrid.style.display = 'grid';

        const metricsRes = await fetchWithTimeout('/api/admin/ml/metrics');
        if (!metricsRes.ok) {
          const err = await metricsRes.json().catch(() => ({}));
          throw new Error(err.detail || 'Evaluation metrics unavailable.');
        }
        const metricsPayload = await metricsRes.json();
        const fin = (metricsPayload.metrics && metricsPayload.metrics.final_test) || {};

        const fmt = (v) => (typeof v === 'number' ? v.toFixed(4) : '--');
        if (el('li-metric-roc')) el('li-metric-roc').textContent = fmt(fin.roc_auc);
        if (el('li-metric-pr')) el('li-metric-pr').textContent = fmt(fin.pr_auc);
        if (el('li-metric-prec')) el('li-metric-prec').textContent = fmt(fin.precision);
        if (el('li-metric-rec')) el('li-metric-rec').textContent = fmt(fin.recall);
        if (el('li-metric-f1')) el('li-metric-f1').textContent = fmt(fin.f1_score);
        if (el('li-metric-brier')) el('li-metric-brier').textContent = fmt(fin.brier_score);
      } catch (err) {
        if (badgeEl) {
          badgeEl.textContent = 'Model Service Unavailable';
          badgeEl.className = 'badge-tag badge-inactive';
        }
        if (unavailMsg) {
          unavailMsg.textContent = err.message || 'Unable to contact ML status service.';
          unavailMsg.style.display = 'block';
        }
        if (metricsGrid) metricsGrid.style.display = 'none';
      }
    }

    function renderShapList(container, items, isPositive) {
      if (!container) return;
      if (!items || items.length === 0) {
        container.innerHTML = `<div class="text-muted" style="font-size:12px;">No significant ${isPositive ? 'positive' : 'negative'} contributors returned.</div>`;
        return;
      }

      const maxAbs = Math.max(...items.map(i => Math.abs(Number(i.shap_value || 0))), 0.01);
      container.innerHTML = items.map(item => {
        const val = Number(item.shap_value || 0);
        const widthPct = Math.min(100, Math.max(8, Math.round((Math.abs(val) / maxAbs) * 100)));
        const label = escapeHtml(formatFeatureLabel(item.feature));
        const raw = escapeHtml(item.feature);
        const signed = val >= 0 ? `+${val.toFixed(4)}` : val.toFixed(4);
        const barClass = isPositive ? 'li-shap-bar-pos' : 'li-shap-bar-neg';

        return `
          <div class="li-shap-item">
            <div class="li-shap-item-head">
              <div>
                <div class="li-shap-feat-name">${label}</div>
                <div class="li-shap-feat-raw"><code>${raw}</code> (val: ${escapeHtml(String(item.feature_value))})</div>
              </div>
              <span class="li-shap-val">${signed}</span>
            </div>
            <div class="li-shap-bar-track" aria-hidden="true">
              <div class="${barClass}" style="width: ${widthPct}%;"></div>
            </div>
          </div>
        `;
      }).join('');
    }

    function renderHistoryRows(history) {
      const tbody = el('tbody-li-history');
      if (!tbody) return;
      if (!history || history.length === 0) {
        tbody.innerHTML = `<tr><td colspan="4" class="text-center text-muted">No prior predictions recorded for this lead.</td></tr>`;
        return;
      }

      tbody.innerHTML = history.map(row => `
        <tr>
          <td><strong>${formatScoreDisplay(row.score_percentage, row.score)}</strong></td>
          <td>${escapeHtml(formatTimestamp(row.prediction_timestamp))}</td>
          <td><code>${escapeHtml(row.model_version || '--')}</code></td>
          <td>
            <span class="badge-tag badge-neutral">${escapeHtml(row.prediction_source || 'unknown')}</span>
            <span class="badge-tag badge-active">${escapeHtml(row.prediction_status || 'success')}</span>
          </td>
        </tr>
      `).join('');
    }

    async function openLeadDetailsModal(leadId, leadName) {
      const modal = el('modal-lead-intelligence');
      if (!modal || state.isLoadingModal) return;

      state.activeLeadId = leadId;
      state.activeLeadName = leadName || leadId;
      state.isLoadingModal = true;

      if (el('li-modal-title')) el('li-modal-title').textContent = `Lead Intelligence — ${state.activeLeadName}`;
      if (el('li-modal-subtitle')) el('li-modal-subtitle').textContent = `Lead Reference: ${leadId} • Prototype Propensity & SHAP Analysis`;
      if (el('li-modal-score')) el('li-modal-score').textContent = 'Loading...';
      if (el('li-modal-tier')) el('li-modal-tier').style.display = 'none';
      if (el('li-modal-version')) el('li-modal-version').textContent = '--';
      if (el('li-modal-timestamp')) el('li-modal-timestamp').textContent = '--';
      if (el('li-modal-source')) el('li-modal-source').textContent = '--';

      const shapStatus = el('li-shap-status');
      const shapCols = el('li-shap-columns');
      const crossBadge = el('li-cross-domain-badge');
      const histStatus = el('li-history-status');

      if (shapStatus) {
        shapStatus.textContent = 'Computing on-demand SHAP explanation...';
        shapStatus.style.display = 'block';
      }
      if (shapCols) shapCols.style.display = 'none';
      if (crossBadge) crossBadge.style.display = 'none';
      if (histStatus) histStatus.style.display = 'none';
      if (el('tbody-li-history')) {
        el('tbody-li-history').innerHTML = `<tr><td colspan="4" class="text-center text-muted">Loading prediction history...</td></tr>`;
      }

      modal.style.display = 'flex';

      try {
        // Fetch prediction, SHAP explanation, and history cleanly
        const [predResult, expResult, histResult] = await Promise.allSettled([
          fetchWithTimeout(`/api/admin/leads/${encodeURIComponent(leadId)}/prediction`),
          fetchWithTimeout(`/api/admin/leads/${encodeURIComponent(leadId)}/prediction/explain?top_k=6`),
          fetchWithTimeout(`/api/admin/leads/${encodeURIComponent(leadId)}/prediction/history?limit=50&offset=0`),
        ]);

        // 1. Overview
        if (predResult.status === 'fulfilled' && predResult.value.ok) {
          const pred = await predResult.value.json();
          if (el('li-modal-score')) el('li-modal-score').textContent = formatScoreDisplay(pred.score_percentage, pred.score);
          const tier = getExperimentalTier(pred.score_percentage);
          const tierEl = el('li-modal-tier');
          if (tierEl) {
            tierEl.textContent = tier.label;
            tierEl.className = `li-tier-pill ${tier.tierClass}`;
            tierEl.style.display = 'inline-block';
          }
          if (el('li-modal-version')) el('li-modal-version').textContent = pred.model_version || '--';
          if (el('li-modal-timestamp')) el('li-modal-timestamp').textContent = formatTimestamp(pred.prediction_timestamp);
          if (el('li-modal-source')) {
            el('li-modal-source').textContent = `${pred.prediction_source || 'unknown'} (${pred.prediction_status || 'success'})`;
          }
        } else {
          if (el('li-modal-score')) el('li-modal-score').textContent = 'Prediction not available';
        }

        // 2. SHAP Explanation
        if (expResult.status === 'fulfilled' && expResult.value.ok) {
          const exp = await expResult.value.json();
          if (crossBadge) {
            crossBadge.style.display = exp.explanation_validity === 'limited_cross_domain' ? 'inline-block' : 'none';
          }
          if (shapStatus) shapStatus.style.display = 'none';
          if (shapCols) shapCols.style.display = 'grid';
          renderShapList(el('li-shap-positive'), exp.top_positive_factors || [], true);
          renderShapList(el('li-shap-negative'), exp.top_negative_factors || [], false);
        } else {
          let errMsg = 'SHAP explanation is currently unavailable for this lead.';
          if (expResult.status === 'fulfilled') {
            const errBody = await expResult.value.json().catch(() => ({}));
            if (errBody.detail) errMsg = errBody.detail;
          } else if (expResult.reason && expResult.reason.message) {
            errMsg = expResult.reason.message;
          }
          if (shapStatus) {
            shapStatus.textContent = errMsg;
            shapStatus.style.display = 'block';
          }
          if (shapCols) shapCols.style.display = 'none';
        }

        // 3. History
        if (histResult.status === 'fulfilled' && histResult.value.ok) {
          const histPayload = await histResult.value.json();
          renderHistoryRows(histPayload.history || []);
        } else {
          if (histStatus) {
            histStatus.textContent = 'Could not load prediction history.';
            histStatus.style.display = 'block';
          }
          if (el('tbody-li-history')) {
            el('tbody-li-history').innerHTML = `<tr><td colspan="4" class="text-center text-warning">History unavailable.</td></tr>`;
          }
        }
      } finally {
        state.isLoadingModal = false;
      }
    }

    async function refreshLeadPrediction(leadId, triggerBtn) {
      if (!leadId) return;
      const origText = triggerBtn ? triggerBtn.textContent : '';
      if (triggerBtn) {
        triggerBtn.disabled = true;
        triggerBtn.textContent = 'Refreshing...';
      }

      try {
        const res = await fetchWithTimeout(`/api/admin/leads/${encodeURIComponent(leadId)}/prediction/refresh`, {
          method: 'POST',
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || `Refresh failed (HTTP ${res.status}).`);
        }

        const refreshed = await res.json();
        showToast(`✓ Prototype score refreshed: ${formatScoreDisplay(refreshed.score_percentage, refreshed.score)}`, 'success');

        await loadPanel();
        const modal = el('modal-lead-intelligence');
        if (modal && modal.style.display === 'flex' && state.activeLeadId === leadId) {
          await openLeadDetailsModal(leadId, state.activeLeadName);
        }
      } catch (err) {
        showToast(err.message || 'Could not refresh lead prediction.', 'error');
      } finally {
        if (triggerBtn) {
          triggerBtn.disabled = false;
          triggerBtn.textContent = origText || 'Refresh';
        }
      }
    }

    async function loadPanel() {
      await Promise.all([loadPredictionsList(), loadModelStatusAndMetrics()]);
    }

    function bindEvents() {
      const searchInput = el('li-search-input');
      const statusSel = el('li-status-filter');
      const sortSel = el('li-sort-by');
      const refreshBtn = el('btn-refresh-lead-intel');
      const prevBtn = el('btn-li-prev');
      const nextBtn = el('btn-li-next');
      const tbody = el('tbody-lead-intelligence');
      const closeModalBtn = el('btn-close-li-modal');
      const modalRefreshBtn = el('btn-li-modal-refresh');
      const modal = el('modal-lead-intelligence');

      if (searchInput) {
        searchInput.addEventListener('input', () => {
          if (state.searchTimer) clearTimeout(state.searchTimer);
          state.searchTimer = setTimeout(() => {
            state.search = searchInput.value;
            state.offset = 0;
            loadPredictionsList();
          }, 250);
        });
      }

      if (statusSel) {
        statusSel.addEventListener('change', () => {
          state.statusFilter = statusSel.value || 'all';
          state.offset = 0;
          loadPredictionsList();
        });
      }

      if (sortSel) {
        sortSel.addEventListener('change', () => {
          state.sortBy = sortSel.value || 'updated_desc';
          state.offset = 0;
          loadPredictionsList();
        });
      }

      if (refreshBtn) {
        refreshBtn.addEventListener('click', loadPanel);
      }

      if (prevBtn) {
        prevBtn.addEventListener('click', () => {
          if (state.offset >= state.limit) {
            state.offset -= state.limit;
            loadPredictionsList();
          }
        });
      }

      if (nextBtn) {
        nextBtn.addEventListener('click', () => {
          if (state.offset + state.limit < state.total) {
            state.offset += state.limit;
            loadPredictionsList();
          }
        });
      }

      if (tbody) {
        tbody.addEventListener('click', (e) => {
          const btn = e.target.closest ? e.target.closest('button[data-action]') : null;
          if (!btn) return;
          const action = btn.getAttribute('data-action');
          const leadId = btn.getAttribute('data-lead-id');
          const leadName = btn.getAttribute('data-lead-name');
          if (action === 'explain' && leadId) {
            openLeadDetailsModal(leadId, leadName);
          } else if (action === 'refresh' && leadId) {
            refreshLeadPrediction(leadId, btn);
          }
        });
      }

      if (closeModalBtn && modal) {
        closeModalBtn.addEventListener('click', () => {
          modal.style.display = 'none';
        });
      }

      if (modalRefreshBtn) {
        modalRefreshBtn.addEventListener('click', () => {
          if (state.activeLeadId) {
            refreshLeadPrediction(state.activeLeadId, modalRefreshBtn);
          }
        });
      }

      if (doc) {
        doc.addEventListener('keydown', (e) => {
          if (e.key === 'Escape' && modal && modal.style.display === 'flex') {
            modal.style.display = 'none';
          }
        });
      }
    }

    bindEvents();

    return {
      state,
      loadPanel,
      loadPredictionsList,
      loadModelStatusAndMetrics,
      openLeadDetailsModal,
      refreshLeadPrediction,
      formatFeatureLabel,
      formatScoreDisplay,
    };
  }

  return {
    createLeadIntelligenceController,
    formatFeatureLabel,
    formatScoreDisplay,
    getExperimentalTier,
  };
}));
