/* Originais e metadados persistidos na API Python, nunca em localStorage. */
const documentDialog = document.querySelector('#documentDialog');
const documentForm = document.querySelector('#documentForm');
const documentError = document.querySelector('#documentError');
const documentTypes = {
  TECHNICAL_REPORT: 'Laudo técnico', RESPONSIBILITY_TERM: 'Termo de responsabilidade',
  INSPECTION_REPORT: 'Relatório de inspeção', PHOTO_EVIDENCE: 'Fotografia de evidência',
  CERTIFICATE: 'Certificado', OTHER: 'Outro documento',
};
let savingDocument = false;
let documentViewRequest = 0;
let extractionVersion = 0;
let extractionController;
const editedFields = new Set();
const automaticValues = new Map();
const extractionStatus = document.querySelector('#extractionStatus');
const retryExtraction = document.querySelector('#retryExtraction');
const suggestionFields = ['title', 'document_type', 'issued_at', 'issuer', 'reference', 'equipment_codes', 'summary'];

documentForm.addEventListener('input', event => {
  if (suggestionFields.includes(event.target.name)) editedFields.add(event.target.name);
});

function cancelExtraction() {
  extractionVersion += 1;
  extractionController?.abort();
  document.querySelector('#saveDocument').disabled = savingDocument;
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
  document.querySelector('#saveDocument').disabled = true;
  try {
    const response = await fetch('/api/v1/documents/extract', {
      method: 'POST', body: payload, signal: controller.signal,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error?.message || 'Não foi possível ler o documento.');
    if (version !== extractionVersion) return;
    let filled = 0;
    for (const name of suggestionFields) {
      const field = documentForm.elements.namedItem(name);
      const value = result[name];
      if (editedFields.has(name) || typeof value !== 'string' || !value.trim()) continue;
      if (name === 'document_type' && ![...field.options].some(option => option.value === value)) continue;
      field.value = value;
      automaticValues.set(name, field.value);
      filled += 1;
    }
    extractionStatus.textContent = filled
      ? 'Campos preenchidos. Reveja as sugestões e complete o que falta. As suas edições foram preservadas.'
      : 'Não foram encontrados novos campos para preencher. Complete manualmente; as suas edições foram preservadas.';
  } catch (error) {
    if (version !== extractionVersion) return;
    extractionStatus.textContent = (error.name === 'AbortError'
      ? 'A leitura demorou demasiado.' : error.message) + ' Pode preencher manualmente ou tentar novamente.';
    retryExtraction.hidden = false;
  } finally {
    clearTimeout(timer);
    if (version === extractionVersion) {
      document.querySelector('#saveDocument').disabled = savingDocument;
      documentForm.removeAttribute('aria-busy');
    }
  }
}

documentForm.elements.file.addEventListener('change', () => {
  // Ao trocar o ficheiro, não reutiliza sugestões automáticas do documento anterior.
  for (const [name, value] of automaticValues) {
    const field = documentForm.elements.namedItem(name);
    if (!editedFields.has(name) && field.value === value) {
      field.value = name === 'document_type' ? 'OTHER' : '';
    }
  }
  automaticValues.clear();
  extractSelectedDocument();
});
retryExtraction.onclick = extractSelectedDocument;
documentForm.addEventListener('reset', () => {
  cancelExtraction();
  editedFields.clear();
  automaticValues.clear();
  retryExtraction.hidden = true;
  extractionStatus.textContent = 'Selecione um documento para preencher automaticamente.';
});
documentDialog.addEventListener('close', () => {
  cancelExtraction();
  if (documentForm.elements.file.files.length) {
    extractionStatus.textContent = 'Pode continuar a editar ou repetir a extração.';
    retryExtraction.hidden = false;
  }
});

async function fetchDocuments() {
  const response = await fetch('/api/v1/documents');
  if (!response.ok) throw new Error('Não foi possível consultar os documentos. Tente novamente.');
  return response.json();
}

function displayDate(value) {
  return value ? new Date(value.slice(0, 10) + 'T12:00:00').toLocaleDateString('pt-PT') : 'Não informada';
}

async function showDocuments() {
  const requestId = ++documentViewRequest;
  dashboard.hidden = true;
  resolution.hidden = false;
  resolution.dataset.view = 'documents';
  document.querySelector('#sideMenu').classList.remove('open');
  resolution.innerHTML = '<p role="status" data-doc-loading>A carregar documentos…</p>';
  try {
    const documents = await fetchDocuments();
    if (requestId !== documentViewRequest || resolution.hidden || !resolution.querySelector('[data-doc-loading]')) return;
    resolution.innerHTML = `<button type="button" class="back-link" id="backFromDocuments">← Voltar ao dashboard</button><div class="document-list-heading"><h2>Arquivo documental</h2><p>${documents.length} documento(s) · Originais conservados por, no mínimo, 10 anos.</p></div><div class="document-list">${documents.map(doc => `<article class="document-card"><h3>${safe(doc.title)}</h3><p class="document-meta">${safe(documentTypes[doc.document_type] || doc.document_type)} · ${safe(doc.issuer)} · Emissão: ${displayDate(doc.issued_at)}</p><p class="document-meta">${safe(doc.reference || 'Sem referência')} · ${safe(doc.equipment_codes.join(', ') || 'Documento geral do edifício')}</p><p>${safe(doc.summary)}</p><p class="document-meta">Recebido: ${displayDate(doc.created_at)} · Conservar pelo menos até ${displayDate(doc.retain_until)}</p><a href="/api/v1/documents/${encodeURIComponent(doc.id)}/download">Descarregar original · ${safe(doc.file_name)}</a><details><summary>Integridade do original</summary><p><code>SHA-256: ${safe(doc.sha256_hash)}</code></p></details></article>`).join('') || '<p class="empty">Ainda não há documentos. Utilize “+ Adicionar documento” para guardar o primeiro.</p>'}</div>`;
    document.querySelector('#backFromDocuments').onclick = closeResolution;
  } catch (error) {
    if (requestId !== documentViewRequest || resolution.hidden || !resolution.querySelector('[data-doc-loading]')) return;
    resolution.innerHTML = `<p role="alert">${safe(error.message)}</p><button class="text-button" id="retryDocuments">Tentar novamente</button>`;
    document.querySelector('#retryDocuments').onclick = showDocuments;
  }
}

document.querySelector('#addDocument').onclick = () => {
  documentError.hidden = true;
  documentForm.elements.issued_at.max = new Date().toISOString().slice(0, 10);
  documentDialog.showModal();
};
document.querySelector('#closeDocument').onclick = () => { if (!savingDocument) documentDialog.close(); };
documentDialog.addEventListener('cancel', event => { if (savingDocument) event.preventDefault(); });
document.querySelector('#documentsButton').onclick = showDocuments;

documentForm.onsubmit = async event => {
  event.preventDefault();
  if (savingDocument) return;
  const values = new FormData(documentForm);
  const file = values.get('file');
  documentError.hidden = true;
  if (!file.size || file.size > 15 * 1024 * 1024) {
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
  document.querySelector('#saveDocument').disabled = true;
  document.querySelector('#saveDocument').textContent = 'A guardar…';
  document.querySelector('#closeDocument').disabled = true;
  try {
    const response = await fetch('/api/v1/documents', {method: 'POST', body: payload});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error?.message || 'Não foi possível guardar o documento.');
    documentDialog.close();
    documentForm.reset();
    notify('Documento guardado. Disponível no arquivo e no relatório.');
    await showDocuments();
  } catch (error) {
    documentError.textContent = error.message;
    documentError.hidden = false;
  } finally {
    savingDocument = false;
    documentForm.elements.file.disabled = false;
    document.querySelector('#saveDocument').disabled = false;
    document.querySelector('#saveDocument').textContent = 'Guardar documento';
    document.querySelector('#closeDocument').disabled = false;
  }
};

document.querySelector('#reportButton').onclick = async () => {
  if (!data) return notify('Aguarde o carregamento dos dados do edifício.');
  const reportWindow = window.open('', '_blank');
  if (!reportWindow) return notify('Permita abrir o relatório numa nova janela.');
  reportWindow.document.body.textContent = 'A preparar relatório e documentos…';
  try {
    const documents = await fetchDocuments();
    generateSafetyReport({...data, documents}, reportWindow);
  } catch (error) {
    reportWindow.document.body.textContent = error.message + ' O relatório não foi gerado para evitar omitir documentos.';
    notify(error.message);
  }
};
