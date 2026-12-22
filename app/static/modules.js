(() => {
  const menu = document.getElementById('module-menu');
  const select = document.getElementById('module-select');
  const body = document.getElementById('module-body');
  const icons = [
    'M3 21V8l9-6 9 6v13H3ZM9 21v-8h6v8',
    'M2 11 12 2l10 9M5 9v12h14V9',
    'M2 5h20v14H2zM2 10h20M6 15h4',
    'M5 2h10l4 4v16H5zM14 2v6h5M8 12h8M8 16h5',
    'M3 5h18v16H3zM7 3v5m10-5v5M3 11h18M7 15h4',
    'M3 6V4h15v3M3 6v14h18V7H3M21 11h-6v5h6',
    'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6M7 10l2 2 4-4',
    'M4 5h16v15H4zM12 2v12m-4-4 4 4 4-4',
    'M3 3v18h18M8 16v-4m5 4V6m5 10V9',
    'M2 3h9l11 11-8 8L2 10zM7 7h1',
    'M15 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM3 21v-2a8 5 0 0 1 16 0v2M18 5q5 3 0 6',
    'M3 7h6m4 0h8M3 17h12m4 0h2M13 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM19 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z'
  ];
  const modules = [

    ['property-module', 'Propiedades'],
    ['tenant-module', 'Mi alquiler'],
    ['pay-module', 'Pagar'],

    ['contract-module', 'Contratos'],
    ['obligation-module', 'Obligaciones'],

    ['portfolio-module', 'Cartera'],
    ['finance-review-module', 'Revisión de pagos'],
    ['owner-payments', 'Pagos recibidos'],
    ['expenses', 'Caja y gastos'],
    ['charge-concept-module', 'Conceptos de cobro'],
    ['user-module', 'Usuarios'],
    ['report-email-module', 'Configuración']
  ];
  let active = 'property-module';
  const settings = document.getElementById('report-email-module');
  const panels = ['channels-module', 'reminders-module'];
  for (const id of panels) settings.append(document.getElementById(id));
  window.addEventListener('ca:session-ready', ({detail}) => {
    settings.hidden = false;
    active = detail.profile.role === 'tenant' ? 'tenant-module' : 'property-module';
    document.getElementById(active).prepend(document.getElementById('overview'));
    document.getElementById('stats').hidden = active === 'tenant-module';
    sync();
  });

  function open(id) {
    if (document.getElementById(id).hidden) return;
    active = id;
    for (const panel of body.children) panel.classList.toggle('current-module', panel.id === id);
    for (const button of menu.children) {
      if (button.getAttribute('aria-controls') === id) button.setAttribute('aria-current', 'page');
      else button.removeAttribute('aria-current');
    }
    select.value = id;
  }

  // The existing role and data loaders own the hidden attribute.
  function sync() {
    const options = [];
    for (const button of menu.children) {
      const id = button.getAttribute('aria-controls');
      button.hidden = document.getElementById(id).hidden;
      if (!button.hidden) options.push(new Option(button.textContent, id));
    }
    select.replaceChildren(...options);
    if (!document.getElementById(active).hidden) open(active);
  }

  const observer = new MutationObserver(sync);
  for (const [id, label] of modules) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const line = document.createElementNS(svg.namespaceURI, 'path');
    line.setAttribute('d', icons[menu.children.length]);
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.append(line);
    button.prepend(svg);
    button.setAttribute('aria-controls', id);
    button.addEventListener('click', () => navigate(id));
    menu.append(button);
    observer.observe(document.getElementById(id), {attributes: true, attributeFilter: ['hidden']});
  }
  function navigate(id) {
    open(id);
    if (id === settings.id) for (const panel of panels) {
      if (!document.getElementById(panel).hidden)
        window.dispatchEvent(new CustomEvent('ca:module-open', {detail: panel}));
    }
    window.dispatchEvent(new CustomEvent('ca:module-open', {detail: active}));
  }
  select.addEventListener('change', () => navigate(select.value));
  window.addEventListener('ca:session-ended', () => { settings.hidden = true; active = 'property-module'; });
  sync();
})();
