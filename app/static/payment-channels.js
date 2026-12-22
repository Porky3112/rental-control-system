(() => {
  const form = $('channel-form');
  const save = form.querySelector('[type=submit]');
  const message = $('channel-status');
  let editing = null;
  let qr = null;
  let revision = 0;
  const orders = new Map();
  const bankStatus = () => request('/finance/bancolombia/status').catch(() => ({available:false}));

  function bankButton(intent) {
    const box = element('div', 'bank-qr');
    const button = element('button', '', 'Generar QR Bancolombia');
    button.type = 'button';
    const info = element('p', 'message');
    box.append(button, info);
    function render(order) {
      const remaining = Date.parse(order.expires) - Date.now();
      if (!(remaining > 0)) {
        orders.delete(intent.id);
        box.replaceChildren(button, info);
        info.textContent = 'QR vencido. Si ya pagaste, espera la confirmación antes de volver a transferir.';
        return;
      }
      const image = element('img', 'payment-qr');
      image.alt = 'QR Bancolombia para la referencia ' + intent.reference;
      image.src = 'data:image/png;base64,' + order.png;
      const expiry = new Date(order.expires).toLocaleString('es-CO', {timeZone:'America/Bogota'});
      info.textContent = 'Válido hasta ' + expiry + ' (Colombia). Verifica el destinatario y el valor en tu banco.';
      box.replaceChildren(image, info);
      setTimeout(() => { if (box.isConnected && orders.get(intent.id) === order) render(order); },
        Math.min(remaining + 100, 2147483647));
    }
    button.onclick = async () => {
      button.disabled = true;
      const session = token;
      try {
        const order = await request('/finance/bancolombia/intents/' + intent.id + '/qr', {method:'POST'});
        if (session !== token || !box.isConnected) return;
        orders.set(intent.id, order);
        render(order);
      } catch (error) { info.textContent = error.message; }
      finally { button.disabled = false; }
    };
    if (orders.has(intent.id)) render(orders.get(intent.id));
    return box;
  }

  function preview(value) {
    qr = value;
    $('channel-preview').hidden = $('channel-remove').hidden = !value;
    if (value) $('channel-preview').src = value;
    else $('channel-preview').removeAttribute('src');
  }

  function edit(channel) {
    form.reset();
    editing = channel?.id || null;
    form.elements.name.value = channel?.name || '';
    form.elements.instructions.value = channel?.instructions || '';
    form.elements.destination.value = channel?.destination || '';
    form.elements.active.checked = channel?.active ?? true;
    $('channel-heading').textContent = editing ? 'Editar medio de pago' : 'Nuevo medio de pago';
    preview(channel?.qr_image);
    form.hidden = false;
    message.textContent = '';
    form.elements.name.focus();
  }

  function closeEditor() {
    editing = null;
    preview(null);
    form.reset();
    form.hidden = true;
  }

  $('channel-new').onclick = () => edit(null);
  $('channel-cancel').onclick = closeEditor;
  $('channel-remove').onclick = () => {
    form.elements.qr.value = '';
    preview(null);
  };
  form.elements.qr.onchange = () => {
    const file = form.elements.qr.files[0];
    if (!file) return;
    message.textContent = '';
    if (file.size > 2097152 || !['image/png', 'image/jpeg'].includes(file.type)) {
      form.elements.qr.value = '';
      message.textContent = 'Selecciona un PNG o JPEG de hasta 2 MB.';
      return;
    }
    save.disabled = true;
    const reader = new FileReader();
    reader.onload = () => {
      if (form.elements.qr.files[0] === file) preview(reader.result);
    };
    reader.onerror = () => { message.textContent = 'No se pudo leer la imagen.'; };
    reader.onloadend = () => { save.disabled = false; };
    reader.readAsDataURL(file);
  };

  form.onsubmit = async event => {
    event.preventDefault();
    const data = {
      name: form.elements.name.value.trim(),
      destination: form.elements.destination.value.trim(),
      instructions: form.elements.instructions.value.trim(),
      active: form.elements.active.checked,
      qr_image: qr || null
    };
    if (!data.destination && !data.instructions && !qr) {
      message.textContent = 'Indica el destino, las instrucciones o un QR.';
      return;
    }
    save.disabled = true;
    try {
      await request('/payment-channels' + (editing ? '/' + editing : ''), {
        method: editing ? 'PUT' : 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
      });
      closeEditor();
      await refreshAdmin();
    } catch (error) {
      message.textContent = error.message;
    } finally {
      save.disabled = false;
    }
  };

  function copyButton(label, value) {
    const button = element('button', 'secondary', label);
    button.type = 'button';
    button.onclick = async () => {
      try {
        await navigator.clipboard.writeText(value);
        button.textContent = 'Copiado';
      } catch {
        button.textContent = 'Selecciona y copia el texto';
      }
    };
    return button;
  }

  function method(channel, admin) {
    const card = element('article', 'user-card payment-method');
    card.append(element('h3', '', channel.name));
    if (admin) card.append(element('span', channel.active ? 'status active' : 'status inactive',
      channel.active ? 'Visible' : 'Oculto'));
    if (channel.destination) {
      card.append(element('strong', 'payment-destination', channel.destination),
        copyButton('Copiar destino', channel.destination));
    }
    if (channel.instructions) card.append(element('p', '', channel.instructions));
    const src = channel.qr_image || channel.image_path;
    if (src) {
      const image = element('img', 'payment-qr');
      image.alt = 'QR de ' + channel.name;
      image.referrerPolicy = 'no-referrer';
      image.src = src;
      card.append(image);
    }
    if (admin) {
      const button = element('button', 'secondary', 'Editar');
      button.onclick = () => edit(channel);
      card.append(button);
    }
    return card;
  }

  async function refreshAdmin() {
    if (!isAdmin()) return;
    const current = ++revision;
    message.textContent = 'Consultando medios…';
    try {
      const [rows, health, bank] = await Promise.all([
        request('/payment-channels?include_inactive=true'), request('/finance/processing-status'), bankStatus()
      ]);
      if (current !== revision) return;
      $('bank-qr-status').textContent = bank.available ? 'QR dinámico Bancolombia habilitado.'
        : 'QR dinámico Bancolombia pendiente de habilitación comercial e integración técnica. Los QR cargados manualmente son estáticos.';
      const incoming = health.imap_status === 'paused_test_mode' ? 'Lectura bancaria pausada en pruebas'
        : !health.imap_polling ? 'Lectura bancaria inactiva'
        : health.bank_auth_configured ? 'Lectura bancaria activa' : 'Falta configurar la autenticación bancaria';
      const outgoing = !health.smtp_configured ? 'Envío de recibos sin configurar'
        : health.same_mailbox ? 'Remitente y buzón coinciden' : 'Remitente de notificaciones independiente';
      $('channel-mail').textContent = incoming + ' · ' + outgoing + '. Los destinatarios deben verificar su correo de reportes.';
      $('channel-list').replaceChildren(...rows.map(row => method(row, true)));
      message.textContent = rows.length ? '' : 'Agrega tu primer medio de pago.';
    } catch (error) { message.textContent = error.message; }
  }

  function reference(intent) {
    const card = element('article', 'user-card payment-method');
    const paid = intent.status === 'confirmed';
    const review = intent.review_status === 'rejected' ? 'Aviso descartado por administración. Pago sin confirmar.'
      : intent.review_status === 'pending' ? 'Pago sin confirmar. Aviso en revisión.' : 'Pendiente de confirmación';
    card.append(element('h3', '', intent.property + ' · Contrato #' + intent.contract_id),
      element('p', '', paid ? 'Pago registrado en la plataforma' : review),
      element('strong', 'payment-destination', '$ ' + Number(intent.amount).toLocaleString('es-CO',
        {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' COP'),
      element('p', '', 'Referencia: ' + intent.reference));
    if (!paid) {
      const concept = 'Alquiler · Contrato ' + intent.contract_id + ' · REF ' + intent.reference;
      card.append(element('p', '', 'Concepto: ' + concept),
        element('p', '', 'Abre tu app bancaria, usa el medio publicado abajo y verifica el destinatario. Incluye la referencia y confirma el valor exacto.'),
        copyButton('Copiar referencia', intent.reference), copyButton('Copiar concepto', concept),
        copyButton('Copiar valor', String(intent.amount)));
    }
    card.append(proofPanel('intent', intent.id));
    if (paid && intent.payment_id) {
      const link = element('a', 'button secondary', 'Descargar recibo PDF');
      attachReceiptDownload(link, '/payments/' + intent.payment_id + '/receipt', intent.payment_id);
      card.append(link);
    }
    return card;
  }

  async function refreshPay() {
    if (currentUser?.role !== 'tenant') return;
    const current = ++revision;
    const status = $('pay-status');
    status.textContent = 'Consultando pagos…';
    try {
      const [channels, intents, bank] = await Promise.all([request('/payment-channels'), request('/finance/payment-intents'), bankStatus()]);
      if (current !== revision) return;
      const pending = intents.filter(item => item.status === 'pending');
      for (const id of orders.keys()) if (!pending.some(row => row.id === id)) orders.delete(id);
      const last = intents.filter(item => item.status === 'confirmed')
        .sort((a,b) => Date.parse(b.confirmed_at) - Date.parse(a.confirmed_at)).slice(0, 1);
      $('pay-references').replaceChildren(...[...pending, ...last].map(intent => {
        const card = reference(intent);
        if (bank.available && intent.status === 'pending' && !intent.review_status) card.append(bankButton(intent));
        return card;
      }));
      $('tenant-channels').replaceChildren(...channels.map(row => method(row, false)));
      status.textContent = bank.available ? 'El QR dinámico incluye el valor y la referencia de cada cobro.' : !channels.length ? 'No hay medios publicados. Contacta a administración antes de pagar.'
        : pending.length ? 'Incluye la referencia de tu obligación en la transferencia.' : 'No tienes referencias pendientes.';
      $('pay-mail').textContent = currentUser.delivery_preference === 'whatsapp'
        ? 'Preferencia de recibos: WhatsApp. Requiere la vinculación del número de la empresa.'
        : !currentUser.email_delivery_configured ? 'El envío por correo no está configurado en esta instalación.'
        : currentUser.report_email_verified ? 'Recibirás el PDF por correo cuando se registre el pago.'
        : 'Verifica tu dirección en Configuración para recibir el PDF.';
    } catch (error) {
      if (current !== revision) return;
      $('tenant-channels').replaceChildren();
      $('pay-references').replaceChildren();
      status.textContent = error.message;
    }
  }

  function configure(profile) {
    $('pay-module').hidden = profile?.role !== 'tenant';
    $('channels-module').hidden = !isAdmin();
  }
  configure(currentUser);
  window.addEventListener('ca:session-ready', event => configure(event.detail.profile));
  window.addEventListener('ca:session-ended', () => {
    revision++;
    orders.clear();
    configure(null);
    closeEditor();
    for (const id of ['channel-list', 'tenant-channels', 'pay-references', 'pay-mail', 'pay-status', 'channel-status', 'channel-mail']) {
      $(id).replaceChildren();
    }
  });
  window.addEventListener('ca:module-open', event => {
    if (event.detail === 'pay-module') refreshPay();
    if (event.detail === 'channels-module') refreshAdmin();
  });
  $('pay-choose').onclick = () => document.querySelector('[aria-controls="obligation-module"]').click();
  $('pay-refresh').onclick = refreshPay;
  setInterval(() => {
    if (!document.hidden && !$('pay-references').querySelector('details[open]') && $('pay-module').classList.contains('current-module')) refreshPay();
  }, 30000);
})();
