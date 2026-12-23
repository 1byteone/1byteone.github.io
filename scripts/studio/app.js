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
  const surfaces = document.querySelectorAll('header,main,dialog[open]:not(#preview)');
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

const shared = key => key.startsWith('shared/');
const lab = key => key.includes('/ai-lab/');
const labLabels = {experiments: '实验', research: '研究', benchmarks: '评测'};
const isAgent = key => key.startsWith('zh/blog/agent-');
const agentRecord = kind => ['routes', 'scenes'].includes(kind);
const agentTabs = ['agent', 'routes', 'scenes'];
const filters = {
  all: ['全部', () => true],
  blog: ['文章', row => row.key.includes('/blog/')],
  projects: ['项目', row => row.key.includes('/projects/')],
  labs: ['实验', row => lab(row.key)],
  resources: ['资源', row => row.kind === 'resources'],
  demos: ['Demo', row => row.kind === 'demos'],
  profile: ['个人资料', row => row.kind === 'profile'],
  navigation: ['导航', row => row.kind === 'navigation'],
  agent: ['Agent 笔记', row => isAgent(row.key)],
  routes: ['学习路线', row => row.kind === 'routes'],
  scenes: ['实战实验', row => row.kind === 'scenes'],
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
  if (language === 'en' && agentTabs.includes(tab)) tab = 'all';
  const rows = library.rows.filter(row => shared(row.key) ? language === 'zh' || !agentRecord(row.kind)
    : row.key.startsWith(language + '/'));
  const notes = rows.filter(filters.agent[1]);
  $('routePanel').hidden = tab !== 'agent';
  $('order').hidden = agentTabs.includes(tab);
  $('routeCount').textContent = notes.length + ' 篇笔记 · ' + notes.filter(r => r.agent_lab).length + ' 篇已关联实验';
  const {agent_chapter: chapters, agent_lab: labs, agent_project: projects} = library.agent;
  const chapterOrder = [...Object.keys(chapters), ''];
  const related = r => [chapters[r.agent_chapter], labs[r.agent_lab], projects[r.agent_project]];
  const titleOf = row => language === 'en' && row.title_en || row.title || row.key.split('/').at(-1);
  press('language', 'language', language);
  press('tabs', 'tab', tab);
  for (const button of $('tabs').children) {
    button.hidden = language === 'en' && agentTabs.includes(button.dataset.tab);
    button.lastChild.textContent = rows.filter(filters[button.dataset.tab][1]).length;
  }
  const terms = $('search').value.trim().toLowerCase().split(/\s+/);
  const items = rows.filter(filters[tab][1]).filter(row => {
    if (tab === 'agent') {
      const route = $('routeFilter').value;
      if (route === 'unlinked' ? row.agent_lab : route && (row.agent_chapter || 'new') !== route) return false;
    }
    const text = [row.title, row.title_en, row.key, ...row.tags, ...related(row)].join(' ').toLowerCase();
    return terms.every(term => text.includes(term));
  });
  if (tab === 'agent') items.sort((a, b) => chapterOrder.indexOf(a.agent_chapter) - chapterOrder.indexOf(b.agent_chapter)
    || a.agent_order - b.agent_order || (a.key < b.key ? -1 : 1));
  else if (tab === 'routes') items.sort((a, b) => a.weight - b.weight);
  else if (tab === 'scenes') {
    const ids = Object.keys(labs);
    items.sort((a, b) => ids.indexOf(a.tags[0]) - ids.indexOf(b.tags[0]));
  }
  else if ($('order').value === 'old') items.reverse();
  else if ($('order').value === 'title') items.sort((a, b) => titleOf(a).localeCompare(titleOf(b), language));
  const total = Math.max(1, Math.ceil(items.length / perPage));
  page = Math.min(total, Math.max(1, page));
  $('prev').disabled = page === 1;
  $('next').disabled = page === total;
  $('pages').textContent = '共 ' + items.length + ' 项　' + page + ' / ' + total;
  $('rows').replaceChildren();
  if (!items.length) $('rows').append(element('p', tab === 'drafts' && !$('search').value ? '还没有草稿。新建内容后，点击「保存草稿」留在本机。' : '没有匹配的内容，请更换搜索词或筛选条件。', 'empty'));
  for (const row of items.slice((page - 1) * perPage, page * perPage)) {
    const kind = row.kind || row.key.split('/')[1];
    const label = lab(row.key) ? labLabels[row.key.split('/')[2]] : filters[kind][0];
    const button = element('button', '', 'row');
    button.title = titleOf(row) + ' · ' + row.key;
    const name = element('span', '', 'name');
    const badge = tab === 'agent' ? (chapters[row.agent_chapter] || '待编排') + ' · ' + row.agent_order : label;
    name.append(element('span', badge, 'kind ' + (kind === 'projects' ? 'project' : kind)),
      element('strong', titleOf(row)));
    const labels = element('span', '', 'labels');
    const tags = tab === 'agent' ? related(row).slice(1) : row.tags;
    for (const tag of tags.filter(Boolean).slice(0, 3)) labels.append(element('span', tag, 'tag'));
    const draft = filters.drafts[1](row);
    const state = row.conflict ? '有冲突' : row.rev ? '本地草稿' : row.hidden ? '已隐藏' : draft ? '源稿' : '已收录';
    button.append(name, labels, element('span', state, 'state' + (row.conflict ? ' bad' : draft ? ' draft' : '')),
      element('span', row.weight ? '顺序 ' + row.weight : row.date || (row.kind === 'scenes' ? '中文' : '中英共用'), 'date'), element('span', '→', 'arrow'));
    button.onclick = () => run(() => openDoc(row.key));
    $('rows').append(button);
  }
}

async function refresh() {
  library = await api('library');
  const selectedRoute = $('routeFilter').value;
  fillChoices('routeFilter', '全部路线', {...library.agent.agent_chapter, new: '待编排', unlinked: '未关联实验'}, selectedRoute);
  $('routeFilter').onchange = filter;
  $('branch').textContent = [library.branch || library.head.slice(0, 8), library.workspace].filter(Boolean).join(' / ');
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

const fieldLabels = {
  agent_chapter: '学习路线', agent_order: '阅读顺序', agent_lab: '实战实验', agent_project: '项目案例',
  weight: '章节顺序 · 1–9999', chapter: '所属路线', intro: '导语', exercise: '动手练习',
  question: '引导问题', project: '项目署名', action: '运行按钮', takeaway: '复盘结论',
  title: '中文标题', title_en: '英文标题', type: '中文类型', type_en: '英文类型',
  description: '中文说明', description_en: '英文说明', category: '资源分类', icon: '图标',
  url: '资源网址 · HTTPS', zh: '中文名称', en: '英文名称', theme: '所属主题', target: '站内目标',
  name: '中文姓名', name_en: '英文姓名', role: '职业', role_en: '职业 · EN',
  bio: '个人简介', bio_en: '个人简介 · EN', location: '所在地', location_en: '所在地 · EN',
  skills: '技能 · 逗号分隔', email: '公开邮箱', github: 'GitHub 主页', github_label: 'GitHub 显示名称',
  draft: '从公开目录隐藏', rows: '分区顺序与名称',
};

function field(name, value, options, label = fieldLabels[name]) {
  const wrap = element('label', label);
  let input;
  if (options) {
    input = element('select');
    for (const [id, title] of Object.entries(options)) input.add(new Option(title, id));
  } else if (name.startsWith('description') || name.startsWith('bio') || ['intro', 'exercise', 'takeaway'].includes(name)) {
    input = element('textarea');
    input.rows = 3;
    input.maxLength = 2000;
  } else {
    input = element('input');
    input.type = name === 'email' ? 'email' : ['url', 'github'].includes(name) ? 'url' : 'text';
  }
  input.name = name;
  input.value = Array.isArray(value) ? value.join(', ') : value ?? '';
  wrap.append(input);
  return wrap;
}

function readGroup(node) {
  return Object.fromEntries(Array.from(node.querySelectorAll('[name]'), input =>
    [input.name, input.type === 'checkbox' ? input.checked : input.value]));
}

function recordValues() {
  if (doc.kind === 'navigation') {
    return {rows: Array.from($('navRows').children, row => ({key: row.dataset.key, ...readGroup(row)}))};
  }
  const values = readGroup($('recordFields'));
  if (doc.kind === 'routes') values.weight = Number(values.weight);
  if (doc.kind === 'profile') values.skills = values.skills.split(/[,，]/).map(x => x.trim()).filter(Boolean);
  return values;
}

function navRows(items) {
  const group = element('ol');
  group.id = 'navRows';
  const announce = element('p', '', 'hint');
  announce.setAttribute('role', 'status');
  function sync() {
    Array.from(group.children).forEach((row, i) => {
      row.querySelector('.position').textContent = String(i + 1).padStart(2, '0') + ' / ' + row.dataset.key;
      row.querySelector('.up').disabled = i === 0;
      row.querySelector('.down').disabled = i === items.length - 1;
    });
  }
  for (const item of items) {
    const row = element('li');
    row.dataset.key = item.key;
    const moves = element('div', '', 'moves');
    for (const [direction, label] of [['up', '↑ 上移'], ['down', '↓ 下移']]) {
      const button = element('button', label, direction);
      button.setAttribute('aria-label', label + ' ' + item.key);
      button.onclick = () => {
        if (direction === 'up') group.insertBefore(row, row.previousElementSibling);
        else group.insertBefore(row.nextElementSibling, row);
        sync();
        (button.disabled ? moves.querySelector(':enabled') : button).focus();
        announce.textContent = row.querySelector('[name=zh]').value + ' 已移至第 ' +
          (Array.from(group.children).indexOf(row) + 1) + ' 位';
        changed();
      };
      moves.append(button);
    }
    row.append(element('span', '', 'position mono'), field('zh', item.zh), field('en', item.en), moves);
    group.append(row);
  }
  sync();
  $('recordFields').append(group, announce);
}

function showRecord() {
  const {kind, values} = doc;
  const hints = {
    routes: '调整章节顺序、引导问题和练习。数值小的排在前面。笔记归属可在各篇文稿设置中调整。',
    scenes: '调整实验说明和所属路线。项目署名为展示文字，案例链接来自笔记。交互逻辑与实验编号保持不变。',
    resources: '中英文目录、Alxian 和 BlogGPT 资源页共用此条目。',
    demos: '填写主题首页下的相对路径，例如 playground/ 或 ?mode=agent#lab。预览时会核对双语页面和锚点。',
    profile: '这里的资料会公开展示。修改 GitHub 主页后，关联资源会同步更新。',
    navigation: '调整中英文公共目录的分区名称和顺序。分区链接保持不变，各主题的专属菜单独立维护。',
  };
  $('recordTitle').textContent = (doc.exists ? '编辑' : '新建') + filters[kind][0];
  $('recordKey').textContent = doc.path + '　/　' + doc.key.split('/').at(-1);
  $('recordHint').textContent = hints[kind];
  const fields = $('recordFields');
  fields.replaceChildren();
  const pair = (...items) => {
    const group = element('div', '', 'pair');
    group.append(...items);
    fields.append(group);
  };
  const input = (name, opts) => field(name, values[name], opts);
  if (agentRecord(kind)) {
    pair(input('title'), kind === 'routes' ? input('weight') : input('chapter', library.agent.agent_chapter));
    if (kind === 'scenes') pair(input('project'), input('action'));
    fields.append(input('question'), input('intro'), input(kind === 'routes' ? 'exercise' : 'takeaway'));
  }
  if (kind === 'navigation') navRows(values.rows);
  if (kind === 'profile') {
    for (const key of ['name', 'role', 'location', 'bio']) pair(input(key), input(key + '_en'));
    fields.append(input('skills'));
    pair(input('github'), input('email'));
  }
  if (kind === 'resources') {
    pair(input('title'), input('title_en'));
    pair(input('type'), input('type_en'));
    pair(input('description'), input('description_en'));
    const labels = {tool: '工具', ai: 'AI', frontend: '前端', 'site.svg': '网站', 'github.svg': 'GitHub',
      'vue.svg': 'Vue', 'docs.svg': '文档'};
    const choices = list => Object.fromEntries(list.map(id => [id, labels[id] || id]));
    pair(input('category', choices(library.categories)), input('icon', choices(library.icons)));
    fields.append(doc.linked ? element('p', '链接跟随个人资料中的 GitHub 主页。', 'hint') : input('url'));
  }
  if (kind === 'demos') {
    pair(input('zh'), input('en'));
    pair(input('theme', {'': '选择已注册主题', ...library.themes}), input('target'));
  }
  if ('draft' in values) {
    const wrap = element('label', '', 'check visibility');
    const hide = element('input');
    hide.type = 'checkbox';
    hide.name = 'draft';
    hide.checked = values.draft;
    wrap.append(hide, '从公开目录隐藏');
    fields.append(wrap, element('p', '隐藏后仍会提交到公开仓库。未准备公开的内容请只保存草稿。', 'hint'));
  }
  if (!doc.exists) requestAnimationFrame(() => fields.querySelector('input')?.focus());
}

const labId = () => doc.key.includes('/research/') ? 'research_id' : 'experiment_id';
function addMetric(metric) {
  const row = element('div', '', 'metric');
  const remove = element('button', '移除', 'plain danger');
  remove.onclick = () => { row.remove(); changed(); };
  row.append(field('name', metric.name, null, '指标名称'), field('value', metric.value, null, '数值'),
    field('unit', metric.unit, null, '单位'), remove);
  $('metrics').append(row);
  return row;
}
$('addMetric').onclick = () => {
  addMetric({}).querySelector('input').focus();
  changed();
};

function showDiff(changes) {
  const box = $('changes');
  box.replaceChildren();
  function pretty(key, value) {
    if (value == null) return '新增';
    if (Object.hasOwn(library.agent, key)) return library.agent[key][value] || value || '未关联';
    if (key === 'rows') return value.map(r => r.key + ' · ' + r.zh + ' / ' + r.en).join('\n');
    if (typeof value === 'boolean') return value ? '隐藏' : '显示';
    return Array.isArray(value) ? value.join('、') : value;
  }
  for (const {field, old, new: next} of changes) {
    const row = element('div');
    row.append(element('strong', fieldLabels[field] || field), element('del', pretty(field, old)),
      element('ins', pretty(field, next)));
    box.append(row);
  }
}

function fillChoices(id, empty, options, value) {
  const field = $(id);
  field.replaceChildren(new Option(empty, ''));
  for (const [key, label] of Object.entries(options)) field.add(new Option(label, key));
  if (value && !Object.hasOwn(options, value)) field.add(new Option('失效 · ' + value, value));
  field.value = value || '';
}

function positionHint() {
  const chapter = $('agent_chapter').value;
  const weight = $('agent_order').valueAsNumber;
  const notes = library.rows.filter(r => isAgent(r.key) && r.key !== doc.key && r.agent_chapter === chapter);
  const before = notes.filter(r => r.agent_order < weight || (r.agent_order === weight && r.key < doc.key));
  $('routePosition').textContent = !chapter ? '暂存于「新笔记」，按内容日期排列。' :
    !$('agent_order').checkValidity() ? '请输入 1–9999 的整数。' :
      '预计在本章第 ' + (before.length + 1) + ' / ' + (notes.length + 1) + ' 位，含本机草稿。';
}

function current() {
  const data = { key: doc.key, rev: doc.rev, base: doc.base };
  if (shared(doc.key)) return {...data, values: recordValues()};
  if (isAgent(doc.key)) {
    for (const id of Object.keys(library.agent)) data[id] = $(id).value;
    data.agent_order = $('agent_order').valueAsNumber;
  }
  data[coverField()] = coverPath;
  data.cover_alt = $('coverAlt').value;
  data.cover_credit = $('coverCredit').value;
  if (lab(doc.key)) {
    data[labId()] = $('recordId').value;
    for (const id of ['model', 'dataset', 'method']) data[id] = $(id).value;
    data.metrics = Array.from($('metrics').children, row => readGroup(row));
  }
  for (const id of inputs) data[id] = $(id).value;
  if (lab(doc.key)) data.status = $('labStatus').value;
  for (const id of lists) data[id] = $(id).value.split(/[,，]/).map(x => x.trim()).filter(Boolean);
  for (const id of flags) data[id] = $(id).checked;
  return data;
}
function status() {
  $('undoBar').hidden = !doc.undo || doc.conflict;
  $('undo').disabled = dirty;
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
  if (!shared(key)) language = key.split('/')[0];
  dirty = false;
  generation++;
  clearTimeout(renderTimer);
  $('path').textContent = key;
  $('filePath').textContent = doc.path;
  $('library').hidden = $('record').hidden = true;
  $('editor').hidden = false;
  $('notice').hidden = true;
  $('panes').hidden = $('settings').hidden = $('writeTools').hidden = $('count').hidden = shared(key);
  $('showTheme').textContent = agentRecord(doc.kind) ? '专题预览' : shared(key) ? '目录预览' : lab(key) ? '实验预览' : '主题预览';
  window.scrollTo(0, 0);
  status();
  if (shared(key)) {
    $('record').hidden = false;
    showRecord();
    return;
  }
  setCover(doc[coverField()], doc.cover_alt, doc.cover_credit);
  $('agentSettings').hidden = !isAgent(key);
  if (isAgent(key)) {
    for (const [name, options] of Object.entries(library.agent)) {
      fillChoices(name, name === 'agent_chapter' ? '新笔记 · 待编排' : '暂不关联', options, doc[name]);
    }
    $('agent_order').value = doc.agent_order;
    positionHint();
  }
  $('labSettings').hidden = !lab(key);
  $('stackSetting').hidden = key.includes('/blog/');
  $('projectSettings').hidden = !key.includes('/projects/');
  $('pickedSetting').hidden = !key.includes('/blog/');
  if (lab(key)) {
    $('recordId').value = doc[labId()];
    $('labStatus').value = doc.status;
    for (const id of ['model', 'dataset', 'method']) $(id).value = doc[id];
    $('metrics').replaceChildren();
    for (const metric of doc.metrics) addMetric(metric);
  }
  for (const id of inputs) $(id).value = doc[id];
  for (const id of lists) $(id).value = doc[id].join(', ');
  for (const id of flags) $(id).checked = doc[id];
  if (!next.exists && !next.rev && translationKey) {
    $('translationKey').value = translationKey;
    dirty = true;
  }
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
  $('kind').value = agentTabs.includes(tab) ? 'agent' : tab === 'labs' ? 'ai-lab/experiments' :
    ['projects', 'resources', 'demos'].includes(tab) ? tab : 'blog';
  $('lang').value = language;
  $('kind').onchange();
  $('slug').value = '';
  $('newDoc').showModal();
  $('slug').focus();
};
$('kind').onchange = () => {
  const both = ['resources', 'demos'].includes($('kind').value);
  const agent = $('kind').value === 'agent';
  $('lang').disabled = both || agent;
  if (agent) $('lang').value = 'zh';
  if (both || $('lang').value === 'shared') $('lang').value = both ? 'shared' : language;
  $('slug').placeholder = agent ? '例如 retry-budget' : '例如 rag-evaluation';
  $('slugLabel').textContent = agent ? '网址标识 · 自动补上 agent- 前缀' : both ? '唯一 ID' : '网址标识';
  $('newHint').textContent = '使用小写英文、数字和连字符。' + (both ? '两种语言共用一个 ID，创建后固定。' : '译文可沿用原文的网址标识。');
};
$('newForm').onsubmit = e => {
  e.preventDefault();
  const agent = $('kind').value === 'agent';
  const slug = $('slug').value;
  const key = agent ? 'zh/blog/' + (slug.startsWith('agent-') ? '' : 'agent-') + slug
    : [$('lang').value, $('kind').value, slug].join('/');
  run(async () => {
    await openDoc(key, true);
    if (agent) $('options').showModal();
  });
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
    row.key.startsWith(lang + doc.key.slice(2, doc.key.lastIndexOf('/') + 1)) && row.translationKey === doc.translationKey);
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
  if (!doc || shared(doc.key)) return;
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
mobile.onchange = () => { if (doc && !shared(doc.key)) setLayout(layout); };
function changed() {
  $('title').value = $('title').value.replace(/[\r\n]+/g, ' ');
  dirty = true;
  status();
  updatePaper();
}
$('agentSettings').oninput = () => { positionHint(); changed(); };
for (const id of [...inputs, ...lists, ...flags, 'labSettings', 'record']) $(id).oninput = changed;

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
let previewVersion = 0;
async function buildPreview() {
  const version = ++previewVersion;
  $('frame').hidden = true;
  $('frame').removeAttribute('src');
  $('theme').disabled = true;
  $('previewState').hidden = false;
  $('previewState').textContent = '正在构建隔离预览，请稍候…';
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
  const both = shared(doc.key);
  const choices = agentRecord(doc.kind) ? {zh: '中文专题'} : both ? {zh: '中文目录', en: '英文目录'} : lab(doc.key) ? {'ai-lab': 'AI Lab'} : library.themes;
  $('preview').querySelector('h2').textContent = $('showTheme').textContent;
  for (const [id, label] of Object.entries(choices)) {
    const disabled = id === 'termfolio' && doc.key.startsWith('zh/blog/');
    const option = new Option(label + (disabled ? '（中文文章需 Next.js 构建）' : ''), id);
    option.disabled = disabled;
    $('theme').add(option);
    if (!disabled && (both ? language : previous) === id) option.selected = true;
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
  $('target').textContent = 'origin/main · ' + result.head.slice(0, 8) + ' → ' + key;
  showDiff(result.changes);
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

let assets = [], coverPath = '';
const coverField = () => lab(doc.key) ? 'cover' : 'listing_image';
const sourceLabels = {kit: '备用', local: '本机', bundle: '文稿', lab: '实验'};
const thumbnail = item => '/thumb/' + item.id;

function setCover(name, alt, credit) {
  coverPath = name;
  $('coverAlt').value = alt;
  $('coverCredit').value = credit;
  $('coverButton').textContent = name ? '封面 ✓' : '封面';
  $('coverName').textContent = name || '默认封面';
  $('defaultCover').disabled = name === (doc.defaultListing || '') && !alt && !credit;
  $('coverHint').textContent = doc.defaultListing ? '案例封面只在列表中显示。恢复默认时使用案例中的实证图片。' :
    lab(doc.key) ? '用于实验列表和详情页。未指定图片时使用实验分类样式。' :
    '支持封面的主题优先使用这张图，默认读取文稿的 featured 图片。案例仅更新列表封面。';
  $('coverPreview').hidden = true;
  $('coverPreview').removeAttribute('src');
  if (name.startsWith('images/')) {
    $('coverPreview').src = '/media/' + doc.key + '/' + name;
    $('coverPreview').hidden = false;
  }
}
$('coverButton').onclick = () => run(async () => {
  $('coverPanel').showModal();
  if (!$('coverPreview').hidden) return;
  const key = doc.key;
  const items = await api('media');
  const item = items.find(i => i.refs.some(r => r.key === key && r.role === '封面' && r.draft === !!doc.rev));
  if (item && $('coverPanel').open && coverPath === doc[coverField()]) {
    $('coverPreview').src = thumbnail(item);
    $('coverPreview').hidden = false;
  }
});
$('coverAlt').oninput = $('coverCredit').oninput = changed;
$('defaultCover').onclick = () => { setCover(doc.defaultListing || '', '', ''); changed(); };
$('chooseCover').onclick = () => { $('coverPanel').close(); run(() => media()); };

function selectAsset(item) {
  selected = item;
  $('assetDetail').hidden = !item;
  if (!item) return;
  press('thumbs', 'id', item.id);
  $('assetImage').src = thumbnail(item);
  $('assetImage').alt = item.alt || item.name;
  $('assetSize').textContent = item.size.join(' × ') + ' px　' + (item.bytes / 1024).toFixed(1) + ' KB';
  $('assetSummary').textContent = item.sources.length + ' 个来源 · ' + item.refs.length + ' 处引用';
  $('assetRefs').replaceChildren(
    ...item.sources.map(s => element('li', sourceLabels[s.type] + ' · ' + s.path)),
    ...item.refs.map(r => element('li', (r.draft ? '草稿' : '源稿') + ' / ' + r.role + ' · ' + r.key +
      (r.alt ? ' · ' + r.alt : '') + (r.credit ? ' · ' + r.credit : ''))));
  $('alt').value = item.alt;
  $('credit').value = item.credit;
  $('assetActions').hidden = !doc;
  $('insert').disabled = !item.reusable;
  $('asCover').disabled = !item.reusable || item.gif;
  $('playGif').hidden = !item.gif;
  $('playGif').textContent = '播放动图';
}
$('playGif').onclick = () => {
  const play = $('assetImage').getAttribute('src') === thumbnail(selected);
  $('assetImage').src = play ? '/gif/' + selected.id : thumbnail(selected);
  $('playGif').textContent = play ? '暂停动图' : '播放动图';
};
$('media').onclose = () => $('assetImage').removeAttribute('src');
function filterAssets(prefer) {
  const query = $('assetSearch').value.trim().toLowerCase().split(/\s+/);
  const origin = $('assetSource').value;
  const usage = $('assetUse').value;
  const items = assets.filter(i => {
    if (origin && !i.sources.some(s => s.type === origin)) return false;
    if (usage && (usage === 'used') !== Boolean(i.refs.length)) return false;
    const text = [i.name, i.alt, i.credit, ...i.sources.map(s => s.path),
      ...i.refs.map(r => [r.title, r.key, r.alt, r.credit].join(' '))].join(' ').toLowerCase();
    return query.every(word => text.includes(word));
  });
  $('assetCount').textContent = items.length + ' / ' + assets.length;
  $('thumbs').replaceChildren();
  $('thumbs').scrollTop = 0;
  if (!items.length) $('thumbs').append(element('p', '没有匹配的素材，请调整筛选或上传图片。', 'hint'));
  for (const item of items) {
    const button = element('button', '', 'thumbnail');
    button.dataset.name = item.name;
    button.dataset.id = item.id;
    button.title = item.sources.map(s => s.path).join('\n');
    const img = element('img');
    img.loading = 'lazy';
    img.src = thumbnail(item);
    img.alt = item.alt || item.name;
    const label = item.alt || item.refs[0]?.title || item.name.split('/').at(-1);
    const meta = sourceLabels[item.sources[0].type] + ' · ' + (item.refs.length ? item.refs.length + ' 处引用' : '未引用');
    button.append(img, element('strong', label), element('small', meta));
    button.onclick = () => selectAsset(item);
    if (item.id === prefer) $('thumbs').prepend(button);
    else $('thumbs').append(button);
  }
  selectAsset(items.find(i => i.id === prefer) || items[0]);
}

async function media(file) {
  if (!$('media').open) $('media').showModal();
  $('file').disabled = true;
  $('file').value = '';
  $('assetSearch').value = $('assetSource').value = $('assetUse').value = '';
  $('thumbs').replaceChildren();
  $('assetCount').textContent = '正在读取素材…';
  selectAsset(null);
  assets = [];
  try {
    let id;
    if (file) {
      if (file.size > 8 * 1024 * 1024) throw new Error('图片不能超过 8 MB。');
      const url = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onerror = () => reject(new Error('无法读取文件。'));
        reader.onload = () => resolve(reader.result);
        reader.readAsDataURL(file);
      });
      id = (await api('upload', {image: url.split(',')[1]})).id;
    }
    assets = await api('media');
    filterAssets(id);
  } catch (err) {
    $('assetCount').textContent = '读取未完成';
    throw err;
  } finally {
    $('file').disabled = false;
  }
}
$('assetSearch').oninput = $('assetSource').onchange = $('assetUse').onchange = () => filterAssets();
$('assets').onclick = $('images').onclick = () => run(() => media());
$('file').onchange = e => run(() => media(e.target.files[0]));
$('saveNote').onclick = () => run(async () => {
  const note = await api('describe', {id: selected.id, revision: selected.revision,
    alt: $('alt').value, credit: $('credit').value});
  Object.assign(selected, note);
  filterAssets(selected.id);
  notice('本机说明已保存。现有文稿中的替代文字和署名保持原样。');
});
async function reuse(cover) {
  const alt = $('alt').value.trim(), credit = $('credit').value.trim();
  if (!alt) throw new Error('请填写图片替代文字。');
  const {name} = await api('reuse', {id: selected.id});
  $('media').close();
  if (cover) {
    setCover(name, alt, credit);
    changed();
    $('coverPanel').showModal();
  } else {
    const caption = credit ? ' "' + credit.replace(/[\\"]/g, '\\$&') + '"' : '';
    insert('\n\n![' + alt.replace(/[\\[\]]/g, '\\$&') + '](' + name + caption + ')\n\n');
  }
}
$('insert').onclick = () => run(() => reuse(false));
$('asCover').onclick = () => run(() => reuse(true));

let historyItem;
const historyLabels = {...fieldLabels, title: '标题', summary: '摘要', date: '日期', tags: '标签',
  role: '角色', body: '正文', featured: '首页推荐', picked: '目录精选', tech_stack: '技术栈',
  translationKey: '译文关联键', cover: '封面', listing_image: '封面', cover_alt: '替代文字',
  cover_credit: '图片来源', metrics: '评测指标', status: '状态', model: '模型', method: '方法',
  dataset: '数据集', experiment_id: '实验编号', research_id: '研究编号'};
function historyOptions() {
  const key = $('historyKey');
  key.replaceChildren();
  const q = $('historySearch').value.trim().toLowerCase();
  for (const r of library.rows) {
    if ([r.key, r.title, r.title_en].join(' ').toLowerCase().includes(q)) {
      key.add(new Option((r.title || '未命名') + ' · ' + r.key, r.key));
    }
  }
  $('findHistory').disabled = !key.value;
  resetHistory(key.value ? '选定条目后，点击「查看记录」。' : '没有匹配的条目。');
}
function resetHistory(message) {
  $('comparison').hidden = true;
  $('historyStatus').textContent = message;
  $('historyItem').textContent = '';
  $('historyDiff').replaceChildren();
  historyItem = null;
}
async function openHistory() {
  if (dirty) {
    if (!confirm('先保存本机草稿，再对比历史版本？')) return;
    await save();
  }
  $('lookup').hidden = !!doc;
  $('historySearch').value = '';
  historyOptions();
  $('history').showModal();
  if (doc) await findHistory(doc.key);
}
async function findHistory(key) {
  resetHistory('正在读取 main 的历史版本…');
  const info = await api('history', {key});
  $('historyItem').textContent = key;
  const count = info.versions.length;
  $('historyStatus').textContent = (count ? count + ' 个版本' : '暂无可用的历史版本。') +
    (info.skipped ? ' · 已跳过 ' + info.skipped + ' 条旧格式或不兼容的记录。' : '');
  if (info.conflict || (doc && (doc.base !== info.base || doc.rev !== info.rev))) {
    $('historyStatus').textContent = '源文件或草稿已更改，请先重新打开并处理冲突。';
    return;
  }
  if (!count) return;
  historyItem = {key, base: info.base, rev: info.rev};
  $('historyFrom').replaceChildren();
  $('historyTo').replaceChildren(new Option(info.rev ? '当前本机草稿' : '当前源稿', 'local'));
  for (const v of info.versions) {
    const label = v.date.slice(0, 16).replace('T', ' ') + '　' + v.sha.slice(0, 8) + '　' + v.title;
    for (const name of ['historyFrom', 'historyTo']) $(name).add(new Option(label, v.sha));
  }
  $('historyFrom').selectedIndex = !info.rev && count > 1 ? 1 : 0;
  $('comparison').hidden = false;
  await compareHistory();
}
function formatField(value) {
  if (typeof value === 'boolean') return value ? '是' : '否';
  if (Array.isArray(value)) return value.map(v => typeof v === 'object' ? JSON.stringify(v) : v).join('\n') || '空';
  return value || '空';
}
async function compareHistory() {
  const from = $('historyFrom').value, to = $('historyTo').value;
  const box = $('historyDiff');
  $('restore').disabled = true;
  box.replaceChildren();
  $('commitInfo').textContent = '− 所选版本　 /　 + 对照版本';
  let result;
  $('historyTo').disabled = $('historyFrom').disabled = true;
  try {
    result = await api('compare', {...historyItem, from, to});
  } finally {
    $('historyTo').disabled = $('historyFrom').disabled = false;
  }
  if (!result.changes.length) box.append(element('p', '两个版本的可编辑内容一致。', 'empty'));
  for (const change of result.changes) {
    const group = element('section');
    group.append(element('strong', historyLabels[change.field] || change.field));
    if (change.lines) {
      for (const line of change.lines) {
        const tag = line.startsWith('+') ? 'ins' : line.startsWith('-') ? 'del' : 'code';
        group.append(element(tag, line.replace(/\n$/, '')));
      }
    } else {
      group.append(element('del', '− ' + formatField(change.old)), element('ins', '+ ' + formatField(change.new)));
    }
    box.append(group);
  }
  box.scrollTop = 0;
  $('restore').disabled = !result.restorable || to !== 'local';
  if (to !== 'local') $('commitInfo').append('　切换到当前稿件后可恢复。');
}
$('versions').onclick = $('docHistory').onclick = () => run(openHistory);
$('historySearch').oninput = historyOptions;
$('historyKey').onchange = () => resetHistory('点击「查看记录」载入版本。');
$('findHistory').onclick = () => run(() => findHistory($('historyKey').value));
$('historyFrom').onchange = $('historyTo').onchange = () => run(compareHistory);
$('restore').onclick = () => run(async () => {
  const from = $('historyFrom').value;
  if (!confirm('将 ' + historyItem.key + ' 的 ' + from.slice(0, 8) + ' 恢复为本机草稿？现有草稿会备份，正式内容保持原样。')) return;
  const next = await api('restore', {...historyItem, from, confirm: from});
  await openDoc(next.key);
  notice('已恢复为本机草稿，请预览后再决定是否发布。');
});
$('undo').onclick = () => run(async () => {
  if (!confirm('撤回本次恢复，回到之前的草稿或源稿？')) return;
  await api('undo', {key: doc.key, base: doc.base, rev: doc.rev, confirm: doc.rev});
  await openDoc(doc.key);
  notice('已撤回恢复。');
});

run(refresh);
