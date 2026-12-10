/* Geração única: registos RS, histórico por equipamento e arquivo documental. */
function mergeSafetyReportData(dashboardData, persisted, documents) {
  const groups = {};
  for (let number = 1; number <= 10; number += 1) {
    const key = 'RS' + number;
    groups[key] = [...(persisted.records_by_group?.[key] || [])];
  }
  const add = (key, item, resolution = false) => {
    const docRefs = [];
    if (item.technicalReportDoc) {
      docRefs.push('Laudo: ' + (item.technicalReportDoc.reference || item.technicalReportDoc.file_name));
    }
    if (item.responsibilityTermDoc) {
      docRefs.push('Termo Resp.: ' + (item.responsibilityTermDoc.reference || item.responsibilityTermDoc.file_name));
    }
    const record = {
      id: item.record_id, installation: item.id || item.equipment,
      date: resolution ? item.resolvedAt : item.reportedAt,
      report_reference: item.reference || item.technicalReportDoc?.reference || item.id || '',
      title: resolution ? item.work : item.description,
      location: item.location, company: resolution ? item.provider : '',
      observations: [item.materials, item.notes, ...docRefs].filter(Boolean).join(' · '),
    };
    // Só uma identidade de registo estável permite deduplicar; equipamento pode ter vários eventos.
    if (!record.id || !groups[key].some(row => row.id === record.id)) groups[key].push(record);
  };
  (dashboardData.incidents || []).forEach(item => add('RS3', item));
  (dashboardData.history || []).forEach(item => {
    if (item.description) add('RS3', item);
    add('RS5', item, true);
  });
  return {...dashboardData, ...persisted, building: dashboardData.building || persisted.building,
    records_by_group: groups, documents};
}

function buildSafetyReportHtml(reportPayload) {
  const esc = value => String(value ?? '').replace(/[&<>"']/g,
    c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
  const building = String(reportPayload.building || 'Edifício não identificado').toUpperCase();
  const elaboratingEntity = reportPayload.elaborating_entity || 'MODELLAME · ENGENHARIA';
  const elaborationDate = reportPayload.elaboration_date || new Date().toLocaleDateString('pt-PT');
  const edition = reportPayload.edition || 'Não indicada';
  const recordsByGroup = reportPayload.records_by_group || {};
  const documents = reportPayload.documents || [];
  const MIN_ROWS = 10;
  const padRows = (rows, columns, minRows = MIN_ROWS) => {
    const padded = [...rows];
    while (padded.length < minRows) padded.push('<tr>' + '<td></td>'.repeat(columns) + '</tr>');
    return padded.join('');
  };
  const renderFooter = (pageNum, totalPages) => `
    <table class="maps-footer">
      <tr>
        <td class="ft-entity" rowspan="2">${esc(elaboratingEntity)}</td>
        <td class="ft-meta">Data de Elaboração: ${esc(elaborationDate)}</td>
        <td class="ft-edition" rowspan="2">Edição<br />${esc(edition)}</td>
        <td class="ft-building ft-bold">${esc(building)}</td>
      </tr>
      <tr>
        <td class="ft-meta ft-bold">VI – Registos de Segurança</td>
        <td class="ft-building">Folha <span class="pg-num">${pageNum}</span> de <span class="pg-total">${totalPages}</span></td>
      </tr>
    </table>
  `;

  const renderRS1 = (rows) => {
    const bodyRows = rows.map((r) => {
      const kind = (r.details?.inspection_type || "").toUpperCase();
      return `<tr>
        <td class="center">${esc(r.date)}</td>
        <td class="center">${kind === "VISTORIA" ? esc(r.report_reference) : ""}</td>
        <td class="center">${kind === "INSPECAO" || !kind ? esc(r.report_reference) : ""}</td>
        <td class="center">${kind === "FISCALIZACAO" ? esc(r.report_reference) : ""}</td>
        <td>${esc(r.details?.other_attachments || "")}</td>
        <td>${esc(r.company)}</td>
        <td>${esc(r.intervener_name)}</td>
        <td>${esc(r.intervener_role)}</td>
        <td class="right">${esc(r.cost)}</td>
        <td>${esc(r.observations || r.title)}</td>
        <td class="center">${esc(r.rubric)}</td>
      </tr>`;
    });

    return `
      <table class="rs-table">
        <thead>
          <tr class="title-row"><th colspan="11">${esc(building)}</th></tr>
          <tr class="subtitle-row"><th colspan="11">RS 1 – Relatórios de vistoria, inspeção e fiscalização</th></tr>
          <tr class="col-head">
            <th rowspan="2" style="width:7%">Data</th>
            <th colspan="3" style="width:18%">Ref. Relatório</th>
            <th rowspan="2" style="width:8%">Outros<br />Anexos</th>
            <th colspan="3" style="width:29%">Vistoria / Inspeção / Fiscalização</th>
            <th rowspan="2" style="width:7%">Custo</th>
            <th rowspan="2" style="width:23%">Observações</th>
            <th rowspan="2" style="width:8%">Rúbrica</th>
          </tr>
          <tr class="col-head">
            <th>Vistoria</th>
            <th>Inspeção</th>
            <th>Fiscalização</th>
            <th>Entidade</th>
            <th>Nome</th>
            <th>Função</th>
          </tr>
        </thead>
        <tbody>${padRows(bodyRows, 11, 12)}</tbody>
      </table>
      <div class="rs-notes">
        <p><strong>Notas:</strong></p>
        <p>1 - As vistorias realizam-se para verificação dos projetos a fim de atribuir a licença de utilização (antes da entrada em funcionamento do estabelecimento) ou para verificação do cumprimento dos projetos de alterações, dos estabelecimentos já licenciados.</p>
        <p>2 - As inspeções regulares são feitas para verificar o cumprimento das condições de segurança contra incêndio, ao longo da vida útil dos estabelecimentos.</p>
        <p>3 - As fiscalizações são efetuadas pela Autoridade Nacional de Emergência e Proteção Civil e pela Autoridade de Segurança Alimentar e Económica.</p>
      </div>
    `;
  };

  const renderStandardRS = (rsCode, subtitle, actionColLabel, rows) => {
    const bodyRows = rows.map(
      (r) => `<tr>
        <td>${esc(r.installation)}</td>
        <td class="center">${esc(r.date)}</td>
        <td class="center">${esc(r.report_reference)}</td>
        <td>${esc([r.title, r.description].filter((value, index, values) => value && values.indexOf(value) === index).join("\n"))}</td>
        <td>${esc(r.location)}</td>
        <td>${esc(r.company)}</td>
        <td>${esc(r.intervener_name)}</td>
        <td>${esc(r.intervener_role)}</td>
        <td class="right">${esc(r.cost)}</td>
        <td>${esc(r.observations)}</td>
        <td class="center">${esc(r.rubric)}</td>
      </tr>`
    );

    return `
      <table class="rs-table">
        <thead>
          <tr class="title-row"><th colspan="11">${esc(building)}</th></tr>
          <tr class="subtitle-row"><th colspan="11">${esc(rsCode)} – ${esc(subtitle)}</th></tr>
          <tr class="col-head">
            <th rowspan="2" style="width:9%">Instalação</th>
            <th rowspan="2" style="width:7%">Data</th>
            <th rowspan="2" style="width:8%">Ref.<br />Relatório</th>
            <th rowspan="2" style="width:15%">${esc(actionColLabel)}</th>
            <th rowspan="2" style="width:11%">Local</th>
            <th colspan="3" style="width:24%">Intervenção realizada</th>
            <th rowspan="2" style="width:6%">Custo</th>
            <th rowspan="2" style="width:13%">Observações</th>
            <th rowspan="2" style="width:7%">Rúbrica</th>
          </tr>
          <tr class="col-head">
            <th>Empresa</th>
            <th>Nome</th>
            <th>Função</th>
          </tr>
        </thead>
        <tbody>${padRows(bodyRows, 11)}</tbody>
      </table>
    `;
  };

  const renderRS6 = (rows) => {
    const bodyRows = rows.map(
      (r) => `<tr>
        <td class="center">${esc(r.start_date)}</td>
        <td class="center">${esc(r.start_time)}</td>
        <td class="center">${esc(r.end_date)}</td>
        <td class="center">${esc(r.end_time)}</td>
        <td>${esc(r.title || r.description)}</td>
        <td>${esc(r.location)}</td>
        <td>${esc(r.company)}</td>
        <td>${esc(r.intervener_name)}</td>
        <td>${esc(r.intervener_role)}</td>
        <td class="right">${esc(r.cost)}</td>
        <td class="center">${esc(r.rubric)}</td>
      </tr>`
    );

    return `
      <table class="rs-table">
        <thead>
          <tr class="title-row"><th colspan="11">${esc(building)}</th></tr>
          <tr class="subtitle-row"><th colspan="11">RS 6 – Relatório das modificações, alterações e trabalhos perigosos efetuados</th></tr>
          <tr class="col-head">
            <th colspan="2" style="width:13%">Início</th>
            <th colspan="2" style="width:13%">Fim</th>
            <th rowspan="2" style="width:20%">Modificação/Alteração/<br />Trabalhos Perigosos</th>
            <th rowspan="2" style="width:11%">Local</th>
            <th colspan="3" style="width:27%">Intervenção</th>
            <th rowspan="2" style="width:8%">Custo</th>
            <th rowspan="2" style="width:8%">Rúbrica</th>
          </tr>
          <tr class="col-head">
            <th>Data</th>
            <th>Hora</th>
            <th>Data</th>
            <th>Hora</th>
            <th>Entidade</th>
            <th>Nome</th>
            <th>Função</th>
          </tr>
        </thead>
        <tbody>${padRows(bodyRows, 11)}</tbody>
      </table>
    `;
  };

  const renderRS7 = (rows) => {
    const item = rows[0] || {};
    const desc = rows.length
      ? rows.map((r) => `[${r.date}] ${r.description}`).join("\n\n")
      : "";
    const preventive = item.details?.preventive_measures || "";
    const corrective = item.details?.corrective_actions || "";
    const signLine = item.date ? `${item.date}  ${item.rubric || item.intervener_name || ""}` : "";

    return `
      <table class="rs7-box">
        <thead>
          <tr class="title-row"><th style="text-align:left;background:#fff;font-size:10pt;text-transform:uppercase;">${esc(building)}</th></tr>
          <tr class="subtitle-row"><th style="text-align:left;background:#fff;font-size:9.5pt;">RS 7 – Relatório de ocorrências relacionadas com segurança contra incêndios</th></tr>
        </thead>
        <tbody>
          <tr><td class="rs7-band">Descrição da Ocorrência</td></tr>
          <tr><td class="rs7-content">${esc(desc)}</td></tr>
          <tr><td class="rs7-band">Medida(s) Preventiva(s)</td></tr>
          <tr><td class="rs7-content">${esc(preventive)}</td></tr>
          <tr><td class="rs7-band">Ação (ões) corretiva(s) da Ocorrência</td></tr>
          <tr><td class="rs7-content">${esc(corrective)}</td></tr>
          <tr><td class="rs7-sign">Data / Assinatura: ${esc(signLine)}</td></tr>
        </tbody>
      </table>
    `;
  };

  const renderRS8 = (rows) => {
    const bodyRows = rows.map(
      (r) => `<tr>
        <td class="center">${esc(r.start_date)}</td>
        <td class="center">${esc(r.start_time)}</td>
        <td class="center">${esc(r.end_date)}</td>
        <td class="center">${esc(r.end_time)}</td>
        <td>${esc(r.title || r.description)}</td>
        <td class="center">${esc(r.report_reference)}</td>
        <td>${esc(r.location)}</td>
        <td class="center">${esc(r.rubric)}</td>
      </tr>`
    );

    return `
      <table class="rs-table">
        <thead>
          <tr class="title-row"><th colspan="8">${esc(building)}</th></tr>
          <tr class="subtitle-row"><th colspan="8">RS 8 – Cópias dos relatórios de intervenção dos bombeiros ou outras emergências na entidade</th></tr>
          <tr class="col-head">
            <th colspan="2" style="width:14%">Início</th>
            <th colspan="2" style="width:14%">Fim</th>
            <th rowspan="2" style="width:36%">Intervenção / Emergência</th>
            <th rowspan="2" style="width:14%">Referência do<br />relatório</th>
            <th rowspan="2" style="width:14%">Local</th>
            <th rowspan="2" style="width:8%">Rúbrica</th>
          </tr>
          <tr class="col-head">
            <th>Data</th>
            <th>Hora</th>
            <th>Data</th>
            <th>Hora</th>
          </tr>
        </thead>
        <tbody>${padRows(bodyRows, 8)}</tbody>
      </table>
    `;
  };

  const renderRS9 = (rows) => {
    const bodyRows = rows.map(
      (r) => `<tr>
        <td class="center">${esc(r.date)}</td>
        <td class="center">${esc(r.report_reference)}</td>
        <td>${esc(r.company)}</td>
        <td>${esc(r.intervener_name)}</td>
        <td>${esc(r.intervener_role)}</td>
        <td>${esc(r.location)}</td>
        <td>${esc(r.details?.training_type || r.title)}</td>
        <td class="center">${esc(r.details?.trainees_count ?? "")}</td>
        <td class="right">${esc(r.cost)}</td>
        <td>${esc(r.observations)}</td>
        <td class="center">${esc(r.rubric)}</td>
      </tr>`
    );

    return `
      <table class="rs-table">
        <thead>
          <tr class="title-row"><th colspan="11">${esc(building)}</th></tr>
          <tr class="subtitle-row"><th colspan="11">RS 9 – Relatório das ações de formação</th></tr>
          <tr class="col-head">
            <th rowspan="2" style="width:7%">Data</th>
            <th rowspan="2" style="width:9%">Referência<br />do relatório</th>
            <th colspan="3" style="width:30%">Ação de Formação</th>
            <th rowspan="2" style="width:10%">Local</th>
            <th rowspan="2" style="width:10%">Tipo de<br />Ação</th>
            <th rowspan="2" style="width:8%">N.º de<br />Formandos</th>
            <th rowspan="2" style="width:7%">Custo</th>
            <th rowspan="2" style="width:11%">Observ.</th>
            <th rowspan="2" style="width:8%">Rúbrica</th>
          </tr>
          <tr class="col-head">
            <th>Empresa /<br />Formação Interna</th>
            <th>Nome do<br />Formador</th>
            <th>Função do<br />Formador</th>
          </tr>
        </thead>
        <tbody>${padRows(bodyRows, 11)}</tbody>
      </table>
    `;
  };

  const renderRS10 = (rows) => {
    const bodyRows = rows.map(
      (r) => `<tr>
        <td class="center">${esc(r.date)}</td>
        <td class="center">${esc(r.report_reference)}</td>
        <td>${esc(r.title || r.details?.modality || "")}</td>
        <td>${esc(r.location)}</td>
        <td>${esc(Array.isArray(r.details?.participating_entities) ? r.details.participating_entities.join(", ") : (r.details?.participating_entities || ""))}</td>
        <td class="center">${esc(r.details?.participants_count ?? "")}</td>
        <td class="right">${esc(r.cost)}</td>
        <td>${esc(r.observations)}</td>
        <td class="center">${esc(r.rubric)}</td>
      </tr>`
    );

    return `
      <table class="rs-table">
        <thead>
          <tr class="title-row"><th colspan="9">${esc(building)}</th></tr>
          <tr class="subtitle-row"><th colspan="9">RS 10 – Relatório dos exercícios de simulacro</th></tr>
          <tr class="col-head">
            <th style="width:8%">Data</th>
            <th style="width:10%">Referência<br />do relatório</th>
            <th style="width:16%">Exercício</th>
            <th style="width:12%">Local</th>
            <th style="width:20%">Entidades participantes</th>
            <th style="width:9%">N.º de<br />participantes</th>
            <th style="width:7%">Custo</th>
            <th style="width:10%">Observ.</th>
            <th style="width:8%">Rúbrica</th>
          </tr>
        </thead>
        <tbody>${padRows(bodyRows, 9)}</tbody>
      </table>
    `;
  };


  const definitions = [
    ['RS1', renderRS1],
    ['RS2', rows => renderStandardRS('RS 2', 'Anomalias em instalações técnicas', 'Anomalia', rows)],
    ['RS3', rows => renderStandardRS('RS 3', 'Anomalias em equipamentos e sistemas de segurança', 'Anomalia', rows)],
    ['RS4', rows => renderStandardRS('RS 4', 'Manutenção em instalações técnicas', 'Ação', rows)],
    ['RS5', rows => renderStandardRS('RS 5', 'Manutenção em equipamentos e sistemas de segurança', 'Ação', rows)],
    ['RS6', renderRS6], ['RS7', renderRS7], ['RS8', renderRS8],
    ['RS9', renderRS9], ['RS10', renderRS10],
  ];
  const sheets = [];
  for (const [key, render] of definitions) {
    const rows = recordsByGroup[key] || [];
    const size = key === 'RS7' ? 1 : 10;
    if (!rows.length) sheets.push({key, hasData:false, html:render([])});
    for (let offset = 0; offset < rows.length; offset += size) {
      sheets.push({key, hasData:true, html:render(rows.slice(offset, offset + size))});
    }
  }

  const equipment = new Map();
  const addEvent = (item, kind, text, date) => {
    const id = item.id || item.equipment || 'Sem referência';
    if (!equipment.has(id)) equipment.set(id, {item, events:[]});
    equipment.get(id).events.push({kind, text, date, provider:item.provider,
      materials:item.materials, notes:item.notes});
  };
  (reportPayload.incidents || []).forEach(item => addEvent(item, 'Avaria aberta', item.description, item.reportedAt));
  (reportPayload.history || []).forEach(item => {
    if (item.description) addEvent(item, 'Avaria registada', item.description, item.reportedAt);
    addEvent(item, item.description ? 'Resolução de avaria' : 'Manutenção periódica', item.work, item.resolvedAt);
  });
  (reportPayload.maintenance || []).forEach(item => addEvent(item, 'Manutenção prevista (não realizada)', '', item.dueDate));
  for (const [code, {item, events}] of equipment) {
    const references = documents.flatMap((doc, index) => (doc.equipment_codes || []).includes(code) ? ['D' + String(index + 1).padStart(3, '0')] : []);
    sheets.push({key:'EQUIPMENT', hasData:true, html:`
      <h2>Histórico por equipamento</h2><h3>${esc(item.equipment)} · ${esc(code)}</h3>
      <p>Localização: ${esc(item.location)}</p>
      ${events.map(event => `<article class="event"><h4>${esc(event.kind)} · ${esc(event.date)}</h4><p>${esc(event.text)}</p>
        ${event.provider ? `<p>Executante: ${esc(event.provider)}</p>` : ''}
        ${event.materials ? `<p>Materiais / substituições: ${esc(event.materials)}</p>` : ''}
        ${event.notes ? `<p>Observações: ${esc(event.notes)}</p>` : ''}</article>`).join('')}
      <p>Documentos associados: ${esc(references.join(', ') || 'Nenhum')}</p>`});
  }

  const types = {
    TECHNICAL_REPORT: 'Laudo técnico / Relatório de manutenção',
    RESPONSIBILITY_TERM: 'Declaração / Termo de responsabilidade',
    FIREFIGHTER_REPORT: 'Relatório de intervenção dos bombeiros',
    INSPECTION_REPORT: 'Relatório de inspeção',
    PHOTO_EVIDENCE: 'Fotografia de evidência',
    CERTIFICATE: 'Certificado',
    OTHER: 'Outro documento',
  };
  const isImageFile = (fileName) => /\.(jpe?g|png|webp)$/i.test(String(fileName || ''));
  const techReportDocs = documents.filter(d => d.document_type === 'TECHNICAL_REPORT');
  const respTermDocs = documents.filter(d => d.document_type === 'RESPONSIBILITY_TERM');
  const orderedDocs = [
    ...techReportDocs,
    ...respTermDocs,
    ...documents.filter(d => d.document_type !== 'TECHNICAL_REPORT' && d.document_type !== 'RESPONSIBILITY_TERM'),
  ];

  // Quadro índice obrigatório de Laudos Técnicos e Declarações de Responsabilidade para inspeção
  if (orderedDocs.length) {
    sheets.push({
      key: 'DOCUMENTS',
      hasData: true,
      useMasthead: true,
      html: `
        <section class="report-documents">
          <h2>Anexo Documental para Inspeção — Laudos Técnicos e Declarações de Responsabilidade</h2>
          <p class="doc-summary-strip">
            <strong>Laudos técnicos arquivados:</strong> ${techReportDocs.length} &nbsp;·&nbsp;
            <strong>Declarações / Termos de responsabilidade:</strong> ${respTermDocs.length} &nbsp;·&nbsp;
            <strong>Total de documentos:</strong> ${orderedDocs.length} (retenção legal mínima: 10 anos)
          </p>
          <table class="rs-table" style="margin-top: 8px;">
            <thead>
              <tr class="col-head">
                <th style="width:7%">Cód.</th>
                <th style="width:20%">Tipo de Documento</th>
                <th style="width:22%">Título / Referência</th>
                <th style="width:16%">Emissor</th>
                <th style="width:9%">Emissão</th>
                <th style="width:14%">Equipamentos</th>
                <th style="width:12%">Ficheiro Original</th>
              </tr>
            </thead>
            <tbody>
              ${orderedDocs.map((doc, idx) => `<tr>
                <td class="center"><strong>D${String(idx + 1).padStart(3, '0')}</strong></td>
                <td>${esc(types[doc.document_type] || doc.document_type)}</td>
                <td><strong>${esc(doc.title)}</strong>${doc.reference ? `<br />Ref.: ${esc(doc.reference)}` : ''}</td>
                <td>${esc(doc.issuer || '—')}</td>
                <td class="center">${esc(doc.issued_at || '—')}</td>
                <td>${esc((doc.equipment_codes || []).join(', ') || 'Geral do edifício')}</td>
                <td>${esc(doc.file_name)}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </section>`,
    });
  }

  orderedDocs.forEach((doc, index) => {
    const annexTag = doc.document_type === 'TECHNICAL_REPORT'
      ? 'Anexo A · Laudo Técnico'
      : doc.document_type === 'RESPONSIBILITY_TERM'
        ? 'Anexo B · Declaração de Responsabilidade'
        : 'Anexo Documental';
    const downloadUrl = `${location.origin}/api/v1/documents/${encodeURIComponent(doc.id)}/download`;
    const inlineUrl = `${downloadUrl}?inline=true`;
    const mediaHtml = isImageFile(doc.file_name)
      ? `<div class="doc-media-preview"><img src="${inlineUrl}" alt="${esc(doc.title)}" /></div>`
      : `<p class="doc-pdf-link"><a href="${downloadUrl}" target="_blank" rel="noopener">Abrir / Descarregar documento original (PDF): ${esc(doc.file_name)}</a></p>`;

    sheets.push({
      key: 'DOCUMENTS',
      hasData: true,
      useMasthead: true,
      html: `
        <section class="report-documents">
          <h2>${annexTag} · D${String(index + 1).padStart(3, '0')}</h2>
          <h3>${esc(doc.title)}</h3>
          <table class="doc-meta-table">
            <tr>
              <td><b>Tipo:</b> ${esc(types[doc.document_type] || doc.document_type)}</td>
              <td><b>Referência:</b> ${esc(doc.reference || 'Não informada')}</td>
              <td><b>Data de emissão:</b> ${esc(doc.issued_at || 'Não informada')}</td>
            </tr>
            <tr>
              <td><b>Empresa / Técnico emissor:</b> ${esc(doc.issuer || 'Não informado')}</td>
              <td colspan="2"><b>Equipamentos abrangidos:</b> ${esc((doc.equipment_codes || []).join(', ') || 'Geral do edifício')}</td>
            </tr>
          </table>
          <div class="doc-summary-box">
            <strong>Conteúdo / Informações registadas para inspeção:</strong>
            <p class="preserve-lines">${esc(doc.summary || 'Sem resumo adicional.')}</p>
          </div>
          ${mediaHtml}
          <p class="document-checksum">
            Recebido em: ${esc(doc.created_at?.slice(0, 10))} · Conservar obrigatoriamente até: ${esc(doc.retain_until)}<br />
            ID: ${esc(doc.id)} · Integridade SHA-256: ${esc(doc.sha256_hash)}
          </p>
        </section>`,
    });
  });

  if (!orderedDocs.length) {
    sheets.push({
      key: 'DOCUMENTS',
      hasData: false,
      useMasthead: true,
      html: '<h2>Anexo Documental — Laudos Técnicos e Declarações de Responsabilidade</h2><p>Sem documentos arquivados até ao momento.</p>',
    });
  }

  const masthead = `<header class="report-masthead"><img src="${location.origin}/static/images/brand/logo-big.png" alt="modellame"><div><strong>MODELLAME</strong><small>ENGENHARIA · SEGURANÇA CONTRA INCÊNDIOS</small></div></header>`;
  return `<!doctype html><html lang="pt-PT"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>VI – Registos de Segurança — ${esc(building)}</title>
    <link rel="icon" type="image/x-icon" href="${location.origin}/static/images/brand/logo.ico">
    <link rel="stylesheet" href="${location.origin}/static/dashboard/letterhead.css">
    </head><body><div class="toolbar"><div class="toolbar-left"><strong>VI – Registos de Segurança</strong><span>${esc(building)}</span></div>
    <div class="toolbar-actions"><select id="rsFilter" aria-label="Filtrar folhas do relatório">
    <option value="ALL">Relatório completo para inspeção (RS 1–10 + Laudos e Termos)</option>
    <option value="FILLED">Apenas folhas com registos e anexos</option>
    ${definitions.map(([key]) => `<option value="${key}">${key}</option>`).join('')}
    <option value="EQUIPMENT">Histórico por equipamento</option>
    <option value="DOCUMENTS">Anexos: Laudos Técnicos e Declarações</option>
    </select><button class="btn-print" onclick="window.print()">Imprimir / Guardar PDF</button></div></div>
    <p id="emptyFilter" hidden>Não existem registos para este filtro.</p>
    ${sheets.map((sheet, index) => `<section class="sheet" data-rs="${sheet.key}" data-has-data="${sheet.hasData ? '1' : '0'}">
      ${sheet.useMasthead || sheet.key === 'EQUIPMENT' ? masthead : ''}<div class="sheet-body">${sheet.html}</div>${renderFooter(index + 1, sheets.length)}</section>`).join('')}
    <script>
      const select = document.getElementById('rsFilter');
      const sheets = [...document.querySelectorAll('.sheet')];
      function applyFilter() {
        const visible = [];
        sheets.forEach(sheet => {
          const show = select.value === 'ALL' || (select.value === 'FILLED' && sheet.dataset.hasData === '1') || select.value === sheet.dataset.rs;
          sheet.hidden = !show;
          if (show) visible.push(sheet);
        });
        document.getElementById('emptyFilter').hidden = visible.length > 0;
        visible.forEach((sheet, index) => {
          sheet.querySelector('.pg-num').textContent = String(index + 1);
          sheet.querySelector('.pg-total').textContent = String(visible.length);
        });
      }
      select.addEventListener('change', applyFilter);
      applyFilter();
    <\/script></body></html>`;
}

function generateSafetyReport(reportPayload, reportWindow = null) {
  // Construir antes de alterar o documento permite ao chamador exibir qualquer erro.
  const html = buildSafetyReportHtml(reportPayload);
  const report = reportWindow || window.open('', '_blank');
  if (!report || report.closed) return false;
  report.document.open();
  report.document.write(html);
  report.document.close();
  return true;
}
