(() => {
  const property = $('expense-property');
  const from = $('cash-from'), to = $('cash-to');
  const detail = $('monthly-detail');
  let id, period;
  const selected = () => Array.from(property.selectedOptions, opt => opt.value).filter(Boolean);
  const form = $('expense-form');
  const message = $('expense-message');
  const list = $('expense-list');
  const total = $('expense-total');
  const currency = new Intl.NumberFormat('es-CO', {
    style: 'currency', currency: 'COP', minimumFractionDigits: 2, maximumFractionDigits: 2
  });
  const today = () => new Intl.DateTimeFormat('sv-SE', {timeZone: 'America/Bogota'}).format(new Date());
  const path = () => `/properties/${id}/expenses`;
  let version = 0;

  function closeEditor() {
    form.reset();
    form.hidden = true;
    property.disabled = from.disabled = to.disabled = $('cash-refresh').disabled = false;
    $('expense-new').hidden = !isAdmin();
  }

  window.addEventListener('ca:session-ended', () => {
    version++;
    closeEditor();
    $('expenses').hidden = true;
    property.replaceChildren();
    detail.hidden = true;
    from.value = to.value = message.textContent = total.textContent = $('expense-heading').textContent = '';
    list.replaceChildren();
  });

  window.addEventListener('ca:properties-loaded', () => {
    const previous = selected();
    closeEditor();
    property.replaceChildren(new Option('Todas las propiedades', ''),
      ...properties.map(p => new Option(p.name + ' (#' + p.id + ')', p.id, false, previous.includes(String(p.id)))));
    if (!selected().length) property.selectedIndex = 0;
    from.value ||= today().slice(0, 7);
    to.value ||= from.value;
    $('expenses').hidden = !properties.length;
    if (properties.length && currentUser.role !== 'tenant') query();
  });

  function query() {
    version++;
    detail.hidden = true;
    window.dispatchEvent(new Event('ca:cash-period'));
    const ids = selected(), start = from.value, end = to.value;
    window.dispatchEvent(new CustomEvent('ca:cash-query', {detail:{start, end, ids, open}}));
    if (ids.length === 1 && start && start === end) open(ids[0], start);
  }

  function open(key, value) {
    if (!form.hidden) return;
    id = key;
    period = value;
    const name = Array.from(property.options).find(opt => opt.value === id).text;
    $('monthly-title').textContent = name + ' · ' + period;
    detail.hidden = false;
    refresh();
    if (selected().length !== 1 || from.value !== to.value) detail.scrollIntoView({block:'start'});
  }

  async function refresh() {
    const current = ++version;
    window.dispatchEvent(new CustomEvent('ca:cash-period', {detail:{id, period}}));
    list.replaceChildren();
    total.textContent = '';
    const [year, number] = period.split('-');
    message.textContent = 'Consultando gastos…';
    try {
      const data = await request(`${path()}?year=${year}&month=${number}`);
      if (current !== version) return;
      total.textContent = 'Total pagado · ' + currency.format(data.total);
      message.textContent = data.items.length ? '' : 'Sin gastos registrados este mes.';
      for (const item of data.items) {
        const card = element('article', 'user-card');
        card.append(element('strong', '', item.concept),
          element('p', '', item.paid_on + ' · ' + currency.format(item.amount)));
        if (item.has_receipt) {
          const link = element('a', 'button secondary', 'Descargar PDF');
          attachReceiptDownload(link, `${path()}/${item.id}/receipt`, 'gasto-' + item.id);
          card.append(link);
        }
        if (item.void_reason) {
          card.append(element('p', '', 'Anulado · ' + item.void_reason));
        } else if (isAdmin()) {
          const button = element('button', 'secondary', 'Anular');
          button.addEventListener('click', async () => {
            const reason = window.prompt('Motivo de anulación (máximo 300 caracteres)');
            if (!reason?.trim()) return;
            button.disabled = true;
            try {
              await request(`${path()}/${item.id}/void`, {method: 'POST', body: new URLSearchParams({reason})});
              if (current === version) { query(); if (detail.hidden) open(id, period); }
            } catch (error) {
              if (current === version) message.textContent = error.message;
              button.disabled = false;
            }
          });
          card.append(button);
        }
        list.append(card);
      }
    } catch (error) {
      if (current === version) message.textContent = error.message;
    }
  }

  property.addEventListener('change', () => {
    if (selected().length) property.options[0].selected = false;
    else property.selectedIndex = 0;
    query();
  });
  $('cash-refresh').addEventListener('click', query);
  for (const field of [from, to]) field.addEventListener('change', query);
  $('expense-cancel').addEventListener('click', closeEditor);
  $('expense-new').addEventListener('click', () => {
    property.disabled = from.disabled = to.disabled = $('cash-refresh').disabled = $('expense-new').hidden = true;
    $('expense-heading').textContent = $('monthly-title').textContent;
    const date = form.elements.paid_on;
    date.max = today();
    date.value = period < date.max.slice(0, 7) ? period + '-01' : date.max;
    form.hidden = false;
    form.elements.concept.focus();
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const current = version;
    const body = new FormData(form);
    if (!body.get('receipt').name) body.delete('receipt');
    const submit = form.querySelector('[type=submit]');
    submit.disabled = $('expense-cancel').disabled = true;
    try {
      await request(path(), {method: 'POST', body});
      if (current !== version) return;
      const paid = body.get('paid_on').slice(0, 7);
      closeEditor();
      if (paid < from.value || paid > to.value) from.value = to.value = paid;
      query();
      if (detail.hidden) open(id, paid);
    } catch (error) {
      if (current === version) message.textContent = error.message;
    } finally {
      submit.disabled = $('expense-cancel').disabled = false;
    }
  });
})();
