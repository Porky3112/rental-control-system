const api = '/api';
let token = localStorage.getItem('ca_token');
let currentUser = null;
let properties = [];
let owners = [];
let editingProperty = null;
const photoObjectUrls = new Set();
const $ = id => document.getElementById(id);
const isAdmin = () => currentUser && ['super_admin', 'admin'].includes(currentUser.role);

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(api + path, { ...options, headers });
  if (!response.ok) {
    let detail = 'No fue posible completar la solicitud';
    try {
      const data = await response.json();
      if (data.detail) detail = data.detail;
    } catch (_) {}
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

function clearPhotoUrls() {
  for (const url of photoObjectUrls) URL.revokeObjectURL(url);
  photoObjectUrls.clear();
}

function showApp() {
  $('login').hidden = Boolean(token);
  $('app').hidden = !token;
  if (token) load();
}

function logout() {
  token = null;
  currentUser = null;
  properties = [];
  owners = [];
  localStorage.removeItem('ca_token');
  clearPhotoUrls();
  showApp();
}

$('login-form').addEventListener('submit', async event => {
  event.preventDefault();
  $('login-error').textContent = '';
  try {
    const data = await request('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: $('email').value,
        password: $('password').value
      })
    });
    token = data.access_token;
    localStorage.setItem('ca_token', token);
    showApp();
  } catch (error) {
    $('login-error').textContent = error.message;
  }
});

$('logout').addEventListener('click', logout);
$('refresh').addEventListener('click', load);
$('new-property').addEventListener('click', () => openPropertyEditor());
$('cancel-property').addEventListener('click', closePropertyEditor);
$('property-search').addEventListener('input', renderProperties);
$('property-filter').addEventListener('change', renderProperties);

async function load() {
  try {
    const [profile, dashboard] = await Promise.all([
      request('/auth/me'),
      request('/dashboard')
    ]);
    currentUser = profile;
    $('welcome').textContent = `${profile.full_name} · ${profile.role}`;
    $('stats').replaceChildren(
      statCard('Propiedades', dashboard.properties),
      statCard('Contratos activos', dashboard.active_contracts),
      statCard('Pagos registrados', dashboard.payments)
    );

    if (isAdmin() || profile.role === 'owner') {
      $('property-module').hidden = false;
      $('new-property').hidden = !isAdmin();
      if (isAdmin()) owners = await request('/users/owners');
      else owners = [];
      await refreshProperties();
      $('content').textContent = 'Consulta y administra las propiedades disponibles según tu perfil.';
    } else {
      $('property-module').hidden = true;
      $('content').textContent = 'Tu sesión está activa. La consulta de cuenta y pagos se encuentra disponible mediante los servicios correspondientes.';
    }
  } catch (error) {
    if (error.status === 401) {
      logout();
      return;
    }
    $('content').textContent = error.message;
  }
}

function statCard(label, value) {
  const card = element('div', 'stat');
  card.append(element('strong', '', value ?? 0), element('span', '', label));
  return card;
}

async function refreshProperties() {
  $('property-message').textContent = 'Cargando propiedades...';
  try {
    properties = await request('/properties');
    $('property-message').textContent = properties.length
      ? `${properties.length} propiedad(es) consultada(s).`
      : 'No hay propiedades registradas para este usuario.';
    renderProperties();
  } catch (error) {
    $('property-message').textContent = error.message;
    $('properties-list').replaceChildren();
  }
}

function renderProperties() {
  clearPhotoUrls();
  const search = $('property-search').value.trim().toLocaleLowerCase();
  const filter = $('property-filter').value;
  const visible = properties.filter(property => {
    const matchesText = `${property.name} ${property.address}`.toLocaleLowerCase().includes(search);
    const matchesStatus = filter === 'all' ||
      (filter === 'active' && property.is_active) ||
      (filter === 'inactive' && !property.is_active);
    return matchesText && matchesStatus;
  });

  const list = $('properties-list');
  list.replaceChildren();
  if (!visible.length) {
    list.append(element('p', 'empty-state', 'No hay propiedades que coincidan con el filtro.'));
    return;
  }
  visible.forEach(property => list.append(buildPropertyCard(property)));
}

function buildPropertyCard(property) {
  const card = element('article', 'property-card');
  const heading = element('div', 'property-heading');
  const title = element('h3', '', property.name);
  const status = element('span', property.is_active ? 'status active' : 'status inactive',
    property.is_active ? 'Activa' : 'Inactiva');
  heading.append(title, status);
  card.append(heading);
  card.append(element('p', 'property-address', property.address));

  const owner = owners.find(item => item.id === property.owner_id);
  card.append(element('p', 'property-owner',
    `Propietario: ${owner ? owner.full_name : `ID ${property.owner_id}`}`));
  if (property.description) card.append(element('p', 'property-description', property.description));

  if (isAdmin()) {
    const actions = element('div', 'property-actions');
    const edit = element('button', 'secondary', 'Editar');
    edit.type = 'button';
    edit.addEventListener('click', () => openPropertyEditor(property));
    const toggle = element('button', 'secondary',
      property.is_active ? 'Desactivar' : 'Activar');
    toggle.type = 'button';
    toggle.addEventListener('click', () => changePropertyStatus(property));
    const upload = element('button', 'secondary', 'Agregar foto');
    upload.type = 'button';
    const fileInput = element('input', 'visually-hidden');
    fileInput.type = 'file';
    fileInput.accept = 'image/jpeg,image/png,image/webp';
    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) uploadPropertyPhoto(property, fileInput.files[0]);
      fileInput.value = '';
    });
    upload.addEventListener('click', () => fileInput.click());
    actions.append(edit, toggle, upload, fileInput);
    card.append(actions);
  }

  const gallery = element('div', 'photo-gallery');
  if (property.photos && property.photos.length) {
    property.photos.forEach((_, index) => {
      const photo = element('div', 'photo-item');
      const image = element('img', 'property-photo');
      image.alt = `Fotografía ${index + 1} de ${property.name}`;
      photo.append(image);
      loadPhoto(property.id, index, image);
      if (isAdmin()) {
        const remove = element('button', 'photo-delete', 'Eliminar foto');
        remove.type = 'button';
        remove.addEventListener('click', () => deletePropertyPhoto(property, index));
        photo.append(remove);
      }
      gallery.append(photo);
    });
  } else {
    gallery.append(element('p', 'empty-photo', 'Sin fotografías registradas.'));
  }
  card.append(gallery);
  return card;
}

async function loadPhoto(propertyId, index, image) {
  try {
    const response = await fetch(`${api}/properties/${propertyId}/photos/${index}`, {
      headers: { Authorization: `Bearer ${token}` }
    });
    if (!response.ok) throw new Error('No disponible');
    const url = URL.createObjectURL(await response.blob());
    photoObjectUrls.add(url);
    image.src = url;
  } catch (_) {
    image.alt = 'No fue posible cargar esta fotografía';
    image.classList.add('photo-unavailable');
  }
}

async function changePropertyStatus(property) {
  const action = property.is_active ? 'desactivar' : 'activar';
  if (!window.confirm(`¿Confirma que desea ${action} la propiedad "${property.name}"?`)) return;
  try {
    await request(`/properties/${property.id}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ is_active: !property.is_active })
    });
    await refreshProperties();
  } catch (error) {
    window.alert(error.message);
  }
}

async function uploadPropertyPhoto(property, file) {
  const form = new FormData();
  form.append('file', file);
  try {
    await request(`/properties/${property.id}/photos`, { method: 'POST', body: form });
    await refreshProperties();
  } catch (error) {
    window.alert(error.message);
  }
}

async function deletePropertyPhoto(property, index) {
  if (!window.confirm('¿Confirma que desea eliminar esta fotografía?')) return;
  try {
    await request(`/properties/${property.id}/photos/${index}`, { method: 'DELETE' });
    await refreshProperties();
  } catch (error) {
    window.alert(error.message);
  }
}

function openPropertyEditor(property = null) {
  editingProperty = property;
  $('property-form').reset();
  $('property-form-error').textContent = '';
  $('property-editor-title').textContent = property ? 'Editar propiedad' : 'Nueva propiedad';
  $('property-name').value = property?.name || '';
  $('property-address').value = property?.address || '';
  $('property-description').value = property?.description || '';

  const select = $('property-owner');
  select.replaceChildren();
  const activeOwners = owners.filter(owner => owner.is_active);
  activeOwners.forEach(owner => {
    const option = element('option', '', `${owner.full_name} · ${owner.email}`);
    option.value = owner.id;
    select.append(option);
  });

  if (property && !activeOwners.some(owner => owner.id === property.owner_id)) {
    const current = owners.find(owner => owner.id === property.owner_id);
    const option = element('option', '',
      current ? `${current.full_name} · inactivo (asignación actual)` : `Propietario ID ${property.owner_id}`);
    option.value = property.owner_id;
    option.disabled = true;
    select.append(option);
  }
  if (property) select.value = String(property.owner_id);
  $('property-editor').hidden = false;
  $('property-editor').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function closePropertyEditor() {
  editingProperty = null;
  $('property-editor').hidden = true;
  $('property-form-error').textContent = '';
}

$('property-form').addEventListener('submit', async event => {
  event.preventDefault();
  $('property-form-error').textContent = '';
  const payload = {
    name: $('property-name').value.trim(),
    address: $('property-address').value.trim(),
    owner_id: Number($('property-owner').value),
    description: $('property-description').value.trim() || null
  };
  try {
    if (editingProperty) {
      await request(`/properties/${editingProperty.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
    } else {
      await request('/properties', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
    }
    closePropertyEditor();
    await refreshProperties();
  } catch (error) {
    $('property-form-error').textContent = error.message;
  }
});

showApp();
