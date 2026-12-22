(() => {
  const $c = id => document.getElementById(id);
  const state = { profile: null, properties: [], tenants: [], concepts: [], contracts: [], editing: null, initializedToken: null };
  const token = () => localStorage.getItem('ca_token');
  const admin = () => state.profile && ['super_admin', 'admin'].includes(state.profile.role);
  const canView = () => state.profile && ['super_admin', 'admin', 'owner'].includes(state.profile.role);

  async function api(path, options = {}) {
    const headers = { ...(options.headers || {}), Authorization: `Bearer ${token()}` };
    const response = await fetch(`/api${path}`, { ...options, headers });
    if (!response.ok) {
      let message = 'No fue posible completar la solicitud';
      try { const body = await response.json(); if (body.detail) message = body.detail; } catch (_) {}
      const error = new Error(message); error.status = response.status; throw error;
    }
    if (response.status === 204) return null;
    const type = response.headers.get('content-type') || '';
    return type.includes('application/json') ? response.json() : response.blob();
  }

  const node = (tag, cls, text) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  };
  const option = (value, label) => {
    const el = node('option', '', label); el.value = String(value); return el;
  };
  const propertyName = id => state.properties.find(p => p.id === id)?.name || `Propiedad ${id}`;
  const tenantName = id => state.tenants.find(t => t.id === id)?.full_name || `Inquilino ${id}`;

  async function initialize() {
    if (!token() || state.initializedToken === token()) return;
    state.initializedToken = token();
    try {
      state.profile = await api('/auth/me');
      if (!canView()) { $c('contract-module').hidden = true; return; }
      $c('contract-module').hidden = false;
      $c('new-contract').hidden = !admin();
      $c('contract-search').closest('label').hidden = !admin();
      $c('contract-filter').closest('label').hidden = !admin();
      if (admin()) await loadLookups();
      else state.properties = await api('/properties');
      await loadContracts();
    } catch (error) {
      if (error.status !== 401) $c('contract-message').textContent = error.message;
    }
  }

  async function loadLookups() {
    const [properties, tenants, concepts] = await Promise.all([
      api('/properties'), api('/users/tenants'), api('/charge-concepts')
    ]);
    state.properties = properties;
    state.tenants = tenants;
    state.concepts = concepts.filter(concept => concept.active);
    fillSelect('contract-property', properties.filter(p => p.is_active).map(p => [p.id, `${p.name} · ${p.address}`]));
    fillSelect('contract-tenant', tenants.map(t => [t.id, `${t.full_name} · ${t.email}`]));
  }
  function fillSelect(id, rows) {
    const select = $c(id); select.replaceChildren();
    select.append(option('', 'Seleccione...'));
    rows.forEach(([value, label]) => select.append(option(value, label)));
  }

  async function loadContracts() {
    $c('contract-message').textContent = 'Cargando contratos...';
    try {
      state.contracts = await api('/contracts');
      $c('contract-message').textContent = `${state.contracts.length} contrato(s) consultado(s).`;
      renderContracts();
    } catch (error) {
      $c('contract-message').textContent = error.message;
      $c('contracts-list').replaceChildren();
    }
  }

  function renderContracts() {
    const query = $c('contract-search').value.trim().toLocaleLowerCase();
    const filter = $c('contract-filter').value;
    const rows = state.contracts.filter(c => {
      const text = ` ${c.id} ${propertyName(c.property_id)} ${admin() ? tenantName(c.tenant_id) : ''} `.toLocaleLowerCase();
      return text.includes(query) && (!admin() || filter === 'all' || (filter === 'active' ? c.active : !c.active));
    });
    const list = $c('contracts-list'); list.replaceChildren();
    if (!rows.length) { list.append(node('p', 'empty-state', 'No hay contratos que coincidan con el filtro.')); return; }
    rows.forEach(contract => list.append(contractCard(contract)));
  }

  function contractCard(c) {
    const card = node('article', 'contract-card');
    const head = node('div', 'property-heading');
    head.append(node('h3', '', `Contrato #${c.id} · ${propertyName(c.property_id)}`));
    head.append(node('span', c.active ? 'status active' : 'status inactive', c.active ? 'Activo' : 'Terminado'));
    card.append(head);
    card.append(node('p', 'property-owner', c.late_fee_enabled
      ? `Mora diaria: ${c.late_fee_daily_rate ?? 'pendiente de definir'} % · Gracia efectiva: ${c.apply_grace ? c.grace_days : 0} días`
      : 'Acumula saldos sin recargo'));
    if (admin()) card.append(node('p', 'property-owner', `Inquilino: ${tenantName(c.tenant_id)}`));
    card.append(node('p', 'property-owner', `Vigencia: ${c.start_date} a ${c.end_date}`));
    card.append(node('p', 'property-owner', `Canon mensual: $ ${Number(c.rent_amount).toLocaleString('es-CO')} · Pago: día ${c.payment_day} · Mes parcial: ${c.proration_mode === 'by_days' ? 'prorrateo por días' : 'mes completo'}`));
    const actions = node('div', 'property-actions');
    if (admin()) {
      const file = node('input');
      file.type = 'file'; file.accept = 'application/pdf'; file.hidden = true;
      file.onchange = async () => {
        if (!file.files.length) return;
        const body = new FormData();
        body.append('file', file.files[0]);
        try {
          await api('/contracts/' + c.id + '/signed', {method:'POST', body});
          await loadContracts();
        } catch (error) { window.alert(error.message); }
        file.value = '';
      };
      actions.append(file, actionButton(c.signed_available ? 'Nueva versión firmada' : 'Cargar PDF firmado', 'secondary', () => file.click()));
    }
    if (c.signed_available) actions.append(actionButton('Descargar firmado', 'secondary', () => downloadPdf(c.id, true)));
    actions.append(actionButton('Para firmar', 'secondary', () =>
      downloadPrivate('/contracts/' + c.id + '/for-signing', 'para-firmar-' + c.id + '.pdf')));
    if (c.document_available) {
      actions.append(actionButton('Descargar PDF', 'secondary', () => downloadPdf(c.id)));
    } else if (admin()) {
      const unavailable = node('span', 'empty-state', 'PDF no disponible');
      unavailable.setAttribute('aria-label', 'Este contrato no tiene un PDF generado');
      actions.append(unavailable);
      actions.append(actionButton('Reconstruir PDF', 'secondary', () => reconstructPdf(c.id)));
    } else {
      actions.append(node('span', 'empty-state', 'PDF no disponible'));
    }
    if (admin() && c.active) {
      actions.append(actionButton('Editar', 'secondary', () => openEditor(c)));
      actions.append(actionButton('Terminar contrato', 'danger-button', () => terminate(c)));
    }
    actions.append(actionButton(admin() ? 'Gestionar cargos' : 'Ver cargos', 'secondary', () => admin() ? manageCharges(c) : viewCharges(c)));
    if (admin()) actions.append(actionButton('Historial', 'secondary', () => showHistory(c.id)));
    card.append(actions);
    return card;
  }

  async function manageCharges(contract) {
    try {
      state.concepts = (await api('/charge-concepts')).filter(concept => concept.active);
      const charges = await api(`/contracts/${contract.id}/charges`);
      const current = charges.map(charge => `#${charge.id} ${charge.concept_name || `Concepto ${charge.concept_id}`}: $${charge.amount} · ${charge.recurring ? 'recurrente' : `único (${charge.charge_date || 'sin fecha'})`} · ${charge.enabled ? 'activo' : 'inactivo'}`).join('\n');
      const targetId = Number(window.prompt(`Cargos actuales del contrato #${contract.id}:\n${current || 'Sin cargos'}\n\nIngrese el ID para editar/desactivar o 0 para agregar uno:`));
      if (Number.isInteger(targetId) && targetId > 0) {
        const existing = charges.find(charge => charge.id === targetId);
        if (!existing) { window.alert('Ese cargo no pertenece al contrato.'); return; }
        const rawAmount = window.prompt(`Nuevo valor para ${existing.concept_name} (ingrese 0 para desactivar):`, existing.amount);
        if (rawAmount === null) return;
        const amount = Number(rawAmount);
        if (!Number.isFinite(amount) || amount < 0) { window.alert('Ingrese un valor válido mayor o igual a cero.'); return; }
        if (amount === 0) {
          if (!window.confirm('¿Desactivar este cargo contractual? Se conservará el registro histórico.')) return;
          await api(`/contracts/${contract.id}/charges/${existing.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ concept_id: existing.concept_id, amount: existing.amount, recurring: existing.recurring, enabled: false, charge_date: existing.charge_date }) });
        } else {
          const recurring = window.confirm('¿Este cargo se repite mensualmente? Aceptar: recurrente. Cancelar: cargo único.');
          const chargeDate = recurring ? null : window.prompt('Fecha en que se cobrará este cargo único (AAAA-MM-DD):', existing.charge_date || '');
          if (!recurring && chargeDate === null) return;
          if (!recurring && !/^\d{4}-\d{2}-\d{2}$/.test(chargeDate)) { window.alert('Ingrese una fecha con formato AAAA-MM-DD.'); return; }
          await api(`/contracts/${contract.id}/charges/${existing.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ concept_id: existing.concept_id, amount, recurring, enabled: true, charge_date: chargeDate }) });
        }
        await loadContracts();
        return;
      }
      if (targetId !== 0) return;
      if (!state.concepts.length) { window.alert('Primero configure al menos un concepto activo.'); return; }
      const menu = state.concepts.map(item => `${item.id}: ${item.name}`).join('\n');
      const conceptId = Number(window.prompt(`Conceptos disponibles:\n${menu}\n\nIngrese el ID para agregar un cargo:`));
      if (!conceptId) return;
      const concept = state.concepts.find(item => item.id === conceptId);
      if (!concept) { window.alert('El ID no corresponde a un concepto activo.'); return; }
      const amount = Number(window.prompt(`Valor para ${concept.name}:`));
      if (!Number.isFinite(amount) || amount <= 0) { window.alert('Ingrese un valor mayor que cero.'); return; }
      const recurring = window.confirm('¿Este cargo se repite mensualmente? Aceptar: recurrente. Cancelar: cargo único.');
      const chargeDate = recurring ? null : window.prompt('Fecha en que se cobrará este cargo único (AAAA-MM-DD):');
      if (!recurring && chargeDate === null) return;
      if (!recurring && !/^\d{4}-\d{2}-\d{2}$/.test(chargeDate)) { window.alert('Ingrese una fecha con formato AAAA-MM-DD.'); return; }
      await api(`/contracts/${contract.id}/charges`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ concept_id: conceptId, amount, recurring, enabled: true, charge_date: chargeDate }) });
      const updated = await api(`/contracts/${contract.id}/charges`);
      window.alert(`Cargo registrado. El contrato ahora tiene ${updated.length} cargo(s).`);
      await loadContracts();
    } catch (error) { window.alert(error.message); }
  }

  async function viewCharges(contract) {
    try {
      const charges = await api(`/contracts/${contract.id}/charges`);
      const active = charges.filter(charge => charge.enabled);
      const detail = active.map(charge => `${charge.concept_name}: $${charge.amount}${charge.recurring ? ' · mensual' : ' · único'}`).join('\n');
      window.alert(detail || 'Este contrato no tiene cargos adicionales activos.');
    } catch (error) { window.alert(error.message); }
  }

  function actionButton(label, cls, callback) {
    const button = node('button', cls, label); button.type = 'button';
    button.addEventListener('click', callback); return button;
  }

  function openEditor(contract = null) {
    state.editing = contract;
    $c('contract-form').reset();
    $c('contract-form-error').textContent = '';
    $c('contract-editor-title').textContent = contract ? `Editar contrato #${contract.id}` : 'Nuevo contrato';
    $c('contract-property').disabled = Boolean(contract);
    if (contract) {
      $c('contract-property').value = String(contract.property_id);
      $c('contract-tenant').value = String(contract.tenant_id);
      $c('contract-start').value = contract.start_date;
      $c('contract-end').value = contract.end_date;
      $c('contract-rent').value = contract.rent_amount;
      $c('contract-payment-day').value = contract.payment_day;
      $c('contract-proration-mode').value = contract.proration_mode || 'full_month';
      $c('contract-grace').value = contract.apply_grace ? contract.grace_days : 0;
      $c('contract-late-enabled').value = String(contract.late_fee_enabled);
      $c('contract-late-daily-rate').value = contract.late_fee_daily_rate ?? 0;
      $c('contract-allocation-order').value = contract.payment_allocation_order || '';
    } else {
      $c('contract-property').value = '';
      $c('contract-tenant').value = '';
      $c('contract-property').disabled = false;
      $c('contract-late-enabled').value = 'false';
      $c('contract-late-daily-rate').value = 0;
      $c('contract-allocation-order').value = 'principal_first';
      $c('contract-proration-mode').value = 'full_month';
    }
    feePreview();
    $c('contract-editor').hidden = false;
    $c('contract-editor').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function closeEditor() {
    state.editing = null;
    $c('contract-editor').hidden = true;
    $c('contract-property').disabled = false;
    $c('contract-form-error').textContent = '';
  }

  async function saveContract(event) {
    event.preventDefault();
    $c('contract-form-error').textContent = '';
    const payload = {
      property_id: Number($c('contract-property').value),
      tenant_id: Number($c('contract-tenant').value),
      start_date: $c('contract-start').value,
      end_date: $c('contract-end').value,
      rent_amount: Number($c('contract-rent').value),
      payment_day: Number($c('contract-payment-day').value),
      proration_mode: $c('contract-proration-mode').value,
      grace_days: Number($c('contract-grace').value),
      late_fee_enabled: $c('contract-late-enabled').value === 'true',
      late_fee_type: 'percent',
      late_fee_value: 0,
      late_fee_daily_rate: Number($c('contract-late-daily-rate').value),
      payment_allocation_order: $c('contract-allocation-order').value
    };
    if (!state.editing && !payload.property_id) {
      $c('contract-form-error').textContent = 'Seleccione una propiedad activa.'; return;
    }
    delete payload.property_id;
    delete payload.tenant_id;
    try {
      if (state.editing) {
        await api(`/contracts/${state.editing.id}`, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
        });
      } else {
        const createPayload = {
          ...payload,
          property_id: Number($c('contract-property').value),
          tenant_id: Number($c('contract-tenant').value)
        };
        await api('/contracts', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(createPayload)
        });
      }
      closeEditor();
      await loadContracts();
    } catch (error) {
      $c('contract-form-error').textContent = error.message;
    }
  }

  async function terminate(c) {
    const reason = window.prompt(`Motivo para terminar el contrato #${c.id} (mínimo 5 caracteres):`);
    if (reason === null) return;
    if (reason.trim().length < 5) { window.alert('El motivo debe contener al menos 5 caracteres.'); return; }
    if (!window.confirm(`¿Confirma terminar el contrato #${c.id}?`)) return;
    try {
      await api(`/contracts/${c.id}/terminate`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ reason: reason.trim() })
      });
      await loadContracts();
    } catch (error) { window.alert(error.message); }
  }

  async function reconstructPdf(id) {
    const confirmed = window.confirm(
      `El PDF del contrato #${id} se reconstruirá usando los datos actualmente registrados. ` +
      'El documento quedará identificado como reconstruido y se registrará en la auditoría. ¿Continuar?'
    );
    if (!confirmed) return;
    try {
      await api(`/contracts/${id}/reconstruct-document`, { method: 'POST' });
      await loadContracts();
      window.alert(`PDF del contrato #${id} reconstruido correctamente.`);
    } catch (error) {
      window.alert(error.message);
    }
  }

  async function downloadPdf(id, signed = false) {
    try {
      const blob = await api(signed ? `/contracts/${id}/signed` : `/contracts/${id}/document`);
      const url = URL.createObjectURL(blob);
      const link = node('a'); link.href = url; link.download = (signed ? 'firmado-' : '') + `contrato-${id}.pdf`;
      document.body.append(link); link.click(); link.remove(); URL.revokeObjectURL(url);
    } catch (error) { window.alert(error.message); }
  }

  function historyActionLabel(action) {
    const labels = {
      'contract.created': 'Contrato creado',
      'contract.updated': 'Contrato actualizado',
      'contract.terminated': 'Contrato terminado',
      'contract.signed_uploaded': 'PDF firmado cargado',
      'contract.document_reconstructed': 'PDF histórico reconstruido'
    };
    return labels[action] || String(action || 'Evento registrado').replace(/[._-]+/g, ' ').replace(/^\w/, c => c.toUpperCase());
  }

  function historyFieldLabel(key) {
    const labels = {
      property_id: 'Propiedad asociada', tenant_id: 'Inquilino asociado',
      start_date: 'Fecha de inicio', end_date: 'Fecha de finalización',
      rent_amount: 'Canon mensual', payment_day: 'Día de pago',
      grace_days: 'Días de gracia', late_fee_enabled: 'Mora habilitada',
      late_fee_type: 'Tipo de mora', late_fee_value: 'Valor de mora',
      late_fee_daily_rate: 'Mora diaria (%)', payment_allocation_order: 'Imputación de abonos',
      reason: 'Motivo de terminación', termination_reason: 'Motivo de terminación',
      active: 'Estado activo', document_path: 'Documento', document_generated_at: 'Fecha de generación del PDF'
    };
    return labels[key] || String(key).replace(/_/g, ' ').replace(/^\w/, c => c.toUpperCase());
  }

  function historyValue(key, value) {
    if (value === null || value === undefined || value === '') return 'Sin información';
    if (key === 'property_id' && Number.isFinite(Number(value))) return `${propertyName(Number(value))} (ID ${value})`;
    if (key === 'tenant_id' && Number.isFinite(Number(value))) return `${tenantName(Number(value))} (ID ${value})`;
    if (typeof value === 'boolean') return value ? 'Sí' : 'No';
    if (key === 'rent_amount' || key === 'late_fee_value') return `$ ${Number(value).toLocaleString('es-CO')}`;
    if (key === 'late_fee_type') return ({ fixed: 'Valor fijo', percent: 'Porcentaje', percentage: 'Porcentaje' })[value] || String(value);
    if (typeof value === 'object') return JSON.stringify(value);
    return String(value);
  }

  function renderHistoryDetails(details) {
    let data = details;
    if (typeof data === 'string') {
      try { data = JSON.parse(data); } catch (_) { return node('p', 'history-detail-text', data); }
    }
    if (!data || typeof data !== 'object') return node('p', 'history-detail-text', String(data));
    const list = node('dl', 'history-detail-list');
    Object.entries(data).forEach(([key, value]) => {
      const term = node('dt', '', historyFieldLabel(key));
      const description = node('dd', '', historyValue(key, value));
      list.append(term, description);
    });
    return list;
  }

  async function showHistory(id) {
    const panel = $c('contract-history'), content = $c('contract-history-content');
    content.textContent = 'Consultando historial...'; panel.hidden = false;
    panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
    try {
      const rows = await api(`/contracts/${id}/history`);
      content.replaceChildren();
      if (!rows.length) content.append(node('p', 'empty-state', 'No hay eventos registrados.'));
      rows.forEach(item => {
        const entry = node('article', 'history-entry');
        entry.append(node('strong', '', historyActionLabel(item.action)));
        entry.append(node('p', '', `${new Date(item.created_at).toLocaleString('es-CO')} · Responsable: ${item.actor_name || `Usuario ${item.actor_id || ''}`}`));
        if (item.details && Object.keys(item.details).length) entry.append(renderHistoryDetails(item.details));
        content.append(entry);
      });
    } catch (error) { content.textContent = error.message; }
  }

  function feePreview() {
    const enabled = $c('contract-late-enabled').value === 'true';
    const grace = $c('contract-grace');
    const rate = $c('contract-late-daily-rate');
    grace.disabled = rate.disabled = !enabled;
    rate.min = enabled ? '0.00001' : '0';
    $c('fee-preview').textContent = enabled
      ? `El recargo inicia el día ${Number(grace.value) + 1} después del vencimiento. Se calcula sobre el capital pendiente sin capitalizar intereses.`
      : 'Cada mes conserva su saldo pendiente y se suma al siguiente sin intereses.';
  }
  $c('contract-late-enabled').addEventListener('change', feePreview);
  $c('contract-grace').addEventListener('input', feePreview);
  $c('new-contract').addEventListener('click', () => openEditor());
  $c('cancel-contract').addEventListener('click', closeEditor);
  $c('contract-form').addEventListener('submit', saveContract);
  $c('contract-search').addEventListener('input', renderContracts);
  $c('contract-filter').addEventListener('change', renderContracts);
  $c('close-history').addEventListener('click', () => { $c('contract-history').hidden = true; });
  window.addEventListener('ca:session-ready', () => { state.initializedToken = null; initialize(); });
  window.addEventListener('ca:session-ended', () => {
    state.profile = null; state.properties = []; state.tenants = []; state.contracts = [];
    state.editing = null; state.initializedToken = null;
    $c('contract-module').hidden = true;
    $c('contracts-list').replaceChildren();
    $c('contract-message').textContent = '';
    $c('contract-editor').hidden = true;
    $c('contract-history').hidden = true;
  });
  window.addEventListener('storage', event => { if (event.key === 'ca_token') { state.initializedToken = null; if (event.newValue) initialize(); else { state.profile = null; $c('contract-module').hidden = true; } } });
})();
