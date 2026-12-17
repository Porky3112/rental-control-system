(() => {
  const menu = document.getElementById('module-menu');
  const select = document.getElementById('module-select');
  const body = document.getElementById('module-body');
  const modules = [
    ['overview', 'Resumen'],
    ['property-module', 'Propiedades'],
    ['tenant-module', 'Mi alquiler'],
    ['pay-module', 'Pagar'],
    ['channels-module', 'Medios de pago'],
    ['contract-module', 'Contratos'],
    ['obligation-module', 'Obligaciones'],
    ['reminders-module', 'Avisos de cobro'],
    ['portfolio-module', 'Cartera'],
    ['finance-review-module', 'Revisión de pagos'],
    ['owner-payments', 'Pagos recibidos'],
    ['expenses', 'Caja y gastos'],
    ['charge-concept-module', 'Conceptos de cobro'],
    ['user-module', 'Usuarios'],
    ['report-email-module', 'Correo de reportes']
  ];
  let active = 'overview';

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
    open(document.getElementById(active).hidden ? 'overview' : active);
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
    window.dispatchEvent(new CustomEvent('ca:module-open', {detail: active}));
  }
  select.addEventListener('change', () => navigate(select.value));
  window.addEventListener('ca:session-ended', () => open('overview'));
  sync();
})();
