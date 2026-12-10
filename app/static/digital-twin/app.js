const refreshEveryMs = 5000;
const initialParams = new URLSearchParams(window.location.search);
const initialQuery = {
  view: initialParams.get('view') === '3d' ? '3d' : initialParams.get('view') === '2d' ? '2d' : null,
  building: initialParams.get('building'),
  floor: initialParams.get('floor'),
  equipment: initialParams.get('equipment'),
  applied: false,
};
const state = {
  buildings: [],
  buildingId: null,
  floorId: null,
  selectedId: null,
  modelFloorView: null,
  view: '2d',
  zoom: 1,
  panX: 0,
  panY: 0,
  dragging: false,
  startX: 0,
  startY: 0,
  initialLoaded: false,
  inFlight: false,
  lastSignature: null,
  iframeReady: false,
  modelViewerLoaded: false,
  loadedModelUrl: null,
  preloadedImages: new Set(),
};
const byId = (id) => document.getElementById(id);
const safe = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const allEquipment = () => state.building?.floors.flatMap((floor) => floor.equipments) ?? [];
Object.defineProperty(state, 'building', { get() { return state.buildings.find((item) => item.id === state.buildingId); } });
const currentFloor = () => state.building?.floors.find((floor) => floor.id === state.floorId) ?? state.building?.floors[0];
const currentEquipment = () => currentFloor()?.equipments ?? [];

function showMapLoader(title = 'A carregar planta 2D…', sub = 'A preparar a visualização do piso') {
  const loader = byId('mapLoader');
  if (!loader) return;
  const titleEl = byId('mapLoaderTitle');
  const subEl = byId('mapLoaderSub');
  if (titleEl) titleEl.textContent = title;
  if (subEl) subEl.textContent = sub;
  loader.classList.remove('is-fading');
  loader.hidden = false;
}

function hideMapLoader() {
  const loader = byId('mapLoader');
  if (!loader || loader.hidden) return;
  loader.classList.add('is-fading');
  window.setTimeout(() => {
    if (loader.classList.contains('is-fading')) {
      loader.hidden = true;
      loader.classList.remove('is-fading');
    }
  }, 200);
}

function showModelLoader(title = 'A carregar modelo 3D…', sub = 'A transferir cena BIM e camadas SCIE', percent = null) {
  const loader = byId('modelLoader');
  if (!loader) return;
  const titleEl = byId('modelLoaderTitle');
  const subEl = byId('modelLoaderSub');
  const barEl = byId('modelLoaderBar');
  if (titleEl) titleEl.textContent = title;
  if (subEl) subEl.textContent = sub;
  if (barEl) {
    if (typeof percent === 'number' && Number.isFinite(percent)) {
      barEl.classList.add('is-determinate');
      barEl.style.width = `${Math.max(4, Math.min(100, Math.round(percent)))}%`;
    } else {
      barEl.classList.remove('is-determinate');
      barEl.style.width = '';
    }
  }
  loader.classList.remove('is-fading');
  loader.hidden = false;
}

function hideModelLoader() {
  const loader = byId('modelLoader');
  if (!loader || loader.hidden) return;
  loader.classList.add('is-fading');
  window.setTimeout(() => {
    if (loader.classList.contains('is-fading')) {
      loader.hidden = true;
      loader.classList.remove('is-fading');
    }
  }, 220);
}

function ensureModelViewerLoaded() {
  if (state.modelViewerLoaded || customElements.get('model-viewer')) {
    state.modelViewerLoaded = true;
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const existing = document.querySelector('script[data-model-viewer-loader]');
    if (existing) {
      existing.addEventListener('load', () => { state.modelViewerLoaded = true; resolve(); }, { once: true });
      existing.addEventListener('error', reject, { once: true });
      return;
    }
    const script = document.createElement('script');
    script.type = 'module';
    script.dataset.modelViewerLoader = '1';
    script.src = 'https://ajax.googleapis.com/ajax/libs/model-viewer/4.0.0/model-viewer.min.js';
    script.onload = () => { state.modelViewerLoaded = true; resolve(); };
    script.onerror = reject;
    document.head.appendChild(script);
  });
}

function resolveFloorImageUrl(floor) {
  if (!floor) return null;
  return floor.plan_2d_url || (floor.level_number === 2 ? '/static/maps/piso-2.png' : floor.level_number === 1 ? '/static/maps/piso-1.png' : null);
}

function preloadSiblingFloors() {
  const floors = state.building?.floors ?? [];
  for (const floor of floors) {
    const url = resolveFloorImageUrl(floor);
    if (!url || state.preloadedImages.has(url)) continue;
    state.preloadedImages.add(url);
    const img = new Image();
    img.decoding = 'async';
    img.src = url;
  }
}

function statusClass(status) {
  return ({ OK: 'ok', DUE_SOON: 'due', OVERDUE: 'overdue', CRITICAL: 'critical', INACTIVE: 'missing', MISSING_INFO: 'missing' })[status] || 'missing';
}
function shortCode(equipment) {
  const raw = equipment.asset_code || '';
  const digits = raw.match(/\d+/)?.[0] || '';
  if (equipment.system_type === 'EXTINGUISHER' || /extintor/i.test(equipment.equipment_type) || /^EXT/i.test(raw)) return `EX${digits.padStart(2, '0')}`;
  if (/porta corta|porta corta-fogo/i.test(equipment.equipment_type) || /^PCF/i.test(raw)) return `CF${digits.padStart(2, '0')}`;
  return raw;
}
function formatDate(value) {
  if (!value) return 'Sem data definida';
  return new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' }).format(new Date(`${value}T00:00:00`));
}
function markerPosition(equipment, floor) {
  const x = Number(equipment.pos_2d_x);
  const y = Number(equipment.pos_2d_y);
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
  if (x >= 0 && x <= 1 && y >= 0 && y <= 1) return { left: x * 100, top: (1 - y) * 100 };
  const width = Number(floor?.plan_2d_width) || 28;
  const height = Number(floor?.plan_2d_height) || 26;
  return { left: Math.max(0, Math.min(100, (x / width) * 100)), top: Math.max(0, Math.min(100, (1 - y / height) * 100)) };
}

async function loadData({ preserveSelection = true, manual = false } = {}) {
  if (state.inFlight) return;
  state.inFlight = true;
  const refreshBtn = byId('refreshButton');
  if (manual && refreshBtn) refreshBtn.classList.add('is-spinning');
  if (manual || !state.initialLoaded) {
    byId('refreshState').textContent = 'A atualizar…';
  }
  try {
    const response = await fetch('/api/v1/digital-twin/buildings', { cache: 'no-store' });
    if (!response.ok) throw new Error('Não foi possível carregar as plantas e os equipamentos.');
    const rawText = await response.text();
    const incoming = JSON.parse(rawText);
    const unchanged = state.initialLoaded && rawText === state.lastSignature;
    state.lastSignature = rawText;

    byId('loadError').hidden = true;
    byId('refreshState').textContent = 'Atualizado agora';
    byId('lastUpdated').textContent = `Última atualização: ${new Intl.DateTimeFormat('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' }).format(new Date())}`;

    if (unchanged && !manual) return;

    const oldBuilding = state.buildingId;
    const oldFloor = state.floorId;
    const oldSelected = state.selectedId;
    const isFirstLoad = !state.initialLoaded;
    state.buildings = incoming;
    state.initialLoaded = true;
    const summaryBar = byId('summaryBar');
    if (summaryBar) summaryBar.classList.remove('is-loading');

    if (!state.buildings.length) {
      hideMapLoader();
      render();
      return;
    }

    if (isFirstLoad && !initialQuery.applied) {
      initialQuery.applied = true;
      const matchedBuilding = initialQuery.building
        ? state.buildings.find((b) => b.id === initialQuery.building)
        : null;
      state.buildingId = matchedBuilding ? matchedBuilding.id : state.buildings[0].id;
      const floors = state.building?.floors ?? [];
      const matchedFloor = initialQuery.floor
        ? floors.find((f) => f.id === initialQuery.floor || String(f.level_number) === initialQuery.floor)
        : null;
      state.floorId = matchedFloor ? matchedFloor.id : floors[0]?.id ?? null;
      if (matchedFloor) state.modelFloorView = Number(matchedFloor.level_number) || null;
      if (initialQuery.equipment) {
        const matchedEq = allEquipment().find(
          (eq) => eq.id === initialQuery.equipment || eq.asset_code === initialQuery.equipment
        );
        if (matchedEq) {
          state.selectedId = matchedEq.id;
          const ownerFloor = floors.find((f) => f.equipments.some((e) => e.id === matchedEq.id));
          if (ownerFloor) {
            state.floorId = ownerFloor.id;
            state.modelFloorView = Number(ownerFloor.level_number) || null;
          }
        }
      }
      if (initialQuery.view) {
        setView(initialQuery.view);
      }
    } else {
      if (!state.buildings.some((building) => building.id === oldBuilding)) state.buildingId = state.buildings[0].id;
      else state.buildingId = oldBuilding;
      const floors = state.building?.floors ?? [];
      state.floorId = floors.some((floor) => floor.id === oldFloor) ? oldFloor : floors[0]?.id ?? null;
      const selectedStillExists = allEquipment().some((equipment) => equipment.id === oldSelected);
      state.selectedId = preserveSelection && selectedStillExists ? oldSelected : null;
    }
    render();
    if (state.view === '3d' && state.selectedId) {
      const item = allEquipment().find((eq) => eq.id === state.selectedId);
      if (item) focusModel(item);
    }
  } finally {
    state.inFlight = false;
    if (refreshBtn) refreshBtn.classList.remove('is-spinning');
  }
}

function render() {
  renderBuildingSelect();
  byId('buildingName').textContent = state.building?.name || 'Nenhum edifício cadastrado';
  const equipments = allEquipment();
  byId('countOk').textContent = equipments.filter((item) => item.status === 'OK').length;
  byId('countDue').textContent = equipments.filter((item) => item.status === 'DUE_SOON').length;
  byId('countOverdue').textContent = equipments.filter((item) => item.status === 'OVERDUE').length;
  byId('countCritical').textContent = equipments.filter((item) => item.status === 'CRITICAL').length;
  byId('countMissing').textContent = equipments.filter((item) => ['MISSING_INFO', 'INACTIVE'].includes(item.status)).length;
  renderFloorTabs();
  renderFloor();
  renderEquipmentList();
  // Só renderiza/sincroniza o 3D quando a aba 3D estiver ativa (evita carga pesada em segundo plano)
  if (state.view === '3d') render3d();
}

function renderBuildingSelect() {
  const wrap = byId('buildingSelectWrap');
  wrap.hidden = state.buildings.length < 2;
  byId('buildingSelect').innerHTML = state.buildings.map((building) => `<option value="${safe(building.id)}" ${building.id === state.buildingId ? 'selected' : ''}>${safe(building.name)}</option>`).join('');
}
function renderFloorTabs() {
  const floors = state.building?.floors ?? [];
  const html = floors.map((floor) => `<button type="button" class="floor-tab ${floor.id === state.floorId ? 'active' : ''}" data-floor="${safe(floor.id)}">${safe(floor.name)}</button>`).join('');
  byId('floorTabs').innerHTML = html;
  byId('floorTabs3d').innerHTML = html;
  for (const button of [...byId('floorTabs').querySelectorAll('[data-floor]'), ...byId('floorTabs3d').querySelectorAll('[data-floor]')]) {
    button.addEventListener('click', () => {
      state.floorId = button.dataset.floor;
      state.modelFloorView = Number(state.building?.floors.find((floor) => floor.id === button.dataset.floor)?.level_number) || null;
      state.selectedId = null;
      resetZoom();
      render();
    });
  }
}
function renderFloor() {
  const floor = currentFloor();
  byId('floorHeading').textContent = floor?.name || 'Piso não configurado';
  byId('equipmentCount').textContent = `${floor?.equipments.length ?? 0} equipamentos`;
  const image = byId('planImage');
  const imageUrl = resolveFloorImageUrl(floor);
  byId('mapEmpty').hidden = Boolean(floor && imageUrl);
  image.hidden = !floor || !imageUrl;

  if (!floor || !imageUrl) {
    hideMapLoader();
  } else if (image.getAttribute('src') !== imageUrl) {
    showMapLoader(`A carregar ${floor.name || 'planta 2D'}…`, 'A decodificar imagem de alta resolução');
    image.classList.add('is-loading-img');
    image.src = imageUrl;
    state.preloadedImages.add(imageUrl);
  } else if (image.complete && image.naturalWidth > 0) {
    image.classList.remove('is-loading-img');
    hideMapLoader();
  }

  byId('mapScale').textContent = floor?.plan_2d_width && floor?.plan_2d_height ? `Planta de referência · ${floor.plan_2d_width} × ${floor.plan_2d_height} m` : 'Planta de referência';
  const area = byId('drawingArea');
  area.innerHTML = (floor?.equipments ?? []).map((equipment) => {
    const position = markerPosition(equipment, floor);
    if (!position) return '';
    const css = statusClass(equipment.status);
    const code = shortCode(equipment);
    return `<button type="button" class="equipment-marker ${css} ${equipment.id === state.selectedId ? 'active' : ''}" style="left:${position.left}%;top:${position.top}%" data-equipment="${safe(equipment.id)}" aria-label="${safe(`${code}, ${equipment.equipment_type}, ${equipment.status_label}`)}"><span class="marker-dot"></span><span class="marker-code">${safe(code)}</span></button>`;
  }).join('');
  area.querySelectorAll('[data-equipment]').forEach((marker) => marker.addEventListener('click', () => selectEquipment(marker.dataset.equipment, true)));
  applyTransform();
}
function renderEquipmentList() {
  const list = byId('equipmentList');
  const items = currentEquipment();
  if (!items.length) {
    list.innerHTML = '<p class="empty-list">Não há equipamentos registados neste piso.</p>';
    return;
  }
  list.innerHTML = items.map((item) => `<button type="button" class="equipment-row ${item.id === state.selectedId ? 'active' : ''}" data-equipment="${safe(item.id)}"><i class="status-dot ${statusClass(item.status)}"></i><span><strong>${safe(shortCode(item))} · ${safe(item.equipment_type)}</strong><small>${safe(item.location_description || item.zone_name || item.floor_name || 'Localização por preencher')} · ${safe(item.status_label)}</small></span><code>${safe(formatDate(item.next_due_date))}</code></button>`).join('');
  list.querySelectorAll('[data-equipment]').forEach((row) => row.addEventListener('click', () => selectEquipment(row.dataset.equipment, true)));
}
function selectEquipment(id, open3d) {
  state.selectedId = id;
  if (open3d) setView('3d');
  else render();
  const item = allEquipment().find((equipment) => equipment.id === id);
  if (item) focusModel(item);
}
function setView(view) {
  state.view = view;
  byId('view2d').hidden = view !== '2d';
  byId('view3d').hidden = view !== '3d';
  document.querySelectorAll('.view-tab').forEach((tab) => {
    const active = tab.dataset.view === view;
    tab.classList.toggle('active', active);
    tab.setAttribute('aria-pressed', String(active));
  });
  if (view === '3d') render3d();
}
function render3d() {
  const floor = currentFloor();
  const selected = allEquipment().find((equipment) => equipment.id === state.selectedId);
  const modelUrl = floor?.model_3d_url || state.building?.model_3d_url;
  const supportedModel = Boolean(modelUrl && /\.(glb|gltf)(?:$|[?#])/i.test(modelUrl));
  const viewer = byId('modelViewer');
  const frame = byId('artifactFrame');
  const placeholder = byId('modelPlaceholder');
  byId('modelHeading').textContent = state.modelFloorView === 'todos' ? 'Modelo 3D · Todos os pisos' : floor?.name ? `Modelo 3D · ${floor.name}` : 'Modelo 3D do edifício';
  placeholder.hidden = true;
  byId('modelNote').hidden = false;

  if (supportedModel) {
    viewer.hidden = false;
    frame.hidden = true;
    if (state.loadedModelUrl !== modelUrl) {
      showModelLoader('A carregar modelo BIM…', 'A descarregar visualizador e geometria 3D', 12);
      ensureModelViewerLoaded()
        .then(() => {
          if (viewer.getAttribute('src') !== modelUrl) viewer.src = modelUrl;
        })
        .catch(() => {
          showModelLoader('Erro ao carregar visualizador 3D', 'Verifique a ligação de rede e tente novamente.');
        });
    } else {
      hideModelLoader();
    }
    byId('modelNote').textContent = 'Modelo BIM cadastrado. Clique num marcador para consultar o código, o estado e o vencimento.';
    renderHotspots(viewer, floor?.equipments ?? []);
  } else {
    viewer.hidden = true;
    viewer.removeAttribute('src');
    frame.hidden = false;
    const localModel = frame.dataset.src || '/static/digital-twin/model-3d.html';
    if (frame.getAttribute('src') !== localModel) {
      state.iframeReady = false;
      showModelLoader('A carregar modelo 3D…', 'A transferir cena BIM e biblioteca WebGL');
      frame.src = localModel;
    } else if (!state.iframeReady) {
      showModelLoader('A preparar modelo 3D…', 'A inicializar geometria e camadas SCIE');
    } else {
      hideModelLoader();
      syncModelFrame();
    }
    byId('modelNote').textContent = 'Modelo IFC local. Clique num equipamento no modelo 3D ou na planta 2D para ver a ficha atualizada.';
  }
  renderDetail(selected || null);
}
function syncModelFrame() {
  const frame = byId('artifactFrame');
  if (frame.hidden || !frame.contentWindow || !state.building) return;
  const equipments = state.building.floors.flatMap((floor) => floor.equipments.map((item) => ({
    ...item,
    floor_number: floor.level_number,
    display_code: shortCode(item),
  })));
  const selected = equipments.find((item) => item.id === state.selectedId);
  frame.contentWindow.postMessage({
    type: 'scie-live-data',
    building_name: state.building.name,
    equipments,
    selected_code: selected?.asset_code || null,
    floor_number: state.modelFloorView ?? currentFloor()?.level_number ?? null,
  }, location.origin);
}
function renderHotspots(viewer, equipments) {
  viewer.replaceChildren();
  for (const [index, equipment] of equipments.entries()) {
    if (equipment.pos_3d_x == null || equipment.pos_3d_y == null || equipment.pos_3d_z == null) continue;
    const button = document.createElement('button');
    button.slot = `hotspot-${index}`;
    button.className = `hotspot ${statusClass(equipment.status)}`;
    button.dataset.position = `${equipment.pos_3d_x}m ${equipment.pos_3d_y}m ${equipment.pos_3d_z}m`;
    button.dataset.normal = '0m 1m 0m';
    button.setAttribute('aria-label', `${shortCode(equipment)} · ${equipment.status_label}`);
    button.innerHTML = `<span class="hotspot-label"><strong>${safe(shortCode(equipment))} · ${safe(equipment.status_label)}</strong><span>${safe(equipment.equipment_type)}</span><span>Vencimento: ${safe(formatDate(equipment.next_due_date))}</span></span>`;
    button.addEventListener('click', () => { state.selectedId = equipment.id; renderDetail(equipment); focusModel(equipment); });
    viewer.append(button);
  }
}
function focusModel(equipment) {
  const viewer = byId('modelViewer');
  if (viewer.hidden || equipment.pos_3d_x == null || equipment.pos_3d_y == null || equipment.pos_3d_z == null) return;
  viewer.cameraTarget = `${equipment.pos_3d_x}m ${equipment.pos_3d_y}m ${equipment.pos_3d_z}m`;
  const button = [...viewer.querySelectorAll('.hotspot')].find((item) => item.getAttribute('aria-label').startsWith(shortCode(equipment)));
  if (button) button.focus({ preventScroll: true });
}
function renderDetail(item) {
  const panel = byId('detailPanel');
  if (!item) {
    panel.innerHTML = '<div class="no-selection">Selecione um equipamento na planta 2D para localizar a bolinha no modelo e consultar os detalhes.</div>';
    return;
  }
  const cls = statusClass(item.status);
  const nextDate = formatDate(item.next_due_date);
  const plans = item.plans?.length ? item.plans.map((plan) => `<div class="detail-line"><strong>${safe(plan.operation_name)}</strong><small>${safe(plan.status)} · ${safe(formatDate(plan.next_due_date))}</small></div>`).join('') : '<div class="detail-line">Nenhum plano de manutenção registado.</div>';
  const recordGroupLabel = (group) => ({
    RS1: 'Inspeção',
    RS2: 'Avaria',
    RS3: 'Avaria',
    RS4: 'Manutenção',
    RS5: 'Manutenção',
    RS6: 'Obra',
    RS7: 'Ocorrência',
    RS8: 'Bombeiros',
    RS9: 'Formação',
    RS10: 'Simulacro',
  })[group] || 'Registo';
  const records = item.records?.length ? item.records.map((record) => `<div class="detail-line"><strong>${safe(recordGroupLabel(record.rs_group))} · ${safe(record.title)}</strong><small>${safe(record.record_number)} · ${safe(new Intl.DateTimeFormat('pt-BR').format(new Date(record.occurred_at)))} · ${safe(record.status)}</small></div>`).join('') : '<div class="detail-line">Nenhum registo associado.</div>';
  panel.innerHTML = `<div class="panel-heading"><div><p class="eyebrow">DETALHAMENTO DO EQUIPAMENTO</p><h2>${safe(shortCode(item))}</h2></div><button type="button" class="refresh-button" id="refreshDetail" aria-label="Atualizar detalhes">↻</button></div><div class="detail-card"><code class="detail-code">${safe(item.asset_code)}</code><h3 class="detail-title">${safe(item.equipment_type)}</h3><p class="detail-meta">${safe(item.floor_name || '')}${item.zone_name ? ` · ${safe(item.zone_name)}` : ''}${item.location_description ? ` · ${safe(item.location_description)}` : ''}</p><div class="detail-status ${cls}"><i class="status-dot ${cls}"></i>${safe(item.status_label)}</div><p class="detail-meta">Última manutenção: ${safe(formatDate(item.last_maintenance_date))}<br>Próximo vencimento: ${safe(nextDate)}<br>Anomalias abertas: ${safe(item.open_anomalies_count)}</p></div><section class="detail-section"><h3>Planos e vencimentos</h3>${plans}</section><section class="detail-section"><h3>Registos recentes</h3>${records}</section>`;
  byId('refreshDetail').addEventListener('click', () => loadData({ manual: true }));
}
function applyTransform() {
  const world = byId('mapWorld');
  world.style.transform = `translate(${state.panX}px,${state.panY}px) scale(${state.zoom})`;
  byId('zoomLevel').textContent = `${Math.round(state.zoom * 100)}%`;
}
function setZoom(nextZoom, centerX, centerY) {
  const viewport = byId('mapViewport');
  const old = state.zoom;
  const next = Math.max(0.75, Math.min(3.5, nextZoom));
  const x = centerX ?? viewport.clientWidth / 2;
  const y = centerY ?? viewport.clientHeight / 2;
  state.panX = x - (x - state.panX) * (next / old);
  state.panY = y - (y - state.panY) * (next / old);
  state.zoom = next;
  applyTransform();
}
function resetZoom() { state.zoom = 1; state.panX = 0; state.panY = 0; applyTransform(); }

const planImageEl = byId('planImage');
if (planImageEl) {
  planImageEl.addEventListener('load', () => {
    planImageEl.classList.remove('is-loading-img');
    hideMapLoader();
    preloadSiblingFloors();
  });
  planImageEl.addEventListener('error', () => {
    planImageEl.classList.remove('is-loading-img');
    hideMapLoader();
    byId('mapEmpty').hidden = false;
  });
}

const modelViewerEl = byId('modelViewer');
if (modelViewerEl) {
  modelViewerEl.addEventListener('progress', (event) => {
    const progress = Number(event.detail?.totalProgress ?? 0) * 100;
    if (progress < 100) {
      showModelLoader('A carregar modelo BIM…', `A descarregar geometria 3D (${Math.round(progress)}%)`, progress);
    }
  });
  modelViewerEl.addEventListener('load', () => {
    state.loadedModelUrl = modelViewerEl.getAttribute('src');
    hideModelLoader();
  });
  modelViewerEl.addEventListener('error', () => {
    showModelLoader('Erro ao carregar modelo BIM', 'Não foi possível abrir o ficheiro 3D deste piso.');
  });
}

document.querySelectorAll('.view-tab').forEach((tab) => tab.addEventListener('click', () => setView(tab.dataset.view)));
byId('buildingSelect').addEventListener('change', (event) => { state.buildingId = event.target.value; state.floorId = state.building?.floors[0]?.id ?? null; state.selectedId = null; resetZoom(); render(); });
byId('backToPlan').addEventListener('click', () => setView('2d'));
byId('chooseEquipment').addEventListener('click', () => setView('2d'));
byId('zoomIn').addEventListener('click', () => setZoom(state.zoom * 1.2));
byId('zoomOut').addEventListener('click', () => setZoom(state.zoom / 1.2));
byId('zoomReset').addEventListener('click', resetZoom);
byId('refreshButton').addEventListener('click', () => loadData({ manual: true }));
byId('artifactFrame').addEventListener('load', () => {
  if (!state.iframeReady && state.view === '3d') {
    showModelLoader('A preparar modelo 3D…', 'A inicializar geometria e camadas SCIE');
  }
  syncModelFrame();
});
window.addEventListener('message', (event) => {
  if (event.origin !== location.origin || !event.data) return;
  if (event.data.type === 'scie-model-ready') {
    state.iframeReady = true;
    hideModelLoader();
    syncModelFrame();
    return;
  }
  if (event.data.type === 'scie-model-error') {
    showModelLoader('Não foi possível abrir o modelo 3D', event.data.message || 'Erro ao inicializar cena WebGL.');
    return;
  }
  if (event.data.type === 'scie-model-floor-selection') {
    const floorNumber = event.data.floor_number === 'todos' ? 'todos' : Number(event.data.floor_number);
    state.modelFloorView = floorNumber;
    const ownerFloor = state.building?.floors.find((floor) => Number(floor.level_number) === floorNumber);
    if (ownerFloor) state.floorId = ownerFloor.id;
    renderFloorTabs();
    renderFloor();
    renderEquipmentList();
    if (state.view === '3d') render3d();
    return;
  }
  if (event.data.type !== 'scie-model-selection') return;
  const normalize = (value) => String(value ?? '').replace(/[^a-z0-9]/gi, '').toUpperCase();
  const equipment = allEquipment().find((item) => normalize(item.asset_code) === normalize(event.data.asset_code));
  if (!equipment) return;
  state.selectedId = equipment.id;
  const ownerFloor = state.building?.floors.find((floor) => floor.equipments.some((item) => item.id === equipment.id));
  if (ownerFloor && ownerFloor.id !== state.floorId) {
    state.floorId = ownerFloor.id;
    state.modelFloorView = Number(ownerFloor.level_number) || null;
    renderFloorTabs();
    renderFloor();
  }
  renderEquipmentList();
  renderDetail(equipment);
});
byId('mapViewport').addEventListener('wheel', (event) => { event.preventDefault(); const rect = byId('mapViewport').getBoundingClientRect(); setZoom(state.zoom * (event.deltaY < 0 ? 1.12 : 1 / 1.12), event.clientX - rect.left, event.clientY - rect.top); }, { passive: false });
byId('mapViewport').addEventListener('pointerdown', (event) => { if (event.target.closest('.equipment-marker')) return; state.dragging = true; state.startX = event.clientX - state.panX; state.startY = event.clientY - state.panY; byId('mapViewport').classList.add('dragging'); byId('mapViewport').setPointerCapture(event.pointerId); });
byId('mapViewport').addEventListener('pointermove', (event) => { if (!state.dragging) return; state.panX = event.clientX - state.startX; state.panY = event.clientY - state.startY; applyTransform(); });
byId('mapViewport').addEventListener('pointerup', () => { state.dragging = false; byId('mapViewport').classList.remove('dragging'); });
byId('mapViewport').addEventListener('pointercancel', () => { state.dragging = false; byId('mapViewport').classList.remove('dragging'); });
document.addEventListener('visibilitychange', () => { if (!document.hidden) loadData(); });
window.addEventListener('focus', () => loadData());
if (initialQuery.view === '3d') {
  setView('3d');
}
loadData().catch((error) => {
  hideMapLoader();
  byId('loadError').hidden = false;
  byId('loadError').textContent = error.message;
  byId('refreshState').textContent = 'Falha ao atualizar';
});
window.setInterval(() => {
  if (document.hidden || state.inFlight) return;
  loadData().catch(() => { byId('refreshState').textContent = 'Sem atualização'; });
}, refreshEveryMs);
