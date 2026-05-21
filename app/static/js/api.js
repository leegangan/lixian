// ═══════════════════════════════════════════
// API Client & Shared Utilities
// ═══════════════════════════════════════════

const API = {
  async get(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    return res.json();
  },
  async post(url, body) {
    const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    return res.json();
  },
  async postForm(url, formData) {
    const res = await fetch(url, { method: 'POST', body: formData });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    return res.json();
  },
  async put(url, body) {
    const res = await fetch(url, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    return res.json();
  },
  async putForm(url, formData) {
    const res = await fetch(url, { method: 'PUT', body: formData });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    return res.json();
  },
  async delete(url) {
    const res = await fetch(url, { method: 'DELETE' });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    return res.json();
  },
};

function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2500);
}

function showLightbox(src) {
  document.getElementById('lightbox-img').src = src;
  document.getElementById('lightbox').classList.add('show');
}
document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('lightbox').addEventListener('click', function() {
    this.classList.remove('show');
  });
});

function formatDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleString('zh-CN');
}

// Upload helper
function setupUpload(zoneId, inputId, previewsId) {
  const zone = document.getElementById(zoneId);
  const input = document.getElementById(inputId);
  const previews = document.getElementById(previewsId);
  const files = [];

  zone.addEventListener('click', () => input.click());
  zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('dragover'); });
  zone.addEventListener('dragleave', () => zone.classList.remove('dragover'));
  zone.addEventListener('drop', e => { e.preventDefault(); zone.classList.remove('dragover'); addFiles(e.dataTransfer.files); });
  input.addEventListener('change', () => { addFiles(input.files); input.value = ''; });

  function addFiles(newFiles) {
    Array.from(newFiles).filter(f => f.type.startsWith('image/')).forEach(f => {
      files.push(f);
      const wrapper = document.createElement('span');
      wrapper.className = 'preview-item';
      const img = document.createElement('img');
      const reader = new FileReader();
      reader.onload = e => {
        img.src = e.target.result;
        img.onclick = ev => { ev.stopPropagation(); showLightbox(e.target.result); };
        const del = document.createElement('button');
        del.className = 'del-btn';
        del.textContent = '×';
        del.onclick = ev => {
          ev.stopPropagation();
          const idx = files.indexOf(f);
          if (idx >= 0) files.splice(idx, 1);
          wrapper.remove();
          updateUI();
        };
        wrapper.appendChild(img);
        wrapper.appendChild(del);
        previews.appendChild(wrapper);
        updateUI();
      };
      reader.readAsDataURL(f);
    });
  }

  function updateUI() {
    if (files.length > 0) {
      zone.querySelector('.icon').style.display = 'none';
      zone.querySelector('p').textContent = `已选择 ${files.length} 张图片，点击继续添加`;
    } else {
      zone.querySelector('.icon').style.display = '';
      zone.querySelector('p').textContent = zone.querySelector('p').dataset.default || '点击或拖拽上传图片';
    }
    zone.dispatchEvent(new CustomEvent('files-changed', { detail: { files, count: files.length } }));
  }

  // Store default text
  const p = zone.querySelector('p');
  if (p) p.dataset.default = p.textContent;

  return {
    getFiles: () => files,
    clear() { files.length = 0; previews.innerHTML = ''; updateUI(); },
  };
}
