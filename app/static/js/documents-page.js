/* Página dedicada de Arquivo Documental — SOTER */
(function initDocumentsPage() {
  const listEl = document.getElementById('documentsList');
  const subtitleEl = document.getElementById('docsCountSubtitle');
  const searchInput = document.getElementById('docSearchInput');
  const typeFilter = document.getElementById('docTypeFilter');
  const openAddBtn = document.getElementById('openAddDocBtn');

  const documentDialog = document.getElementById('documentDialog');
  const documentForm = document.getElementById('documentForm');
  const documentError = document.getElementById('documentError');
  const closeDocumentBtn = document.getElementById('closeDocument');
  const saveDocumentBtn = document.getElementById('saveDocument');
  const extractionStatus = document.getElementById('extractionStatus');
  const retryExtraction = document.getElementById('retryExtraction');

  const DOCUMENT_TYPES = {
    TECHNICAL_REPORT: 'Laudo técnico',
    RESPONSIBILITY_TERM: 'Termo de responsabilidade',
    FIREFIGHTER_REPORT: 'Relatório dos bombeiros',
    INSPECTION_REPORT: 'Relatório de inspeção',
    PHOTO_EVIDENCE: 'Fotografia de evidência',
    CERTIFICATE: 'Certificado',
    OTHER: 'Outro documento',
  };

  const suggestionFields = ['title', 'document_type', 'issued_at', 'issuer', 'reference', 'equipment_codes', 'summary'];
  const editedFields = new Set();
  const automaticValues = new Map();
  let documentsCache = [];
  let savingDocument = false;
  let extractionVersion = 0;
  let extractionController = null;

  function escapeHtml(val) {
    return String(val ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
  }

  function displayDate(value) {
    return value ? new Date(value.slice(0, 10) + 'T12:00:00').toLocaleDateString('pt-PT') : 'Não informada';
  }

  function notify(msg) {
    if (typeof window.soterNotify === 'function') window.soterNotify(msg);
  }

  function cancelExtraction() {
    extractionVersion += 1;
    if (extractionController) extractionController.abort();
    saveDocumentBtn.disabled = savingDocument;
    documentForm.removeAttribute('aria-busy');
  }

  async function extractSelectedDocument() {
    if (savingDocument) return;
    cancelExtraction();
    const version = extractionVersion;
    const file = documentForm.elements.file.files[0];
    retryExtraction.hidden = true;
    if (!file) {
      extractionStatus.textContent = 'Selecione um documento para preencher automaticamente.';
      return;
    }
    if (!file.size || file.size > 15 * 1024 * 1024) {
      extractionStatus.textContent = 'Escolha um ficheiro não vazio de até 15 MB.';
      return;
    }

    const controller = new AbortController();
    extractionController = controller;
    const timer = setTimeout(() => controller.abort(), 65000);
    const payload = new FormData();
    payload.append('file', file);
    extractionStatus.textContent = 'A ler o documento… Pode editar os campos enquanto aguarda.';
    documentForm.setAttribute('aria-busy', 'true');
    saveDocumentBtn.disabled = true;

    try {
      const response = await fetch('/api/v1/documents/extract', {
        method: 'POST',
        body: payload,
        signal: controller.signal,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error?.message || 'Não foi possível ler o documento.');
      if (version !== extractionVersion) return;

      let filled = 0;
      for (const name of suggestionFields) {
        const field = documentForm.elements.namedItem(name);
        const value = result[name];
        if (editedFields.has(name) || typeof value !== 'string' || !value.trim()) continue;
        if (name === 'document_type' && ![...field.options].some((opt) => opt.value === value)) continue;
        field.value = value;
        automaticValues.set(name, field.value);
        filled += 1;
      }
      extractionStatus.textContent = filled
        ? 'Campos preenchidos. Reveja as sugestões e complete o que falta. As suas edições foram preservadas.'
        : 'Não foram encontrados novos campos para preencher. Complete manualmente.';
    } catch (error) {
      if (version !== extractionVersion) return;
      extractionStatus.textContent = (error.name === 'AbortError'
        ? 'A leitura demorou demasiado.' : error.message) + ' Pode preencher manualmente ou tentar novamente.';
      retryExtraction.hidden = false;
    } finally {
      clearTimeout(timer);
      if (version === extractionVersion) {
        saveDocumentBtn.disabled = savingDocument;
        documentForm.removeAttribute('aria-busy');
      }
    }
  }

  function renderDocuments() {
    const q = (searchInput.value || '').trim().toLowerCase();
    const typeVal = typeFilter.value;

    const filtered = documentsCache.filter((doc) => {
      if (typeVal && doc.document_type !== typeVal) return false;
      if (!q) return true;
      const haystack = [
        doc.title,
        doc.reference,
        doc.issuer,
        doc.summary,
        doc.file_name,
        ...(doc.equipment_codes || []),
      ].join(' ').toLowerCase();
      return haystack.includes(q);
    });

    if (subtitleEl) {
      subtitleEl.textContent = `${documentsCache.length} documento(s) arquivado(s) · Originais conservados por, no mínimo, 10 anos.`;
    }

    if (!filtered.length) {
      listEl.innerHTML = documentsCache.length
        ? '<div class="docs-empty">Nenhum documento corresponde aos filtros aplicados.</div>'
        : '<div class="docs-empty">Ainda não há documentos arquivados. Utilize “+ Adicionar documento” para guardar o primeiro.</div>';
      return;
    }

    listEl.innerHTML = filtered.map((doc) => {
      const codes = (doc.equipment_codes || []).length
        ? doc.equipment_codes.join(', ')
        : 'Documento geral do edifício';
      return `
        <article class="doc-item">
          <div class="doc-item-top">
            <h2>${escapeHtml(doc.title)}</h2>
            <span class="doc-type-badge">${escapeHtml(DOCUMENT_TYPES[doc.document_type] || doc.document_type)}</span>
          </div>
          <p class="doc-meta-line">
            <span><strong>Emissor:</strong> ${escapeHtml(doc.issuer)}</span>
            <span><strong>Emissão:</strong> ${displayDate(doc.issued_at)}</span>
            <span><strong>Ref.:</strong> ${escapeHtml(doc.reference || 'Sem referência')}</span>
            <span><strong>Equipamentos:</strong> ${escapeHtml(codes)}</span>
          </p>
          <p class="doc-summary">${escapeHtml(doc.summary)}</p>
          <div class="doc-footer">
            <span class="doc-retention">Recebido em ${displayDate(doc.created_at)} · Conservar até ${displayDate(doc.retain_until)}</span>
            <a class="btn-secondary" href="/api/v1/documents/${encodeURIComponent(doc.id)}/download">
              Descarregar original · ${escapeHtml(doc.file_name)}
            </a>
          </div>
          <details class="doc-integrity">
            <summary>Integridade do original (SHA-256)</summary>
            <code>${escapeHtml(doc.sha256_hash)}</code>
          </details>
        </article>
      `;
    }).join('');
  }

  async function loadDocuments() {
    try {
      const res = await fetch('/api/v1/documents');
      if (!res.ok) throw new Error('Não foi possível carregar os documentos.');
      const list = await res.json();
      documentsCache = Array.isArray(list) ? list : [];
      listEl.removeAttribute('aria-busy');
      renderDocuments();
    } catch (err) {
      listEl.removeAttribute('aria-busy');
      listEl.innerHTML = `<div class="docs-empty">${escapeHtml(err.message || 'Erro ao carregar documentos.')}</div>`;
    }
  }

  openAddBtn.addEventListener('click', () => {
    documentError.hidden = true;
    documentForm.elements.issued_at.max = new Date().toISOString().slice(0, 10);
    documentDialog.showModal();
  });

  closeDocumentBtn.addEventListener('click', () => {
    if (!savingDocument) documentDialog.close();
  });

  documentDialog.addEventListener('cancel', (event) => {
    if (savingDocument) event.preventDefault();
  });

  documentDialog.addEventListener('close', () => {
    cancelExtraction();
    if (documentForm.elements.file.files.length) {
      extractionStatus.textContent = 'Pode continuar a editar ou repetir a extração.';
      retryExtraction.hidden = false;
    }
  });

  documentForm.addEventListener('input', (event) => {
    if (suggestionFields.includes(event.target.name)) editedFields.add(event.target.name);
  });

  documentForm.elements.file.addEventListener('change', () => {
    for (const [name, value] of automaticValues) {
      const field = documentForm.elements.namedItem(name);
      if (!editedFields.has(name) && field.value === value) {
        field.value = name === 'document_type' ? 'OTHER' : '';
      }
    }
    automaticValues.clear();
    extractSelectedDocument();
  });

  retryExtraction.addEventListener('click', extractSelectedDocument);

  documentForm.addEventListener('reset', () => {
    cancelExtraction();
    editedFields.clear();
    automaticValues.clear();
    retryExtraction.hidden = true;
    extractionStatus.textContent = 'Selecione um documento para preencher automaticamente.';
  });

  documentForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (savingDocument) return;
    const values = new FormData(documentForm);
    const file = values.get('file');
    documentError.hidden = true;
    if (!file || !file.size || file.size > 15 * 1024 * 1024) {
      documentError.textContent = 'Escolha um ficheiro não vazio de até 15 MB.';
      documentError.hidden = false;
      return;
    }
    const metadata = Object.fromEntries([...values].filter(([key]) => key !== 'file'));
    const payload = new FormData();
    payload.append('metadata', JSON.stringify(metadata));
    payload.append('file', file);

    cancelExtraction();
    savingDocument = true;
    documentForm.elements.file.disabled = true;
    saveDocumentBtn.disabled = true;
    saveDocumentBtn.textContent = 'A guardar…';
    closeDocumentBtn.disabled = true;

    try {
      const response = await fetch('/api/v1/documents', { method: 'POST', body: payload });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error?.message || 'Não foi possível guardar o documento.');
      documentDialog.close();
      documentForm.reset();
      notify('Documento guardado. Disponível no arquivo e no relatório.');
      await loadDocuments();
    } catch (error) {
      documentError.textContent = error.message;
      documentError.hidden = false;
    } finally {
      savingDocument = false;
      documentForm.elements.file.disabled = false;
      saveDocumentBtn.disabled = false;
      saveDocumentBtn.textContent = 'Guardar documento';
      closeDocumentBtn.disabled = false;
    }
  });

  searchInput.addEventListener('input', renderDocuments);
  typeFilter.addEventListener('change', renderDocuments);

  loadDocuments();
})();
