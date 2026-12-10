async function getDashboardData() {
  const [dashRes, ffRes] = await Promise.all([
    fetch('/api/v1/dashboard/data'),
    fetch('/api/v1/safety-records/firefighter-tasks').catch(() => null),
  ]);
  if (!dashRes.ok) throw new Error('Falha ao carregar dados');
  const dash = await dashRes.json();
  let firefighterTasks = [];
  if (ffRes && ffRes.ok) {
    const list = await ffRes.json();
    firefighterTasks = Array.isArray(list) ? list : [];
  }
  return { ...dash, firefighterTasks };
}

const dashboard = document.querySelector('#dashboard');
const resolution = document.querySelector('#resolution');
const quickActionsBar = document.querySelector('#quickActionsBar');
const toast = document.querySelector('#toast');
let data;
let availableEquipments = [];

function safe(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}

function notify(message) {
  if (typeof window.soterNotify === 'function') {
    window.soterNotify(message);
    return;
  }
  if (!toast) return;
  toast.textContent = message; toast.classList.add('show');
  window.setTimeout(() => toast.classList.remove('show'), 2800);
}

function refreshIcons() {
  if (window.lucide && typeof window.lucide.createIcons === 'function') {
    window.lucide.createIcons();
  }
}

async function fetchAvailableEquipments(force = false) {
  if (availableEquipments.length && !force) return availableEquipments;
  try {
    const res = await fetch('/api/v1/equipments?limit=100');
    if (!res.ok) return availableEquipments;
    const body = await res.json();
    availableEquipments = body.items || [];
  } catch {
    // mantém cache atual
  }
  return availableEquipments;
}

function renderDashboard() {
  dashboard.hidden = false;
  resolution.hidden = true;
  if (quickActionsBar) quickActionsBar.hidden = false;

  const buildingNameEl = document.querySelector('#buildingName');
  if (buildingNameEl && data.building) buildingNameEl.textContent = data.building;
  const todayEl = document.querySelector('#today');
  if (todayEl && data.date) todayEl.textContent = data.date;
  const profileNameEl = document.querySelector('#profileName');
  const profileAvatarEl = document.querySelector('#profileAvatar');
  if (profileNameEl && data.manager) {
    profileNameEl.textContent = data.manager;
    if (profileAvatarEl) {
      profileAvatarEl.textContent = data.manager
        .split(/\s+/)
        .filter(Boolean)
        .slice(0, 2)
        .map((p) => p[0].toUpperCase())
        .join('');
    }
  }

  const urgent = [...data.incidents].sort((a, b) => Number(b.priority === 'Urgente') - Number(a.priority === 'Urgente'));
  const busy = new Set([...urgent, ...data.maintenance].map(item => item.id));
  const healthy = (data.healthy || []).filter(item => !busy.has(item.id));
  const sectionIcon = (tone) =>
    tone === 'red' ? 'alert-triangle' : tone === 'amber' ? 'calendar-clock' : 'shield-check';

  const section = (items, tone, title, caption, action) => `
    <section class="equipment-section ${tone}">
      <div class="equipment-heading">
        <div>
          <h2><i data-lucide="${sectionIcon(tone)}" class="section-status-icon" width="18" height="18"></i>${title} <small>${items.length}</small></h2>
          <p>${caption}</p>
        </div>
        ${action && items.length ? `<button class="text-button" id="${action.id}">${action.label}</button>` : ''}
      </div>
      <div class="equipment-grid">
        ${items.map((item) => {
          const compactSub = tone === 'red'
            ? `${item.location} · ${item.reportedAt || item.priority || ''}`
            : `${item.location} · até ${item.dueDate}`;
          const detailText = tone === 'red'
            ? item.description
            : tone === 'amber'
              ? `Manutenção prevista até ${item.dueDate}${item.daysUntil != null ? ` (em ${item.daysUntil} dias)` : ''}.`
              : `Próxima manutenção prevista: ${item.dueDate}.`;
          const stateText = tone === 'red'
            ? `${item.priority || 'Avaria pendente'}`
            : tone === 'amber'
              ? 'Manutenção próxima'
              : 'Em dia';
          const actionBtn = tone === 'red'
            ? `<div class="card-bottom-actions">
                <button class="text-button btn-with-icon" type="button" data-anepc-contact="${safe(item.id)}" data-anepc-context="${safe(item.description || item.equipment)}" title="Ver empresas certificadas pela ANEPC em Bragança"><i data-lucide="phone" width="13" height="13"></i><span>Contactar ANEPC</span></button>
                <button class="text-button btn-with-icon" type="button" data-resolve="${safe(item.id)}"><span>Tratar</span><i data-lucide="arrow-right" width="13" height="13"></i></button>
              </div>`
            : tone === 'amber'
              ? `<div class="card-bottom-actions">
                  <button class="text-button btn-with-icon" type="button" data-anepc-contact="${safe(item.id)}" data-anepc-context="Manutenção periódica prevista até ${safe(item.dueDate || '')}" title="Ver empresas certificadas pela ANEPC em Bragança"><i data-lucide="phone" width="13" height="13"></i><span>Contactar ANEPC</span></button>
                  <button class="text-button btn-with-icon" type="button" data-maintain="${safe(item.id)}"><span>Registar</span><i data-lucide="arrow-right" width="13" height="13"></i></button>
                </div>`
              : '';
          return `
            <article class="equipment-card" data-expand-card data-card-code="${safe(item.id)}" tabindex="0" aria-expanded="false">
              <div class="card-top">
                <div class="card-top-left">
                  ${tone !== 'green' ? `<input type="checkbox" class="row-select" aria-label="Selecionar ${safe(item.id)}" ${tone === 'red' ? 'data-incident-select' : 'data-maint-select'}="${safe(item.id)}">` : ''}
                  <code>${safe(item.id)}</code>
                </div>
                <i data-lucide="chevron-down" class="card-chevron" width="16" height="16"></i>
              </div>
              <h3>${safe(item.equipment)}</h3>
              <p class="card-compact-meta">${safe(compactSub)}</p>
              <div class="card-expand-wrap">
                <div class="card-expand-inner">
                  <div class="card-expand-body">
                    <p class="card-location"><strong>Local:</strong> ${safe(item.location)}</p>
                    <p class="card-detail">${safe(detailText)}</p>
                    <div class="card-bottom">
                      <span class="state-label">
                        <i data-lucide="${sectionIcon(tone)}" width="12" height="12"></i>
                        ${safe(stateText)}
                      </span>
                      ${actionBtn}
                    </div>
                  </div>
                </div>
              </div>
            </article>`;
        }).join('') || '<p class="empty">Nenhum equipamento nesta situação.</p>'}
      </div>
    </section>`;

  const ffTasks = Array.isArray(data.firefighterTasks) ? data.firefighterTasks : [];
  const firefighterSection = ffTasks.length
    ? `<section class="equipment-section red">
        <div class="equipment-heading">
          <div>
            <h2><i data-lucide="flame" class="section-status-icon" width="18" height="18"></i>Laudos dos bombeiros pendentes <small>${ffTasks.length}</small></h2>
            <p>Ocorrências com acionamento dos bombeiros que aguardam o anexo do relatório de intervenção.</p>
          </div>
        </div>
        <div class="equipment-grid">
          ${ffTasks.map((task) => {
            const when = task.occurred_at ? new Date(task.occurred_at).toLocaleDateString('pt-PT') : '';
            return `
              <article class="equipment-card expanded" aria-expanded="true">
                <div class="card-top">
                  <div class="card-top-left"><code>${safe(task.origin_occurrence_number || task.record_number)}</code></div>
                </div>
                <h3>${safe(task.title)}</h3>
                <p class="card-compact-meta">${safe(task.location)}${when ? ` · ${safe(when)}` : ''}</p>
                <div class="card-expand-wrap">
                  <div class="card-expand-inner">
                    <div class="card-expand-body">
                      <p class="card-detail">${safe(task.description || 'Anexar relatório de intervenção dos bombeiros.')}</p>
                      <div class="card-bottom">
                        <span class="state-label"><i data-lucide="file-warning" width="12" height="12"></i>Laudo pendente</span>
                        <button class="text-button btn-with-icon" type="button" data-firefighter-task="${safe(task.id)}"><span>Registar laudo</span><i data-lucide="arrow-right" width="13" height="13"></i></button>
                      </div>
                    </div>
                  </div>
                </div>
              </article>`;
          }).join('')}
        </div>
      </section>`
    : '';

  dashboard.innerHTML = '<div class="equipment-board">' +
    firefighterSection +
    section(urgent, 'red', 'Precisa de atenção', 'Avarias por resolver, por ordem de urgência. Clique num cartão para expandir.', { id: 'resolveSelected', label: 'Tratar selecionadas' }) +
    section(data.maintenance, 'amber', 'Planear manutenção', 'Antecedência de 2 meses para organizar a intervenção periódica. Clique para ver detalhes.', { id: 'maintainSelected', label: 'Registar selecionadas' }) +
    section(healthy, 'green', 'Tudo em dia', 'Sem intervenção necessária neste momento.') + '</div>';

  dashboard.querySelectorAll('[data-expand-card]').forEach((card) => {
    const toggleCard = () => {
      const next = card.classList.toggle('expanded');
      card.setAttribute('aria-expanded', String(next));
    };
    card.addEventListener('click', (event) => {
      if (event.target.closest('button, input, a')) return;
      toggleCard();
    });
    card.addEventListener('keydown', (event) => {
      if (event.target !== card) return;
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        toggleCard();
      }
    });
    const cardCode = card.dataset.cardCode;
    if (cardCode) {
      card.addEventListener('mouseenter', () => highlightMiniPlanPin(cardCode));
      card.addEventListener('mouseleave', () => highlightMiniPlanPin(null));
    }
  });

  dashboard.querySelectorAll('[data-resolve]').forEach(button => button.onclick = (e) => { e.stopPropagation(); openResolution([button.dataset.resolve]); });
  dashboard.querySelectorAll('[data-maintain]').forEach(button => button.onclick = (e) => { e.stopPropagation(); openMaintenance([button.dataset.maintain]); });
  dashboard.querySelectorAll('[data-anepc-contact]').forEach(button => button.onclick = (e) => { e.stopPropagation(); openAnepcContactsModal(button.dataset.anepcContact, button.dataset.anepcContext || ''); });
  dashboard.querySelectorAll('[data-firefighter-task]').forEach(button => button.onclick = (e) => { e.stopPropagation(); openFirefighterReportModal(button.dataset.firefighterTask); });
  const resolve = document.querySelector('#resolveSelected');
  if (resolve) resolve.onclick = () => openResolution([...dashboard.querySelectorAll('[data-incident-select]:checked')].map(node => node.dataset.incidentSelect));
  const maintain = document.querySelector('#maintainSelected');
  if (maintain) maintain.onclick = () => openMaintenance([...dashboard.querySelectorAll('[data-maint-select]:checked')].map(node => node.dataset.maintSelect));
  refreshIcons();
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

/**
 * Formulário unificado de conclusão de manutenção (RS 5):
 * - mode === 'incident': fecha ticket de anomalia RS 3 -> gera RS 5
 * - mode === 'maintenance': conclui manutenção agendada selecionada no board -> gera RS 5
 * - mode === 'periodic': botão principal do dashboard "Finalizar manutenção periódica" -> permite escolher 1+ equipamentos -> gera RS 5
 */
async function openInterventionForm(ids, mode) {
  const isIncident = mode === 'incident';
  const isPeriodic = mode === 'periodic';

  let selected = [];
  let pickerEquipments = [];

  if (isPeriodic) {
    pickerEquipments = await fetchAvailableEquipments(true);
  } else {
    if (!ids.length) {
      return notify(isIncident ? 'Selecione pelo menos uma avaria.' : 'Selecione pelo menos uma manutenção.');
    }
    const sourceList = isIncident ? data.incidents : data.maintenance;
    selected = sourceList.filter((item) => ids.includes(item.id));
    if (!selected.length) return;
  }

  const archivedDocs = await fetchArchivedDocsSafe();
  const techReports = archivedDocs.filter((d) => d.document_type === 'TECHNICAL_REPORT');
  const respTerms = archivedDocs.filter((d) => d.document_type === 'RESPONSIBILITY_TERM');
  const todayIso = new Date().toISOString().slice(0, 10);

  const eyebrowLabel = isIncident
    ? `REGISTO DE RESOLUÇÃO · ${selected.length} ITEM(S)`
    : isPeriodic
      ? 'FINALIZAR MANUTENÇÃO PERIÓDICA'
      : `REGISTO DE MANUTENÇÃO PERIÓDICA · ${selected.length} ITEM(S)`;

  const headingTitle = isIncident
    ? 'Registar resolução e documentos obrigatórios'
    : 'Finalizar manutenção periódica';

  let equipmentSelectionHtml = '';
  if (isPeriodic) {
    if (pickerEquipments.length) {
      equipmentSelectionHtml = `
        <div class="periodic-picker-box">
          <div>
            <strong>Equipamentos incluídos na manutenção periódica *</strong>
            <small>Selecione um ou mais equipamentos verificados pelo técnico.</small>
          </div>
          <div class="periodic-eq-grid">
            ${pickerEquipments.map((eq) => {
              const loc = [eq.floor_name, eq.zone_name].filter(Boolean).join(' · ');
              return `
                <label class="periodic-eq-option">
                  <input type="checkbox" name="periodic_equipment_id" value="${safe(eq.id)}" data-code="${safe(eq.asset_code)}" />
                  <span>
                    <code>${safe(eq.asset_code)}</code> · ${safe(eq.equipment_type)}
                    ${loc ? `<br><small>${safe(loc)}</small>` : ''}
                  </span>
                </label>`;
            }).join('')}
          </div>
        </div>`;
    } else {
      const fallbackItems = [...(data?.maintenance || []), ...(data?.healthy || [])];
      equipmentSelectionHtml = `
        <div class="periodic-picker-box">
          <div>
            <strong>Equipamentos incluídos na manutenção periódica *</strong>
            <small>Selecione um ou mais equipamentos verificados pelo técnico.</small>
          </div>
          <div class="periodic-eq-grid">
            ${fallbackItems.map((eq) => `
              <label class="periodic-eq-option">
                <input type="checkbox" name="periodic_equipment_code" value="${safe(eq.id)}" data-code="${safe(eq.id)}" />
                <span><code>${safe(eq.id)}</code> · ${safe(eq.equipment)}<br><small>${safe(eq.location)}</small></span>
              </label>
            `).join('') || '<p class="empty">Nenhum equipamento registado (cadastre em Gerir equipamentos).</p>'}
          </div>
        </div>`;
    }
  } else {
    equipmentSelectionHtml = `
      <div class="selected-items">
        ${selected.map((item) => `<div><strong>${safe(item.equipment)} · ${safe(item.id)}</strong><small>${safe(item.description || ('Manutenção prevista até ' + item.dueDate))} · ${safe(item.location)}</small></div>`).join('')}
      </div>`;
  }

  const dashboardGridEl = document.querySelector('#dashboardGrid');
  if (dashboardGridEl) dashboardGridEl.hidden = true;
  dashboard.hidden = true;
  if (quickActionsBar) quickActionsBar.hidden = true;
  resolution.hidden = false;
  resolution.innerHTML = `
    <button class="back-link" id="back">← Voltar ao resumo</button>
    <div class="form-card">
      <p class="eyebrow">${eyebrowLabel}</p>
      <h1>${headingTitle}</h1>

      <div class="maint-stepper" aria-label="Etapas do registo">
        <div class="maint-step-pill active" id="stepPill1">
          <span class="maint-step-num" id="stepNum1">1</span>
          <span>Equipamentos e documentos</span>
        </div>
        <span class="maint-step-divider" aria-hidden="true"></span>
        <div class="maint-step-pill" id="stepPill2">
          <span class="maint-step-num" id="stepNum2">2</span>
          <span>Rever e confirmar</span>
        </div>
      </div>

      <div id="resolveError" class="form-error-inline" hidden role="alert"></div>

      <form id="resolveForm">
        <!-- PASSO 1: Equipamentos + Relatório de Manutenção + Termo de Responsabilidade -->
        <div class="maint-wizard-step" id="maintStep1">
          ${equipmentSelectionHtml}

          <div class="upload-slot" id="techUploadSlot">
            <div class="upload-slot-header">
              <strong>Relatório de Manutenção *</strong>
              <span class="upload-slot-badge" id="techSlotBadge">Obrigatório</span>
            </div>
            <input type="file" class="sr-only-file" name="technical_report_file" id="techReportFile" accept="application/pdf,image/jpeg,image/png,image/webp" />
            <div class="file-dropzone" id="techDropzone" role="button" tabindex="0" aria-label="Selecionar Relatório de Manutenção">
              <span class="file-dropzone-icon"><i data-lucide="upload-cloud" width="18" height="18"></i></span>
              <span class="file-dropzone-copy">
                <span class="file-dropzone-title" id="techDropTitle">Selecionar PDF ou imagem</span>
                <span class="file-dropzone-sub" id="techDropSub">Arraste aqui ou clique · PDF preenche o passo seguinte</span>
              </span>
              <button type="button" class="file-dropzone-clear" id="techClearBtn" hidden>Remover</button>
            </div>
            ${techReports.length ? `
              <select name="existing_technical_report_id" id="existingTechSelect" aria-label="Ou escolher relatório já arquivado">
                <option value="">Ou escolher relatório já arquivado…</option>
                ${techReports.map((doc) => `<option value="${safe(doc.id)}">${safe(doc.title)} (${safe(doc.reference || doc.issued_at || doc.file_name)})</option>`).join('')}
              </select>
            ` : '<input type="hidden" name="existing_technical_report_id" id="existingTechSelect" value="" />'}
          </div>

          <div class="upload-slot" id="termUploadSlot">
            <div class="upload-slot-header">
              <strong>Termo de Responsabilidade *</strong>
              <span class="upload-slot-badge" id="termSlotBadge">Obrigatório</span>
            </div>
            <input type="file" class="sr-only-file" name="responsibility_term_file" id="respTermFile" accept="application/pdf,image/jpeg,image/png,image/webp" />
            <div class="file-dropzone" id="termDropzone" role="button" tabindex="0" aria-label="Selecionar Termo de Responsabilidade">
              <span class="file-dropzone-icon"><i data-lucide="upload-cloud" width="18" height="18"></i></span>
              <span class="file-dropzone-copy">
                <span class="file-dropzone-title" id="termDropTitle">Selecionar PDF ou imagem</span>
                <span class="file-dropzone-sub" id="termDropSub">Arraste aqui ou clique · até 15 MB</span>
              </span>
              <button type="button" class="file-dropzone-clear" id="termClearBtn" hidden>Remover</button>
            </div>
            ${respTerms.length ? `
              <select name="existing_responsibility_term_id" id="existingTermSelect" aria-label="Ou escolher termo já arquivado">
                <option value="">Ou escolher termo já arquivado…</option>
                ${respTerms.map((doc) => `<option value="${safe(doc.id)}">${safe(doc.title)} (${safe(doc.reference || doc.issued_at || doc.file_name)})</option>`).join('')}
              </select>
            ` : '<input type="hidden" name="existing_responsibility_term_id" id="existingTermSelect" value="" />'}
          </div>

          <div class="maint-step-actions">
            <button class="btn-secondary" type="button" id="cancelResolution">Cancelar</button>
            <button class="btn-primary" type="button" id="maintNextStepBtn">Continuar →</button>
          </div>
        </div>

        <!-- PASSO 2: Rever dados extraídos e guardar -->
        <div class="maint-wizard-step" id="maintStep2" hidden>
          <div class="extract-banner" id="extractBanner" role="status"></div>

          <div class="attached-docs-strip">
            <div class="attached-docs-pills" id="attachedDocsPills"></div>
            <button type="button" class="text-button" id="editDocsBtn">Alterar</button>
          </div>

          <label>Descrição do trabalho realizado *
            <textarea name="work" rows="4" required placeholder="Descreva a manutenção ou substituição realizada..."></textarea>
          </label>
          <div class="form-row">
            <label>Data da intervenção *
              <input name="date" type="date" value="${todayIso}" max="${todayIso}" required>
            </label>
            <label>Empresa executora *
              <input name="provider" required placeholder="Nome da empresa ou técnico">
            </label>
          </div>
          <div class="form-row">
            <label>Ref. do relatório <span class="optional">(opcional)</span>
              <input name="reference" placeholder="Ex.: 2026/0842">
            </label>
            <label>Materiais / peças substituídas <span class="optional">(opcional)</span>
              <input name="materials" placeholder="Ex.: EXT-03 Kidde K6ABC">
            </label>
          </div>
          <label>Observações <span class="optional">(opcional)</span>
            <textarea name="notes" rows="2" placeholder="Notas complementares..."></textarea>
          </label>

          <div class="maint-step-actions">
            <button class="btn-secondary" type="button" id="maintPrevStepBtn">← Voltar</button>
            <button class="btn-primary" type="submit" id="saveResolutionBtn">Guardar manutenção</button>
          </div>
        </div>
      </form>
    </div>`;

  document.querySelector('#back').onclick = closeResolution;
  document.querySelector('#cancelResolution').onclick = closeResolution;

  const resolveForm = document.querySelector('#resolveForm');
  const errorEl = document.querySelector('#resolveError');
  const step1El = document.querySelector('#maintStep1');
  const step2El = document.querySelector('#maintStep2');
  const stepPill1 = document.querySelector('#stepPill1');
  const stepPill2 = document.querySelector('#stepPill2');
  const stepNum1 = document.querySelector('#stepNum1');
  const techReportFileInput = document.querySelector('#techReportFile');
  const respTermFileInput = document.querySelector('#respTermFile');
  const existingTechSelect = document.querySelector('#existingTechSelect');
  const existingTermSelect = document.querySelector('#existingTermSelect');
  const techUploadSlot = document.querySelector('#techUploadSlot');
  const termUploadSlot = document.querySelector('#termUploadSlot');
  const techSlotBadge = document.querySelector('#techSlotBadge');
  const termSlotBadge = document.querySelector('#termSlotBadge');
  const nextStepBtn = document.querySelector('#maintNextStepBtn');
  const prevStepBtn = document.querySelector('#maintPrevStepBtn');
  const editDocsBtn = document.querySelector('#editDocsBtn');
  const extractBanner = document.querySelector('#extractBanner');
  const attachedDocsPills = document.querySelector('#attachedDocsPills');

  let lastExtractedFileKey = null;
  let lastExtractOutcome = { ok: false, message: '' };

  function formatBytes(bytes) {
    if (!bytes) return '';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function wireDropzone({ input, zone, titleEl, subEl, clearBtn, defaultSub, onChange }) {
    if (!input || !zone) return;
    const openPicker = () => input.click();
    zone.addEventListener('click', (e) => {
      if (e.target.closest('button')) return;
      openPicker();
    });
    zone.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openPicker();
      }
    });
    zone.addEventListener('dragover', (e) => {
      e.preventDefault();
      zone.classList.add('is-dragover');
    });
    zone.addEventListener('dragleave', () => zone.classList.remove('is-dragover'));
    zone.addEventListener('drop', (e) => {
      e.preventDefault();
      zone.classList.remove('is-dragover');
      if (e.dataTransfer?.files?.length) {
        input.files = e.dataTransfer.files;
        onChange();
      }
    });
    clearBtn?.addEventListener('click', (e) => {
      e.stopPropagation();
      input.value = '';
      onChange();
    });
    input.addEventListener('change', onChange);

    return () => {
      const file = input.files?.[0];
      if (file) {
        titleEl.textContent = file.name;
        subEl.textContent = `${formatBytes(file.size)} · Clique para trocar`;
        if (clearBtn) clearBtn.hidden = false;
      } else {
        titleEl.textContent = 'Selecionar PDF ou imagem';
        subEl.textContent = defaultSub;
        if (clearBtn) clearBtn.hidden = true;
      }
    };
  }

  let syncTechDrop = () => {};
  let syncTermDrop = () => {};

  function updateUploadSlotStates() {
    syncTechDrop();
    syncTermDrop();

    const techFile = techReportFileInput?.files?.[0];
    const hasTech = Boolean((techFile && techFile.size > 0) || existingTechSelect?.value);
    if (techUploadSlot) techUploadSlot.classList.toggle('has-file', hasTech);
    if (techSlotBadge) {
      techSlotBadge.textContent = techFile ? '✓ Pronto' : existingTechSelect?.value ? '✓ Arquivado' : 'Obrigatório';
    }

    const termFile = respTermFileInput?.files?.[0];
    const hasTerm = Boolean((termFile && termFile.size > 0) || existingTermSelect?.value);
    if (termUploadSlot) termUploadSlot.classList.toggle('has-file', hasTerm);
    if (termSlotBadge) {
      termSlotBadge.textContent = termFile ? '✓ Pronto' : existingTermSelect?.value ? '✓ Arquivado' : 'Obrigatório';
    }
  }

  syncTechDrop = wireDropzone({
    input: techReportFileInput,
    zone: document.querySelector('#techDropzone'),
    titleEl: document.querySelector('#techDropTitle'),
    subEl: document.querySelector('#techDropSub'),
    clearBtn: document.querySelector('#techClearBtn'),
    defaultSub: 'Arraste aqui ou clique · PDF preenche o passo seguinte',
    onChange: () => {
      lastExtractedFileKey = null;
      updateUploadSlotStates();
    },
  }) || (() => {});

  syncTermDrop = wireDropzone({
    input: respTermFileInput,
    zone: document.querySelector('#termDropzone'),
    titleEl: document.querySelector('#termDropTitle'),
    subEl: document.querySelector('#termDropSub'),
    clearBtn: document.querySelector('#termClearBtn'),
    defaultSub: 'Arraste aqui ou clique · até 15 MB',
    onChange: updateUploadSlotStates,
  }) || (() => {});

  existingTechSelect?.addEventListener('change', updateUploadSlotStates);
  existingTermSelect?.addEventListener('change', updateUploadSlotStates);
  refreshIcons();

  function goToStep(stepNumber) {
    errorEl.hidden = true;
    const isStep2 = stepNumber === 2;
    step1El.hidden = isStep2;
    step2El.hidden = !isStep2;

    stepPill1.classList.toggle('active', !isStep2);
    stepPill1.classList.toggle('done', isStep2);
    if (stepNum1) stepNum1.textContent = isStep2 ? '✓' : '1';
    stepPill2.classList.toggle('active', isStep2);

    if (isStep2) {
      const techFile = techReportFileInput?.files?.[0];
      const termFile = respTermFileInput?.files?.[0];
      const techDoc = techReports.find((d) => d.id === existingTechSelect?.value);
      const termDoc = respTerms.find((d) => d.id === existingTermSelect?.value);
      const techLabel = techFile ? techFile.name : (techDoc?.title || 'Relatório selecionado');
      const termLabel = termFile ? termFile.name : (termDoc?.title || 'Termo selecionado');
      attachedDocsPills.innerHTML = `
        <span class="attached-doc-pill">✓ Relatório: ${safe(techLabel)}</span>
        <span class="attached-doc-pill">✓ Termo: ${safe(termLabel)}</span>
      `;
      if (extractBanner) {
        extractBanner.classList.toggle('is-ok', lastExtractOutcome.ok);
        extractBanner.textContent = lastExtractOutcome.message
          || 'Documentos prontos. Complete ou reveja os dados abaixo para finalizar.';
      }
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

  prevStepBtn?.addEventListener('click', () => goToStep(1));
  editDocsBtn?.addEventListener('click', () => goToStep(1));

  nextStepBtn?.addEventListener('click', async () => {
    errorEl.hidden = true;
    const techFile = techReportFileInput?.files?.[0];
    const existingTechId = String(existingTechSelect?.value || '').trim();
    const termFile = respTermFileInput?.files?.[0];
    const existingTermId = String(existingTermSelect?.value || '').trim();

    const hasTechReport = Boolean((techFile && techFile.size > 0) || existingTechId);
    const hasRespTerm = Boolean((termFile && termFile.size > 0) || existingTermId);

    if (!hasTechReport || !hasRespTerm) {
      const missing = [];
      if (!hasTechReport) missing.push('Relatório de Manutenção');
      if (!hasRespTerm) missing.push('Termo de Responsabilidade');
      errorEl.textContent = `Para avançar, anexe ou selecione: ${missing.join(' e ')}.`;
      errorEl.hidden = false;
      errorEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    const fileKey = techFile ? `${techFile.name}:${techFile.size}:${techFile.lastModified}` : null;
    if (techFile && techFile.size > 0 && fileKey !== lastExtractedFileKey) {
      nextStepBtn.disabled = true;
      nextStepBtn.textContent = 'A ler dados do PDF…';
      try {
        const fd = new FormData();
        fd.append('file', techFile);
        const res = await fetch('/api/v1/documents/extract', { method: 'POST', body: fd });
        const suggested = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(suggested.error?.message || 'Não foi possível extrair os dados automaticamente.');
        }

        if (suggested.summary) resolveForm.elements.work.value = suggested.summary;
        if (suggested.issuer) resolveForm.elements.provider.value = suggested.issuer;
        if (suggested.issued_at) resolveForm.elements.date.value = suggested.issued_at;
        if (suggested.reference) resolveForm.elements.reference.value = suggested.reference;
        if (suggested.materials && resolveForm.elements.materials) {
          resolveForm.elements.materials.value = suggested.materials;
        }
        if (suggested.notes && resolveForm.elements.notes) {
          resolveForm.elements.notes.value = suggested.notes;
        }
        if (suggested.equipment_codes) {
          const norm = (v) => String(v || '').replace(/[^a-z0-9]/gi, '').toUpperCase();
          const extractedCodes = new Set(
            String(suggested.equipment_codes).split(',').map(norm).filter(Boolean)
          );
          resolveForm.querySelectorAll('input[name="periodic_equipment_id"], input[name="periodic_equipment_code"]').forEach((cb) => {
            if (extractedCodes.has(norm(cb.dataset.code || cb.value))) {
              cb.checked = true;
            }
          });
        }
        lastExtractedFileKey = fileKey;
        lastExtractOutcome = {
          ok: true,
          message: '✓ Dados extraídos automaticamente do relatório PDF. Reveja e confirme antes de guardar.',
        };
      } catch (err) {
        lastExtractOutcome = {
          ok: false,
          message: `${err?.message || 'Não foi possível ler este ficheiro automaticamente.'} Preencha os campos abaixo manualmente.`,
        };
      } finally {
        nextStepBtn.disabled = false;
        nextStepBtn.textContent = 'Continuar →';
      }
    } else if (!techFile) {
      lastExtractOutcome = {
        ok: false,
        message: 'Documentos arquivados selecionados. Reveja ou preencha os dados da intervenção abaixo.',
      };
    }

    goToStep(2);
  });

  resolveForm.onsubmit = async (event) => {
    event.preventDefault();
    const errorEl = document.querySelector('#resolveError');
    const saveBtn = document.querySelector('#saveResolutionBtn');
    errorEl.hidden = true;

    const fields = new FormData(event.currentTarget);

    let equipmentIds = [];
    let equipmentCodes = [];
    if (isPeriodic) {
      const checkedIdNodes = [...resolveForm.querySelectorAll('input[name="periodic_equipment_id"]:checked')];
      const checkedCodeNodes = [...resolveForm.querySelectorAll('input[name="periodic_equipment_code"]:checked')];
      equipmentIds = checkedIdNodes.map((n) => n.value);
      equipmentCodes = [
        ...checkedIdNodes.map((n) => n.dataset.code),
        ...checkedCodeNodes.map((n) => n.dataset.code || n.value),
      ].filter(Boolean);

      if (!equipmentIds.length && !equipmentCodes.length) {
        errorEl.textContent = 'Selecione pelo menos um equipamento para finalizar a manutenção periódica.';
        errorEl.hidden = false;
        errorEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
        return;
      }
    } else {
      equipmentCodes = selected.map((item) => item.id);
    }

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
    const eqCodesStr = equipmentCodes.join(', ');

    saveBtn.disabled = true;
    saveBtn.textContent = 'A guardar manutenção e documentos…';

    try {
      let savedTech = techReports.find((d) => d.id === existingTechId) || null;
      if (techFile && techFile.size > 0) {
        savedTech = await uploadMandatoryDocument({
          file: techFile,
          documentType: 'TECHNICAL_REPORT',
          title: `Laudo Técnico — ${eqCodesStr}`,
          issuedAt: resolvedAt,
          issuer: provider,
          reference,
          equipmentCodes: eqCodesStr,
          summary: [work, materials ? `Materiais: ${materials}` : '', notes].filter(Boolean).join('\n'),
        });
      }

      let savedTerm = respTerms.find((d) => d.id === existingTermId) || null;
      if (termFile && termFile.size > 0) {
        savedTerm = await uploadMandatoryDocument({
          file: termFile,
          documentType: 'RESPONSIBILITY_TERM',
          title: `Declaração de Responsabilidade — ${eqCodesStr}`,
          issuedAt: resolvedAt,
          issuer: provider,
          reference: reference ? `TR-${reference}` : '',
          equipmentCodes: eqCodesStr,
          summary: `Termo de responsabilidade referente à intervenção em ${eqCodesStr}: ${work}`,
        });
      }

      // Persiste o registo oficial RS 5 na API
      const rs5Res = await fetch('/api/v1/safety-records/rs5', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          equipment_ids: equipmentIds,
          equipment_codes: equipmentCodes,
          maintenance_kind: isIncident ? 'corrective' : 'periodic',
          work_description: work,
          performed_at: resolvedAt,
          provider_name: provider,
          report_reference: reference || null,
          materials: materials || null,
          observations: notes || null,
          technical_report_document_id: savedTech.id,
          responsibility_term_document_id: savedTerm.id,
        }),
      });
      const rs5Body = await rs5Res.json();
      if (!rs5Res.ok) {
        throw new Error(rs5Body.error?.message || 'Erro ao registar a manutenção.');
      }

      // Recarrega os dados reais da API e da mini-planta 2D para mover o equipamento para "Em dia"
      try {
        const previousHistory = Array.isArray(data?.history) ? data.history : [];
        data = await getDashboardData();
        data.history = previousHistory;
      } catch {
        if (isIncident) {
          data.incidents = data.incidents.filter((item) => !ids.includes(item.id));
        } else if (mode === 'maintenance') {
          data.maintenance = data.maintenance.filter((item) => !ids.includes(item.id));
        } else if (isPeriodic && data?.maintenance) {
          data.maintenance = data.maintenance.filter((item) => !equipmentCodes.includes(item.id));
        }
      }
      if (isIncident) {
        selected.forEach((item) => {
          data.history.unshift({
            ...item,
            resolvedAt,
            work,
            provider,
            reference: rs5Body.record_number || reference || item.id,
            materials,
            notes,
            technicalReportDoc: savedTech,
            responsibilityTermDoc: savedTerm,
          });
        });
      }
      refreshMiniPlanData();
      if (typeof window.soterRefreshAlerts === 'function') window.soterRefreshAlerts();

      closeResolution();
      notify(`${rs5Body.message} Documentos arquivados.`);
    } catch (err) {
      errorEl.textContent = err.message || 'Erro ao guardar a manutenção.';
      errorEl.hidden = false;
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Guardar manutenção';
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

function closeResolution() {
  resolution.hidden = true;
  const dashboardGridEl = document.querySelector('#dashboardGrid');
  if (dashboardGridEl) dashboardGridEl.hidden = false;
  dashboard.hidden = false;
  if (quickActionsBar) quickActionsBar.hidden = false;
  renderDashboard();
  refreshMiniPlanData();
}

// --- Compatibilidade com links legados (#history / #documents) ---
if (location.hash === '#history') {
  window.location.replace('/historico');
} else if (location.hash === '#documents') {
  window.location.replace('/documentos');
}

// --- Botão 1: Registar anomalia (RS 3) -> cria ticket de manutenção ---
const actionRegisterAnomalyBtn = document.querySelector('#actionRegisterAnomalyBtn');
const newReportDialog = document.querySelector('#newReportDialog');
const newReportForm = document.querySelector('#newReportForm');
const newReportEquipment = document.querySelector('#newReportEquipment');
const newReportError = document.querySelector('#newReportError');
const closeNewReportBtn = document.querySelector('#closeNewReport');

async function populateAnomalyEquipmentSelect() {
  const list = await fetchAvailableEquipments(true);
  if (!list.length) {
    newReportEquipment.innerHTML = '<option value="">Nenhum equipamento registado (cadastre em Gerir equipamentos)</option>';
    return;
  }
  newReportEquipment.innerHTML = '<option value="">Selecione o equipamento…</option>' +
    list.map((eq) => {
      const loc = [eq.floor_name, eq.zone_name].filter(Boolean).join(' · ');
      return `<option value="${safe(eq.public_token)}">${safe(eq.asset_code)} — ${safe(eq.equipment_type)}${loc ? ' (' + safe(loc) + ')' : ''}</option>`;
    }).join('');
}

if (actionRegisterAnomalyBtn && newReportDialog) {
  actionRegisterAnomalyBtn.onclick = async () => {
    newReportError.hidden = true;
    newReportForm.reset();
    if (data?.manager && newReportForm.elements.reporter_name) {
      newReportForm.elements.reporter_name.value = data.manager;
    }
    newReportDialog.showModal();
    await populateAnomalyEquipmentSelect();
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
    const severity = String(fields.get('severity') || 'HIGH');
    const title = String(fields.get('title') || '').trim();
    const description = String(fields.get('description') || '').trim();
    const reporterName = String(fields.get('reporter_name') || '').trim() || data?.manager || 'Gestor de Segurança';

    if (!token) {
      newReportError.textContent = 'Selecione o equipamento afetado para registar a anomalia.';
      newReportError.hidden = false;
      return;
    }

    const eq = availableEquipments.find((item) => item.public_token === token);
    saveBtn.disabled = true;
    saveBtn.textContent = 'A registar anomalia…';

    try {
      const response = await fetch(`/api/v1/equipments/public/${encodeURIComponent(token)}/report`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title,
          description: description || title,
          severity,
          reporter_name: reporterName,
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error?.message || 'Não foi possível registar a anomalia.');
      }

      const todayLabel = new Date().toLocaleDateString('pt-PT', { day: '2-digit', month: 'short', year: 'numeric' });
      const locText = eq
        ? [eq.floor_name, eq.zone_name, eq.location_description].filter(Boolean).join(' · ') || eq.building_name || 'Edifício'
        : 'Edifício';

      if (data) {
        data.incidents.unshift({
          id: eq?.asset_code || result.record_number,
          equipment: eq?.equipment_type || 'Equipamento',
          location: locText,
          description: description ? `${title} — ${description}` : title,
          reportedAt: todayLabel,
          priority: severity === 'HIGH' || severity === 'CRITICAL' ? 'Urgente' : 'Pendente',
          reference: result.record_number,
        });
        renderDashboard();
      }

      newReportDialog.close();
      newReportForm.reset();
      notify(`Anomalia registada (${result.record_number}) — pedido de manutenção adicionado.`);
    } catch (err) {
      newReportError.textContent = err.message || 'Erro ao registar a anomalia.';
      newReportError.hidden = false;
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Registar anomalia';
    }
  };
}

// --- Botão 2: Finalizar manutenção periódica (RS 5) ---
const actionPeriodicMaintBtn = document.querySelector('#actionPeriodicMaintBtn');
if (actionPeriodicMaintBtn) {
  actionPeriodicMaintBtn.onclick = () => openInterventionForm([], 'periodic');
}

// --- Botão 3: Registar ocorrência (RS 7) com 1+ equipamentos e descrição individual ---
const actionRegisterOccurrenceBtn = document.querySelector('#actionRegisterOccurrenceBtn');
const occurrenceDialog = document.querySelector('#occurrenceDialog');
const occurrenceForm = document.querySelector('#occurrenceForm');
const occurrenceError = document.querySelector('#occurrenceError');
const closeOccurrenceBtn = document.querySelector('#closeOccurrence');
const addOccurrenceEqBtn = document.querySelector('#addOccurrenceEqBtn');
const occurrenceEquipmentsList = document.querySelector('#occurrenceEquipmentsList');

function buildEquipmentOptionsHtml(selectedId = '') {
  if (!availableEquipments.length) {
    return '<option value="">Nenhum equipamento registado (cadastre em Gerir equipamentos)</option>';
  }
  return '<option value="">Selecione o equipamento…</option>' +
    availableEquipments.map((eq) => {
      const loc = [eq.floor_name, eq.zone_name].filter(Boolean).join(' · ');
      const sel = eq.id === selectedId ? ' selected' : '';
      return `<option value="${safe(eq.id)}"${sel}>${safe(eq.asset_code)} — ${safe(eq.equipment_type)}${loc ? ' (' + safe(loc) + ')' : ''}</option>`;
    }).join('');
}

function updateRemoveButtonsVisibility() {
  if (!occurrenceEquipmentsList) return;
  const rows = occurrenceEquipmentsList.querySelectorAll('.occurrence-eq-row');
  rows.forEach((row) => {
    const removeBtn = row.querySelector('.remove-eq-btn');
    if (removeBtn) removeBtn.hidden = rows.length <= 1;
  });
}

function addOccurrenceEquipmentRow() {
  if (!occurrenceEquipmentsList) return;
  const row = document.createElement('div');
  row.className = 'occurrence-eq-row';
  row.innerHTML = `
    <div class="occurrence-eq-row-top">
      <select class="occ-eq-select" required aria-label="Equipamento relacionado">
        ${buildEquipmentOptionsHtml()}
      </select>
      <button type="button" class="remove-eq-btn" aria-label="Remover equipamento">Remover</button>
    </div>
    <textarea
      class="occ-eq-desc"
      rows="2"
      maxlength="2000"
      required
      placeholder="Descrição do envolvimento / estado deste equipamento na ocorrência *"
    ></textarea>
  `;
  row.querySelector('.remove-eq-btn').addEventListener('click', () => {
    row.remove();
    updateRemoveButtonsVisibility();
  });
  occurrenceEquipmentsList.appendChild(row);
  updateRemoveButtonsVisibility();
}

function localDateTimeNowValue() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

if (actionRegisterOccurrenceBtn && occurrenceDialog) {
  actionRegisterOccurrenceBtn.onclick = async () => {
    occurrenceError.hidden = true;
    occurrenceForm.reset();
    const dtInput = document.querySelector('#occurrenceDateTime');
    if (dtInput) dtInput.value = localDateTimeNowValue();
    if (data?.manager && occurrenceForm.elements.intervener_name) {
      occurrenceForm.elements.intervener_name.value = data.manager;
    }
    occurrenceEquipmentsList.innerHTML = '<p class="empty" style="padding:8px 0;">A carregar equipamentos…</p>';
    occurrenceDialog.showModal();
    await fetchAvailableEquipments(true);
    occurrenceEquipmentsList.innerHTML = '';
    addOccurrenceEquipmentRow();
    refreshIcons();
  };
}

if (closeOccurrenceBtn && occurrenceDialog) {
  closeOccurrenceBtn.onclick = () => occurrenceDialog.close();
}

if (addOccurrenceEqBtn) {
  addOccurrenceEqBtn.onclick = () => addOccurrenceEquipmentRow();
}

if (occurrenceForm) {
  occurrenceForm.onsubmit = async (event) => {
    event.preventDefault();
    occurrenceError.hidden = true;
    const saveBtn = document.querySelector('#saveOccurrence');
    const fields = new FormData(occurrenceForm);

    const rows = [...occurrenceEquipmentsList.querySelectorAll('.occurrence-eq-row')];
    const equipmentsPayload = [];
    for (const row of rows) {
      const eqId = row.querySelector('.occ-eq-select')?.value?.trim() || '';
      const eqDesc = row.querySelector('.occ-eq-desc')?.value?.trim() || '';
      if (!eqId || eqDesc.length < 3) {
        occurrenceError.textContent = 'Selecione cada equipamento e preencha uma descrição (mínimo 3 caracteres) para cada um.';
        occurrenceError.hidden = false;
        return;
      }
      equipmentsPayload.push({ equipment_id: eqId, description: eqDesc });
    }

    if (!equipmentsPayload.length) {
      occurrenceError.textContent = 'Associe pelo menos um equipamento à ocorrência.';
      occurrenceError.hidden = false;
      return;
    }

    const dtValue = String(fields.get('occurred_at') || '').trim();
    const occurredAtIso = dtValue ? new Date(dtValue).toISOString() : null;
    const firefightersCalled = Boolean(fields.get('firefighters_called'));

    saveBtn.disabled = true;
    saveBtn.textContent = 'A guardar ocorrência…';

    try {
      const res = await fetch('/api/v1/safety-records/rs7', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: String(fields.get('title') || '').trim(),
          description: String(fields.get('description') || '').trim(),
          occurred_at: occurredAtIso,
          location_text: String(fields.get('location_text') || '').trim() || null,
          intervener_name: String(fields.get('intervener_name') || '').trim() || null,
          observations: String(fields.get('observations') || '').trim() || null,
          firefighters_called: firefightersCalled,
          equipments: equipmentsPayload,
        }),
      });
      const result = await res.json();
      if (!res.ok) {
        throw new Error(result.error?.message || 'Não foi possível guardar a ocorrência.');
      }

      if (result.firefighter_task_id && data) {
        const ffRes = await fetch('/api/v1/safety-records/firefighter-tasks').catch(() => null);
        if (ffRes && ffRes.ok) {
          data.firefighterTasks = await ffRes.json();
          renderDashboard();
        }
      }

      occurrenceDialog.close();
      occurrenceForm.reset();
      notify(result.message || `Ocorrência registada (${result.equipments.length} equipamento(s) associado(s)).`);
    } catch (err) {
      occurrenceError.textContent = err.message || 'Erro ao registar a ocorrência.';
      occurrenceError.hidden = false;
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Guardar ocorrência';
    }
  };
}

// --- Modal 4: Concluir tarefa de laudo dos bombeiros ---
const firefighterReportDialog = document.querySelector('#firefighterReportDialog');
const firefighterReportForm = document.querySelector('#firefighterReportForm');
const firefighterTaskIdInput = document.querySelector('#firefighterTaskId');
const firefighterTaskSummary = document.querySelector('#firefighterTaskSummary');
const firefighterIssuedAtInput = document.querySelector('#firefighterIssuedAt');
const firefighterReportError = document.querySelector('#firefighterReportError');
const closeFirefighterReportBtn = document.querySelector('#closeFirefighterReport');

function openFirefighterReportModal(taskId) {
  if (!firefighterReportDialog || !firefighterReportForm) return;
  const task = (data?.firefighterTasks || []).find((t) => t.id === taskId);
  firefighterReportError.hidden = true;
  firefighterReportForm.reset();
  if (firefighterTaskIdInput) firefighterTaskIdInput.value = taskId;
  const todayIso = new Date().toISOString().slice(0, 10);
  if (firefighterIssuedAtInput) {
    firefighterIssuedAtInput.value = todayIso;
    firefighterIssuedAtInput.max = todayIso;
  }
  if (firefighterTaskSummary && task) {
    firefighterTaskSummary.textContent = `Anexe o relatório de intervenção dos bombeiros referente a: ${task.title}.`;
  }
  firefighterReportDialog.showModal();
}

if (closeFirefighterReportBtn && firefighterReportDialog) {
  closeFirefighterReportBtn.onclick = () => firefighterReportDialog.close();
}

if (firefighterReportForm) {
  firefighterReportForm.onsubmit = async (event) => {
    event.preventDefault();
    firefighterReportError.hidden = true;
    const saveBtn = document.querySelector('#saveFirefighterReport');
    const fields = new FormData(firefighterReportForm);
    const taskId = String(fields.get('task_id') || '').trim();
    const file = fields.get('firefighter_file');
    const issuedAt = String(fields.get('issued_at') || new Date().toISOString().slice(0, 10));
    const issuer = String(fields.get('issuer') || 'Bombeiros Voluntários').trim();
    const reference = String(fields.get('report_reference') || '').trim();
    const observations = String(fields.get('observations') || '').trim();

    if (!file || !file.size) {
      firefighterReportError.textContent = 'Anexe o ficheiro do relatório de intervenção dos bombeiros.';
      firefighterReportError.hidden = false;
      return;
    }

    const task = (data?.firefighterTasks || []).find((t) => t.id === taskId);
    saveBtn.disabled = true;
    saveBtn.textContent = 'A guardar laudo…';

    try {
      const savedDoc = await uploadMandatoryDocument({
        file,
        documentType: 'FIREFIGHTER_REPORT',
        title: task ? task.title : 'Relatório de intervenção dos bombeiros',
        issuedAt,
        issuer,
        reference,
        equipmentCodes: '',
        summary: observations || task?.description || 'Relatório de intervenção dos bombeiros.',
      });

      const res = await fetch(`/api/v1/safety-records/rs8/${encodeURIComponent(taskId)}/complete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          firefighter_report_document_id: savedDoc.id,
          report_reference: reference || null,
          observations: observations || null,
        }),
      });
      const result = await res.json();
      if (!res.ok) {
        throw new Error(result.error?.message || 'Não foi possível concluir o registo do laudo dos bombeiros.');
      }

      if (data && Array.isArray(data.firefighterTasks)) {
        data.firefighterTasks = data.firefighterTasks.filter((t) => t.id !== taskId);
        renderDashboard();
      }

      firefighterReportDialog.close();
      firefighterReportForm.reset();
      notify(result.message || 'Relatório de intervenção dos bombeiros registado com sucesso.');
    } catch (err) {
      firefighterReportError.textContent = err.message || 'Erro ao guardar o laudo dos bombeiros.';
      firefighterReportError.hidden = false;
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Guardar laudo dos bombeiros';
    }
  };
}

// --- Mini-Planta 2D no canto do Dashboard (clique abre o Modelo 3D) ---
const miniPlanState = {
  building: null,
  floorId: null,
};

function miniPinStatusClass(status) {
  return ({ OK: 'ok', DUE_SOON: 'due', OVERDUE: 'overdue', CRITICAL: 'critical', INACTIVE: 'missing', MISSING_INFO: 'missing' })[status] || 'missing';
}

function miniPinPosition(equipment, floor) {
  const x = Number(equipment.pos_2d_x);
  const y = Number(equipment.pos_2d_y);
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
  if (x >= 0 && x <= 1 && y >= 0 && y <= 1) return { left: x * 100, top: (1 - y) * 100 };
  const width = Number(floor?.plan_2d_width) || 28;
  const height = Number(floor?.plan_2d_height) || 26;
  return {
    left: Math.max(0, Math.min(100, (x / width) * 100)),
    top: Math.max(0, Math.min(100, (1 - y / height) * 100)),
  };
}

function buildMiniPlanUrl(view, equipmentId = null) {
  const floor = miniPlanState.building?.floors.find((f) => f.id === miniPlanState.floorId);
  const params = new URLSearchParams({ view });
  if (miniPlanState.building?.id) params.set('building', miniPlanState.building.id);
  if (floor?.level_number != null) params.set('floor', String(floor.level_number));
  if (equipmentId) params.set('equipment', equipmentId);
  return `/plantas?${params.toString()}`;
}

function highlightMiniPlanPin(assetCode) {
  const pinsWrap = document.querySelector('#miniPlanPins');
  if (!pinsWrap) return;
  const norm = (v) => String(v ?? '').replace(/[^a-z0-9]/gi, '').toUpperCase();
  const target = assetCode ? norm(assetCode) : '';
  pinsWrap.querySelectorAll('.mini-plan-pin').forEach((pin) => {
    const match = Boolean(target && norm(pin.dataset.assetCode) === target);
    pin.classList.toggle('highlighted', match);
  });
}

function renderMiniPlan() {
  const aside = document.querySelector('#miniPlanAside');
  const titleEl = document.querySelector('#miniPlanFloorTitle');
  const floorsEl = document.querySelector('#miniPlanFloors');
  const skeletonEl = document.querySelector('#miniPlanSkeleton');
  const worldEl = document.querySelector('#miniPlanWorld');
  const imgEl = document.querySelector('#miniPlanImage');
  const pinsEl = document.querySelector('#miniPlanPins');
  const statsEl = document.querySelector('#miniPlanStats');
  const open3dLink = document.querySelector('#miniPlanOpen3d');
  const open2dLink = document.querySelector('#miniPlanOpen2d');

  if (!aside || !miniPlanState.building) return;
  const floors = miniPlanState.building.floors || [];
  const floor = floors.find((f) => f.id === miniPlanState.floorId) || floors[0];
  if (!floor) {
    aside.hidden = true;
    return;
  }
  miniPlanState.floorId = floor.id;

  if (titleEl) titleEl.textContent = floor.name || `Piso ${floor.level_number}`;
  if (floorsEl) {
    floorsEl.innerHTML = floors.map((f) => `
      <button
        type="button"
        class="mini-floor-btn ${f.id === floor.id ? 'active' : ''}"
        data-mini-floor="${safe(f.id)}"
        aria-pressed="${f.id === floor.id}"
      >P${safe(f.level_number)}</button>
    `).join('');
    floorsEl.querySelectorAll('[data-mini-floor]').forEach((btn) => {
      btn.addEventListener('click', (event) => {
        event.stopPropagation();
        miniPlanState.floorId = btn.dataset.miniFloor;
        renderMiniPlan();
      });
    });
  }

  const imageUrl = floor.plan_2d_url || (floor.level_number === 2 ? '/static/maps/piso-2.png' : '/static/maps/piso-1.png');
  if (imgEl && imgEl.getAttribute('src') !== imageUrl) {
    if (skeletonEl) skeletonEl.hidden = false;
    if (worldEl) worldEl.hidden = true;
    imgEl.onload = () => {
      if (skeletonEl) skeletonEl.hidden = true;
      if (worldEl) worldEl.hidden = false;
    };
    imgEl.src = imageUrl;
    if (imgEl.complete && imgEl.naturalWidth > 0) {
      if (skeletonEl) skeletonEl.hidden = true;
      if (worldEl) worldEl.hidden = false;
    }
  } else {
    if (skeletonEl) skeletonEl.hidden = true;
    if (worldEl) worldEl.hidden = false;
  }

  const eqs = floor.equipments || [];
  if (pinsEl) {
    pinsEl.innerHTML = eqs.map((eq) => {
      const pos = miniPinPosition(eq, floor);
      if (!pos) return '';
      const cls = miniPinStatusClass(eq.status);
      return `<button
        type="button"
        class="mini-plan-pin ${cls}"
        style="left:${pos.left}%;top:${pos.top}%"
        data-asset-code="${safe(eq.asset_code)}"
        data-eq-id="${safe(eq.id)}"
        title="${safe(eq.asset_code)} — ${safe(eq.equipment_type)} (${safe(eq.status_label)}) · Clique para abrir em 3D"
        aria-label="Abrir ${safe(eq.asset_code)} no modelo 3D"
      ></button>`;
    }).join('');
    pinsEl.querySelectorAll('.mini-plan-pin').forEach((pin) => {
      pin.addEventListener('click', (event) => {
        event.stopPropagation();
        window.location.href = buildMiniPlanUrl('3d', pin.dataset.eqId);
      });
    });
  }

  if (statsEl) {
    const critical = eqs.filter((e) => e.status === 'CRITICAL' || e.status === 'OVERDUE').length;
    const due = eqs.filter((e) => e.status === 'DUE_SOON').length;
    const ok = eqs.filter((e) => e.status === 'OK').length;
    statsEl.innerHTML = `
      ${critical ? `<span class="mini-stat critical"><i></i>${critical} avaria${critical > 1 ? 's' : ''}</span>` : ''}
      ${due ? `<span class="mini-stat due"><i></i>${due} a vencer</span>` : ''}
      <span class="mini-stat ok"><i></i>${ok} em dia</span>
    `;
  }

  if (open3dLink) open3dLink.href = buildMiniPlanUrl('3d');
  if (open2dLink) open2dLink.href = buildMiniPlanUrl('2d');
}

async function refreshMiniPlanData() {
  const aside = document.querySelector('#miniPlanAside');
  if (!aside) return;
  try {
    const res = await fetch('/api/v1/digital-twin/buildings', { cache: 'no-store' });
    if (!res.ok) throw new Error('Falha ao carregar planta 2D');
    const buildings = await res.json();
    if (!Array.isArray(buildings) || !buildings.length) {
      aside.hidden = true;
      return;
    }
    const chosen = buildings.find((b) => (b.floors || []).some((f) => (f.equipments || []).length > 0)) || buildings[0];
    const prevFloorId = miniPlanState.floorId;
    miniPlanState.building = chosen;
    miniPlanState.floorId = chosen.floors?.some((f) => f.id === prevFloorId)
      ? prevFloorId
      : (chosen.floors?.[0]?.id || null);
    renderMiniPlan();
    refreshIcons();
  } catch {
    aside.hidden = true;
  }
}

async function initMiniPlanWidget() {
  const stage = document.querySelector('#miniPlanStage');
  const aside = document.querySelector('#miniPlanAside');
  if (!stage || !aside) return;

  const open3d = () => {
    window.location.href = buildMiniPlanUrl('3d');
  };
  stage.addEventListener('click', open3d);
  stage.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      open3d();
    }
  });

  await refreshMiniPlanData();
}

// --- Modal 5: Empresas certificadas pela ANEPC (Região de Bragança) ---
const anepcContactsDialog = document.querySelector('#anepcContactsDialog');
const anepcContactsList = document.querySelector('#anepcContactsList');
const anepcContactsSubtitle = document.querySelector('#anepcContactsSubtitle');
const anepcPortalLink = document.querySelector('#anepcPortalLink');
const closeAnepcContactsBtn = document.querySelector('#closeAnepcContacts');

if (closeAnepcContactsBtn && anepcContactsDialog) {
  closeAnepcContactsBtn.onclick = () => anepcContactsDialog.close();
}

async function openAnepcContactsModal(equipmentCode, contextText = '') {
  if (!anepcContactsDialog || !anepcContactsList) return;
  if (anepcContactsSubtitle) {
    anepcContactsSubtitle.textContent = `A procurar empresas certificadas pela ANEPC em Bragança para ${equipmentCode}…`;
  }
  anepcContactsList.innerHTML = `
    <div class="skel-card" aria-hidden="true">
      <div class="skel-row-flex"><span class="skel skel-title" style="width:52%;"></span><span class="skel skel-badge" style="width:96px;"></span></div>
      <span class="skel skel-line-sm" style="width:72%;"></span>
      <span class="skel skel-line" style="width:86%;"></span>
    </div>
    <div class="skel-card" aria-hidden="true">
      <div class="skel-row-flex"><span class="skel skel-title" style="width:46%;"></span><span class="skel skel-badge" style="width:96px;"></span></div>
      <span class="skel skel-line-sm" style="width:66%;"></span>
      <span class="skel skel-line" style="width:80%;"></span>
    </div>`;
  anepcContactsDialog.showModal();

  try {
    const params = new URLSearchParams({ equipment_code: equipmentCode, district: 'Bragança' });
    const res = await fetch(`/api/v1/companies/recommended?${params.toString()}`);
    if (!res.ok) throw new Error('Não foi possível consultar as empresas certificadas.');
    const payload = await res.json();

    if (anepcPortalLink && payload.anepc_portal_url) {
      anepcPortalLink.href = payload.anepc_portal_url;
    }
    if (anepcContactsSubtitle) {
      const scopeText = payload.system_type_label ? ` (${payload.system_type_label})` : '';
      anepcContactsSubtitle.textContent = `Empresas com registo ativo na ANEPC no distrito de ${payload.district} habilitadas para ${equipmentCode}${scopeText}.`;
    }

    const companies = Array.isArray(payload.companies) ? payload.companies : [];
    if (!companies.length) {
      anepcContactsList.innerHTML = '<p class="empty">Nenhuma empresa certificada pela ANEPC encontrada para este tipo de equipamento em Bragança.</p>';
      return;
    }

    const buildingLabel = data?.building || 'Edifício';
    anepcContactsList.innerHTML = companies.map((comp) => {
      const subject = encodeURIComponent(`Manutenção SCIE — ${equipmentCode} (${buildingLabel})`);
      const plainMsg = `Bom dia, precisamos de manutenção no equipamento ${equipmentCode} (${buildingLabel}, Bragança). Detalhes: ${contextText || 'Manutenção preventiva / corretiva.'}`;
      const body = encodeURIComponent(plainMsg);
      const waDigits = String(comp.phone || '').replace(/\D+/g, '');
      const waHref = waDigits ? `https://wa.me/${waDigits}?text=${encodeURIComponent(plainMsg)}` : '';
      const mapsQuery = encodeURIComponent(comp.address || `${comp.name}, ${comp.district}, Portugal`);
      const mapsHref = `https://www.google.com/maps/search/?api=1&query=${mapsQuery}`;
      const metaParts = [
        comp.tax_id ? `NIF ${comp.tax_id}` : null,
        comp.anepc_valid_until
          ? `Válido até ${new Date(comp.anepc_valid_until + 'T12:00:00').toLocaleDateString('pt-PT')}`
          : null,
      ].filter(Boolean);
      return `
        <article class="anepc-company-card">
          <div class="anepc-company-top">
            <h3>${safe(comp.name)}</h3>
            <span class="anepc-badge">✓ ${safe(comp.anepc_registration)}</span>
          </div>
          <div class="anepc-company-meta-row">
            <p class="anepc-company-meta">${safe(metaParts.join(' · ') || comp.district)}</p>
            <a class="anepc-maps-link" href="${mapsHref}" target="_blank" rel="noopener" title="${safe(comp.address || comp.district)}">
              <i data-lucide="map-pin" width="12" height="12"></i>
              <span>Mapa ↗</span>
            </a>
          </div>
          <div class="anepc-scopes">
            ${(comp.certified_scope_labels || []).map((lbl) => `<span class="anepc-scope-tag">${safe(lbl)}</span>`).join('')}
          </div>
          <div class="anepc-company-actions">
            ${waHref ? `<a class="anepc-act anepc-act-primary" href="${waHref}" target="_blank" rel="noopener"><i data-lucide="message-circle" width="14" height="14"></i><span>WhatsApp</span></a>` : ''}
            ${comp.email ? `<a class="anepc-act anepc-act-secondary" href="mailto:${safe(comp.email)}?subject=${subject}&body=${body}"><i data-lucide="mail" width="14" height="14"></i><span>E-mail</span></a>` : ''}
            ${comp.phone ? `<button type="button" class="anepc-act anepc-act-secondary" data-copy-phone="${safe(comp.phone)}"><i data-lucide="copy" width="13" height="13"></i><span>Copiar tel.</span></button>` : ''}
          </div>
        </article>`;
    }).join('');

    anepcContactsList.querySelectorAll('[data-copy-phone]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const phone = btn.dataset.copyPhone || '';
        try {
          await navigator.clipboard.writeText(phone);
          const label = btn.querySelector('span');
          if (label) label.textContent = 'Copiado ✓';
          notify(`Telefone copiado: ${phone}`);
          window.setTimeout(() => {
            if (label) label.textContent = 'Copiar tel.';
          }, 1800);
        } catch {
          notify(`Telefone: ${phone}`);
        }
      });
    });
    refreshIcons();
  } catch (err) {
    anepcContactsList.innerHTML = `<p class="form-error-inline">${safe(err.message || 'Erro ao carregar empresas certificadas.')}</p>`;
  }
}

refreshIcons();
initMiniPlanWidget();
getDashboardData().then((result) => {
  data = result;
  renderDashboard();
}).catch(() => { dashboard.innerHTML = '<p class="load-error">Não foi possível carregar os dados.</p>'; });
