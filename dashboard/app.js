const $ = (id) => document.getElementById(id);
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
    const [items, ticketData] = await Promise.all([request('/incidents'), request('/tickets')]);
    $('health').textContent = 'API online';
    $('incidents').innerHTML = items.length ? items.map(i => `<article class="incident"><div class="incident-top"><h3>${esc(i.cause.replaceAll('_',' '))}</h3><span class="status">${esc(i.status)}</span></div><p class="meta">Confidence ${(i.confidence*100).toFixed(0)}% · suggested action: <b>${esc(i.suggested_fix)}</b><br>Created ${esc(i.created_at)} · incident ${esc(i.id)}</p><details><summary>Evidence</summary><pre class="evidence">${esc((i.evidence||[]).join('\n'))}</pre></details>${i.status==='pending'?`<button data-approve="${esc(i.id)}">Approve suggestion</button>`:''}</article>`).join('') : '<div class="intro empty">No incidents recorded yet.</div>';
    $('tickets').innerHTML = ticketData.tickets.map(t => `<div class="ticket"><b>#${esc(t.id)} ${esc(t.title)}</b> <span class="meta">${esc(t.status)}</span></div>`).join('');
  } catch (error) { $('health').textContent = 'API unavailable'; $('incidents').innerHTML = `<p class="error">${esc(error.message)}</p>`; }
}
$('refresh').addEventListener('click', refresh);
$('incidents').addEventListener('click', async (event) => {
  const id = event.target.dataset.approve;
  if (!id) return;
  event.target.disabled = true;
  try { await request(`/incidents/${encodeURIComponent(id)}/approve`, { method: 'POST', body: JSON.stringify({ actor: $('actor').value.trim() || 'local-engineer' }) }); await refresh(); }
  catch (error) { alert(error.message); event.target.disabled = false; }
});
$('ticket-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  try { await request('/tickets', { method: 'POST', body: JSON.stringify({ title: $('ticket-title').value.trim() }) }); $('ticket-title').value = ''; await refresh(); }
  catch (error) { alert(error.message); }
});
refresh();
