const $ = (id) => document.getElementById(id);
let lastUpdatedAt = null;

async function request(path, options = {}) {
  const response = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...options });
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  return response.json();
}
function esc(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
}
function incidentTitle(item) {
  const text = (item.evidence || []).join(' ').toLowerCase();
  if (item.cause === 'application_error' && text.includes('500')) {
    const rate = Number(item.metrics?.http_5xx_rate ?? item.metrics?.error_rate ?? 0);
    return text.includes('spike') || rate > 5 ? 'Ticketing API: HTTP 500 spike' : 'Ticketing API: HTTP 500 error';
  }
  if (item.cause === 'latency') return 'Ticketing API: latency spike';
  if (item.cause === 'memory_pressure') return 'Ticketing API: memory pressure';
  if (item.cause === 'deployment_regression') return 'Ticketing API: deployment regression';
  return 'Ticketing API: incident needs review';
}
function timestamp(item) {
  const value = String(item.created_at || '').replace(' ', 'T');
  const date = new Date(`${value}${value.endsWith('Z') ? '' : 'Z'}`);
  return Number.isNaN(date.valueOf()) ? null : date;
}
function relativeTime(date) {
  if (!date) return 'time unavailable';
  const seconds = Math.max(0, Math.floor((Date.now() - date.valueOf()) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} hr ago`;
  return `${Math.floor(seconds / 86400)} days ago`;
}
function evidenceLines(item) {
  const lines = ['Affected service: Ticketing API'];
  if (item.metrics?.error_rate !== undefined) lines.push(`Error rate: ${item.metrics.error_rate}%`);
  else if (item.metrics?.http_5xx_rate !== undefined) lines.push(`HTTP 5xx rate: ${item.metrics.http_5xx_rate}%`);
  else if (item.metrics?.latency_ms !== undefined) lines.push(`Observed latency: ${item.metrics.latency_ms} ms`);
  else if (item.metrics?.memory_percent !== undefined) lines.push(`Memory use: ${item.metrics.memory_percent}%`);
  const signal = (item.evidence || []).find(Boolean);
  if (signal) lines.push(`Signal: ${signal}`);
  return lines.slice(0, 3);
}
function renderIncident(item) {
  const date = timestamp(item);
  const id = String(item.id);
  const shortId = id.slice(0, 8);
  const confidence = Math.round(Number(item.confidence || 0) * 100);
  const lowConfidence = confidence < 60;
  const status = esc(item.status);
  const action = esc(item.suggested_fix);
  const evidence = evidenceLines(item).map((line) => `<li>${esc(line)}</li>`).join('');
  const exactTime = date ? date.toLocaleString() : 'Time unavailable';
  return `<article class="incident">
    <div class="incident-top"><div class="cause-wrap"><span class="cause-icon" aria-hidden="true">!</span><h3>${esc(incidentTitle(item))}</h3></div><span class="status ${status}">${status}</span></div>
    <div class="incident-summary"><span class="confidence ${lowConfidence ? 'confidence-low' : ''}">Model confidence ${confidence}%${lowConfidence ? ' · Low confidence' : ''}</span><span class="action-chip">Suggested: ${action}</span></div>
    <ul class="key-evidence">${evidence}</ul>
    <div class="incident-meta"><time title="${esc(exactTime)}">${esc(relativeTime(date))}</time><span>Incident <code>${esc(shortId)}</code><button class="copy-id" data-copy="${esc(id)}" title="Copy full incident ID" aria-label="Copy full incident ID">Copy</button></span></div>
    <details><summary>View full evidence</summary><pre class="evidence">${esc((item.evidence || []).join('\n') || 'No log evidence attached.')}</pre></details>
    <div class="incident-actions">${item.status === 'pending' ? `<button class="button button-primary" data-approve="${esc(id)}">Approve ${action}</button><button class="button secondary" data-reject="${esc(id)}">Reject</button><p class="decision-note">Approval records your decision only. No action will run.</p>` : ''}<button class="button secondary" data-audit="${esc(id)}">View audit trail</button><pre class="audit" id="audit-${esc(id)}" hidden></pre></div>
  </article>`;
}
function setNavHighlight() {
  const sections = [...document.querySelectorAll('main section[id]')];
  if (!('IntersectionObserver' in window)) return;
  const observer = new IntersectionObserver((entries) => {
    const visible = entries.filter((entry) => entry.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
    if (!visible) return;
    document.querySelectorAll('.sidebar nav a').forEach((link) => {
      const active = link.getAttribute('href') === `#${visible.target.id}`;
      link.classList.toggle('active', active);
      if (active) link.setAttribute('aria-current', 'location'); else link.removeAttribute('aria-current');
    });
  }, { rootMargin: '-90px 0px -65% 0px', threshold: [0, 0.2, 0.5] });
  sections.forEach((section) => observer.observe(section));
}
async function refresh() {
  $('health').className = 'connection';
  $('health').innerHTML = '<i></i> Checking dashboard';
  try {
    const [incidents, ticketData, faults] = await Promise.all([
      request('/incidents'), request('/tickets'), request('/debug/faults'), request('/health')
    ]);
    const pending = incidents.filter((item) => item.status === 'pending').length;
    const approved = incidents.filter((item) => item.status === 'approved').length;
    $('stat-total').textContent = incidents.length;
    $('stat-pending').textContent = pending;
    $('nav-pending').textContent = pending;
    $('stat-approved').textContent = approved;
    $('service-status').textContent = Object.values(faults).some(Boolean) ? 'Degraded' : 'Healthy';
    $('health').className = 'connection online';
    $('health').innerHTML = '<i></i> Dashboard live';
    $('incident-count').textContent = `${incidents.length} incident${incidents.length === 1 ? '' : 's'}`;
    $('incidents').innerHTML = incidents.length ? incidents.map(renderIncident).join('') : '<div class="empty-card">No incidents yet. Use the fault lab below to create a test incident.</div>';
    $('tickets').innerHTML = ticketData.tickets.length ? ticketData.tickets.map((ticket) => `<div class="ticket"><b>#${esc(ticket.id)} ${esc(ticket.title)}</b><span class="ticket-status">${esc(ticket.status.replaceAll('_', ' '))}</span></div>`).join('') : '<div class="empty-card">No tickets yet. Create one above.</div>';
    $('faults').innerHTML = Object.entries(faults).map(([name, enabled]) => `<label class="fault-toggle"><input type="checkbox" data-fault="${esc(name)}" ${enabled ? 'checked' : ''}><span>${esc(name.replaceAll('_', ' '))}</span></label>`).join('');
    lastUpdatedAt = Date.now();
    updateRefreshLabel();
  } catch (error) {
    $('health').className = 'connection offline';
    $('health').innerHTML = '<i></i> Dashboard offline';
    $('service-status').textContent = 'Unavailable';
    $('incidents').innerHTML = `<div class="error-card"><b>Could not load app data.</b><p>${esc(error.message)}</p><p>Start OpsPilot with <code>python -m opspilot.api</code>, then reload this page.</p></div>`;
  }
}
function updateRefreshLabel() {
  if (lastUpdatedAt !== null) $('updated-at').textContent = `Updated ${Math.floor((Date.now() - lastUpdatedAt) / 1000)}s ago`;
}
$('refresh').addEventListener('click', refresh);
$('incidents').addEventListener('click', async (event) => {
  const approveId = event.target.dataset.approve;
  const rejectId = event.target.dataset.reject;
  const auditId = event.target.dataset.audit;
  const copyId = event.target.dataset.copy;
  try {
    if (approveId) {
      event.target.disabled = true;
      await request(`/incidents/${encodeURIComponent(approveId)}/approve`, { method: 'POST', body: JSON.stringify({ actor: 'local-engineer' }) });
      await refresh();
    } else if (rejectId) {
      event.target.disabled = true;
      await request(`/incidents/${encodeURIComponent(rejectId)}/reject`, { method: 'POST', body: JSON.stringify({ actor: 'local-engineer' }) });
      await refresh();
    } else if (auditId) {
      const rows = await request(`/incidents/${encodeURIComponent(auditId)}/audit`);
      const panel = $(`audit-${auditId}`);
      panel.textContent = JSON.stringify(rows, null, 2);
      panel.hidden = !panel.hidden;
    } else if (copyId) {
      await navigator.clipboard.writeText(copyId);
      event.target.textContent = 'Copied';
      setTimeout(() => { if (event.target.isConnected) event.target.textContent = 'Copy'; }, 1200);
    }
  } catch (error) {
    alert(error.message);
    if (approveId || rejectId) event.target.disabled = false;
  }
});
$('faults').addEventListener('change', async (event) => {
  const fault = event.target.dataset.fault;
  if (!fault) return;
  try {
    await request(`/debug/faults/${encodeURIComponent(fault)}`, { method: 'POST', body: JSON.stringify({ enabled: event.target.checked }) });
  } catch (error) { alert(error.message); event.target.checked = !event.target.checked; }
});
$('call-api').addEventListener('click', async () => {
  const result = $('fault-result');
  result.className = 'inline-result';
  try {
    await request('/tickets');
    result.textContent = 'Request succeeded. No active fault was detected.';
  } catch (error) {
    result.className = 'inline-result fail';
    result.textContent = `Request failed as simulated: ${error.message}`;
  }
  await refresh();
});
$('ticket-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = $('ticket-title').value.trim();
  if (!title) return;
  try {
    await request('/tickets', { method: 'POST', body: JSON.stringify({ title }) });
    $('ticket-title').value = '';
    await refresh();
  } catch (error) { alert(error.message); }
});
setNavHighlight();
refresh();
setInterval(refresh, 15000);
setInterval(updateRefreshLabel, 1000);
