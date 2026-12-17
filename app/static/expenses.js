(() => {
  const property = $('expense-property');
  const month = $('expense-month');
  const form = $('expense-form');
  const message = $('expense-message');
  const list = $('expense-list');
  const total = $('expense-total');
  const currency = new Intl.NumberFormat('es-CO', {
    style: 'currency', currency: 'COP', minimumFractionDigits: 2, maximumFractionDigits: 2
  });
  const today = () => new Intl.DateTimeFormat('sv-SE', {timeZone: 'America/Bogota'}).format(new Date());
  const path = () => `/properties/${property.value}/expenses`;
  let version = 0;

  function closeEditor() {
    form.reset();
    form.hidden = true;
    property.disabled = month.disabled = false;
    $('expense-new').hidden = !isAdmin();
  }

  window.addEventListener('ca:session-ended', () => {
    version++;
    closeEditor();
    $('expenses').hidden = true;
    property.replaceChildren();
    month.value = message.textContent = total.textContent = $('expense-heading').textContent = '';
    list.replaceChildren();
  });

  window.addEventListener('ca:properties-loaded', () => {
    const previous = property.value;
    closeEditor();
    property.replaceChildren(...properties.map(p => new Option(`${p.name} (#${p.id})`, p.id)));
    if (properties.some(p => String(p.id) === previous)) property.value = previous;
    month.value ||= today().slice(0, 7);
    $('expenses').hidden = !properties.length;
    refresh();
  });

  async function refresh() {
    const current = ++version;
    window.dispatchEvent(new Event('ca:cash-period'));
    list.replaceChildren();
    total.textContent = '';
    if (!property.value || !month.value) {
      message.textContent = 'Selecciona una propiedad y un mes.';
      return;
    }
    const [year, period] = month.value.split('-');
    message.textContent = 'Consultando gastos…';
    try {
      const data = await request(`${path()}?year=${year}&month=${period}`);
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
              if (current === version) await refresh();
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

  property.addEventListener('change', refresh);
  $('cash-refresh').addEventListener('click', refresh);
  month.addEventListener('change', refresh);
  $('expense-cancel').addEventListener('click', closeEditor);
  $('expense-new').addEventListener('click', () => {
    property.disabled = month.disabled = $('expense-new').hidden = true;
    $('expense-heading').textContent = property.selectedOptions[0].text;
    const date = form.elements.paid_on;
    date.max = today();
    date.value = month.value && month.value < date.max.slice(0, 7) ? month.value + '-01' : date.max;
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
      month.value = body.get('paid_on').slice(0, 7);
      closeEditor();
      await refresh();
    } catch (error) {
      if (current === version) message.textContent = error.message;
    } finally {
      submit.disabled = $('expense-cancel').disabled = false;
    }
  });
})();
