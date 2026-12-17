'use strict';

const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name=studio]').content;
const mobile = matchMedia('(max-width: 720px)');
const inputs = ['title', 'summary', 'body', 'date', 'translationKey', 'role', 'status'];
const lists = ['tags', 'tech_stack'];
const flags = ['featured', 'picked'];
let library, doc, review, selected, noticeTimer, renderTimer;
let language = 'zh', tab = 'all', page = 1, dirty = false, busy = false;
let generation = 0, layout = mobile.matches ? 'write' : 'split';
const perPage = 10;

function element(tag, text, className) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (className) el.className = className;
  return el;
}

function notice(text, error = false) {
  const box = $('notice');
  const parent = document.querySelector('dialog[open]') || document.body;
  parent.append(box);
  box.hidden = false;
  box.classList.toggle('error', error);
  box.textContent = text;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => box.hidden = true, error ? 10000 : 3000);
}

async function api(action, data = {}) {
  const response = await fetch('/api/' + action, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Studio': token },
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || '请求失败，请重试。');
  return result;
}

// Keep a save, document change, upload or publication bound to its initiating form.
async function run(task) {
  if (busy) return;
  busy = true;
  const focus = document.activeElement;
  const surfaces = document.querySelectorAll('header,main,dialog[open]:not(#preview,#media)');
  for (const surface of surfaces) surface.inert = true;
  document.body.setAttribute('aria-busy', 'true');
  try {
    await task();
  } catch (err) {
    notice(err.message, true);
  } finally {
    for (const surface of surfaces) surface.inert = false;
    document.body.removeAttribute('aria-busy');
    busy = false;
    if (document.activeElement === document.body && focus?.isConnected) focus.focus();
  }
}

function press(group, name, value) {
  for (const button of $(group).querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(button.dataset[name] === value));
  }
}
for (const button of document.querySelectorAll('[data-close]')) {
  button.onclick = () => button.closest('dialog').close();
}
for (const dialog of document.querySelectorAll('dialog')) {
  dialog.oncancel = e => { if (dialog.inert) e.preventDefault(); };
}

const filters = {
  all: ['全部', () => true],
  blog: ['文章', row => row.key.includes('/blog/')],
  projects: ['项目', row => row.key.includes('/projects/')],
  drafts: ['草稿', row => row.rev || row.sourceDraft],
};
for (const [id, [name]] of Object.entries(filters)) {
  const button = element('button', name);
  button.dataset.tab = id;
  button.append(element('small'));
  button.onclick = () => { tab = id; filter(); };
  $('tabs').append(button);
}

function showRows() {
  if (!library) return;
  const rows = library.rows.filter(row => row.key.startsWith(language + '/'));
  press('language', 'language', language);
  press('tabs', 'tab', tab);
  for (const button of $('tabs').children) {
    button.lastChild.textContent = rows.filter(filters[button.dataset.tab][1]).length;
  }
  const terms = $('search').value.trim().toLowerCase().split(/\s+/);
  const items = rows.filter(filters[tab][1]).filter(row => {
    const text = [row.title, row.key, ...row.tags].join(' ').toLowerCase();
    return terms.every(term => text.includes(term));
  });
  if ($('order').value === 'old') items.reverse();
  if ($('order').value === 'title') items.sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'));
  const total = Math.max(1, Math.ceil(items.length / perPage));
  page = Math.min(total, Math.max(1, page));
  $('prev').disabled = page === 1;
  $('next').disabled = page === total;
  $('pages').textContent = '共 ' + items.length + ' 篇　' + page + ' / ' + total;
  $('rows').replaceChildren();
  if (!items.length) $('rows').append(element('p', tab === 'drafts' && !$('search').value ? '还没有草稿。新建内容后，点击「保存草稿」留在本机。' : '没有匹配的内容，请更换搜索词或筛选条件。', 'empty'));
  for (const row of items.slice((page - 1) * perPage, page * perPage)) {
    const project = filters.projects[1](row);
    const button = element('button', '', 'row');
    button.title = row.title + ' · ' + row.key;
    const name = element('span', '', 'name');
    name.append(element('span', project ? '项目' : '文章', project ? 'kind project' : 'kind'),
      element('strong', row.title || row.key.split('/')[2]));
    const labels = element('span', '', 'labels');
    for (const tag of row.tags.slice(0, 3)) labels.append(element('span', tag, 'tag'));
    const draft = filters.drafts[1](row);
    const state = row.conflict ? '有冲突' : row.rev ? '本地草稿' : draft ? '源稿' : '已收录';
    button.append(name, labels, element('span', state, 'state' + (row.conflict ? ' bad' : draft ? ' draft' : '')),
      element('span', row.date, 'date'), element('span', '→', 'arrow'));
    button.onclick = () => run(() => openDoc(row.key));
    $('rows').append(button);
  }
}

async function refresh() {
  library = await api('library');
  $('branch').textContent = library.branch || library.head.slice(0, 8);
  showRows();
}
function filter() { page = 1; showRows(); }
$('search').oninput = $('order').onchange = filter;
for (const button of $('language').children) {
  button.onclick = () => { language = button.dataset.language; filter(); };
}
for (const [id, delta] of [['prev', -1], ['next', 1]]) {
  $(id).onclick = () => { page += delta; showRows(); $('tabs').scrollIntoView({block: 'nearest'}); };
}

function current() {
  const data = { key: doc.key, rev: doc.rev, base: doc.base };
  for (const id of inputs) data[id] = $(id).value;
  for (const id of lists) data[id] = $(id).value.split(/[,，]/).map(x => x.trim()).filter(Boolean);
  for (const id of flags) data[id] = $(id).checked;
  return data;
}
function status() {
  $('saved').textContent = dirty ? '尚未保存' : doc.rev ? '草稿已保存在本机' : doc.exists ? '已读取源文件' : '新文稿';
  $('discard').disabled = !(doc.rev || dirty);
  $('publish').disabled = $('save').disabled = doc.conflict;
  $('warning').hidden = !doc.conflict;
  $('warning').textContent = '源文件已改变，暂时无法保存或发布。请先复制要保留的内容，再放弃本地草稿并重新打开。';
}

async function openDoc(key, creating = false, translationKey = '') {
  const next = await api('load', {key});
  if (creating && (next.exists || next.rev)) throw new Error('此网址已有内容或草稿，请从内容库打开。');
  if (translationKey && (next.exists || next.rev) && translationKey !== next.translationKey) {
    throw new Error('同名文稿的关联键不同，请在内容库中核对。');
  }
  for (const dialog of document.querySelectorAll('dialog[open]')) dialog.close();
  doc = next;
  language = key.split('/')[0];
  dirty = false;
  for (const id of inputs) $(id).value = doc[id];
  for (const id of lists) $(id).value = doc[id].join(', ');
  for (const id of flags) $(id).checked = doc[id];
  if (!next.exists && !next.rev && translationKey) {
    $('translationKey').value = translationKey;
    dirty = true;
  }
  $('path').textContent = key;
  $('filePath').textContent = 'content/' + key + '/index.md';
  $('projectSettings').hidden = key.includes('/blog/');
  $('pickedSetting').hidden = !$('projectSettings').hidden;
  $('library').hidden = true;
  $('editor').hidden = false;
  $('markdown').replaceChildren();
  $('body').scrollTop = $('paper').scrollTop = 0;
  $('notice').hidden = true;
  window.scrollTo(0, 0);
  setLayout(layout);
  status();
  if (!doc.exists && !doc.rev) requestAnimationFrame(() => $('title').focus());
}

async function goHome() {
  if (dirty && !confirm('未保存的修改将丢失。确定返回内容库？')) return;
  generation++;
  clearTimeout(renderTimer);
  doc = null;
  dirty = false;
  $('editor').hidden = true;
  $('library').hidden = false;
  window.scrollTo(0, 0);
  await refresh();
}
$('back').onclick = $('home').onclick = () => run(goHome);
$('create').onclick = () => {
  $('kind').value = tab === 'projects' ? 'projects' : 'blog';
  $('lang').value = language;
  $('slug').value = '';
  $('newDoc').showModal();
  $('slug').focus();
};
$('newForm').onsubmit = e => {
  e.preventDefault();
  run(() => openDoc([$('lang').value, $('kind').value, $('slug').value].join('/'), true));
};
$('settings').onclick = () => $('options').showModal();
$('translate').onclick = () => run(async () => {
  if (dirty) {
    if (!confirm('先保存本机草稿，再打开另一语言版本？')) return;
    await save();
  }
  await refresh();
  const lang = language === 'zh' ? 'en' : 'zh';
  const key = lang + doc.key.slice(2);
  const other = doc.translationKey && library.rows.find(row =>
    row.key.startsWith(lang + '/' + doc.key.split('/')[1] + '/') && row.translationKey === doc.translationKey);
  await openDoc(other?.key || key, false, doc.translationKey);
});
async function save() {
  doc = await api('save', current());
  dirty = false;
  status();
}
$('save').onclick = () => run(async () => { await save(); notice('草稿已保存在本机'); });
$('discard').onclick = () => run(async () => {
  if (!confirm('确定放弃这份本地草稿和未保存的修改？源文件会保留。')) return;
  if (doc.rev) await api('discard', {key: doc.key, rev: doc.rev});
  dirty = false;
  if (doc.exists) await openDoc(doc.key);
  else await goHome();
});

function updatePaper() {
  const version = ++generation;
  clearTimeout(renderTimer);
  $('count').textContent = $('body').value.replace(/\s/g, '').length.toLocaleString() + ' 字符';
  if (layout === 'write') return;
  $('paperTitle').textContent = $('title').value || '未命名文稿';
  $('paperMeta').textContent = $('date').value + '　/　' + (language === 'zh' ? '中文' : 'EN');
  $('paperSummary').textContent = $('summary').value;
  renderTimer = setTimeout(async () => {
    try {
      const result = await api('render', {key: doc.key, body: $('body').value});
      // The local renderer escapes raw HTML and only emits local image URLs.
      if (version === generation) $('markdown').innerHTML = result.html;
    } catch (err) {
      if (version === generation) $('markdown').textContent = err.message;
    }
  }, 220);
}
function setLayout(mode) {
  layout = mobile.matches && mode === 'split' ? 'write' : mode;
  $('panes').dataset.mode = layout;
  press('mode', 'mode', layout);
  updatePaper();
}
for (const button of $('mode').children) button.onclick = () => setLayout(button.dataset.mode);
mobile.onchange = () => { if (doc) setLayout(layout); };
function changed() {
  $('title').value = $('title').value.replace(/[\r\n]+/g, ' ');
  dirty = true;
  status();
  updatePaper();
}
for (const id of [...inputs, ...lists, ...flags]) $(id).oninput = changed;

function insert(text, offset = text.length, length = 0) {
  if (layout === 'read') setLayout('write');
  const body = $('body');
  const start = body.selectionStart;
  body.setRangeText(text);
  body.focus();
  body.setSelectionRange(start + offset, start + offset + length);
  changed();
}
for (const button of document.querySelectorAll('[data-format]')) {
  button.onclick = () => {
    const body = $('body');
    const selection = body.value.slice(body.selectionStart, body.selectionEnd);
    const [prefix, suffix, sample] = {
      h: ['## ', '', '小标题'], b: ['**', '**', '重点'], quote: ['> ', '', '引用'],
      list: ['- ', '', '列表项'], link: ['[', '](https://)', '链接文字'],
      code: ['```\n', '\n```\n', 'code'],
    }[button.dataset.format];
    const newLine = !['b', 'link'].includes(button.dataset.format) && body.selectionStart &&
      body.value[body.selectionStart - 1] !== '\n' ? '\n' : '';
    const text = selection || sample;
    insert(newLine + prefix + text + suffix, newLine.length + prefix.length, text.length);
  };
}

window.addEventListener('beforeunload', e => {
  if (dirty || busy && $('release').open) { e.preventDefault(); e.returnValue = true; }
});
document.addEventListener('keydown', e => {
  if (e.isComposing) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's' && doc) {
    e.preventDefault();
    if (!busy && !document.querySelector('dialog[open]:not(#options)')) $('save').click();
  }
  if (e.key === '/' && !doc && !document.querySelector('dialog[open]') && e.target !== $('search')) {
    e.preventDefault();
    $('search').focus();
  }
});

async function media(file) {
  if (!$('media').open) {
    $('media').showModal();
    $('alt').value = '';
  }
  $('file').disabled = true;
  try {
    await loadImages(file);
  } finally {
    $('file').disabled = false;
  }
}
async function loadImages(file) {
  $('file').value = '';
  $('insert').disabled = true;
  selected = null;
  $('thumbs').replaceChildren();
  if (file) {
    if (file.size > 8 * 1024 * 1024) throw new Error('图片不能超过 8 MB。');
    const url = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error('无法读取文件。'));
      reader.onload = () => resolve(reader.result);
      reader.readAsDataURL(file);
    });
    selected = (await api('upload', {image: url.split(',')[1]})).name;
  }
  const items = await api('media', {key: doc.key});
  if (!items.length) $('thumbs').append(element('p', '尚无图片', 'hint'));
  for (const item of items) {
    const button = element('button', '', 'thumbnail');
    button.dataset.name = button.title = item.name;
    const img = element('img');
    img.src = '/media/' + doc.key + '/' + item.name;
    img.alt = item.name.split('/')[1];
    img.loading = 'lazy';
    button.append(img, (item.local ? '本机 ' : '文稿 ') + item.size.join('×'));
    button.onclick = () => {
      selected = item.name;
      press('thumbs', 'name', selected);
      $('insert').disabled = false;
      $('alt').focus();
    };
    if (item.name === selected) $('thumbs').prepend(button);
    else $('thumbs').append(button);
  }
  press('thumbs', 'name', selected);
  $('insert').disabled = !selected;
  if (selected) $('alt').focus();
}
$('images').onclick = () => run(() => media());
$('file').onchange = e => run(() => media(e.target.files[0]));
for (const id of ['drop', 'body']) {
  $(id).ondragover = e => { if (e.dataTransfer.types.includes('Files')) e.preventDefault(); };
  $(id).ondrop = e => {
    const file = e.dataTransfer.files[0];
    if (file) { e.preventDefault(); run(() => media(file)); }
  };
}
$('body').onpaste = e => {
  const file = e.clipboardData.files[0];
  if (file) { e.preventDefault(); run(() => media(file)); }
};
$('insert').onclick = () => {
  const alt = $('alt').value.trim();
  if (!alt) { notice('请填写图片替代文字。', true); $('alt').focus(); return; }
  $('media').close();
  insert('\n\n![' + alt.replace(/[\\[\]]/g, '\\$&') + '](' + selected + ')\n\n');
};

let previewVersion = 0;
async function buildPreview() {
  const version = ++previewVersion;
  $('frame').hidden = true;
  $('frame').removeAttribute('src');
  $('theme').disabled = true;
  $('previewState').hidden = false;
  $('previewState').textContent = '正在用 Hugo 生成当前文稿的主题预览…';
  try {
    const result = await api('preview', {...current(), theme: $('theme').value});
    if (version !== previewVersion) return;
    $('frame').src = result.url;
    $('frame').hidden = false;
    $('previewState').hidden = true;
  } catch (err) {
    if (version === previewVersion) $('previewState').textContent = err.message;
  } finally {
    if (version === previewVersion) $('theme').disabled = false;
  }
}
$('showTheme').onclick = () => {
  const previous = $('theme').value;
  $('theme').replaceChildren();
  for (const [id, label] of Object.entries(library.themes)) {
    const disabled = id === 'termfolio' && doc.key.startsWith('zh/blog/');
    const option = new Option(label + (disabled ? '（中文文章需 Next.js 构建）' : ''), id);
    option.disabled = disabled;
    $('theme').add(option);
    if (!disabled && previous === id) option.selected = true;
  }
  $('preview').showModal();
  buildPreview();
};
$('preview').onclose = () => {
  previewVersion++;
  $('frame').removeAttribute('src');
};
$('theme').onchange = buildPreview;
for (const button of $('device').children) {
  button.onclick = () => {
    press('device', 'width', button.dataset.width);
    $('frame').classList.toggle('mobile', button.dataset.width === 'mobile');
  };
}

const releaseHint = $('releaseInfo').textContent;
$('publish').onclick = () => run(async () => {
  if (dirty || !doc.rev) await save();
  const {key, rev, base, title} = doc;
  const result = await api('review', {key, rev, base});
  review = {key, rev, base, head: result.head, confirm: key, ticket: result.ticket};
  $('confirmTitle').textContent = title;
  $('target').textContent = 'origin/main · ' + result.head.slice(0, 8) + ' → content/' + key + '/';
  $('files').replaceChildren(...result.files.map(file => element('li', file)));
  $('releaseInfo').textContent = result.branch === 'main' ? releaseHint : '当前分支为 ' + result.branch + '。请在同步后的 main 分支发布。';
  $('confirm').disabled = result.branch !== 'main';
  $('release').showModal();
});
$('confirm').onclick = () => run(async () => {
  $('confirm').disabled = true;
  $('releaseInfo').textContent = '正在检查远端、构建页面并推送，请勿关闭窗口…';
  try {
    const result = await api('publish', review);
    $('release').close();
    $('published').textContent = '提交 ' + result.sha.slice(0, 12) + ' 已推送。' + (result.synced
      ? '本地已同步。请等待 Pages 构建完成。'
      : '本地同步或草稿清理未完成。请保留本地修改，核对 Git 记录后再同步，请勿重复发布。');
    $('result').showModal();
    await goHome();
  } catch (err) {
    $('releaseInfo').textContent = '已停止操作，请核对远端记录后再重新检查发布范围。';
    throw err;
  }
});
run(refresh);
