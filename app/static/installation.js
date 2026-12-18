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
    if (!isSuperAdmin()) return;
    const version = ++revision;
    try {
      const data = await request('/installation');
      if (version !== revision) return;
      for (const key of ['name','inbox','sender','whatsapp']) form.elements[key].value = data[key];
      form.elements.inbox.placeholder = data.default_inbox;
      form.elements.sender.placeholder = data.default_sender;
      $('company').hidden = false;
      status.textContent = data.relay ? 'Conector de mensajería configurado.' : 'WhatsApp y SMS sin proveedor conectado.';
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
      status.textContent = 'Configuración guardada. La entrega depende de los proveedores del servidor.';
    } catch (error) { if (version === revision) status.textContent = error.message; }
  };
})();
