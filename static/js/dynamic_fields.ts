// @ts-nocheck
/**
 * Dynamic Fields Builder for MELODI Product Module
 * Provides visual UI for adding Translations and Media entries
 * instead of raw JSON textareas.
 */

const LANG_OPTIONS = [
  { code: 'fr', label: 'Français' },
  { code: 'en', label: 'English' },
  { code: 'es', label: 'Español' },
  { code: 'de', label: 'Deutsch' },
  { code: 'pt', label: 'Português' },
  { code: 'ar', label: 'العربية' },
  { code: 'zh', label: '中文' },
  { code: 'it', label: 'Italiano' },
  { code: 'nl', label: 'Nederlands' },
  { code: 'ja', label: '日本語' },
];

const MEDIA_TYPES = [
  { value: 'banner', label: 'Bannière' },
  { value: 'thumbnail', label: 'Miniature' },
  { value: 'gallery', label: 'Galerie' },
  { value: 'icon', label: 'Icône' },
  { value: 'video', label: 'Vidéo' },
  { value: 'document', label: 'Document' },
];

/* ══════════════════════════════════════════
   TRANSLATIONS BUILDER
   ══════════════════════════════════════════ */

/**
 * Initialize the translations builder.
 * @param {string} containerId  - ID of the container div
 * @param {string} hiddenInputId - ID of the hidden input that stores JSON
 * @param {object} initialData  - Initial translations object {lang: {name, description}}
 */
function initTranslationsBuilder(containerId, hiddenInputId, initialData) {
  const container = document.getElementById(containerId);
  const hiddenInput = document.getElementById(hiddenInputId);
  if (!container || !hiddenInput) return;

  let entries = [];

  // Parse initial data
  if (initialData && typeof initialData === 'object') {
    for (const [lang, fields] of Object.entries(initialData)) {
      if (typeof fields === 'object') {
        entries.push({ lang, name: fields.name || '', description: fields.description || '' });
      }
    }
  }

  function render() {
    container.innerHTML = '';

    if (entries.length === 0) {
      container.innerHTML = `
        <div class="text-center py-3 text-muted small border rounded" style="background:#fafafa;">
          <img src="/static_base_icons?name=translate&fill=%23bbb" alt="" style="width:24px;height:24px;" class="d-block mx-auto mb-1 opacity-75">
          Aucune traduction ajoutée
        </div>`;
    }

    entries.forEach(function(entry, idx) {
      const row = document.createElement('div');
      row.className = 'border rounded p-3 mb-2 position-relative';
      row.style.background = '#fafbfc';
      row.style.animation = 'mp-fadeIn 0.25s ease forwards';

      row.innerHTML = `
        <button type="button" class="btn btn-sm position-absolute top-0 end-0 mt-1 me-1 p-0 border-0" 
                onclick="removeTranslation('${containerId}', '${hiddenInputId}', ${idx})" 
                title="Supprimer cette traduction" style="line-height:1;">
          <img src="/static_base_icons?name=close&fill=%23dc2626" alt="" style="width:16px;height:16px;">
        </button>
        <div class="row g-2">
          <div class="col-md-3">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Langue</label>
            <select class="form-select form-select-sm" onchange="updateTranslation('${containerId}', '${hiddenInputId}', ${idx}, 'lang', this.value)">
              ${LANG_OPTIONS.map(l => `<option value="${l.code}" ${l.code === entry.lang ? 'selected' : ''}>${l.label} (${l.code})</option>`).join('')}
            </select>
          </div>
          <div class="col-md-4">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Nom traduit</label>
            <input type="text" class="form-control form-control-sm" value="${escapeAttr(entry.name)}" placeholder="Nom dans cette langue"
                   onchange="updateTranslation('${containerId}', '${hiddenInputId}', ${idx}, 'name', this.value)">
          </div>
          <div class="col-md-5">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Description</label>
            <input type="text" class="form-control form-control-sm" value="${escapeAttr(entry.description)}" placeholder="Description traduite (optionnel)"
                   onchange="updateTranslation('${containerId}', '${hiddenInputId}', ${idx}, 'description', this.value)">
          </div>
        </div>`;
      container.appendChild(row);
    });

    serialize();
  }

  function serialize() {
    const result = {};
    entries.forEach(function(e) {
      if (e.lang) {
        const obj = {};
        if (e.name) obj.name = e.name;
        if (e.description) obj.description = e.description;
        if (Object.keys(obj).length > 0) {
          result[e.lang] = obj;
        }
      }
    });
    hiddenInput.value = JSON.stringify(result);
  }

  // Expose methods globally via data attributes on container
  container._entries = entries;
  container._render = render;
  container._serialize = serialize;

  render();
}

function addTranslation(containerId, hiddenInputId) {
  const container = document.getElementById(containerId);
  if (!container || !container._entries) return;
  container._entries.push({ lang: 'en', name: '', description: '' });
  container._render();
}

function removeTranslation(containerId, hiddenInputId, idx) {
  const container = document.getElementById(containerId);
  if (!container || !container._entries) return;
  container._entries.splice(idx, 1);
  container._render();
}

function updateTranslation(containerId, hiddenInputId, idx, field, value) {
  const container = document.getElementById(containerId);
  if (!container || !container._entries) return;
  container._entries[idx][field] = value;
  container._serialize();
}


/* ══════════════════════════════════════════
   MEDIA BUILDER
   ══════════════════════════════════════════ */

/**
 * Initialize the media builder.
 * @param {string} containerId  - ID of the container div
 * @param {string} hiddenInputId - ID of the hidden input that stores JSON
 * @param {Array}  initialData  - Initial media array [{url, type, alt}]
 */
function initMediaBuilder(containerId, hiddenInputId, initialData) {
  const container = document.getElementById(containerId);
  const hiddenInput = document.getElementById(hiddenInputId);
  if (!container || !hiddenInput) return;

  let entries = [];

  if (Array.isArray(initialData)) {
    initialData.forEach(function(item) {
      entries.push({
        url: item.url || '',
        type: item.type || 'banner',
        alt: item.alt || '',
      });
    });
  }

  function render() {
    container.innerHTML = '';

    if (entries.length === 0) {
      container.innerHTML = `
        <div class="text-center py-3 text-muted small border rounded" style="background:#fafafa;">
          <img src="/static_base_icons?name=perm_media&fill=%23bbb" alt="" style="width:24px;height:24px;" class="d-block mx-auto mb-1 opacity-75">
          Aucun média ajouté
        </div>`;
    }

    entries.forEach(function(entry, idx) {
      const row = document.createElement('div');
      row.className = 'border rounded p-3 mb-2 position-relative';
      row.style.background = '#fafbfc';
      row.style.animation = 'mp-fadeIn 0.25s ease forwards';

      row.innerHTML = `
        <button type="button" class="btn btn-sm position-absolute top-0 end-0 mt-1 me-1 p-0 border-0" 
                onclick="removeMedia('${containerId}', '${hiddenInputId}', ${idx})" 
                title="Supprimer ce média" style="line-height:1;">
          <img src="/static_base_icons?name=close&fill=%23dc2626" alt="" style="width:16px;height:16px;">
        </button>
        <div class="row g-2">
          <div class="col-md-6">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">URL du média</label>
            <input type="url" class="form-control form-control-sm" value="${escapeAttr(entry.url)}" placeholder="https://example.com/image.jpg"
                   onchange="updateMedia('${containerId}', '${hiddenInputId}', ${idx}, 'url', this.value)">
          </div>
          <div class="col-md-3">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Type</label>
            <select class="form-select form-select-sm" onchange="updateMedia('${containerId}', '${hiddenInputId}', ${idx}, 'type', this.value)">
              ${MEDIA_TYPES.map(m => `<option value="${m.value}" ${m.value === entry.type ? 'selected' : ''}>${m.label}</option>`).join('')}
            </select>
          </div>
          <div class="col-md-3">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Texte alt</label>
            <input type="text" class="form-control form-control-sm" value="${escapeAttr(entry.alt)}" placeholder="Description"
                   onchange="updateMedia('${containerId}', '${hiddenInputId}', ${idx}, 'alt', this.value)">
          </div>
        </div>
        ${entry.url && isImageUrl(entry.url) ? `<div class="mt-2"><img src="${escapeAttr(entry.url)}" alt="preview" style="max-height:48px; border-radius:6px; border:1px solid #e5e7eb;"></div>` : ''}
      `;
      container.appendChild(row);
    });

    serialize();
  }

  function serialize() {
    const result = entries
      .filter(function(e) { return e.url; })
      .map(function(e) {
        const obj = { url: e.url, type: e.type };
        if (e.alt) obj.alt = e.alt;
        return obj;
      });
    hiddenInput.value = JSON.stringify(result);
  }

  container._entries = entries;
  container._render = render;
  container._serialize = serialize;

  render();
}

function addMedia(containerId, hiddenInputId) {
  const container = document.getElementById(containerId);
  if (!container || !container._entries) return;
  container._entries.push({ url: '', type: 'banner', alt: '' });
  container._render();
}

function removeMedia(containerId, hiddenInputId, idx) {
  const container = document.getElementById(containerId);
  if (!container || !container._entries) return;
  container._entries.splice(idx, 1);
  container._render();
}

function updateMedia(containerId, hiddenInputId, idx, field, value) {
  const container = document.getElementById(containerId);
  if (!container || !container._entries) return;
  container._entries[idx][field] = value;
  container._serialize();
}


/* ── Helpers ── */
function escapeAttr(str) {
  if (!str) return '';
  return str.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function isImageUrl(url) {
  return /\.(jpg|jpeg|png|gif|webp|svg|bmp)(\?.*)?$/i.test(url);
}
