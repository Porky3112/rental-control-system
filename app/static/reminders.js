(() => {
  const form = $('rule-form');
  const fields = form.elements;
  const status = $('rule-status');
  let editing = null;
  let version = 0;

  function setTiming() {
    const when = fields.when.value;
    fields.days.disabled = $('rule-days').hidden = ['fee', 'due'].includes(when);
    fields.days.max = when === 'before' ? 90 : 365;
  }

  function edit(rule) {
    editing = rule?.id;
    form.reset();
    fields.name.value = rule?.name || '';
    if (rule) {
      fields.when.value = rule.on_fee_start ? 'fee' : rule.days_offset < 0 ? 'before'
        : rule.days_offset > 0 ? 'after' : 'due';
      fields.days.value = Math.abs(rule.days_offset) || 1;
      fields.repeat.value = rule.repeat_every_days;
      fields.active.checked = rule.active;
      for (const input of fields.via) input.checked = rule.channels.includes(input.value);
    }
    setTiming();
    form.hidden = false;
    fields.name.focus();
  }

  async function refresh() {
    const current = ++version;
    status.textContent = 'Consultando reglas…';
    try {
      const [rules, health] = await Promise.all([request('/alert-rules'), request('/finance/processing-status')]);
      if (current !== version) return;
      $('reminder-health').textContent = health.imap_status === 'paused_test_mode'
        ? 'Modo de prueba. La programación automática está pausada.'
        : !health.smtp_configured && !health.whatsapp_configured ? 'Falta configurar el correo de salida.'
        : 'Revisión cada hora entre las 8 y las 20, hora de Bogotá.';
      status.textContent = rules.length ? '' : 'No hay avisos de cobro configurados.';
      $('mobile-health').textContent = !health.messaging_configured
        ? 'Vincula el WhatsApp de la empresa para activar este canal.'
        : !health.whatsapp_configured ? 'Falta el número de WhatsApp de la empresa.' : 'Consulta la vinculación de WhatsApp en Configuración.';
      $('rules').replaceChildren();
      for (const rule of rules) {
        const card = element('article', 'user-card');
        const offset = rule.days_offset;
        const timing = rule.on_fee_start ? 'Primer día con recargo' : !offset ? 'Día del vencimiento'
          : Math.abs(offset) + (offset < 0 ? ' días antes del vencimiento' : ' días después del vencimiento');
        const button = element('button', 'secondary', 'Editar');
        button.onclick = () => edit(rule);
        card.append(element('strong', '', rule.name), element('p', '', timing + ' · ' + rule.channels.filter(c => ['email','whatsapp'].includes(c)).map(c => c === 'email' ? 'Correo' : 'WhatsApp').join(', ')),
          element('p', '', (rule.active ? 'Activo' : 'Pausado') + ' · ' +
            (rule.repeat_every_days ? 'Cada ' + rule.repeat_every_days + ' días' : 'Una sola vez')), button);
        $('rules').append(card);
      }
    } catch (error) { if (current === version) status.textContent = error.message; }
  }

  fields.when.onchange = setTiming;
  $('rule-new').onclick = () => edit(null);
  $('rule-cancel').onclick = () => { form.hidden = true; };
  form.onsubmit = async event => {
    event.preventDefault();
    const when = fields.when.value;
    const button = form.querySelector('[type=submit]');
    button.disabled = true;
    try {
      await request('/alert-rules' + (editing ? '/' + editing : ''), {
        method: editing ? 'PUT' : 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({name: fields.name.value.trim(), active: fields.active.checked,
          on_fee_start: when === 'fee', channels: new FormData(form).getAll('via'), repeat_every_days: Number(fields.repeat.value),
          days_offset: fields.days.disabled ? 0 : Number(fields.days.value) * (when === 'before' ? -1 : 1)})
      });
      form.hidden = true;
      await refresh();
    } catch (error) { status.textContent = error.message; }
    finally { button.disabled = false; }
  };
  const configure = () => { $('reminders-module').hidden = !isAdmin(); };
  configure();
  window.addEventListener('ca:session-ready', configure);
  window.addEventListener('ca:module-open', event => { if (event.detail === 'reminders-module') refresh(); });
  window.addEventListener('ca:session-ended', () => {
    version++;
    configure();
    form.reset();
    form.hidden = true;
    $('rules').replaceChildren();
    status.textContent = $('reminder-health').textContent = '';
  });
})();
