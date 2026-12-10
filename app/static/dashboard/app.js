// Mockdata temporária. A camada de dados pode ser substituída por chamadas à API FastAPI.
const mockData = {
  building: 'Edifício Atlântico', manager: 'Mariana Silva', date: '10 de dezembro de 2026',
  incidents: [
    { id: 'PCF-014', equipment: 'Porta corta-fogo', location: 'Piso 1 · corredor norte', description: 'Não fecha totalmente de forma automática.', reportedAt: '08 dez 2026', priority: 'Urgente' },
    { id: 'EXT-001', equipment: 'Extintor de pó ABC', location: 'Piso 1 · bloco D', description: 'Pó extintor visível na parte exterior.', reportedAt: '06 dez 2026', priority: 'Urgente' },
    { id: 'BIA-003', equipment: 'Boca de incêndio armada', location: 'Piso 0 · átrio principal', description: 'Vidro de proteção partido.', reportedAt: '04 dez 2026', priority: 'Pendente' },
  ],
  maintenance: [
    { id: 'EXT-001—012', equipment: 'Extintores · Piso 1', location: '12 equipamentos', dueDate: '15 jan 2027', daysUntil: 36 },
    { id: 'CA-001', equipment: 'Central de alarme', location: '1 equipamento', dueDate: '02 fev 2027', daysUntil: 54 },
    { id: 'PCF-001—018', equipment: 'Portas corta-fogo', location: '18 equipamentos', dueDate: '18 fev 2027', daysUntil: 70 },
  ], history: [],
};

async function getDashboardData() {
  // Integração: GET /api/v1/buildings/current/dashboard
  const response = await fetch('/api/v1/dashboard/data');
  if (!response.ok) throw new Error('Falha ao carregar dados');
  return response.json();
}

const dashboard = document.querySelector('#dashboard');
const resolution = document.querySelector('#resolution');
const toast = document.querySelector('#toast');
let data;

function safe(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}
function notify(message) {
  toast.textContent = message; toast.classList.add('show');
  window.setTimeout(() => toast.classList.remove('show'), 2500);
}

function renderDashboard() {
  dashboard.hidden = false;
  resolution.hidden = true;
  document.querySelector('#buildingName').textContent = data.building;
  document.querySelector('#today').textContent = data.date;
  document.querySelector('#profileButton').textContent = data.manager;
  const urgent = [...data.incidents].sort((a,b) => Number(b.priority === 'Urgente') - Number(a.priority === 'Urgente'));
  const busy = new Set([...urgent, ...data.maintenance].map(item => item.id));
  const healthy = (data.healthy || []).filter(item => !busy.has(item.id));
  const section = (items, tone, title, caption, action) => `<section class="equipment-section ${tone}"><div class="equipment-heading"><div><h2><span class="signal" aria-hidden="true"></span>${title} <small>${items.length}</small></h2><p>${caption}</p></div>${action && items.length ? `<button class="text-button" id="${action.id}">${action.label}</button>` : ''}</div><div class="equipment-grid">${items.map(item => `<article class="equipment-card"><div class="card-top"><code>${safe(item.id)}</code>${tone !== 'green' ? `<input type="checkbox" class="row-select" aria-label="Selecionar ${safe(item.id)}" ${tone === 'red' ? 'data-incident-select' : 'data-maint-select'}="${safe(item.id)}">` : '<span aria-hidden="true">✓</span>'}</div><h3>${safe(item.equipment)}</h3><p class="card-location">${safe(item.location)}</p><p class="card-detail">${safe(tone === 'red' ? item.description : tone === 'amber' ? 'Manutenção até ' + item.dueDate : 'Próxima manutenção: ' + item.dueDate)}</p><div class="card-bottom"><span class="state-label">${tone === 'red' ? '! Avaria pendente' : tone === 'amber' ? '◷ Manutenção próxima' : '✓ Em dia'}</span>${tone === 'red' ? `<button class="text-button" data-resolve="${safe(item.id)}">Tratar →</button>` : ''}</div></article>`).join('') || '<p class="empty">Nenhum equipamento nesta situação.</p>'}</div></section>`;
  dashboard.innerHTML = '<div class="equipment-board">' +
    section(urgent, 'red', 'Precisa de atenção', 'Avarias por resolver, por ordem de urgência.', {id:'resolveSelected', label:'Tratar selecionadas'}) +
    section(data.maintenance, 'amber', 'Planear manutenção', 'Antecedência de 2 meses para organizar a intervenção.', {id:'maintainSelected', label:'Registar selecionadas'}) +
    section(healthy, 'green', 'Tudo em dia', 'Sem intervenção necessária neste momento.') + '</div>';
  dashboard.querySelectorAll('[data-resolve]').forEach(button => button.onclick = () => openResolution([button.dataset.resolve]));
  const resolve = document.querySelector('#resolveSelected');
  if (resolve) resolve.onclick = () => openResolution([...dashboard.querySelectorAll('[data-incident-select]:checked')].map(node => node.dataset.incidentSelect));
  const maintain = document.querySelector('#maintainSelected');
  if (maintain) maintain.onclick = () => openMaintenance([...dashboard.querySelectorAll('[data-maint-select]:checked')].map(node => node.dataset.maintSelect));
}
function openResolution(ids) {
  if (!ids.length) return notify('Selecione pelo menos uma avaria.');
  const selected = data.incidents.filter((item) => ids.includes(item.id));
  dashboard.hidden = true; resolution.hidden = false;
  resolution.innerHTML = `<button class="back-link" id="back">← Voltar ao resumo</button><div class="form-card"><p class="eyebrow">REGISTO DE RESOLUÇÃO · ${selected.length} AVARIA(S)</p><h1>O que foi realizado?</h1><p class="form-intro">As informações serão associadas ${selected.length === 1 ? 'à avaria selecionada' : 'às avarias selecionadas'} e guardadas no histórico do equipamento.</p>
    <div class="selected-items">${selected.map((item) => `<div><strong>${safe(item.equipment)} · ${safe(item.id)}</strong><small>${safe(item.description)} · ${safe(item.location)}</small></div>`).join('')}</div>
    <form id="resolveForm"><label>Descrição do trabalho realizado<textarea name="work" rows="4" required placeholder="Descreva a verificação, reparação ou substituição realizada..."></textarea></label><div class="form-row"><label>Data da resolução<input name="date" type="date" value="2026-12-10" required></label><label>Responsável / empresa<input name="provider" required placeholder="Nome do técnico ou empresa"></label></div><label>Materiais ou peças substituídas <span class="optional">(opcional)</span><input name="materials" placeholder="Ex.: mola hidráulica, extintor substituído"></label><label>Anotações adicionais <span class="optional">(opcional)</span><textarea name="notes" rows="2" placeholder="Referência de documento, observações..."></textarea></label><div class="form-actions"><button class="text-button" type="button" id="cancelResolution">Cancelar</button><button class="button" type="submit">Guardar resolução</button></div></form></div>`;
  document.querySelector('#back').onclick = closeResolution;
  document.querySelector('#cancelResolution').onclick = closeResolution;
  document.querySelector('#resolveForm').onsubmit = (event) => {
    event.preventDefault(); const fields = new FormData(event.currentTarget); const resolvedAt = fields.get('date');
    selected.forEach((item) => data.history.unshift({ ...item, resolvedAt, work: fields.get('work'), provider: fields.get('provider'), materials: fields.get('materials'), notes: fields.get('notes') }));
    data.incidents = data.incidents.filter((item) => !ids.includes(item.id)); closeResolution(); notify('Resolução registada no histórico.');
  };
  window.scrollTo(0, 0);
}

function closeResolution() { resolution.hidden = true; dashboard.hidden = false; renderDashboard(); }
function openMaintenance(ids) {
  if (!ids.length) return notify('Selecione pelo menos uma manutenção.');
  const selected = data.maintenance.filter((item) => ids.includes(item.id));
  selected.forEach((item) => data.history.unshift({ equipment: item.equipment, id: item.id, location: item.location, resolvedAt: '10 dez 2026', work: 'Manutenção periódica realizada.', provider: 'A preencher', materials: '', notes: 'Registo de demonstração.' }));
  data.maintenance = data.maintenance.filter((item) => !ids.includes(item.id)); renderDashboard(); notify(`${selected.length} manutenção(ões) registada(s) no histórico.`);
}

function showHistory() {
  dashboard.hidden = false; resolution.hidden = true;
  dashboard.innerHTML = `<button class="back-link" id="backDashboard">← Voltar ao resumo</button><section class="section"><div class="section-heading"><div><h2>Histórico de avarias</h2><p>Resoluções e manutenções registadas neste edifício</p></div></div>${data.history.length ? data.history.map((item) => `<article class="record"><span class="mark done">✓</span><div class="record-copy"><strong>${safe(item.equipment)} · ${safe(item.id)}</strong><p>${safe(item.work)}</p><small>${safe(item.resolvedAt)} · ${safe(item.provider)} · ${safe(item.location)}</small>${item.materials ? `<small>Materiais: ${safe(item.materials)}</small>` : ''}</div></article>`).join('') : '<p class="empty">Ainda não há registos no histórico.</p>'}</section>`;
  document.querySelector('#backDashboard').onclick = renderDashboard;
}

document.querySelector('[data-view="dashboard"]').onclick = () => { closeResolution(); document.querySelector('#sideMenu').classList.remove('open'); };
document.querySelector('#reportButton').onclick = () => {
  const report = window.open('', '_blank');
  if (!report) return notify('Permita abrir o relatório numa nova janela.');
  const rows = [...data.incidents.map(item => ({...item, work: 'Avaria aberta: ' + item.description})), ...data.history];
  report.document.write(`<!doctype html><html lang="pt"><title>Relatório de segurança</title><style>body{font:15px Arial;max-width:900px;margin:50px auto;color:#222}article{border-bottom:1px solid #ccc;padding:18px 0}button{padding:10px}@media print{button{display:none}}</style><h1>Relatório de segurança contra incêndios</h1><h2>${safe(data.building)}</h2><p>Emitido em ${new Date().toLocaleDateString('pt-PT')}</p><button onclick="print()">Imprimir / Guardar PDF</button>${rows.map(item => `<article><h3>${safe(item.equipment)} · ${safe(item.id)}</h3><p>Localização: ${safe(item.location)}</p><p>${safe(item.work)}</p><p>${safe(item.resolvedAt || item.reportedAt || '')} · ${safe(item.provider || '')}</p><p>${safe(item.materials || '')} ${safe(item.notes || '')}</p></article>`).join('')}<h2>Manutenções previstas</h2>${data.maintenance.map(item => `<p>${safe(item.equipment)} · ${safe(item.id)} — ${safe(item.dueDate)}</p>`).join('')}</html>`);
  report.document.close();
};
document.querySelector('#historyButton').onclick = showHistory;
document.querySelector('#reportButton').onclick = () => {
  if (!data) return notify('Aguarde o carregamento dos dados.');
  if (!generateSafetyReport(data)) notify('Permita abrir o relatório numa nova janela.');
};
document.querySelector('#menuToggle').onclick = () => document.querySelector('#sideMenu').classList.toggle('open');
getDashboardData().then((result) => { data = result; renderDashboard(); }).catch(() => { dashboard.innerHTML = '<p class="load-error">Não foi possível carregar os dados.</p>'; });
