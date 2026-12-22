async function downloadPrivate(path, filename) {
  try {
    const response = await fetch(api + path, {headers:{Authorization:'Bearer ' + token}});
    if (!response.ok) throw new Error('El documento no está disponible.');
    const url = URL.createObjectURL(await response.blob());
    const link = element('a');
    link.href = url;
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  } catch (error) { window.alert(error.message); }
}

function proofPanel(kind, id) {
  const path = '/proofs/' + kind + '/' + id;
  const panel = element('details', 'proof-panel');
  const list = element('div', 'proof-list');
  const status = element('p', 'message');
  status.setAttribute('role','status');
  const input = element('input');
  input.type = 'file';
  input.multiple = true;
  input.accept = 'application/pdf,image/jpeg,image/png';
  const label = element('label', '', 'Hasta 5 archivos por carga · PDF, JPG o PNG · 10 MB por archivo');
  label.append(input);
  const upload = element('button', 'secondary', 'Cargar comprobantes');
  upload.type = 'button';
  panel.append(element('summary', '', 'Comprobantes de transferencia'), list, label, upload, status);
  async function refresh() {
    try {
      const rows = await request(path);
      list.replaceChildren();
      if (!rows.length) list.textContent = 'Sin comprobantes adjuntos.';
      rows.forEach(row => {
        const name = 'comprobante-' + row.id + '.' + row.format;
        const button = element('button', 'secondary', 'Descargar ' + name);
        button.type = 'button';
        button.onclick = () => downloadPrivate(path + '/' + row.id, name);
        list.append(button);
      });
    } catch (error) { status.textContent = error.message; }
  }
  panel.ontoggle = () => { if (panel.open) refresh(); };
  upload.onclick = async () => {
    if (!input.files.length || input.files.length > 5) {
      status.textContent = 'Selecciona entre uno y cinco archivos.';
      return;
    }
    const body = new FormData();
    for (const file of input.files) {
      if (file.size > 10485760) { status.textContent = 'El máximo es 10 MB por archivo.'; return; }
      body.append('files', file);
    }
    upload.disabled = true;
    try {
      const result = await request(path, {method:'POST',body});
      input.value = '';
      status.textContent = result.count + ' archivo(s) guardado(s). El estado del pago no cambia.';
      await refresh();
    } catch (error) { status.textContent = error.message; }
    finally { upload.disabled = false; }
  };
  return panel;
}

(() => {
  const form = $('template-form'), message = $('template-message');
  let revision = 0;
  async function update(suffix = '', options = {}) {
    const version = ++revision;
    message.textContent = '';
    try {
      const result = await request('/contract-template' + suffix, options);
      if (version !== revision) return;
      $('template-current').textContent = result.custom ? 'Activa · Plantilla de la empresa' : 'Activa · Plantilla del sistema';
      $('template-actions').hidden = !result.custom;
      if (options.method) { form.reset(); message.textContent = 'Plantilla actualizada.'; }
    } catch (error) { if (version === revision) message.textContent = error.message; }
  }
  form.onsubmit = event => {
    event.preventDefault();
    if (confirm('¿Usar este PDF para las próximas descargas de contratos para firmar?'))
      update('', {method:'PUT', body:new FormData(form)});
  };
  $('template-download').onclick = () => downloadPrivate('/contract-template/download','plantilla.pdf');
  $('template-restore').onclick = () => {
    if (confirm('¿Restaurar la plantilla del sistema?')) update('?restore=true', {method:'PUT'});
  };
  window.addEventListener('ca:session-ready', () => { $('template').hidden = !isAdmin(); });
  window.addEventListener('ca:module-open', event => {
    if (isAdmin() && event.detail === 'report-email-module') update();
  });
  window.addEventListener('ca:session-ended', () => {
    revision++;
    form.reset();
    $('template').hidden = true;
    message.textContent = $('template-current').textContent = '';
  });
})();
