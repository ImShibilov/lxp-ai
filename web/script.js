// ============================================================
// LXP AI — логика интерфейса (чистый JavaScript)
// Разделы: INIT, SIDEBAR TOGGLE, CATEGORIES, THEME, SETTINGS,
//          RIPPLE, CHAT LOGIC, TEXTAREA, HOTKEYS
// ============================================================

// INIT: ссылки на элементы и состояние
const $ = (id) => document.getElementById(id);
const el = {
  sidebar: $('sidebar'), scrim: $('scrim'), toggle: $('libToggle'),
  log: $('chatLog'), input: $('input'), send: $('sendBtn'),
  logo: $('logo'), typing: $('typingBar'), empty: $('empty'),
};
let isBusy = false; // true, пока AI «печатает»
let conversation = []; // история текущего диалога в памяти страницы

// Задержка для каскадного появления элементов библиотеки (используется в CSS как --i)
document.querySelectorAll('.stagger').forEach((node, i) => node.style.setProperty('--i', i));

// SIDEBAR TOGGLE: открытие и закрытие библиотеки
function toggleSidebar(force) {
  const open = force ?? !el.sidebar.classList.contains('open');
  el.sidebar.classList.toggle('open', open);
  el.scrim.classList.toggle('show', open);
  el.toggle.setAttribute('aria-expanded', open);
  el.sidebar.setAttribute('aria-hidden', !open);
}
el.toggle.addEventListener('click', () => toggleSidebar());
el.scrim.addEventListener('click', () => toggleSidebar(false));

// CATEGORIES: сворачивание и раскрытие категорий
document.querySelectorAll('.cat__head').forEach((head) => {
  head.addEventListener('click', () => {
    const open = head.parentElement.classList.toggle('open');
    head.setAttribute('aria-expanded', open);
  });
});

// Пункты библиотеки подставляют запрос в поле ввода
document.querySelectorAll('.item').forEach((btn) => {
  btn.addEventListener('click', () => {
    toggleSidebar(false);
    el.input.value = `Покажи материалы из раздела «${btn.dataset.topic}»`;
    onInput();
    el.input.focus();
  });
});

// THEME: светлая и тёмная темы (фиолетовая гамма), выбор запоминается
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  document.querySelectorAll('[data-theme-set]').forEach((b) =>
    b.classList.toggle('active', b.dataset.themeSet === theme));
  try { localStorage.setItem('lxp-theme', theme); } catch (e) {}
}
let savedTheme = 'light';
try { savedTheme = localStorage.getItem('lxp-theme') || 'light'; } catch (e) {}
applyTheme(savedTheme);
// Смена темы с круговым «растеканием» от места клика (если браузер поддерживает)
function switchTheme(theme, x, y) {
  const motionOff = document.body.classList.contains('no-motion');
  if (!document.startViewTransition || motionOff || document.documentElement.dataset.theme === theme) return applyTheme(theme);
  const t = document.startViewTransition(() => applyTheme(theme));
  t.ready.then(() => {
    const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    document.documentElement.animate(
      { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`] },
      { duration: 650, easing: 'cubic-bezier(.4, 0, .2, 1)', pseudoElement: '::view-transition-new(root)' }
    );
  });
}
document.querySelectorAll('[data-theme-set]').forEach((b) =>
  b.addEventListener('click', (e) => switchTheme(b.dataset.themeSet, e.clientX, e.clientY)));

// SETTINGS: выключатель анимаций
$('motionSwitch').addEventListener('change', (e) =>
  document.body.classList.toggle('no-motion', !e.target.checked));

// RIPPLE: волна от точки нажатия на кнопках и пунктах меню
document.addEventListener('pointerdown', (e) => {
  const t = e.target.closest('.item, .seg__btn, .cat__head, .send, .switch');
  if (!t) return;
  const r = t.getBoundingClientRect();
  const s = Math.max(r.width, r.height) * 2;
  const d = document.createElement('span');
  d.className = 'ripple';
  d.style.cssText = `width:${s}px;height:${s}px;left:${e.clientX - r.left - s / 2}px;top:${e.clientY - r.top - s / 2}px`;
  t.append(d);
  d.addEventListener('animationend', () => d.remove());
});

// CHAT LOGIC: реальные запросы к локальному FastAPI backend

const timeNow = () => new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });

function scrollToBottom() { el.log.scrollTop = el.log.scrollHeight; } // авто-скролл

// Добавляет сообщение в стиле Discord; роль: 'user' или 'ai'
function addMessage(role, text, sources = []) {
  if (el.empty) {
    el.empty.remove();
    el.empty = null;
    const d = document.createElement('div');
    d.className = 'divider';
    d.textContent = new Date().toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' });
    el.log.append(d);
  }
  const row = document.createElement('div');
  row.className = `msg msg--${role}`;
  row.innerHTML = '<div class="msg__avatar"></div><div><div class="msg__meta"><span class="msg__name"></span><span class="msg__time"></span></div><div class="msg__text"></div><div class="msg__sources"></div></div>';
  row.querySelector('.msg__avatar').textContent = role === 'user' ? 'Вы' : 'AI';
  row.querySelector('.msg__name').textContent = role === 'user' ? 'Вы' : 'LXP AI';
  row.querySelector('.msg__time').textContent = timeNow();
  const box = row.querySelector('.msg__text');
  box.textContent = text; // Never render model output as HTML.
  const sourceBox = row.querySelector('.msg__sources');
  for (const source of sources) {
    if (!source || typeof source.title !== 'string') continue;
    const item = document.createElement('div');
    item.className = 'source-item';
    const label = document.createElement('span');
    label.textContent = `[${source.label || source.type || 'Источник'}] `;
    item.append(label);
    if (typeof source.url === 'string' && /^https?:\/\//i.test(source.url)) {
      const link = document.createElement('a');
      link.href = source.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = source.title;
      item.append(link);
    } else {
      const title = document.createElement('span');
      title.textContent = source.title;
      item.append(title);
    }
    sourceBox.append(item);
  }
  el.log.append(row);
  scrollToBottom();
}

async function sendMessage(text) {
  text = text.trim();
  if (!text || isBusy) return;
  const historyForRequest = conversation.slice(-12);
  conversation.push({ role: 'user', content: text });
  addMessage('user', text);
  el.input.value = '';
  onInput();
  isBusy = true;
  el.send.disabled = true;
  el.logo.classList.add('loading');
  el.typing.classList.add('active');
  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: text, history: historyForRequest }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || `Ошибка сервера (${response.status})`);
    }
    const answer = data.answer || 'Сервер не вернул текст ответа.';
    conversation.push({ role: 'assistant', content: answer });
    conversation = conversation.slice(-12);
    addMessage('ai', answer, data.sources || []);
  } catch (error) {
    const message = `Не удалось получить ответ: ${error.message}. Проверьте, запущены ли сервер LXP AI и Ollama.`;
    conversation.push({ role: 'assistant', content: message });
    conversation = conversation.slice(-12);
    addMessage('ai', message);
  } finally {
    el.typing.classList.remove('active');
    el.logo.classList.remove('loading');
    el.send.disabled = false;
    isBusy = false;
    el.input.focus();
  }
}

el.send.addEventListener('click', () => sendMessage(el.input.value));

// TEXTAREA: авторасширение (высота считается по скрытой копии — переход плавный)
function autoResize() {
  const ghost = el.input.cloneNode();
  ghost.style.cssText = `position:absolute;visibility:hidden;height:0;transition:none;width:${el.input.offsetWidth}px`;
  ghost.value = el.input.value;
  document.body.append(ghost);
  const h = Math.min(Math.max(ghost.scrollHeight, 44), 180);
  ghost.remove();
  el.input.style.height = h + 'px';
}
function onInput() {
  autoResize();
  // Кнопка отправки плавно появляется, когда в поле есть текст
  el.send.classList.toggle('visible', !!el.input.value.trim());
}
el.input.addEventListener('input', onInput);
el.input.addEventListener('keydown', (e) => {
  // Enter — отправить, Shift+Enter — новая строка
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    sendMessage(el.input.value);
  }
});

// HOTKEYS: Ctrl+B — библиотека, Esc — закрыть
document.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') {
    e.preventDefault();
    toggleSidebar();
  } else if (e.key === 'Escape') {
    toggleSidebar(false);
  }
});
