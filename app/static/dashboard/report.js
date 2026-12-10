/* Relatório imprimível: agrupa eventos pela referência estável do equipamento. */
function generateSafetyReport(data, reportWindow = null) {
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const groups = new Map();
  const add = (item, kind) => {
    if (!groups.has(item.equipment)) groups.set(item.equipment, new Map());
    const category = groups.get(item.equipment);
    if (!category.has(item.id)) category.set(item.id, {item, events: []});
    category.get(item.id).events.push({item, kind});
  };
  data.incidents.forEach(item => add(item, 'Avaria aberta'));
  data.history.forEach(item => add(item, item.description ? 'Resolução de avaria' : 'Manutenção periódica'));
  data.maintenance.forEach(item => add(item, 'Manutenção prevista'));
  const report = reportWindow || window.open('', '_blank');
  if (!report) return false;
  const content = [...groups].map(([category, equipment]) => `<section><h2>${escape(category)}</h2>${[...equipment.values()].map(({item, events}) => `<article><h3>${escape(item.id)}</h3><p class="location">Localização: ${escape(item.location)}</p>${events.map(({item: event, kind}) => `<div class="event"><h4>${escape(kind)} <span>${escape(event.resolvedAt || event.reportedAt || event.dueDate)}</span></h4>${event.description ? `<p><b>Avaria registada em ${escape(event.reportedAt)}:</b> ${escape(event.description)}</p>` : ''}${event.work ? `<p><b>Trabalho realizado:</b> ${escape(event.work)}</p>` : ''}${event.provider ? `<p><b>Executante:</b> ${escape(event.provider)}</p>` : ''}${event.materials ? `<p><b>Materiais / substituições:</b> ${escape(event.materials)}</p>` : ''}${event.notes ? `<p><b>Observações:</b> ${escape(event.notes)}</p>` : ''}</div>`).join('')}</article>`).join('')}</section>`).join('');
  report.document.write(`<!doctype html><html lang="pt-PT"><head><meta charset="utf-8"><title>Registo de segurança — ${escape(data.building)}</title><style>
  *{box-sizing:border-box}body{margin:0;background:#e8e9eb;color:#222;font:11pt/1.6 Arial,sans-serif}.toolbar{max-width:210mm;margin:20px auto;text-align:right}button{background:#222;color:white;border:0;padding:12px 20px;border-radius:6px;cursor:pointer}.paper{width:210mm;margin:20px auto;padding:18mm;background:white}header{display:flex;align-items:center;justify-content:space-between;border-bottom:3px solid #222;padding-bottom:8mm}header img{width:40mm;filter:brightness(0)}header div{text-align:right;font-size:9pt;letter-spacing:1px}h1{font-size:25pt;line-height:1.2;margin:12mm 0 3mm}h2{font-size:14pt;border-bottom:1px solid #aaa;padding-bottom:3mm;margin-top:10mm}h3{font-size:12pt;margin-bottom:0}h4{font-size:10pt;margin:0}h4 span{float:right;font-weight:normal}.meta{display:grid;grid-template-columns:1fr 1fr;border-block:1px solid #ddd;padding:5mm 0;margin:8mm 0}.meta small{display:block;color:#525252}.location{color:#525252;margin-top:0;font-size:10pt}.event{border-left:2px solid #aaa;padding:3mm 5mm;margin:4mm 0;break-inside:avoid}.event p{margin:2mm 0;font-size:10pt}footer{margin-top:12mm;border-top:1px solid #aaa;padding-top:4mm;color:#525252;font-size:8pt}article{margin-bottom:7mm}@page{size:A4;margin:16mm}@media print{body{background:white}.toolbar{display:none}.paper{width:auto;margin:0;padding:0}h2,h3{break-after:avoid}}
  </style></head><body><div class="toolbar"><button onclick="window.print()">Imprimir / Guardar PDF</button></div><main class="paper"><header><img src="${location.origin}/static/images/brand/logo-big.png" alt="modellame"><div>ENGENHARIA<br>SEGURANÇA CONTRA INCÊNDIOS</div></header><h1>Registo de segurança</h1><p>Avarias, intervenções e manutenção de equipamentos</p><div class="meta"><div><small>EDIFÍCIO</small><strong>${escape(data.building)}</strong><small>RESPONSÁVEL DE SEGURANÇA</small>${escape(data.manager)}</div><div><small>DATA DE EMISSÃO</small>${new Date().toLocaleDateString('pt-PT')}<small>ÂMBITO</small>Todos os registos disponíveis</div></div>${content || '<p>Sem registos disponíveis.</p>'}<footer>modellame · Segurança contra incêndios<br>Referências de equipamento identificam os pontos de instalação, preservando o histórico após substituições.<br>Relatório dos registos disponíveis; não substitui laudos ou termos de responsabilidade. Documentos anexos não disponibilizados nesta demonstração.</footer></main></body></html>`);
  report.document.close();
  const documents = data.documents || [];
  const attachmentSection = report.document.createElement('section');
  attachmentSection.className = 'report-documents';
  attachmentSection.innerHTML = `<h2>Arquivo documental · ${documents.length} documento(s)</h2><p>Informações transcritas no registo do documento. Consulte os originais para o conteúdo integral.</p>${documents.map((doc, index) => `<article><h3>D${String(index + 1).padStart(3, '0')} · ${escape(doc.title)}</h3><p><b>Tipo:</b> ${escape(typeof documentTypes !== 'undefined' ? documentTypes[doc.document_type] || doc.document_type : doc.document_type)}<br><b>Referência:</b> ${escape(doc.reference || 'Não informada')}<br><b>Emissor:</b> ${escape(doc.issuer)}<br><b>Emissão:</b> ${escape(doc.issued_at || 'Não informada')}<br><b>Equipamentos:</b> ${escape(doc.equipment_codes.join(', ') || 'Geral do edifício')}</p><p style="white-space:pre-wrap"><b>Informações registadas:</b><br>${escape(doc.summary)}</p><p><b>Recebido:</b> ${escape(doc.created_at.slice(0, 10))} · <b>Retenção mínima até:</b> ${escape(doc.retain_until)}</p><p><a href="${location.origin}/api/v1/documents/${encodeURIComponent(doc.id)}/download">Original: ${escape(doc.file_name)}</a></p><p class="document-checksum">ID: ${escape(doc.id)}<br>SHA-256: ${escape(doc.sha256_hash)}</p></article>`).join('') || '<p>Sem documentos arquivados.</p>'}`;
  const footer = report.document.querySelector('footer');
  footer.before(attachmentSection);
  footer.textContent = 'modellame · Segurança contra incêndios — Referências identificam os pontos de instalação e preservam o histórico após substituições. Relatório dos registos disponíveis; não substitui laudos ou termos de responsabilidade originais.';
  report.document.querySelectorAll('article').forEach(article => {
    const equipmentCode = article.querySelector('h3')?.textContent;
    const references = documents.flatMap((doc, index) => doc.equipment_codes.includes(equipmentCode) ? ['D' + String(index + 1).padStart(3, '0')] : []);
    if (references.length) {
      const note = report.document.createElement('p');
      note.textContent = 'Documentos associados: ' + references.join(', ') + ' — consulte o arquivo documental no final.';
      article.append(note);
    }
  });
  const design = report.document.createElement('link');
  design.rel = 'stylesheet';
  design.href = location.origin + '/static/dashboard/letterhead.css';
  report.document.head.appendChild(design);
  const masthead = report.document.querySelector('header div');
  masthead.innerHTML = '<strong class="wordmark">MODELLAME</strong><span>ENGENHARIA · SEGURANÇA CONTRA INCÊNDIOS</span><small>REGISTOS DO EDIFÍCIO</small>';
  const title = report.document.querySelector('h1');
  title.insertAdjacentHTML('beforebegin', '<p class="document-kicker">MANUTENÇÃO &amp; SEGURANÇA / RELATÓRIO</p>');
  return true;
}
