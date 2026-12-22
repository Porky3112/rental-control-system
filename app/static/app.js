const api = '/api';
let token = localStorage.getItem('ca_token');
let currentUser = null;
let properties = [];
let propertyPage = 1;
const propertiesPerPage = 10;
let owners = [];
let editingProperty = null;
let users = [];
let editingUser = null;
let financeObligations = [];
const photoObjectUrls = new Set();
const $ = id => document.getElementById(id);
const isAdmin = () => currentUser && ['super_admin', 'admin'].includes(currentUser.role);
const isSuperAdmin = () => currentUser && currentUser.role === 'super_admin';

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(api + path, { ...options, headers });
  if (!response.ok) {
    let detail = 'No fue posible completar la solicitud';
    try {
      const data = await response.json();
      if (typeof data.detail === 'string') detail = data.detail;
      else if (Array.isArray(data.detail)) detail = data.detail.map(item => item.msg || String(item)).join('; ');
      else if (data.detail) detail = JSON.stringify(data.detail);
    } catch (_) {}
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

function attachReceiptDownload(link, path, paymentId) {
  link.href = path.startsWith('/api/') ? path : `${api}${path}`;
  link.removeAttribute('target');
  link.addEventListener('click', async event => {
    event.preventDefault();
    link.setAttribute('aria-busy', 'true');
    try {
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const response = await fetch(link.href, { headers });
      if (!response.ok) {
        let detail = 'No fue posible descargar el recibo';
        try { const data = await response.json(); if (data.detail) detail = data.detail; } catch (_) {}
        throw new Error(detail);
      }
      const file = await response.blob();
      if (file.type !== 'application/pdf') throw new Error('La respuesta no es un comprobante PDF válido');
      const objectUrl = URL.createObjectURL(file);
      const download = document.createElement('a');
      download.href = objectUrl;
      download.download = `recibo-${paymentId}.pdf`;
      document.body.append(download);
      download.click();
      download.remove();
      setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
      if (link.nextElementSibling?.dataset.receiptError === 'true') link.nextElementSibling.remove();
    } catch (error) {
      link.title = error.message;
      link.setAttribute('aria-label', `No se pudo descargar el recibo: ${error.message}`);
      let status = link.nextElementSibling;
      if (status?.dataset.receiptError !== 'true') {
        status = element('span', 'message');
        status.dataset.receiptError = 'true';
        link.after(status);
      }
      status.textContent = `No se pudo descargar el recibo: ${error.message}`;
    } finally {
      link.removeAttribute('aria-busy');
    }
  });
}

function clearPhotoUrls() {
  for (const url of photoObjectUrls) URL.revokeObjectURL(url);
  photoObjectUrls.clear();
}

function showApp() {
  const brand = document.querySelector('header');
  (token ? document.querySelector('#app > nav') : $('login')).prepend(brand);
  $('login').hidden = Boolean(token);
  $('app').hidden = !token;
  if (token) load();
}

function logout() {
  token = null;
  currentUser = null;
  document.querySelectorAll('#my-profile dd').forEach(field => field.textContent = '');
  properties = [];
  financeObligations = [];
  owners = [];
  users = [];
  editingUser = null;
  localStorage.removeItem('ca_token');
  clearPhotoUrls();
  window.dispatchEvent(new CustomEvent('ca:session-ended'));
  $('user-module').hidden = true;
  $('contract-module').hidden = true;
  $('tenant-module').hidden = true;
  $('obligation-module').hidden = true;
  $('finance-review-module').hidden = true;
  $('portfolio-module').hidden = $('owner-payments').hidden = $('property-module').hidden = true;
  $('owner-payment-list').replaceChildren();
  $('properties-list').replaceChildren();
  $('property-search').value = '';
  $('property-filter').value = 'all';
  propertyPage = 1;
  closePropertyEditor();
  $('stats').replaceChildren();
  $('content').textContent = 'Consultando información...';

  $('portfolio-results').replaceChildren();
  $('portfolio-month').value = '';
  $('charge-concept-module').hidden = true;
  showApp();
}

$('login-form').addEventListener('submit', async event => {
  event.preventDefault();
  $('login-error').textContent = '';
  try {
    const data = await request('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: $('email').value, password: $('password').value })
    });
    token = data.access_token;
    localStorage.setItem('ca_token', token);
    showApp();
  } catch (error) {
    $('login-error').textContent = error.message;
  }
});

$('logout').addEventListener('click', logout);
$('report-email-form').addEventListener('submit', saveReportEmail);
$('refresh').addEventListener('click', load);
$('tenant-refresh').addEventListener('click', loadTenantAccount);
$('generate-obligations').addEventListener('click', generateObligations);
$('finance-review-refresh').addEventListener('click', async () => {
  await refreshObligations();
  await refreshFinanceReview();
});

$('portfolio-month').addEventListener('change', refreshPortfolio);
$('bank-notice-filter').addEventListener('change', refreshFinanceReview);
$('email-delivery-filter').addEventListener('change', refreshFinanceReview);
$('charge-concept-form').addEventListener('submit', saveChargeConcept);
$('new-property').addEventListener('click', () => openPropertyEditor());
$('cancel-property').addEventListener('click', closePropertyEditor);
$('property-search').addEventListener('input', () => renderProperties(1));
$('property-filter').addEventListener('change', () => renderProperties(1));
$('property-prev').addEventListener('click', () => renderProperties(propertyPage - 1));
$('property-next').addEventListener('click', () => renderProperties(propertyPage + 1));
$('new-user').addEventListener('click', () => openUserEditor());
$('cancel-user').addEventListener('click', closeUserEditor);
$('user-search').addEventListener('input', renderUsers);
$('user-role-filter').addEventListener('change', refreshUsers);
$('user-status-filter').addEventListener('change', refreshUsers);
$('user-role').addEventListener('change', updateIdentityFieldAvailability);
$('user-form').addEventListener('submit', saveUser);

function updateIdentityFieldAvailability() {
  const allowed = ['owner', 'tenant'].includes($('user-role').value);
  $('user-identity-type').disabled = !allowed;
  $('user-identity-number').disabled = !allowed;
  if (!allowed) {
    $('user-identity-type').value = '';
    $('user-identity-number').value = '';
  }
}

async function load() {
  try {
    const [profile, dashboard] = await Promise.all([request('/auth/me'), request('/dashboard')]);
    currentUser = profile;
    window.dispatchEvent(new CustomEvent('ca:session-ready', { detail: { profile } }));
    $('welcome').textContent = `${profile.full_name} · ${profile.role}`;
    renderProfile(profile);
    renderReportEmail(profile);
    $('user-module').hidden = !isAdmin();
    $('tenant-module').hidden = profile.role !== 'tenant';
    $('obligation-module').hidden = false;
    $('finance-review-module').hidden = !isAdmin();
    $('portfolio-module').hidden = !isAdmin();
    $('owner-payments').hidden = profile.role !== 'owner';
    $('generate-obligations').hidden = !isAdmin();
    await refreshObligations();
    if (isAdmin()) await refreshFinanceReview();
    $('charge-concept-module').hidden = !isAdmin();
    if (isAdmin()) {
      $('user-role').querySelectorAll('option').forEach(option => {
        option.hidden = profile.role === 'admin' && !['owner', 'tenant'].includes(option.value);
      });
      $('user-role-filter').querySelectorAll('option').forEach(option => {
        option.hidden = profile.role === 'admin' && !['', 'owner', 'tenant'].includes(option.value);
      });
      $('new-user').hidden = false;
      await refreshUsers();
      await refreshChargeConcepts();
    }
    $('stats').replaceChildren(
      statCard('Propiedades', dashboard.properties),
      statCard('Contratos activos', dashboard.active_contracts),
      statCard('Pagos registrados', dashboard.payments)
    );

    if (isAdmin() || profile.role === 'owner') {
      $('property-module').hidden = false;
      $('new-property').hidden = !isAdmin();
      if (isAdmin()) owners = await request('/users/owners');
      else owners = [];
      await refreshProperties();
      $('content').textContent = 'Consulta y administra las propiedades disponibles según tu perfil.';
      if (profile.role === 'owner') await loadOwnerPayments();
    } else {
      $('property-module').hidden = true;
      $('content').textContent = 'Consulta la información de tu alquiler en el panel Mi alquiler.';
      if (profile.role === 'tenant') await loadTenantAccount();
    }
  } catch (error) {
    if (error.status === 401) {
      logout();
      return;
    }
    $('content').textContent = error.message;
  }
}

function renderProfile(profile) {
  const roles = {super_admin:'Superadministrador', admin:'Administrador', owner:'Propietario', tenant:'Inquilino'};
  $('profile-name').textContent = profile.full_name;
  $('profile-role').textContent = roles[profile.role];
  $('profile-email').textContent = profile.email;
  $('profile-date').textContent = profile.joined_on
    ? new Intl.DateTimeFormat('es-CO', {dateStyle:'long', timeZone:'UTC'}).format(new Date(profile.joined_on))
    : 'Sin fecha registrada';
}

function renderReportEmail(profile) {
  $('report-email-input').value = profile.report_email || '';
  const status = $('report-email-status');
  if (profile.report_email_verified) {
    status.textContent = `Los avisos y reportes se enviarán a ${profile.report_email}.`;
  } else if (profile.report_email) {
    status.textContent = profile.email_delivery_configured
      ? `Confirma ${profile.report_email} desde el enlace que enviamos. No se enviarán datos hasta verificarlo.`
      : 'Correo guardado, pero el envío del sistema todavía no está configurado. No se enviarán datos hasta verificarlo.';
  } else {
    status.textContent = 'Configura y verifica un correo para recibir avisos y documentos relacionados con tu cuenta.';
  }
}

async function saveReportEmail(event) {
  event.preventDefault();
  $('report-email-status').textContent = 'Guardando y enviando confirmación…';
  try {
    const profile = await request('/auth/me/report-email', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: $('report-email-input').value.trim() })
    });
    currentUser = { ...currentUser, ...profile };
    renderReportEmail(currentUser);
  } catch (error) {
    $('report-email-status').textContent = error.message;
  }
}

async function handleReportEmailVerification() {
  const params = new URLSearchParams(window.location.hash.replace(/^#/, ''));
  const verificationToken = params.get('verify_report_email');
  if (!verificationToken) return;
  window.history.replaceState({}, '', `${window.location.pathname}${window.location.search}`);
  const message = $('email-link-status');
  message.textContent = 'Verificando correo…';
  try {
    await request('/auth/verify-report-email', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token: verificationToken })
    });
    message.textContent = 'Correo verificado. Desde ahora recibirás allí los reportes y avisos autorizados.';
    if (token) {
      const profile = await request('/auth/me');
      currentUser = profile;
      renderReportEmail(profile);
    }
  } catch (error) {
    message.textContent = error.message;
  }
}

async function loadTenantAccount() {
  $('tenant-message').textContent = 'Cargando información de tu alquiler...';
  const account = $('tenant-account');
  account.replaceChildren();
  try {
    const [leases, intents, payments] = await Promise.all([request('/my-account'), request('/finance/payment-intents'), request('/payments')]);
    if (!leases.length) account.append(element('p', 'empty-state', 'No tienes contratos activos asociados.'));
    leases.forEach(lease => {
      const card = element('article', 'contract-card');
      card.append(element('h3', '', lease.property), element('p', 'property-address', lease.address));
      card.append(element('p', 'property-owner', `Canon mensual: $ ${Number(lease.rent).toLocaleString('es-CO')} · Fecha límite: día ${lease.due_day}`));
      card.append(element('p', 'property-owner', `Contrato vigente hasta: ${lease.end_date}`));
      account.append(card);
    });
    const paymentHistory = element('div', 'user-list');
    paymentHistory.append(element('h3', '', 'Historial de pagos y comprobantes'));
    if (!payments.length) paymentHistory.append(element('p', 'empty-state', 'Aún no tienes pagos registrados.'));
    payments.forEach(payment => {
      const row = element('p', 'property-owner', `Contrato #${payment.contract_id} · $ ${Number(payment.amount).toLocaleString('es-CO')} · ${new Date(payment.paid_at).toLocaleString('es-CO')} · Ref. ${payment.reference}`);
      if (payment.receipt) {
        const receipt = element('a', 'button secondary', 'Descargar recibo PDF');
        attachReceiptDownload(receipt, payment.receipt, payment.id);
        row.append(' ', receipt);
      } else {
        row.append(' ', element('span', 'empty-state', 'Comprobante no disponible'));
      }
      paymentHistory.append(row);
    });
    account.append(paymentHistory);
    const declarations = element('div', 'user-list');
    declarations.append(element('h4', '', 'Referencias de pago'));
    if (!intents.length) declarations.append(element('p', 'empty-state', 'Aún no has creado declaraciones de pago.'));
    intents.forEach(intent => {
      const row = element('article', 'user-card');
      row.append(element('strong', '', `${intent.reference} · $ ${Number(intent.amount).toLocaleString('es-CO')}`));
      row.append(element('p', '', `Estado: ${intent.status} · Obligaciones: ${intent.allocations.map(item => `#${item.obligation_id}: $${Number(item.amount).toLocaleString('es-CO')}`).join(' · ')}`));
      if (intent.status === 'pending') {
        const cancel = element('button', 'secondary', 'Cancelar referencia'); cancel.type = 'button';
        cancel.addEventListener('click', async () => { try { await request(`/finance/payment-intents/${intent.id}`, {method:'DELETE'}); await loadTenantAccount(); await refreshObligations(); } catch(error) { $('tenant-message').textContent = error.message; } });
        row.append(cancel);
      }
      declarations.append(row);
    });
    account.prepend(declarations);
    $('tenant-message').textContent = `${leases.length} contrato(s) activo(s).`;
  } catch (error) { $('tenant-message').textContent = error.message; }
}

async function refreshObligations() {
  const list = $('obligations-list');
  $('obligation-message').textContent = 'Cargando obligaciones...';
  list.replaceChildren();
  try {
    financeObligations = await request('/finance/obligations');
    if (isAdmin()) {
      renderManualOptions();
      refreshPortfolio();
    }
    if (!financeObligations.length) list.append(element('p', 'empty-state', 'Aún no hay obligaciones generadas.'));
    const grouped = new Map();
    financeObligations.forEach(item => { if (!grouped.has(item.contract_id)) grouped.set(item.contract_id, []); grouped.get(item.contract_id).push(item); });
    grouped.forEach((items, contractId) => {
      const form = element('form', 'contract-card');
      form.append(element('h3', '', `${items[0].property}${items[0].tenant_name ? ' · ' + items[0].tenant_name : ''} · Contrato #${contractId}`));
      const cents = items.reduce((sum, row) => sum + Math.round(Number(row.total_outstanding) * 100), 0);
      form.append(element('p', '', 'Saldo acumulado de todos los periodos: $ ' +
        (cents / 100).toLocaleString('es-CO', {minimumFractionDigits: 2, maximumFractionDigits: 2})));
      items.forEach(obligation => {
        const card = element('div', 'user-card');
        const title = element('label', 'property-owner');
        let checkbox = null;
        if (currentUser?.role === 'tenant') {
          checkbox = document.createElement('input'); checkbox.type = 'checkbox'; checkbox.dataset.obligationId = obligation.id; checkbox.disabled = Number(obligation.available_to_pay) <= 0;
          title.append(checkbox, ` ${String(obligation.month).padStart(2, '0')}/${obligation.year} · vence ${obligation.due_date}`);
        } else title.textContent = `${String(obligation.month).padStart(2, '0')}/${obligation.year} · vence ${obligation.due_date}`;
        const today = new Intl.DateTimeFormat('sv-SE', {timeZone:'America/Bogota'}).format(new Date());
        const paid = Number(obligation.total_outstanding) === 0;
        const overdue = obligation.due_date < today;
        const state = paid ? 'Pagada · sin saldo' : overdue ? 'Alerta · vencida' :
          obligation.due_date === today ? 'Alerta · vence hoy' : 'Al día · pendiente de pago';
        card.append(element('strong', paid ? 'settled' : overdue ? 'overdue' : '', state));
        if (Number(obligation.reserved_amount)) card.append(element('p', '', 'Referencia pendiente de confirmación'));
        card.append(title, element('p', '', `Capital: $ ${Number(obligation.principal_outstanding).toLocaleString('es-CO')} · Mora: $ ${Number(obligation.late_fee_outstanding).toLocaleString('es-CO')} · Saldo: $ ${Number(obligation.total_outstanding).toLocaleString('es-CO')}`));
        card.append(element('p', '', `Reservado en referencias pendientes: $ ${Number(obligation.reserved_amount).toLocaleString('es-CO')} · Disponible para declarar: $ ${Number(obligation.available_to_pay).toLocaleString('es-CO')}`));
        if (Array.isArray(obligation.details) && obligation.details.length) {
          const details = element('ul', 'obligation-details');
          obligation.details.forEach(item => details.append(element('li', '', `${item.description}: $ ${Number(item.amount).toLocaleString('es-CO')}${item.charge_date ? ` · Fecha del cargo: ${item.charge_date}` : ''}`)));
          card.append(details);
        }
        if (obligation.has_unallocated_payments) card.append(element('p', 'message', 'Hay pagos históricos pendientes de asignación administrativa.'));
        card.append(element('p', 'property-owner', Number(obligation.fee_rate)
          ? `Mora diaria: ${Number(obligation.fee_rate)} % · Gracia: ${obligation.fee_grace_days} días`
          : 'Saldo acumulable sin recargo'));
        if (currentUser?.role === 'tenant') {
          const amount = document.createElement('input'); amount.type='number'; amount.min='0.01'; amount.step='0.01'; amount.max=obligation.available_to_pay; amount.value=obligation.available_to_pay; amount.disabled=true; amount.dataset.amountFor=obligation.id; amount.setAttribute('aria-label', 'Valor del abono (COP)');
          checkbox.addEventListener('change', () => { amount.disabled = !checkbox.checked; });
          card.append(element('label', '', 'Abono a declarar (COP)'), amount);
        }
        form.append(card);
      });
      if (currentUser?.role === 'tenant') {
        const submit = element('button', '', 'Crear referencia para estos abonos'); submit.type='submit'; form.append(submit);
        form.addEventListener('submit', async event => {
          event.preventDefault();
          const allocations = [...form.querySelectorAll('input[type="checkbox"]:checked')].map(box => ({ obligation_id:Number(box.dataset.obligationId), amount:Number(form.querySelector(`[data-amount-for="${box.dataset.obligationId}"]`).value) }));
          if (!allocations.length || allocations.some(row => !Number.isFinite(row.amount) || row.amount <= 0)) { $('obligation-message').textContent='Seleccione obligaciones e indique abonos mayores que cero.'; return; }
          try {
            await request('/finance/payment-intents', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({contract_id:Number(contractId),allocations})});
            document.querySelector('[aria-controls="pay-module"]').click();
            await refreshObligations();
            await loadTenantAccount();
          } catch(error) { $('obligation-message').textContent=error.message; }
        });
      }
      list.append(form);
    });
    $('obligation-message').textContent = `${financeObligations.length} obligación(es) consultada(s).`;
  } catch (error) { $('obligation-message').textContent = error.message; }
}

function fillPropertyPicker(picker) {
  const chosen = new Set(Array.from(picker.selectedOptions, option => option.value));
  picker.replaceChildren(new Option('Todas las propiedades', ''),
    ...properties.map(p => new Option(p.name + ' (#' + p.id + ')', p.id, false, chosen.has(String(p.id)))));
  if (!picker.selectedOptions.length) picker.selectedIndex = 0;
}
function normalizePicker(picker) {
  if (!picker.selectedOptions.length) picker.selectedIndex = 0;
  else if (picker.selectedOptions.length > 1) picker.options[0].selected = false;
}
const portfolioPicker = $('portfolio-properties');
window.addEventListener('ca:properties-loaded', () => {
  if (isAdmin()) {
    fillPropertyPicker(portfolioPicker);
    refreshPortfolio();
  }
});
window.addEventListener('ca:session-ended', () => portfolioPicker.replaceChildren());
portfolioPicker.onchange = () => { normalizePicker(portfolioPicker); refreshPortfolio(); };
$('portfolio-compare').onclick = refreshPortfolio;
$('portfolio-end').onchange = refreshPortfolio;
$('portfolio-search').oninput = refreshPortfolio;
function refreshPortfolio() {
  if (!isAdmin()) return;
  const from = $('portfolio-month').value;
  const end = $('portfolio-end').value || from;
  const status = $('portfolio-status');
  const results = $('portfolio-results');
  results.replaceChildren();
  if (!from || end < from) {
    status.textContent = 'Selecciona un intervalo válido.';
    return;
  }
  const query = $('portfolio-search').value.trim().toLowerCase();
  const currency = new Intl.NumberFormat('es-CO', {style:'currency', currency:'COP', minimumFractionDigits:2});
  const keys = ['amount','late_fee_accrued','paid','total_outstanding'];
  const totals = keys.map(() => 0);
  const table = element('table');
  table.setAttribute('aria-label', 'Cartera de ' + from + ' a ' + end);
  const header = table.createTHead().insertRow();
  for (const label of ['Propiedad / Inquilino', 'Mes', 'Facturado', 'Mora causada', 'Pagos aplicados', 'Saldo'])
    header.append(element('th', '', label));
  const body = table.createTBody();
  const ids = new Set(Array.from(portfolioPicker.selectedOptions, option => option.value).filter(Boolean));
  for (const o of financeObligations) {
    if (ids.size && !ids.has(String(o.property_id))) continue;
    const period = o.year + '-' + String(o.month).padStart(2, '0');
    if (period < from || period > end) continue;
    const name = o.property + ' (#' + o.property_id + ') · ' + o.tenant_name + ' · Contrato #' + o.contract_id;
    const amounts = keys.map(key => currency.format(o[key]));
    if (![name,period,...amounts,...keys.map(key => o[key])].join(' ').toLowerCase().includes(query)) continue;
    const row = body.insertRow();
    row.append(element('th', '', name));
    row.insertCell().textContent = period;
    keys.forEach((key,i) => {
      row.insertCell().textContent = amounts[i];
      totals[i] += Math.round(Number(o[key])*100);
    });
  }
  if (!body.rows.length) { status.textContent = 'No hay obligaciones para estos filtros.'; return; }
  const foot = table.createTFoot().insertRow();
  foot.append(element('th','','Total'));
  foot.insertCell().textContent = body.rows.length;
  totals.forEach(value => foot.insertCell().textContent = currency.format(value/100));
  status.textContent = 'Saldos actuales por mes de obligación. Incluye abonos posteriores.';
  results.append(table);
}

async function refreshFinanceReview() {
  if (!isAdmin()) return;
  $('portfolio-month').value ||= new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'America/Bogota', year: 'numeric', month: '2-digit'
  }).format(new Date());
  void refreshPortfolio();
  const list = $('finance-review-list');
  const message = $('finance-review-message');
  const noticeStatus = $('bank-notice-filter').value;
  const emailStatus = $('email-delivery-filter').value;
  list.replaceChildren(); message.textContent = 'Cargando revisiones pendientes...';
  try {
    const [intents, notices, payments, recorded, processing, emailDeliveries] = await Promise.all([
      request('/finance/payment-intents?status=pending'),
      request(`/finance/bank-notices?status=${encodeURIComponent(noticeStatus)}`),
      request('/finance/unallocated-payments'),
      request('/payments'),
      request('/finance/processing-status'),
      request(`/finance/email-deliveries?status=${encodeURIComponent(emailStatus)}`)
    ]);
    const noticeCounts = processing.notices || {};
    const emailCounts = processing.emails || {};
    const statusView = $('finance-processing-status');
    statusView.replaceChildren(
      element('h3', '', 'Procesamiento automático'),
      element('p', '', `Lectura del correo bancario: ${processing.imap_status === 'active' ? `activo · consulta cada ${processing.imap_poll_seconds}s` : processing.imap_status === 'paused_test_mode' ? 'configurado · pausado en modo de pruebas' : processing.imap_status === 'not_scheduled' ? 'buzón configurado sin lectura programada' : 'sin configurar'} · último ciclo: ${processing.last_run_at ? new Date(processing.last_run_at).toLocaleString('es-CO') : 'aún no ejecutado'} · avisos persistidos en revisión: ${noticeCounts.pending || 0} · conciliados: ${noticeCounts.matched || 0} · rechazados: ${noticeCounts.rejected || 0}`),
      element('p', '', `Envíos de comprobantes: en cola ${emailCounts.pending || 0} · con error ${emailCounts.failed || 0} · enviados ${emailCounts.sent || 0}${processing.last_error ? ` · último error del buzón: ${processing.last_error}` : ''}`)
    );
    message.textContent = `${intents.length} declaraciones · ${notices.length} avisos · ${payments.length} pagos históricos por asignar · ${recorded.length} pagos registrados.`;
    list.append(element('h3', '', 'Declaraciones pendientes'));
    if (!intents.length) list.append(element('p', 'empty-state', 'No hay declaraciones pendientes.'));
    intents.forEach(intent => {
      const card=element('article','user-card');
      const suffix = intent.document_suffix ? ' · Documento terminado en ' + intent.document_suffix : '';
      if (intent.tenant_name) card.append(element('p','', intent.tenant_name + suffix + ' · Contrato #' + intent.contract_id));
      card.append(element('h4','',`${intent.property} · ${intent.reference}`),element('p','',`$ ${Number(intent.amount).toLocaleString('es-CO')} · ${intent.allocations.map(row=>`obligación #${row.obligation_id}: $${Number(row.amount).toLocaleString('es-CO')}`).join(' · ')}`));
      const date=document.createElement('input');date.type='datetime-local';const now=new Date();date.value=new Date(now.getTime()-now.getTimezoneOffset()*60000).toISOString().slice(0,16);date.setAttribute('aria-label','Fecha y hora del pago');
      const confirm=element('button','','Confirmar pago');confirm.type='button';confirm.addEventListener('click',async()=>{try{const result=await request(`/finance/payment-intents/${intent.id}/confirm`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({paid_at:new Date(date.value).toISOString()})});await refreshFinanceReview();await refreshObligations();message.textContent='Pago confirmado. ';const receipt=element('a','button secondary','Descargar recibo PDF');attachReceiptDownload(receipt,result.receipt,result.id);message.append(receipt);}catch(error){message.textContent=error.message;}});
      card.append(proofPanel('intent', intent.id), date,confirm);list.append(card);
    });
    const noticeStatusLabel = {pending:'Avisos bancarios pendientes',matched:'Avisos bancarios conciliados',rejected:'Avisos bancarios rechazados'}[noticeStatus];
    list.append(element('h3','',noticeStatusLabel));
    if (!notices.length) list.append(element('p','empty-state',`No hay avisos ${noticeStatus === 'pending' ? 'pendientes' : noticeStatus === 'matched' ? 'conciliados' : 'rechazados'}.`));
    notices.forEach(notice=>{
      const card=element('article','user-card');
      card.append(element('h4','',`${notice.sender||'Remitente desconocido'} · ${notice.reference||'sin referencia'}`),element('p','',`Contrato: ${notice.contract_id??'no identificado'} · Importe: ${notice.amount?`$ ${Number(notice.amount).toLocaleString('es-CO')}`:'no identificado'} · ${notice.review_reason}`));
      if (notice.status === 'matched' && notice.payment_id) {
        const receipt=element('a','button secondary','Descargar recibo PDF');attachReceiptDownload(receipt,`/api/payments/${notice.payment_id}/receipt`,notice.payment_id);card.append(receipt);
      }
      if (notice.status !== 'pending') { list.append(card); return; }
      const matches=intents.filter(item=>item.contract_id===notice.contract_id&&Number(item.amount)===Number(notice.amount)&&(!notice.reference||item.reference===notice.reference));
      if(matches.length){const select=document.createElement('select');matches.forEach(item=>{const option=document.createElement('option');option.value=item.id;option.textContent=`${item.reference} · $ ${Number(item.amount).toLocaleString('es-CO')}`;select.append(option);});const match=element('button','','Conciliar aviso');match.type='button';match.addEventListener('click',async()=>{try{const result=await request(`/finance/bank-notices/${notice.id}/match`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({intent_id:Number(select.value)})});await refreshFinanceReview();await refreshObligations();message.textContent='Aviso conciliado. ';const receipt=element('a','button secondary','Descargar recibo PDF');attachReceiptDownload(receipt,result.receipt,result.payment_id);message.append(receipt);}catch(error){message.textContent=error.message;}});card.append(select,match);}
      const reject=element('button','secondary','Rechazar');reject.type='button';reject.addEventListener('click',async()=>{const reason=window.prompt('Motivo del rechazo (mínimo 5 caracteres):');if(!reason)return;try{await request(`/finance/bank-notices/${notice.id}/reject`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason})});await refreshFinanceReview();}catch(error){message.textContent=error.message;}});card.append(reject);list.append(card);
    });
    list.append(element('h3','','Pagos históricos sin asignar'));
    if(!payments.length)list.append(element('p','empty-state','No hay pagos históricos pendientes de asignación.'));
    payments.forEach(payment=>{
      const card=element('form','user-card');card.append(element('h4','',`Pago #${payment.id} · Contrato #${payment.contract_id}`),element('p','',`$ ${Number(payment.amount).toLocaleString('es-CO')} · ${payment.reference} · ${payment.paid_at}`));
      financeObligations.filter(row=>row.contract_id===payment.contract_id&&Number(row.total_outstanding)>0).forEach(row=>{const label=element('label','','Obligación '+row.id+' · saldo $ '+Number(row.total_outstanding).toLocaleString('es-CO'));const amount=document.createElement('input');amount.type='number';amount.min='0';amount.max=row.total_outstanding;amount.step='0.01';amount.value='0';amount.dataset.obligationId=row.id;label.append(amount);card.append(label);});
      const submit=element('button','','Guardar asignación');submit.type='submit';card.append(submit);
      card.addEventListener('submit',async event=>{event.preventDefault();const allocations=[...card.querySelectorAll('[data-obligation-id]')].filter(input=>Number(input.value)>0).map(input=>({obligation_id:Number(input.dataset.obligationId),amount:Number(input.value)}));try{await request(`/finance/unallocated-payments/${payment.id}/allocate`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({allocations})});await refreshFinanceReview();await refreshObligations();}catch(error){message.textContent=error.message;}});list.append(card);
    });
    const emailStatusLabel = {pending:'Mensajes en cola',sending:'Mensajes en envío',sent:'Mensajes enviados',failed:'Mensajes fallidos'}[emailStatus];
    list.append(element('h3', '', emailStatusLabel));
    if (!emailDeliveries.length) list.append(element('p', 'empty-state', `No hay ${emailStatusLabel.toLowerCase()}.`));
    emailDeliveries.forEach(delivery => {
      const card = element('article', 'user-card');
      const detail = delivery.status === 'failed' ? `Error: ${delivery.last_error || 'sin detalle'}` : delivery.sent_at ? `Enviado: ${new Date(delivery.sent_at).toLocaleString('es-CO')}` : `Creado: ${new Date(delivery.created_at).toLocaleString('es-CO')}`;
      card.append(element('h4', '', delivery.subject), element('p', '', `${delivery.channel} · ${delivery.recipient} · ${delivery.status} · intentos: ${delivery.attempts} · ${detail}`));
      if (delivery.status === 'failed') {
        const retry = element('button', 'secondary', 'Reintentar envío'); retry.type = 'button';
        retry.addEventListener('click', async () => {
          retry.disabled = true;
          try { await request(`/finance/email-deliveries/${delivery.id}/retry`, {method:'POST'}); await refreshFinanceReview(); }
          catch (error) { retry.disabled = false; message.textContent = error.message; }
        });
        card.append(retry);
      }
      list.append(card);
    });
    list.append(element('h3','','Pagos registrados'));
    if(!recorded.length)list.append(element('p','empty-state','Aún no hay pagos registrados.'));
    recorded.forEach(payment=>{const row=element('article','user-card');row.append(element('p','',`Contrato #${payment.contract_id} · $ ${Number(payment.amount).toLocaleString('es-CO')} · ${new Date(payment.paid_at).toLocaleString('es-CO')} · ${payment.status} · Ref. ${payment.reference}`));const receipt=element('a','button secondary','Descargar recibo PDF');attachReceiptDownload(receipt,`/api/payments/${payment.id}/receipt`,payment.id);row.append(receipt, proofPanel('payment',payment.id));list.append(row);});
  } catch(error) { message.textContent=error.message; }
}

async function generateObligations() {
  const now = new Date();
  const month = now.getMonth() + 1;
  const year = now.getFullYear();
  if (!window.confirm(`Se crearán las obligaciones faltantes de ${String(month).padStart(2, '0')}/${year}, en la base conectada a esta aplicación. ¿Continuar?`)) return;
  try {
    const result = await request('/obligations/generate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ year, month }) });
    $('obligation-message').textContent = `${result.created} obligación(es) nueva(s); la operación es idempotente.`;
    await refreshObligations();
  } catch (error) { $('obligation-message').textContent = error.message; }
}

async function loadOwnerPayments() {
  try {
    const payments = await request('/payments');
    const content = $('owner-payment-list');
    content.replaceChildren(element('p', '', `${payments.length} pago(s) registrado(s) en tus contratos.`));
    payments.forEach(payment => {
      const row = element('p', 'property-owner', `Contrato #${payment.contract_id} · $ ${Number(payment.amount).toLocaleString('es-CO')} · ${new Date(payment.paid_at).toLocaleString('es-CO')} · ${payment.status}`);
      const receipt = element('a', 'button secondary', 'Recibo PDF');
      attachReceiptDownload(receipt, `/api/payments/${payment.id}/receipt`, payment.id);
      row.append(' ', receipt); content.append(row);
    });
  } catch (error) { $('owner-payment-list').textContent = `No se pudieron cargar los pagos: ${error.message}`; }
}

async function refreshChargeConcepts() {
  const list = $('charge-concepts-list');
  try {
    const concepts = await request('/charge-concepts');
    list.replaceChildren();
    if (!concepts.length) list.append(element('p', 'empty-state', 'No hay conceptos configurados.'));
    concepts.forEach(concept => {
      const card = element('article', 'user-card');
      card.append(element('h3', '', concept.name));
      if (concept.description) card.append(element('p', 'property-owner', concept.description));
      card.append(element('span', concept.active ? 'status active' : 'status inactive', concept.active ? 'Activo' : 'Inactivo'));
      const edit = element('button', 'secondary', 'Editar'); edit.type = 'button';
      edit.addEventListener('click', async () => {
        const name = window.prompt('Nombre del concepto:', concept.name);
        if (name === null) return;
        const description = window.prompt('Descripción:', concept.description || '');
        if (description === null) return;
        try {
          await request(`/charge-concepts/${concept.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, description, active: concept.active }) });
          await refreshChargeConcepts();
        } catch (error) { window.alert(error.message); }
      });
      const toggle = element('button', 'secondary', concept.active ? 'Desactivar' : 'Activar'); toggle.type = 'button';
      toggle.addEventListener('click', async () => {
        try {
          await request(`/charge-concepts/${concept.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ active: !concept.active }) });
          await refreshChargeConcepts();
        } catch (error) { window.alert(error.message); }
      });
      const remove = element('button', 'secondary', 'Eliminar');
      remove.type = 'button';
      remove.onclick = async () => {
        if (!confirm('¿Eliminar este concepto sin uso? Si ya está asociado, solo podrás desactivarlo.')) return;
        try {
          await request('/charge-concepts/' + concept.id, {method:'DELETE'});
          await refreshChargeConcepts();
          $('charge-concept-message').textContent = 'Concepto eliminado.';
        } catch (error) { $('charge-concept-message').textContent = error.message; }
      };
      card.append(edit, toggle, remove); list.append(card);
    });
  } catch (error) { $('charge-concept-message').textContent = error.message; }
}

async function saveChargeConcept(event) {
  event.preventDefault();
  $('charge-concept-message').textContent = '';
  try {
    await request('/charge-concepts', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: $('charge-concept-name').value.trim(), description: $('charge-concept-description').value.trim() || null }) });
    $('charge-concept-form').reset();
    $('charge-concept-message').textContent = 'Concepto creado.';
    await refreshChargeConcepts();
  } catch (error) { $('charge-concept-message').textContent = error.message; }
}

async function refreshUsers() {
  if (!isAdmin()) return;
  $('user-message').textContent = 'Cargando usuarios...';
  const params = new URLSearchParams();
  const role = $('user-role-filter').value;
  const status = $('user-status-filter').value || 'all';
  if (role) params.set('role', role);
  params.set('status', status);
  try {
    users = await request(`/users?${params.toString()}`);
    $('user-message').textContent = `${users.length} usuario(s) consultado(s).`;
    renderUsers();
  } catch (error) {
    $('user-message').textContent = error.message;
    $('users-list').replaceChildren();
  }
}

function roleLabel(role) {
  return ({ owner: 'Propietario', tenant: 'Inquilino', admin: 'Administrador', super_admin: 'Superadministrador' })[role] || role;
}

function renderUsers() {
  const query = $('user-search').value.trim().toLocaleLowerCase();
  const visible = users.filter(user => `${user.full_name} ${user.email} ${roleLabel(user.role)}`.toLocaleLowerCase().includes(query));
  const list = $('users-list');
  list.replaceChildren();
  if (!visible.length) {
    list.append(element('p', 'empty-state', 'No hay usuarios que coincidan con la búsqueda.'));
    return;
  }
  visible.forEach(user => {
    const card = element('article', 'user-card');
    const heading = element('div', 'property-heading');
    heading.append(element('h3', '', user.full_name));
    heading.append(element('span', user.is_active ? 'status active' : 'status inactive', user.is_active ? 'Activo' : 'Inactivo'));
    card.append(heading);
    card.append(element('p', '', user.email));
    card.append(element('p', '', 'WhatsApp: ' + (user.whatsapp || 'Sin registrar')));
    if (user.phone) card.append(element('p', '', `Teléfono: ${user.phone}`));
    card.append(element('p', '', `Rol: ${roleLabel(user.role)}`));
    if (['owner', 'tenant'].includes(user.role)) {
      const identity = user.has_identity
        ? `${user.identity_type || 'Documento'} · ${user.identity_number_masked || '••••'}`
        : 'No registrado';
      card.append(element('p', '', `Identificación: ${identity}`));
    }
    const actions = element('div', 'property-actions');
    const edit = element('button', 'secondary', 'Editar');
    edit.type = 'button';
    edit.addEventListener('click', () => openUserEditor(user));
    actions.append(edit);
    if (user.id !== currentUser.id) {
      const toggle = element('button', user.is_active ? 'danger-button' : 'secondary', user.is_active ? 'Desactivar' : 'Activar');
      toggle.type = 'button';
      toggle.addEventListener('click', () => changeUserStatus(user));
      actions.append(toggle);
    }
    card.append(actions);
    list.append(card);
  });
}

function openUserEditor(user = null) {
  editingUser = user;
  $('user-form').reset();
  $('user-form-error').textContent = '';
  $('user-editor-title').textContent = user ? `Editar usuario #${user.id}` : 'Crear usuario';
  $('user-name').value = user?.full_name || '';
  $('user-email').value = user?.email || '';
  $('user-whatsapp').value = user?.whatsapp || '';
  $('user-whatsapp').required = !user;
  $('user-phone').value = user?.phone || '';
  $('user-role').value = user?.role || (currentUser.role === 'admin' ? 'owner' : 'owner');
  $('user-role').disabled = Boolean(user);
  $('user-password').required = !user;
  $('user-password').disabled = Boolean(user);
  $('user-password-label').hidden = Boolean(user);
  const identityAllowed = !user || ['owner', 'tenant'].includes(user.role);
  $('user-identity-type').disabled = !identityAllowed;
  $('user-identity-number').disabled = !identityAllowed;
  $('user-identity-type').value = '';
  $('user-identity-number').value = '';
  if (user && ['owner', 'tenant'].includes(user.role)) {
    $('user-identity-type').value = user.identity_type || '';
    $('user-identity-number').placeholder = user.has_identity
      ? `Documento actual: ${user.identity_number_masked}. Ingrese uno nuevo para reemplazarlo.`
      : 'Número de documento';
  } else {
    $('user-identity-number').placeholder = 'Número de documento';
  }
  $('user-editor').hidden = false;
  $('user-editor').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function closeUserEditor() {
  editingUser = null;
  $('user-editor').hidden = true;
  $('user-form').reset();
  $('user-role').disabled = false;
  $('user-password').disabled = false;
  $('user-password').required = false;
  $('user-password-label').hidden = false;
  $('user-form-error').textContent = '';
}

async function saveUser(event) {
  event.preventDefault();
  $('user-form-error').textContent = '';
  const role = $('user-role').value;
  const identityType = $('user-identity-type').value;
  const identityNumber = $('user-identity-number').value.trim();
  if (['owner', 'tenant'].includes(role) && Boolean(identityType) !== Boolean(identityNumber) && !editingUser) {
    $('user-form-error').textContent = 'Para registrar identificación debe indicar tipo y número de documento.';
    return;
  }
  if (editingUser && Boolean(identityType) !== Boolean(identityNumber) && identityNumber) {
    $('user-form-error').textContent = 'Para actualizar identificación debe indicar tipo y número de documento.';
    return;
  }
  try {
    if (editingUser) {
      await request(`/users/${editingUser.id}`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ full_name: $('user-name').value.trim(), email: $('user-email').value.trim(), phone: $('user-phone').value.trim() || null, whatsapp: $('user-whatsapp').value.trim() || null })
      });
      if (['owner', 'tenant'].includes(editingUser.role) && identityType && identityNumber) {
        await request(`/users/${editingUser.id}/identity`, {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ identity_type: identityType, identity_number: identityNumber })
        });
      }
    } else {
      const payload = {
        full_name: $('user-name').value.trim(), email: $('user-email').value.trim(),
        whatsapp: $('user-whatsapp').value.trim(), phone: $('user-phone').value.trim() || null, role, password: $('user-password').value
      };
      if (['owner', 'tenant'].includes(role) && identityType && identityNumber) {
        payload.identity_type = identityType;
        payload.identity_number = identityNumber;
      }
      await request('/users', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
      });
    }
    closeUserEditor();
    await refreshUsers();
    if (isAdmin()) owners = await request('/users/owners');
  } catch (error) {
    $('user-form-error').textContent = error.message;
  }
}

async function changeUserStatus(user) {
  const activate = !user.is_active;
  const action = activate ? 'activar' : 'desactivar';
  if (!window.confirm(`¿Confirma que desea ${action} a ${user.full_name}?`)) return;
  try {
    await request(`/users/${user.id}/status`, {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ is_active: activate })
    });
    await refreshUsers();
    owners = await request('/users/owners');
  } catch (error) {
    window.alert(error.message);
  }
}

function statCard(label, value) {
  const card = element('div', 'stat');
  card.append(element('strong', '', value ?? 0), element('span', '', label));
  return card;
}

async function refreshProperties() {
  $('property-message').textContent = 'Cargando propiedades...';
  try {
    properties = await request('/properties');
    window.dispatchEvent(new Event('ca:properties-loaded'));
    $('property-message').textContent = properties.length
      ? `${properties.length} propiedad(es) consultada(s).`
      : 'No hay propiedades registradas para este usuario.';
    renderProperties();
  } catch (error) {
    $('property-message').textContent = error.message;
    $('properties-list').replaceChildren();
  }
}

function renderProperties(page = propertyPage) {
  clearPhotoUrls();
  const search = $('property-search').value.trim().toLocaleLowerCase();
  const filter = $('property-filter').value;
  const visible = properties.filter(property => {
    const matchesText = `${property.name} ${property.address} ${property.tenant?.name || ''}`.toLocaleLowerCase().includes(search);
    const matchesStatus = filter === 'all' || (filter === 'active' && property.is_active) || (filter === 'inactive' && !property.is_active);
    return matchesText && matchesStatus;
  });
  const list = $('properties-list');
  list.replaceChildren();
  const pages = Math.ceil(visible.length / propertiesPerPage);
  propertyPage = Math.max(1, Math.min(page, pages));
  const start = (propertyPage - 1) * propertiesPerPage;
  $('property-pages').hidden = pages < 2;
  $('property-prev').disabled = propertyPage === 1;
  $('property-next').disabled = propertyPage >= pages;
  $('property-page').textContent = `Página ${propertyPage} de ${pages}`;
  $('property-message').textContent = visible.length
    ? `Mostrando ${start + 1}–${Math.min(start + propertiesPerPage, visible.length)} de ${visible.length} propiedades`
    : '';
  if (!visible.length) {
    list.append(element('p', 'empty-state', 'No hay propiedades que coincidan con el filtro.'));
    return;
  }
  for (const property of visible.slice(start, start + propertiesPerPage)) {
    const entry = element('details', 'property-entry');
    entry.name = 'property-detail';
    const summary = element('summary');
    const name = element('strong', '', property.name);
    summary.append(name, element('span', 'property-address', property.address),
      element('span', property.is_active ? 'status active' : 'status inactive',
        property.is_active ? 'Activa' : 'Inactiva'));
    entry.append(summary);
    entry.addEventListener('toggle', () => {
      if (entry.open && entry.isConnected && !entry.querySelector('article')) {
        entry.append(buildPropertyDetail(property));
      }
    });
    list.append(entry);
  }
}

const featureLabels = {kind: 'Tipo', area_m2: 'Área', bedrooms: 'Habitaciones', bathrooms: 'Baños', parking: 'Parqueaderos'};
function buildPropertyDetail(property) {
  const card = element('article', 'property-detail');
  card.append(element('p', 'property-address', `#${property.id} · ${property.address}`));
  const tenant = property.tenant;
  card.append(element('strong', '', tenant ? `Inquilino: ${tenant.name} · Contrato #${tenant.contract_id}` : 'Sin contrato activo'));
  const features = Object.entries(featureLabels).flatMap(([key, label]) => {
    const value = property.features?.[key];
    if (value == null || value === '') return [];
    return [label + ': ' + (key === 'area_m2' ? value.toLocaleString('es-CO') + ' m²' : value)];
  });
  if (features.length) card.append(element('p', 'property-description', features.join(' · ')));
  if (isAdmin()) {
    const owner = owners.find(item => item.id === property.owner_id);
    card.append(element('p', 'property-owner', `Propietario: ${owner ? owner.full_name : `ID ${property.owner_id}`}`));
  }
  if (property.description) card.append(element('p', 'property-description', property.description));
  if (isAdmin()) {
    const actions = element('div', 'property-actions');
    const edit = element('button', 'secondary', 'Editar');
    edit.type = 'button'; edit.addEventListener('click', () => openPropertyEditor(property));
    const toggle = element('button', 'secondary', property.is_active ? 'Desactivar' : 'Activar');
    toggle.type = 'button'; toggle.addEventListener('click', () => changePropertyStatus(property));
    const upload = element('button', 'secondary', 'Agregar foto');
    upload.type = 'button';
    const fileInput = element('input', 'visually-hidden');
    fileInput.type = 'file'; fileInput.accept = 'image/jpeg,image/png,image/webp';
    fileInput.addEventListener('change', () => { if (fileInput.files && fileInput.files[0]) uploadPropertyPhoto(property, fileInput.files[0]); fileInput.value = ''; });
    upload.addEventListener('click', () => fileInput.click());
    actions.append(edit, toggle, upload, fileInput); card.append(actions);
  }
  const gallery = element('div', 'photo-gallery');
  if (property.photos && property.photos.length) {
    property.photos.forEach((_, index) => {
      const photo = element('div', 'photo-item');
      const image = element('img', 'property-photo');
      image.alt = `Fotografía ${index + 1} de ${property.name}`; photo.append(image); loadPhoto(property.id, index, image);
      if (isAdmin()) {
        const remove = element('button', 'photo-delete', 'Eliminar foto');
        remove.type = 'button'; remove.addEventListener('click', () => deletePropertyPhoto(property, index)); photo.append(remove);
      }
      gallery.append(photo);
    });
  } else gallery.append(element('p', 'empty-photo', 'Sin fotografías registradas.'));
  card.append(gallery);
  return card;
}

async function loadPhoto(propertyId, index, image) {
  try {
    const response = await fetch(`${api}/properties/${propertyId}/photos/${index}`, { headers: { Authorization: `Bearer ${token}` } });
    if (!response.ok) throw new Error('No disponible');
    const blob = await response.blob();
    if (!image.isConnected) return;
    const url = URL.createObjectURL(blob); photoObjectUrls.add(url); image.src = url;
  } catch (_) { image.alt = 'No fue posible cargar esta fotografía'; image.classList.add('photo-unavailable'); }
}

async function changePropertyStatus(property) {
  const action = property.is_active ? 'desactivar' : 'activar';
  if (!window.confirm(`¿Confirma que desea ${action} la propiedad "${property.name}"?`)) return;
  try {
    await request(`/properties/${property.id}/status`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ is_active: !property.is_active }) });
    await refreshProperties();
  } catch (error) { window.alert(error.message); }
}

async function uploadPropertyPhoto(property, file) {
  const form = new FormData(); form.append('file', file);
  try { await request(`/properties/${property.id}/photos`, { method: 'POST', body: form }); await refreshProperties(); }
  catch (error) { window.alert(error.message); }
}

async function deletePropertyPhoto(property, index) {
  if (!window.confirm('¿Confirma que desea eliminar esta fotografía?')) return;
  try { await request(`/properties/${property.id}/photos/${index}`, { method: 'DELETE' }); await refreshProperties(); }
  catch (error) { window.alert(error.message); }
}

function openPropertyEditor(property = null) {
  editingProperty = property;
  $('property-form').reset(); $('property-form-error').textContent = '';
  $('property-editor-title').textContent = property ? 'Editar propiedad' : 'Nueva propiedad';
  $('property-name').value = property?.name || '';
  for (const key of Object.keys(featureLabels)) $('property-' + key).value = property?.features?.[key] ?? '';
  $('property-address').value = property?.address || '';
  $('property-description').value = property?.description || '';
  const select = $('property-owner'); select.replaceChildren();
  const activeOwners = owners.filter(owner => owner.is_active);
  activeOwners.forEach(owner => { const option = element('option', '', `${owner.full_name} · ${owner.email}`); option.value = owner.id; select.append(option); });
  if (property && !activeOwners.some(owner => owner.id === property.owner_id)) {
    const current = owners.find(owner => owner.id === property.owner_id);
    const option = element('option', '', current ? `${current.full_name} · inactivo (asignación actual)` : `Propietario ID ${property.owner_id}`);
    option.value = property.owner_id; option.disabled = true; select.append(option);
  }
  if (property) select.value = String(property.owner_id);
  $('property-editor').hidden = false; $('property-editor').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function closePropertyEditor() { editingProperty = null; $('property-editor').hidden = true; $('property-form-error').textContent = ''; }

$('property-form').addEventListener('submit', async event => {
  event.preventDefault(); $('property-form-error').textContent = '';
  const save = event.currentTarget.querySelector('[type=submit]');
  if (save.disabled) return;
  save.disabled = true;
  const payload = { name: $('property-name').value.trim(), address: $('property-address').value.trim(), owner_id: Number($('property-owner').value), description: $('property-description').value.trim() || null };
  payload.features = {};
  for (const key of Object.keys(featureLabels)) {
    const value = $('property-' + key).value.trim();
    payload.features[key] = !value ? null : key === 'kind' ? value : Number(value);
  }
  try {
    if (editingProperty) await request(`/properties/${editingProperty.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    else await request('/properties', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    await refreshProperties();
    closePropertyEditor();
  } catch (error) { $('property-form-error').textContent = error.message; }
  finally { save.disabled = false; }
});

showApp();
handleReportEmailVerification();

function renderManualOptions() {
  const query = $('manual-search').value.trim().toLowerCase();
  const options = financeObligations
    .filter(o => o.active_contract && Number(o.available_to_pay) > 0)
    .map(o => new Option(o.property + ' · ' + o.tenant_name + ' · Contrato #' + o.contract_id +
      ' · ' + o.month + '/' + o.year + ' · Obligación #' + o.id + ' · $' +
      Number(o.available_to_pay).toLocaleString('es-CO'), o.id))
    .filter(opt => opt.text.toLowerCase().includes(query));
  $('manual-id').replaceChildren(new Option(options.length ? 'Selecciona un cobro' : 'Sin obligaciones disponibles', ''), ...options);
  $('manual-value').value = '';
  $('manual-value').removeAttribute('max');
}
$('manual-search').oninput = renderManualOptions;
$('manual-id').onchange = () => {
  const item = financeObligations.find(o => String(o.id) === $('manual-id').value);
  $('manual-value').value = $('manual-value').max = item?.available_to_pay || '';
};
$('manual').onsubmit = async event => {
  event.preventDefault();
  const item = financeObligations.find(o => String(o.id) === $('manual-id').value);
  const amount = $('manual-value').value;
  if (!item || !confirm('¿Confirmas que recibiste $' + amount + ' para ' + item.property + ', contrato #' + item.contract_id + '?')) return;
  const status = $('manual-result');
  const submit = event.submitter;
  submit.disabled = true;
  try {
    const files = Array.from($('manual-files').files);
    if (files.length > 5 || files.some(file => file.size > 10485760)) {
      status.textContent = 'Adjunta hasta 5 comprobantes de máximo 10 MB cada uno.';
      return;
    }
    const payload = {
      declaration:{contract_id:item.contract_id, allocations:[{obligation_id:item.id, amount}]},
      confirmation:{paid_at:new Date($('manual-date').value).toISOString()}
    };
    const body = new FormData();
    if (files.length) {
      for (const [key, value] of Object.entries(payload)) body.append(key, JSON.stringify(value));
      for (const file of files) body.append('files', file);
    }
    status.textContent = 'Registrando pago…';
    const result = await request('/finance/manual-payment' + (files.length ? '/with-proofs' : ''),
      files.length ? {method:'POST', body} :
        {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    $('manual').reset();
    status.textContent = 'Pago registrado. ' + (files.length ? 'Comprobantes guardados: ' + files.length + '. ' : '');
    const receipt = element('a','button secondary','Descargar recibo PDF');
    attachReceiptDownload(receipt,result.receipt,result.id);
    status.append(receipt, proofPanel('payment', result.id));
    await refreshObligations();
    await refreshFinanceReview();
  } catch (error) { status.textContent = error.message; }
  finally { submit.disabled = false; }
};
window.addEventListener('ca:session-ended', () => {
  $('manual').reset();
  $('manual-id').replaceChildren();
  $('manual-result').replaceChildren();
  $('portfolio-search').value = $('portfolio-end').value = '';
});
