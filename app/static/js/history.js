/* Página dedicada de Histórico de Avarias e Manutenções — SOTER */
(function initHistoryPage() {
  const listEl = document.getElementById('historyList');
  const searchInput = document.getElementById('historySearch');
  const groupFilter = document.getElementById('historyGroupFilter');
  const reportBtn = document.getElementById('historyReportBtn');

  const RS_LABELS = {
    RS1: 'Inspeção / Auditoria',
    RS2: 'Avaria em sistema',
    RS3: 'Anomalia / Ocorrência',
    RS4: 'Manutenção preventiva',
    RS5: 'Manutenção / Resolução',
    RS6: 'Alteração / Obra',
    RS7: 'Incidente / Sinistro',
    RS8: 'Formação',
    RS9: 'Simulacro',
    RS10: 'Outro registo',
  };

  let allRecords = [];
  let reportPayloadCache = null;

  function escapeHtml(val) {
    return String(val ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
  }

  function toneForGroup(group) {
    if (group === 'RS2' || group === 'RS3' || group === 'RS7') return 'tone-critical';
    if (group === 'RS4' || group === 'RS5') return 'tone-ok';
    if (group === 'RS1' || group === 'RS6') return 'tone-warning';
    return 'tone-neutral';
  }

  function updateSummary(records) {
    const anomalies = records.filter((r) => r.rs_group === 'RS2' || r.rs_group === 'RS3').length;
    const maintenance = records.filter((r) => r.rs_group === 'RS4' || r.rs_group === 'RS5').length;
    const other = records.length - anomalies - maintenance;

    document.getElementById('histTotal').textContent = String(records.length);
    document.getElementById('histAnomalies').textContent = String(anomalies);
    document.getElementById('histMaintenance').textContent = String(maintenance);
    document.getElementById('histOther').textContent = String(other);
    const summaryEl = document.getElementById('historySummary');
    if (summaryEl) summaryEl.classList.remove('is-loading');
  }

  function renderRecords() {
    const q = (searchInput.value || '').trim().toLowerCase();
    const grp = groupFilter.value;

    const filtered = allRecords.filter((rec) => {
      if (grp && rec.rs_group !== grp) return false;
      if (!q) return true;
      const haystack = [
        rec.rs_group,
        rec.record_number,
        rec.report_reference,
        rec.installation,
        rec.title,
        rec.description,
        rec.location,
        rec.company,
        rec.intervener_name,
        rec.observations,
      ].join(' ').toLowerCase();
      return haystack.includes(q);
    });

    if (!filtered.length) {
      listEl.innerHTML = '<div class="empty-state">Nenhum registo encontrado para os critérios selecionados.</div>';
      return;
    }

    listEl.innerHTML = filtered.map((rec) => {
      const tone = toneForGroup(rec.rs_group);
      const groupLabel = RS_LABELS[rec.rs_group] || rec.rs_group;
      const showDesc = rec.description && rec.description !== rec.title;
      const eqBreakdown = Array.isArray(rec.details?.equipments) && rec.details.equipments.length
        ? `<div class="history-obs"><strong>Equipamentos envolvidos:</strong><ul style="margin:6px 0 0;padding-left:18px;">${rec.details.equipments.map((eq) => `<li><code>${escapeHtml(eq.asset_code)}</code> (${escapeHtml(eq.equipment_type)}): ${escapeHtml(eq.description)}</li>`).join('')}</ul></div>`
        : '';
      return `
        <article class="history-row">
          <span class="rs-badge ${tone}" title="${escapeHtml(groupLabel)}">${escapeHtml(rec.rs_group)}</span>
          <div class="history-body">
            <div class="history-top">
              <h2 class="history-title">${escapeHtml(rec.title)}</h2>
              <span class="history-protocol">${escapeHtml(rec.record_number || rec.report_reference || '—')}</span>
            </div>
            ${showDesc ? `<p class="history-desc">${escapeHtml(rec.description)}</p>` : ''}
            <div class="history-meta">
              <span><strong>Equipamento:</strong> ${escapeHtml(rec.installation || '—')}</span>
              <span><strong>Data:</strong> ${escapeHtml(rec.date || rec.start_date || '—')}</span>
              <span><strong>Local:</strong> ${escapeHtml(rec.location || '—')}</span>
              <span><strong>Entidade:</strong> ${escapeHtml(rec.company || '—')}</span>
              ${rec.intervener_name ? `<span><strong>Interveniente:</strong> ${escapeHtml(rec.intervener_name)}</span>` : ''}
              ${rec.cost ? `<span><strong>Custo:</strong> ${escapeHtml(rec.cost)}</span>` : ''}
            </div>
            ${eqBreakdown}
            ${rec.observations ? `<p class="history-obs"><strong>Observações:</strong> ${escapeHtml(rec.observations)}</p>` : ''}
          </div>
        </article>
      `;
    }).join('');
  }

  async function loadHistory() {
    try {
      const res = await fetch('/api/v1/dashboard/report-data');
      if (!res.ok) throw new Error('Não foi possível carregar o histórico.');
      const payload = await res.json();
      reportPayloadCache = payload;

      const bNameEl = document.getElementById('buildingName');
      if (bNameEl && payload.building) bNameEl.textContent = payload.building;

      const groups = payload.records_by_group || {};
      const flat = [];
      for (const [rsGroup, items] of Object.entries(groups)) {
        if (!Array.isArray(items)) continue;
        for (const item of items) {
          flat.push({ ...item, rs_group: rsGroup });
        }
      }
      // Ordenar por data (DD/MM/YYYY) descendente
      flat.sort((a, b) => {
        const toIso = (d) => {
          const parts = String(d || '').split('/');
          return parts.length === 3 ? `${parts[2]}-${parts[1]}-${parts[0]}` : '';
        };
        return toIso(b.date || b.start_date).localeCompare(toIso(a.date || a.start_date));
      });

      allRecords = flat;
      updateSummary(allRecords);
      listEl.removeAttribute('aria-busy');
      renderRecords();
    } catch (err) {
      const summaryEl = document.getElementById('historySummary');
      if (summaryEl) summaryEl.classList.remove('is-loading');
      listEl.removeAttribute('aria-busy');
      listEl.innerHTML = `<div class="empty-state">${escapeHtml(err.message || 'Erro ao carregar histórico.')}</div>`;
    }
  }

  searchInput.addEventListener('input', renderRecords);
  groupFilter.addEventListener('change', renderRecords);

  if (reportBtn) {
    reportBtn.addEventListener('click', async () => {
      const reportWindow = window.open('', '_blank');
      if (!reportWindow) {
        if (window.soterNotify) window.soterNotify('Permita abrir o relatório numa nova janela.');
        return;
      }
      reportWindow.document.body.textContent = 'A preparar relatório e documentos…';
      reportBtn.disabled = true;
      try {
        const [dashRes, docsRes, recRes] = await Promise.all([
          fetch('/api/v1/dashboard/data'),
          fetch('/api/v1/documents'),
          reportPayloadCache ? Promise.resolve(null) : fetch('/api/v1/dashboard/report-data'),
        ]);
        const dashData = dashRes.ok ? await dashRes.json() : { history: [] };
        const documents = docsRes.ok ? await docsRes.json() : [];
        const records = reportPayloadCache || (recRes && recRes.ok ? await recRes.json() : null);
        if (!records) throw new Error('Não foi possível obter os registos de segurança.');
        if (reportWindow.closed) return;
        const merged = mergeSafetyReportData(dashData, records, documents);
        if (!generateSafetyReport(merged, reportWindow)) {
          throw new Error('Não foi possível abrir o relatório.');
        }
      } catch (err) {
        if (!reportWindow.closed) {
          reportWindow.document.body.textContent = err.message || 'Erro ao gerar relatório.';
        }
        if (window.soterNotify) window.soterNotify(err.message || 'Erro ao gerar relatório.');
      } finally {
        reportBtn.disabled = false;
      }
    });
  }

  loadHistory();
})();
