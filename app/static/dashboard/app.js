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
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}
function notify(message) {
  toast.textContent = message; toast.classList.add('show');
  window.setTimeout(() => toast.classList.remove('show'), 2800);
}

function renderDashboard() {
  dashboard.hidden = false;
  resolution.hidden = true;
  document.querySelector('#buildingName').textContent = data.building;
  document.querySelector('#today').textContent = data.date;
  document.querySelector('#profileButton').textContent = data.manager;
  const urgent = [...data.incidents].sort((a, b) => Number(b.priority === 'Urgente') - Number(a.priority === 'Urgente'));
  const busy = new Set([...urgent, ...data.maintenance].map(item => item.id));
  const healthy = (data.healthy || []).filter(item => !busy.has(item.id));
  const section = (items, tone, title, caption, action) => `<section class="equipment-section ${tone}"><div class="equipment-heading"><div><h2><span class="signal" aria-hidden="true"></span>${title} <small>${items.length}</small></h2><p>${caption}</p></div>${action && items.length ? `<button class="text-button" id="${action.id}">${action.label}</button>` : ''}</div><div class="equipment-grid">${items.map(item => `<article class="equipment-card"><div class="card-top"><code>${safe(item.id)}</code>${tone !== 'green' ? `<input type="checkbox" class="row-select" aria-label="Selecionar ${safe(item.id)}" ${tone === 'red' ? 'data-incident-select' : 'data-maint-select'}="${safe(item.id)}">` : '<span aria-hidden="true">✓</span>'}</div><h3>${safe(item.equipment)}</h3><p class="card-location">${safe(item.location)}</p><p class="card-detail">${safe(tone === 'red' ? item.description : tone === 'amber' ? 'Manutenção até ' + item.dueDate : 'Próxima manutenção: ' + item.dueDate)}</p><div class="card-bottom"><span class="state-label">${tone === 'red' ? '! Avaria pendente' : tone === 'amber' ? '◷ Manutenção próxima' : '✓ Em dia'}</span>${tone === 'red' ? `<button class="text-button" data-resolve="${safe(item.id)}">Tratar →</button>` : tone === 'amber' ? `<button class="text-button" data-maintain="${safe(item.id)}">Registar →</button>` : ''}</div></article>`).join('') || '<p class="empty">Nenhum equipamento nesta situação.</p>'}</div></section>`;
  dashboard.innerHTML = '<div class="equipment-board">' +
    section(urgent, 'red', 'Precisa de atenção', 'Avarias por resolver, por ordem de urgência.', { id: 'resolveSelected', label: 'Tratar selecionadas' }) +
    section(data.maintenance, 'amber', 'Planear manutenção', 'Antecedência de 2 meses para organizar a intervenção.', { id: 'maintainSelected', label: 'Registar selecionadas' }) +
    section(healthy, 'green', 'Tudo em dia', 'Sem intervenção necessária neste momento.') + '</div>';
  dashboard.querySelectorAll('[data-resolve]').forEach(button => button.onclick = () => openResolution([button.dataset.resolve]));
  dashboard.querySelectorAll('[data-maintain]').forEach(button => button.onclick = () => openMaintenance([button.dataset.maintain]));
  const resolve = document.querySelector('#resolveSelected');
  if (resolve) resolve.onclick = () => openResolution([...dashboard.querySelectorAll('[data-incident-select]:checked')].map(node => node.dataset.incidentSelect));
  const maintain = document.querySelector('#maintainSelected');
  if (maintain) maintain.onclick = () => openMaintenance([...dashboard.querySelectorAll('[data-maint-select]:checked')].map(node => node.dataset.maintSelect));
}

async function fetchArchivedDocsSafe() {
  try {
    const res = await fetch('/api/v1/documents');
    if (!res.ok) return [];
    const list = await res.json();
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

async function uploadMandatoryDocument({ file, documentType, title, issuedAt, issuer, reference, equipmentCodes, summary }) {
  const payload = new FormData();
  payload.append('metadata', JSON.stringify({
    title,
    document_type: documentType,
    issued_at: issuedAt,
    issuer,
    reference: reference || '',
    equipment_codes: equipmentCodes,
    summary,
  }));
  payload.append('file', file);
  const response = await fetch('/api/v1/documents', { method: 'POST', body: payload });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error?.message || `Falha ao guardar ${title}.`);
  return result;
}

async function openInterventionForm(ids, mode) {
  const isIncident = mode === 'incident';
  if (!ids.length) {
    return notify(isIncident ? 'Selecione pelo menos uma avaria.' : 'Selecione pelo menos uma manutenção.');
  }
  const sourceList = isIncident ? data.incidents : data.maintenance;
  const selected = sourceList.filter((item) => ids.includes(item.id));
  if (!selected.length) return;

  const archivedDocs = await fetchArchivedDocsSafe();
  const techReports = archivedDocs.filter((d) => d.document_type === 'TECHNICAL_REPORT');
  const respTerms = archivedDocs.filter((d) => d.document_type === 'RESPONSIBILITY_TERM');
  const todayIso = new Date().toISOString().slice(0, 10);

  dashboard.hidden = true;
  resolution.hidden = false;
  resolution.innerHTML = `
    <button class="back-link" id="back">← Voltar ao resumo</button>
    <div class="form-card">
      <p class="eyebrow">${isIncident ? 'REGISTO DE RESOLUÇÃO (RS 3 → RS 5)' : 'REGISTO DE MANUTENÇÃO DE ROTINA (RS 5)'} · ${selected.length} ITEM(S)</p>
      <h1>${isIncident ? 'Registar resolução e documentos obrigatórios' : 'Registar manutenção e documentos obrigatórios'}</h1>
      <p class="form-intro">
        Para conformidade SCIE, toda a manutenção (de rotina ou corretiva) exige o <strong>Laudo Técnico / Relatório de Manutenção</strong> e a <strong>Declaração / Termo de Responsabilidade</strong> arquivados.
      </p>
      <div class="selected-items">
        ${selected.map((item) => `<div><strong>${safe(item.equipment)} · ${safe(item.id)}</strong><small>${safe(item.description || ('Manutenção prevista até ' + item.dueDate))} · ${safe(item.location)}</small></div>`).join('')}
      </div>
      <div id="resolveError" class="form-error-inline" hidden role="alert"></div>
      <form id="resolveForm">
        <div class="mandatory-docs-block">
          <div class="mandatory-docs-title">
            <span>Documentos obrigatórios da intervenção</span>
            <span class="mandatory-badge">Obrigatório p/ inspeção</span>
          </div>

          <div class="doc-requirement-card">
            <strong>1. Laudo Técnico / Relatório de Manutenção *</strong>
            <small>Ao anexar um PDF ou imagem, o sistema extrai automaticamente sugestões para os campos abaixo.</small>
            <input type="file" name="technical_report_file" id="techReportFile" accept="application/pdf,image/jpeg,image/png,image/webp" />
            <small id="techExtractStatus" role="status"></small>
            ${techReports.length ? `
              <span class="doc-or-divider">ou selecionar laudo já arquivado</span>
              <select name="existing_technical_report_id">
                <option value="">— Selecionar laudo existente —</option>
                ${techReports.map((doc) => `<option value="${safe(doc.id)}">${safe(doc.title)} (${safe(doc.reference || doc.issued_at || doc.file_name)})</option>`).join('')}
              </select>
            ` : '<input type="hidden" name="existing_technical_report_id" value="" />'}
          </div>

          <div class="doc-requirement-card">
            <strong>2. Declaração / Termo de Responsabilidade *</strong>
            <small>Declaração assinada pela empresa/técnico responsável pelos equipamentos intervencionados.</small>
            <input type="file" name="responsibility_term_file" id="respTermFile" accept="application/pdf,image/jpeg,image/png,image/webp" />
            ${respTerms.length ? `
              <span class="doc-or-divider">ou selecionar declaração já arquivada</span>
              <select name="existing_responsibility_term_id">
                <option value="">— Selecionar termo existente —</option>
                ${respTerms.map((doc) => `<option value="${safe(doc.id)}">${safe(doc.title)} (${safe(doc.reference || doc.issued_at || doc.file_name)})</option>`).join('')}
              </select>
            ` : '<input type="hidden" name="existing_responsibility_term_id" value="" />'}
          </div>
        </div>

        <label>Descrição do trabalho realizado
          <textarea name="work" rows="4" required placeholder="Descreva a verificação, reparação, recarga ou substituição realizada..."></textarea>
        </label>
        <div class="form-row">
          <label>Data da intervenção
            <input name="date" type="date" value="${todayIso}" max="${todayIso}" required>
          </label>
          <label>Responsável / empresa executora
            <input name="provider" required placeholder="Nome do técnico ou empresa certificada">
          </label>
        </div>
        <div class="form-row">
          <label>Ref. do laudo / relatório <span class="optional">(opcional)</span>
            <input name="reference" placeholder="Ex.: LAUDO-2026-102">
          </label>
          <label>Materiais ou peças substituídas <span class="optional">(opcional)</span>
            <input name="materials" placeholder="Ex.: lacre, mola hidráulica, extintor substituído">
          </label>
        </div>
        <label>Observações adicionais <span class="optional">(opcional)</span>
          <textarea name="notes" rows="2" placeholder="Notas complementares para o registo RS 5..."></textarea>
        </label>
        <div class="form-actions">
          <button class="text-button" type="button" id="cancelResolution">Cancelar</button>
          <button class="button" type="submit" id="saveResolutionBtn">Guardar manutenção e documentos</button>
        </div>
      </form>
    </div>`;

  document.querySelector('#back').onclick = closeResolution;
  document.querySelector('#cancelResolution').onclick = closeResolution;

  // Sugestão automática via parser de PDF já existente ao selecionar o Laudo Técnico
  const resolveForm = document.querySelector('#resolveForm');
  const techReportFileInput = document.querySelector('#techReportFile');
  const techExtractStatus = document.querySelector('#techExtractStatus');
  if (techReportFileInput) {
    techReportFileInput.addEventListener('change', async () => {
      const file = techReportFileInput.files && techReportFileInput.files[0];
      if (!file) {
        techExtractStatus.textContent = '';
        return;
      }
      techExtractStatus.textContent = 'A ler o laudo para sugerir campos…';
      try {
        const fd = new FormData();
        fd.append('file', file);
        const res = await fetch('/api/v1/documents/extract', { method: 'POST', body: fd });
        if (!res.ok) throw new Error('Preencha os campos manualmente.');
        const suggested = await res.json();
        if (suggested.summary && !resolveForm.elements.work.value.trim()) {
          resolveForm.elements.work.value = suggested.summary;
        }
        if (suggested.issuer && !resolveForm.elements.provider.value.trim()) {
          resolveForm.elements.provider.value = suggested.issuer;
        }
        if (suggested.issued_at) {
          resolveForm.elements.date.value = suggested.issued_at;
        }
        if (suggested.reference && !resolveForm.elements.reference.value.trim()) {
          resolveForm.elements.reference.value = suggested.reference;
        }
        techExtractStatus.textContent = 'Sugestões preenchidas a partir do laudo. Reveja antes de guardar.';
      } catch {
        techExtractStatus.textContent = 'Laudo anexado. Preencha ou reveja os campos abaixo.';
      }
    });
  }

  resolveForm.onsubmit = async (event) => {
    event.preventDefault();
    const errorEl = document.querySelector('#resolveError');
    const saveBtn = document.querySelector('#saveResolutionBtn');
    errorEl.hidden = true;

    const fields = new FormData(event.currentTarget);
    const techFile = fields.get('technical_report_file');
    const existingTechId = String(fields.get('existing_technical_report_id') || '').trim();
    const termFile = fields.get('responsibility_term_file');
    const existingTermId = String(fields.get('existing_responsibility_term_id') || '').trim();

    const hasTechReport = (techFile && techFile.size > 0) || Boolean(existingTechId);
    const hasRespTerm = (termFile && termFile.size > 0) || Boolean(existingTermId);

    if (!hasTechReport || !hasRespTerm) {
      const missing = [];
      if (!hasTechReport) missing.push('Laudo Técnico / Relatório de Manutenção');
      if (!hasRespTerm) missing.push('Declaração / Termo de Responsabilidade');
      errorEl.textContent = `Obrigatório anexar ou selecionar: ${missing.join(' e ')}.`;
      errorEl.hidden = false;
      errorEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    const resolvedAt = String(fields.get('date') || todayIso);
    const work = String(fields.get('work') || '').trim();
    const provider = String(fields.get('provider') || '').trim();
    const reference = String(fields.get('reference') || '').trim();
    const materials = String(fields.get('materials') || '').trim();
    const notes = String(fields.get('notes') || '').trim();
    const eqCodes = selected.map((item) => item.id).join(', ');

    saveBtn.disabled = true;
    saveBtn.textContent = 'A guardar documentos…';

    try {
      let savedTech = techReports.find((d) => d.id === existingTechId) || null;
      if (techFile && techFile.size > 0) {
        savedTech = await uploadMandatoryDocument({
          file: techFile,
          documentType: 'TECHNICAL_REPORT',
          title: `Laudo Técnico — ${eqCodes}`,
          issuedAt: resolvedAt,
          issuer: provider,
          reference,
          equipmentCodes: eqCodes,
          summary: [work, materials ? `Materiais: ${materials}` : '', notes].filter(Boolean).join('\n'),
        });
      }

      let savedTerm = respTerms.find((d) => d.id === existingTermId) || null;
      if (termFile && termFile.size > 0) {
        savedTerm = await uploadMandatoryDocument({
          file: termFile,
          documentType: 'RESPONSIBILITY_TERM',
          title: `Declaração de Responsabilidade — ${eqCodes}`,
          issuedAt: resolvedAt,
          issuer: provider,
          reference: reference ? `TR-${reference}` : '',
          equipmentCodes: eqCodes,
          summary: `Termo de responsabilidade referente à intervenção em ${eqCodes}: ${work}`,
        });
      }

      selected.forEach((item) => {
        data.history.unshift({
          ...item,
          resolvedAt,
          work,
          provider,
          reference: reference || savedTech?.reference || item.id,
          materials,
          notes,
          technicalReportDoc: savedTech,
          responsibilityTermDoc: savedTerm,
        });
      });

      if (isIncident) {
        data.incidents = data.incidents.filter((item) => !ids.includes(item.id));
      } else {
        data.maintenance = data.maintenance.filter((item) => !ids.includes(item.id));
      }

      closeResolution();
      notify('Manutenção, laudo técnico e declaração de responsabilidade guardados.');
    } catch (err) {
      errorEl.textContent = err.message || 'Erro ao guardar os documentos obrigatórios.';
      errorEl.hidden = false;
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Guardar manutenção e documentos';
    }
  };
  window.scrollTo(0, 0);
}

function openResolution(ids) {
  openInterventionForm(ids, 'incident');
}

function openMaintenance(ids) {
  openInterventionForm(ids, 'maintenance');
}

function closeResolution() { resolution.hidden = true; dashboard.hidden = false; renderDashboard(); }

function showHistory() {
  dashboard.hidden = false; resolution.hidden = true;
  dashboard.innerHTML = `<button class="back-link" id="backDashboard">← Voltar ao resumo</button><section class="section"><div class="section-heading"><div><h2>Histórico de avarias e manutenções</h2><p>Resoluções e manutenções registadas neste edifício com laudo técnico e declaração de responsabilidade</p></div></div>${data.history.length ? data.history.map((item) => `<article class="record"><span class="mark done">✓</span><div class="record-copy"><strong>${safe(item.equipment)} · ${safe(item.id)}</strong><p>${safe(item.work)}</p><small>${safe(item.resolvedAt)} · ${safe(item.provider)} · ${safe(item.location)}</small>${item.materials ? `<small>Materiais: ${safe(item.materials)}</small>` : ''}<div class="doc-status-chips">${item.technicalReportDoc ? `<a class="doc-chip" href="/api/v1/documents/${encodeURIComponent(item.technicalReportDoc.id)}/download">✓ Laudo Técnico</a>` : ''}${item.responsibilityTermDoc ? `<a class="doc-chip" href="/api/v1/documents/${encodeURIComponent(item.responsibilityTermDoc.id)}/download">✓ Declaração de Responsabilidade</a>` : ''}</div></div></article>`).join('') : '<p class="empty">Ainda não há registos no histórico.</p>'}</section>`;
  document.querySelector('#backDashboard').onclick = renderDashboard;
}

document.querySelector('[data-view="dashboard"]').onclick = () => { closeResolution(); document.querySelector('#sideMenu').classList.remove('open'); };
document.querySelector('#historyButton').onclick = () => { showHistory(); document.querySelector('#sideMenu').classList.remove('open'); };
document.querySelector('#menuToggle').onclick = () => document.querySelector('#sideMenu').classList.toggle('open');

// --- Modal: Novo report / pedido de manutenção ---
const newReportBtn = document.querySelector('#newReportBtn');
const newReportDialog = document.querySelector('#newReportDialog');
const newReportForm = document.querySelector('#newReportForm');
const newReportEquipment = document.querySelector('#newReportEquipment');
const newReportError = document.querySelector('#newReportError');
const closeNewReportBtn = document.querySelector('#closeNewReport');
let availableEquipments = [];

async function loadEquipmentsForReport() {
  try {
    const res = await fetch('/api/v1/equipments?limit=100');
    if (!res.ok) throw new Error('Falha ao carregar equipamentos.');
    const body = await res.json();
    availableEquipments = body.items || [];
    if (!availableEquipments.length) {
      newReportEquipment.innerHTML = '<option value="">Nenhum equipamento registado (cadastre em Gerir equipamentos)</option>';
      return;
    }
    newReportEquipment.innerHTML = '<option value="">Selecione o equipamento…</option>' +
      availableEquipments.map((eq) => {
        const loc = [eq.floor_name, eq.zone_name].filter(Boolean).join(' · ');
        return `<option value="${safe(eq.public_token)}">${safe(eq.asset_code)} — ${safe(eq.equipment_type)}${loc ? ' (' + safe(loc) + ')' : ''}</option>`;
      }).join('');
  } catch {
    newReportEquipment.innerHTML = '<option value="">Não foi possível carregar os equipamentos</option>';
  }
}

if (newReportBtn && newReportDialog) {
  newReportBtn.onclick = async () => {
    newReportError.hidden = true;
    newReportForm.reset();
    newReportDialog.showModal();
    await loadEquipmentsForReport();
  };
}
if (closeNewReportBtn && newReportDialog) {
  closeNewReportBtn.onclick = () => newReportDialog.close();
}

if (newReportForm) {
  newReportForm.onsubmit = async (event) => {
    event.preventDefault();
    newReportError.hidden = true;
    const saveBtn = document.querySelector('#saveNewReport');
    const fields = new FormData(newReportForm);
    const token = String(fields.get('equipment_token') || '').trim();
    const requestKind = String(fields.get('request_kind') || 'incident');
    const severity = String(fields.get('severity') || 'MEDIUM');
    const title = String(fields.get('title') || '').trim();
    const description = String(fields.get('description') || '').trim();

    if (!token) {
      newReportError.textContent = 'Selecione um equipamento para criar o pedido.';
      newReportError.hidden = false;
      return;
    }

    const eq = availableEquipments.find((item) => item.public_token === token);
    saveBtn.disabled = true;
    saveBtn.textContent = 'A registar…';

    try {
      const response = await fetch(`/api/v1/equipments/public/${encodeURIComponent(token)}/report`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title,
          description: description || title,
          severity,
          reporter_name: data?.manager || 'Gestor de Segurança',
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error?.message || 'Não foi possível criar o pedido.');
      }

      const todayLabel = new Date().toLocaleDateString('pt-PT', { day: '2-digit', month: 'short', year: 'numeric' });
      const locText = eq
        ? [eq.floor_name, eq.zone_name, eq.location_description].filter(Boolean).join(' · ') || eq.building_name || 'Edifício'
        : 'Edifício';

      if (data) {
        if (requestKind === 'maintenance') {
          data.maintenance.unshift({
            id: eq?.asset_code || result.record_number,
            equipment: eq?.equipment_type || title,
            location: locText,
            dueDate: todayLabel,
            daysUntil: 0,
            description: title,
          });
        } else {
          data.incidents.unshift({
            id: eq?.asset_code || result.record_number,
            equipment: eq?.equipment_type || 'Equipamento',
            location: locText,
            description: description ? `${title} — ${description}` : title,
            reportedAt: todayLabel,
            priority: severity === 'HIGH' || severity === 'CRITICAL' ? 'Urgente' : 'Pendente',
            reference: result.record_number,
          });
        }
        renderDashboard();
      }

      newReportDialog.close();
      newReportForm.reset();
      notify(`Pedido registado com protocolo ${result.record_number}.`);
    } catch (err) {
      newReportError.textContent = err.message || 'Erro ao registar o pedido.';
      newReportError.hidden = false;
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Criar pedido';
    }
  };
}

getDashboardData().then((result) => { data = result; renderDashboard(); }).catch(() => { dashboard.innerHTML = '<p class="load-error">Não foi possível carregar os dados.</p>'; });
