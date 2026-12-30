const $ = (id) => document.getElementById(id);
// Empty means same-origin, so this works on localhost, a LAN hostname, or a
// reverse-proxy URL without hard-coding 127.0.0.1 into the browser.
const api = () => $('api').value.trim().replace(/\/$/, '');
async function request(path, options = {}) {
  const response = await fetch(`${api()}${path}`, { headers: { 'Content-Type': 'application/json' }, ...options });
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  return response.json();
}
function esc(value) { return String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
async function refresh() {
  $('health').textContent = 'Loading';
  try {
    const [items, ticketData, faults] = await Promise.all([request('/incidents'), request('/tickets'), request('/debug/faults')]);
    $('health').textContent = 'API online';
    $('incidents').innerHTML = items.length ? items.map(i => `<article class="incident"><div class="incident-top"><h3>${esc(i.cause.replaceAll('_',' '))}</h3><span class="status">${esc(i.status)}</span></div><p class="meta">Confidence ${(i.confidence*100).toFixed(0)}% | suggested action: <b>${esc(i.suggested_fix)}</b><br>Created ${esc(i.created_at)} | incident ${esc(i.id)}</p><details><summary>Evidence</summary><pre class="evidence">${esc((i.evidence||[]).join('\n'))}</pre></details>${i.status==='pending'?`<button data-approve="${esc(i.id)}">Record human approval</button>`:''}<button class="secondary" data-audit="${esc(i.id)}">View audit</button><pre class="audit" id="audit-${esc(i.id)}" hidden></pre></article>`).join('') : '<div class="intro empty">No incidents recorded yet.</div>';
    $('tickets').innerHTML = ticketData.tickets.map(t => `<div class="ticket"><b>#${esc(t.id)} ${esc(t.title)}</b> <span class="meta">${esc(t.status)}</span></div>`).join('');
    $('faults').innerHTML = Object.entries(faults).map(([name, enabled]) => `<label class="toggle"><input type="checkbox" data-fault="${esc(name)}" ${enabled?'checked':''}> ${esc(name.replaceAll('_',' '))}</label>`).join('');
  } catch (error) { $('health').textContent = 'API unavailable'; $('incidents').innerHTML = `<div class="intro error"><b>Could not load app data.</b><p>${esc(error.message)}</p><p>Start OpsPilot with <code>python -m opspilot.api</code>, then reload this page. API requests use the same host and port as the dashboard unless an API URL is entered above.</p></div>`; }
}
$('refresh').addEventListener('click', refresh);
$('incidents').addEventListener('click', async (event) => {
  const id = event.target.dataset.approve;
  if (id) {
    event.target.disabled = true;
    try { await request(`/incidents/${encodeURIComponent(id)}/approve`, { method: 'POST', body: JSON.stringify({ actor: $('actor').value.trim() || 'local-engineer' }) }); await refresh(); }
    catch (error) { alert(error.message); event.target.disabled = false; }
    return;
  }
  const auditId = event.target.dataset.audit;
  if (auditId) {
    try { const rows = await request(`/incidents/${encodeURIComponent(auditId)}/audit`); const panel = $(`audit-${auditId}`); panel.textContent = JSON.stringify(rows, null, 2); panel.hidden = !panel.hidden; }
    catch (error) { alert(error.message); }
  }
});
$('faults').addEventListener('change', async (event) => {
  const fault = event.target.dataset.fault;
  if (!fault) return;
  try { await request(`/debug/faults/${encodeURIComponent(fault)}`, { method: 'POST', body: JSON.stringify({ enabled: event.target.checked }) }); }
  catch (error) { alert(error.message); event.target.checked = !event.target.checked; }
});
$('call-api').addEventListener('click', async () => {
  try { await request('/tickets'); $('fault-result').textContent = 'Ticket API call succeeded.'; }
  catch (error) { $('fault-result').textContent = `Ticket API call failed as expected: ${error.message}`; }
  await refresh();
});
$('ticket-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  try { await request('/tickets', { method: 'POST', body: JSON.stringify({ title: $('ticket-title').value.trim() }) }); $('ticket-title').value = ''; await refresh(); }
  catch (error) { alert(error.message); }
});
refresh();
