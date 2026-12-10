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
/* Exportação oficial no formato Capítulo VI — Registos de Segurança (RS 1 a RS 10, MAPS). */

function generateSafetyReport(reportPayload) {
  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));

  const building = (reportPayload.building || "CENTRO OFTALMOLÓGICO DE BRAGANÇA").toUpperCase();
  const elaboratingEntity = reportPayload.elaborating_entity || "MODELLAME · ENGENHARIA";
  const elaborationDate = reportPayload.elaboration_date || "dezembro 2026";
  const edition = reportPayload.edition || "N.º 1 de 2026";
  const recordsByGroup = reportPayload.records_by_group || {};
  const MIN_ROWS = 14;

  const padRows = (rowsHtml, colCount, minRows = MIN_ROWS) => {
    const out = [...rowsHtml];
    while (out.length < minRows) {
      out.push(`<tr>${"<td></td>".repeat(colCount)}</tr>`);
    }
    return out.join("");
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
        <td class="ft-building">Página <span class="pg-num">${pageNum}</span> de <span class="pg-total">${totalPages}</span></td>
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
        <td>${esc(r.title || r.description)}</td>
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

  const sheets = [
    { key: "RS1", hasData: (recordsByGroup.RS1 || []).length > 0, html: renderRS1(recordsByGroup.RS1 || []) },
    {
      key: "RS2",
      hasData: (recordsByGroup.RS2 || []).length > 0,
      html: renderStandardRS("RS 2", "Relatórios de anomalias relacionadas com instalações técnicas", "Anomalia", recordsByGroup.RS2 || []),
    },
    {
      key: "RS3",
      hasData: (recordsByGroup.RS3 || []).length > 0,
      html: renderStandardRS("RS 3", "Relatórios de anomalias relacionadas com os equipamentos e sistemas de segurança", "Anomalia", recordsByGroup.RS3 || []),
    },
    {
      key: "RS4",
      hasData: (recordsByGroup.RS4 || []).length > 0,
      html: renderStandardRS("RS 4", "Relação das Ações de Manutenção efetuadas nas Instalações Técnicas", "Ação", recordsByGroup.RS4 || []),
    },
    {
      key: "RS5",
      hasData: (recordsByGroup.RS5 || []).length > 0,
      html: renderStandardRS("RS 5", "Relação das Ações de Manutenção efetuadas nos equipamentos e sistemas de segurança", "Ação", recordsByGroup.RS5 || []),
    },
    { key: "RS6", hasData: (recordsByGroup.RS6 || []).length > 0, html: renderRS6(recordsByGroup.RS6 || []) },
    { key: "RS7", hasData: (recordsByGroup.RS7 || []).length > 0, html: renderRS7(recordsByGroup.RS7 || []) },
    { key: "RS8", hasData: (recordsByGroup.RS8 || []).length > 0, html: renderRS8(recordsByGroup.RS8 || []) },
    { key: "RS9", hasData: (recordsByGroup.RS9 || []).length > 0, html: renderRS9(recordsByGroup.RS9 || []) },
    { key: "RS10", hasData: (recordsByGroup.RS10 || []).length > 0, html: renderRS10(recordsByGroup.RS10 || []) },
  ];

  const report = window.open("", "_blank");
  if (!report) return false;

  const sheetsHtml = sheets
    .map(
      (s, idx) => `
      <section class="sheet" data-rs="${s.key}" data-has-data="${s.hasData ? "1" : "0"}">
        <div class="sheet-body">${s.html}</div>
        ${renderFooter(idx + 1, sheets.length)}
      </section>
    `
    )
    .join("");

  report.document.write(`<!doctype html>
  <html lang="pt-PT">
    <head>
      <meta charset="utf-8" />
      <title>VI – Registos de Segurança — ${esc(building)}</title>
      <link rel="stylesheet" href="${location.origin}/static/dashboard/letterhead.css" />
    </head>
    <body>
      <div class="toolbar">
        <div class="toolbar-left">
          <strong>VI – Registos de Segurança</strong>
          <span>${esc(building)}</span>
        </div>
        <div class="toolbar-actions">
          <select id="rsFilter" aria-label="Filtrar folhas do relatório">
            <option value="ALL">Todas as folhas (RS 1 a RS 10)</option>
            <option value="FILLED">Apenas RS com registos preenchidos</option>
            <option value="RS1">RS 1 – Vistorias, Inspeções e Fiscalizações</option>
            <option value="RS2">RS 2 – Anomalias em Instalações Técnicas</option>
            <option value="RS3">RS 3 – Anomalias em Equipamentos de Segurança</option>
            <option value="RS4">RS 4 – Manutenção em Instalações Técnicas</option>
            <option value="RS5">RS 5 – Manutenção em Equipamentos de Segurança</option>
            <option value="RS6">RS 6 – Modificações e Trabalhos Perigosos</option>
            <option value="RS7">RS 7 – Ocorrências SCIE</option>
            <option value="RS8">RS 8 – Intervenção de Bombeiros / Emergências</option>
            <option value="RS9">RS 9 – Ações de Formação</option>
            <option value="RS10">RS 10 – Exercícios de Simulacro</option>
          </select>
          <button type="button" class="btn-print" onclick="window.print()">Imprimir / Guardar PDF</button>
        </div>
      </div>

      ${sheetsHtml}

      <script>
        const filterSelect = document.getElementById("rsFilter");
        const allSheets = [...document.querySelectorAll(".sheet")];

        function applyFilter() {
          const val = filterSelect.value;
          const visible = [];
          allSheets.forEach((sheet) => {
            const show =
              val === "ALL" ||
              (val === "FILLED" && sheet.dataset.hasData === "1") ||
              sheet.dataset.rs === val;
            sheet.style.display = show ? "flex" : "none";
            if (show) visible.push(sheet);
          });
          // Atualiza numeração de páginas dinamicamente
          visible.forEach((sheet, idx) => {
            const num = sheet.querySelector(".pg-num");
            const tot = sheet.querySelector(".pg-total");
            if (num) num.textContent = String(idx + 1);
            if (tot) tot.textContent = String(visible.length);
          });
        }

        filterSelect.addEventListener("change", applyFilter);
      <\/script>
    </body>
  </html>`);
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
}}