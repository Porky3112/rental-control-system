(() => {
  const menu = document.getElementById('module-menu');
  const select = document.getElementById('module-select');
  const body = document.getElementById('module-body');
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
