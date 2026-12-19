(() => {
  const form = $('company-form');
  const status = $('company-status');
  let revision = 0;
  function brand(data) {
    document.title = document.querySelector('header h1').textContent = data.name;
    const mark = document.querySelector('.brand-mark');
    mark.textContent = data.name === 'Control de Alquileres' ? 'CA' : data.name.slice(0,2).toUpperCase();
    if (data.logo) {
      const img = new Image();
      img.alt = data.name;
      img.src = data.logo;
      mark.replaceChildren(img);
    }
  }
  request('/brand').then(brand).catch(() => {});
  window.addEventListener('ca:session-ended', () => {
    revision++;
    form.reset();
    $('company').hidden = true;
    status.textContent = form.elements.inbox.placeholder = form.elements.sender.placeholder = '';
  });
  window.addEventListener('ca:session-ready', async () => {
    if (!isAdmin()) return;
    const version = ++revision;
    try {
      const data = await request('/installation');
      if (version !== revision) return;
      for (const key of ['name','inbox','sender','whatsapp']) form.elements[key].value = data[key];
      form.elements.inbox.placeholder = data.default_inbox;
      form.elements.sender.placeholder = data.default_sender;
      $('company').hidden = false;
      for (const key of ['name','logo','clear','whatsapp']) form.elements[key].closest('label').hidden = !isSuperAdmin();
      $('wa-panel').hidden = !isSuperAdmin();
      status.textContent = !isSuperAdmin() ? '' : data.relay ? 'Conector de mensajería configurado.' : 'Guarda el número de la empresa y vincula WhatsApp.';
    } catch (error) { if (version === revision) $('report-email-status').textContent = error.message; }
  });
  form.onsubmit = async event => {
    event.preventDefault();
    const version = revision;
    try {
      const data = await request('/installation', {method:'PUT',body:new FormData(form)});
      if (version !== revision) return;
      brand(data);
      form.elements.logo.value = '';
      form.elements.clear.checked = false;
      status.textContent = 'Configuración guardada.';
    } catch (error) { if (version === revision) status.textContent = error.message; }
  };
})();

(() => {
  const choice = $('delivery-channel'), notice = $('delivery-status');
  const panel = $('wa-panel'), qr = $('wa-qr'), state = $('wa-state');
  let timer, sequence = 0;
  function clearLink() {
    clearTimeout(timer);
    sequence++;
    qr.hidden = true;
    qr.removeAttribute('src');
    state.textContent = '';
  }
  window.addEventListener('ca:session-ended', () => {
    clearLink();
    panel.open = false;
    $('personal-number').textContent = notice.textContent = '';
    choice.value = 'email';
  });
  window.addEventListener('ca:session-ready', ({detail:{profile}}) => {
    $('personal-number').textContent = profile.whatsapp ? 'Mi WhatsApp: ' + profile.whatsapp
      : 'WhatsApp sin registrar. Solicita a administración que agregue tu número.';
    choice.value = profile.delivery_preference || 'email';
    for (const option of choice.options) option.disabled = !profile.whatsapp && option.value !== 'email';
  });
  $('delivery-choice').onsubmit = async event => {
    event.preventDefault();
    const profile = currentUser;
    try {
      const result = await request('/auth/me/delivery', {method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({channel:choice.value, whatsapp:profile.whatsapp})});
      if (profile !== currentUser) return;
      profile.delivery_preference = result.delivery_preference;
      notice.textContent = 'Preferencia guardada. ' + (choice.value === 'email' ? '' : 'Los envíos requieren que administración vincule WhatsApp.');
    } catch (error) { notice.textContent = error.message; }
  };
  async function link(action, poll = false) {
    clearTimeout(timer);
    const current = ++sequence;
    if (!poll) state.textContent = 'Consultando…';
    try {
      const data = await request('/installation/whatsapp/' + action, {method:'POST'});
      if (current !== sequence || !isSuperAdmin()) return;
      state.textContent = ({paused:'Vinculación pausada en la demo.', connected:'WhatsApp vinculado.',
        connecting:'Preparando conexión…', pairing:'Escanea el código con el teléfono de la empresa.',
        offline:'Sin conexión.', mismatch:'El número vinculado no coincide con el guardado.',
        missing:'Falta instalar Baileys en el servidor.', logged_out:'Sesión cerrada.'})[data.state] || 'No se pudo conectar.';
      qr.hidden = !data.qr;
      if (data.qr) qr.src = data.qr;
      else qr.removeAttribute('src');
      if (['connecting','pairing'].includes(data.state)) timer = setTimeout(() => link('status', true), 3000);
    } catch (error) { if (current === sequence) { clearLink(); state.textContent = error.message; } }
  }
  panel.ontoggle = () => { if (!panel.open) clearLink(); };
  $('wa-pair').onclick = () => link('pair');
  $('wa-check').onclick = () => link('status');
  window.addEventListener('ca:module-open', event => {
    if (event.detail !== 'report-email-module') { panel.open = false; clearLink(); }
  });
})();
