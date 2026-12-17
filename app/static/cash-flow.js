(() => {
  const stats = $('cash-stats');
  const detail = $('cash-detail');
  const status = $('cash-status');
  const download = $('cash-export');
  const currency = new Intl.NumberFormat('es-CO', {
    style: 'currency', currency: 'COP', minimumFractionDigits: 2, maximumFractionDigits: 2
  });
  let report = null;
  let version = 0;

  function clear() {
    version++;
    report = null;
    download.disabled = true;
    stats.replaceChildren();
    detail.replaceChildren();
    status.textContent = '';
  }

  const kind = item => item.kind === 'income' ? 'Ingreso' : 'Egreso';

  function render(data) {
    const net = statCard('Flujo neto', currency.format(data.net));
    net.classList.toggle('negative', data.net.startsWith('-'));
    stats.replaceChildren(statCard('Ingresos', currency.format(data.income)),
      statCard('Egresos', currency.format(data.expense)), net);
    status.textContent = data.items.length
      ? 'Por fecha de pago en Bogotá. Se excluyen los gastos anulados.'
      : 'Sin movimientos en este mes.';
    if (!data.items.length) return;
    const table = element('table');
    table.setAttribute('aria-label', 'Flujo de caja de ' + data.period);
    const header = table.createTHead().insertRow();
    for (const label of ['Fecha', 'Tipo', 'Concepto', 'Importe']) header.append(element('th', '', label));
    const body = table.createTBody();
    for (const item of data.items) {
      const row = body.insertRow();
      row.insertCell().textContent = item.day;
      row.insertCell().textContent = kind(item);
      row.insertCell().textContent = item.concept + ' (#' + item.id + ')';
      row.insertCell().textContent = currency.format(item.amount);
    }
    detail.append(table);
  }

  window.addEventListener('ca:session-ended', clear);
  window.addEventListener('ca:cash-period', async () => {
    clear();
    const current = version;
    const id = $('expense-property').value;
    const [year, month] = $('expense-month').value.split('-');
    if (!id || !year || !month) return;
    status.textContent = 'Consultando movimientos…';
    try {
      const data = await request(`/finance/properties/${id}/cash-flow?year=${year}&month=${month}`);
      if (version !== current) return;
      render(data);
      report = data;
      download.disabled = false;
    } catch (error) {
      if (version === current) status.textContent = error.message;
    }
  });

  // Quote every cell and keep user-entered names and concepts literal in spreadsheets.
  function textCell(value) {
    const clean = value.replace(/[\r\n\t]/g, ' ');
    return /^[\s]*[=+@-]/.test(clean) ? "'" + clean : clean;
  }

  download.addEventListener('click', () => {
    if (!report) return;
    const amount = value => value.replace('.', ',');
    const rows = [
      ['Propiedad', textCell(report.property_name), 'ID', report.property_id, 'Periodo', report.period],
      ['Fecha', 'Tipo', 'ID', 'Concepto', 'Ingreso COP', 'Egreso COP'],
      ...report.items.map(item => [item.day, kind(item), item.id, textCell(item.concept),
        item.kind === 'income' ? amount(item.amount) : '',
        item.kind === 'expense' ? amount(item.amount) : '']),
      ['', '', '', 'Totales', amount(report.income), amount(report.expense)],
      ['', '', '', 'Flujo neto COP', amount(report.net), '']
    ];
    const csv = rows.map(row => row.map(value => '"' + String(value).replaceAll('"', '""') + '"')
      .join(';')).join('\r\n');
    const url = URL.createObjectURL(new Blob(['\uFEFF', csv], {type: 'text/csv;charset=utf-8'}));
    const link = element('a');
    link.href = url;
    link.download = `flujo-${report.property_id}-${report.period}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  });
})();
