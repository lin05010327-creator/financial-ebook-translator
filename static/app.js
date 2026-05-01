const form = document.getElementById('uploadForm');
const fileInput = document.getElementById('file');
const fileTitle = document.getElementById('fileTitle');
const fileDesc = document.getElementById('fileDesc');
const startBtn = document.getElementById('startBtn');
const message = document.getElementById('message');
const dropZone = document.getElementById('dropZone');
const taskPanel = document.getElementById('taskPanel');
const stage = document.getElementById('stage');
const statusEl = document.getElementById('status');
const bar = document.getElementById('bar');
const progress = document.getElementById('progress');
const counts = document.getElementById('counts');
const errorBox = document.getElementById('error');
const downloads = document.getElementById('downloads');
const downloadHtml = document.getElementById('downloadHtml');
const downloadTxt = document.getElementById('downloadTxt');
const previewPanel = document.getElementById('previewPanel');
const preview = document.getElementById('preview');
const accessPassword = document.getElementById('accessPassword');

let currentTaskId = null;
let pollTimer = null;
accessPassword.value = localStorage.getItem('ebook_translator_access_password') || '';

['dragenter','dragover','dragleave','drop'].forEach(name => {
  window.addEventListener(name, e => { e.preventDefault(); e.stopPropagation(); });
});

dropZone.addEventListener('dragenter', () => dropZone.classList.add('drag'));
dropZone.addEventListener('dragover', () => dropZone.classList.add('drag'));
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag'));
dropZone.addEventListener('drop', e => {
  dropZone.classList.remove('drag');
  if (e.dataTransfer.files && e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]);
});
fileInput.addEventListener('change', () => { if (fileInput.files[0]) setFile(fileInput.files[0]); });

function setFile(file) {
  const dt = new DataTransfer();
  dt.items.add(file);
  fileInput.files = dt.files;
  fileTitle.textContent = file.name;
  fileDesc.textContent = `大小：${(file.size / 1024 / 1024).toFixed(2)} MB。点击“开始整本翻译”。`;
  startBtn.disabled = false;
  message.textContent = '';
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  if (!fileInput.files[0]) return;
  startBtn.disabled = true;
  message.textContent = '正在上传并创建翻译任务……';
  errorBox.classList.add('hidden');
  downloads.classList.add('hidden');
  previewPanel.classList.add('hidden');
  preview.innerHTML = '';

  const data = new FormData();
  data.append('file', fileInput.files[0]);
  data.append('target_language', document.getElementById('targetLanguage').value);
  data.append('output_mode', document.getElementById('outputMode').value);
  data.append('access_password', accessPassword.value || '');
  localStorage.setItem('ebook_translator_access_password', accessPassword.value || '');

  try {
    const res = await fetch('/api/tasks', { method: 'POST', body: data });
    const json = await res.json();
    if (!res.ok) throw new Error(json.detail || '创建任务失败');
    currentTaskId = json.task_id;
    taskPanel.classList.remove('hidden');
    message.textContent = '任务已创建，正在后台处理。';
    pollTask();
    pollTimer = setInterval(pollTask, 1600);
    taskPanel.scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (err) {
    message.textContent = err.message;
    startBtn.disabled = false;
  }
});

function authQuery() { return `access_password=${encodeURIComponent(accessPassword.value || '')}`; }

async function pollTask() {
  if (!currentTaskId) return;
  try {
    const res = await fetch(`/api/tasks/${currentTaskId}?${authQuery()}`);
    const task = await res.json();
    if (!res.ok) throw new Error(task.detail || '查询任务失败');
    renderTask(task);
    if (task.status === 'completed') {
      clearInterval(pollTimer);
      await loadPreview();
      startBtn.disabled = false;
    }
    if (task.status === 'failed') {
      clearInterval(pollTimer);
      startBtn.disabled = false;
    }
  } catch (err) {
    clearInterval(pollTimer);
    errorBox.textContent = err.message;
    errorBox.classList.remove('hidden');
    startBtn.disabled = false;
  }
}

function renderTask(task) {
  stage.textContent = task.stage || '';
  statusEl.textContent = task.status;
  const p = task.progress || 0;
  bar.style.width = `${p}%`;
  progress.textContent = `${p}%`;
  counts.textContent = task.segment_count ? `段落：${task.translated_count || 0} / ${task.segment_count}` : '';
  if (task.error) {
    errorBox.textContent = task.error;
    errorBox.classList.remove('hidden');
  } else {
    errorBox.classList.add('hidden');
  }
  if (task.status === 'completed') {
    downloadHtml.href = `/api/tasks/${task.task_id}/download/html?${authQuery()}`;
    downloadTxt.href = `/api/tasks/${task.task_id}/download/txt?${authQuery()}`;
    downloads.classList.remove('hidden');
  }
}

async function loadPreview() {
  const res = await fetch(`/api/tasks/${currentTaskId}/preview?limit=80&${authQuery()}`);
  const json = await res.json();
  if (!res.ok) throw new Error(json.detail || '加载预览失败');
  previewPanel.classList.remove('hidden');
  preview.innerHTML = json.segments.map(seg => {
    const loc = seg.page ? `第 ${seg.page} 页` : (seg.chapter || '章节');
    const source = escapeHtml(seg.source || '');
    const translated = escapeHtml(seg.translated || '');
    return `<article class="seg"><div class="loc">${loc}</div><div class="orig"><b>原文</b><p>${source}</p></div><div class="trans"><b>译文</b><p>${translated}</p></div></article>`;
  }).join('');
  previewPanel.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[m]));
}
