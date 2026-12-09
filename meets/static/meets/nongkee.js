// ==========================================================================
// nongkee Core Client Application Script (Modals, Rooms, Friends, Profile Menu)
// ==========================================================================

const stage = document.querySelector('#stage');
const createForm = document.querySelector('#createModal');
const detail = document.querySelector('#modal');
const roomField = document.querySelector('#selectedRoom');
const launch = document.querySelector('#launchMeetBtn');
const createError = document.querySelector('#createError');
const scrim = document.querySelector('#scrim');

let lastTrigger = null;
let detailRequest = null;
let picker = null;

function getCsrfToken() {
  const match = document.cookie.match(/csrftoken=([^;]+)/);
  if (match) return match[1];
  const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
  return input ? input.value : '';
}

// --------------------------------------------------------------------------
// Modal Management (Detail & Create)
// --------------------------------------------------------------------------
function setModal(name, trigger) {
  if (stage) {
    stage.classList.toggle('open-detail', name === 'detail');
    stage.classList.toggle('open-create', name === 'create');
  }
  if (detail) detail.hidden = name !== 'detail';
  if (createForm) createForm.hidden = name !== 'create';
  if (scrim) scrim.hidden = !name;

  if (name) {
    lastTrigger = trigger || lastTrigger;
    const focusTarget = document.querySelector(name === 'create' ? '#newTitle' : '#closeDetail');
    try { focusTarget?.focus(); } catch (e) {}
  } else {
    try { lastTrigger?.focus(); } catch (e) {}
    if (new URLSearchParams(location.search).has('meet')) {
      history.replaceState(null, '', location.pathname);
    }
  }
}

// --------------------------------------------------------------------------
// Room Selection & Filter Connecting
// --------------------------------------------------------------------------
function selectRoom(room) {
  if (roomField) roomField.value = room;
  const summaryRoom = document.querySelector('#summaryRoomName');
  if (summaryRoom) summaryRoom.textContent = room || 'Belum dipilih';
  if (launch) launch.disabled = !room;
  document.querySelectorAll('#roomScrollBox [data-room]').forEach(button => {
    const selected = button.dataset.room === room;
    button.classList.toggle('selected', selected);
    button.setAttribute('aria-pressed', selected);
  });
}

function connectRoomFilters(filters, target, pickerMode = false) {
  if (!filters || !target) return null;
  let pending;
  const read = () => ({
    date: filters.querySelector('select[name="date"]')?.value || '',
    window: filters.querySelector('input[name="window"]:checked')?.value || '',
    building: filters.querySelector('input[name="building"]:checked')?.value || '',
  });

  async function refresh(preselected = '') {
    pending?.abort();
    const request = new AbortController();
    pending = request;
    const current = read();
    const query = new URLSearchParams({ ...current, picker: pickerMode ? '1' : '0' });
    if (pickerMode) {
      selectRoom('');
      const availEl = document.querySelector('#availCount');
      if (availEl) availEl.textContent = '';
    }
    target.textContent = 'Loading rooms…';
    try {
      const roomUrl = stage?.dataset?.roomOptions || '/rooms/options/';
      const response = await fetch(`${roomUrl}?${query}`, { signal: request.signal });
      if (!response.ok) throw new Error('Room lookup failed');
      const html = await response.text();
      if (request.signal.aborted) return;
      target.innerHTML = html;
      if (pickerMode) {
        const available = target.querySelector('[data-available]')?.dataset?.available;
        const availEl = document.querySelector('#availCount');
        if (availEl && available !== undefined) availEl.textContent = `${available} available`;
        if (preselected) {
          const button = [...target.querySelectorAll('[data-room]:enabled')].find(item => item.dataset.room === preselected);
          if (button) selectRoom(preselected);
        }
      }
    } catch (error) {
      if (!request.signal.aborted) {
        target.textContent = 'Couldn’t load rooms. ';
        const retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'mini-pill';
        retry.textContent = 'Retry';
        retry.addEventListener('click', () => refresh(preselected));
        target.append(retry);
      }
    }
  }

  filters.addEventListener('change', () => refresh(pickerMode ? (roomField?.value || '') : ''));
  return {
    read,
    refresh,
    set(values) {
      if (values.date && filters.querySelector('select')) {
        filters.querySelector('select').value = values.date;
      }
      filters.querySelectorAll('input[type="radio"]').forEach(input => {
        if (values[input.name] !== undefined) input.checked = input.value === values[input.name];
      });
    },
  };
}

function openCreate(trigger, slot, preselected = '') {
  if (!createForm) {
    const params = new URLSearchParams();
    params.set('create', '1');
    if (preselected) params.set('room', preselected);
    location.assign(`/?${params.toString()}`);
    return;
  }
  if (createError) createError.hidden = true;
  if (slot && picker) picker.set(slot);
  detailRequest?.abort();
  setModal('create', trigger);
  picker?.refresh(preselected);
}

// Rooms Directory & Creation Modal Init
const directory = document.querySelector('#directoryFilters');
if (directory) {
  const grid = document.querySelector('#roomsGrid');
  if (grid) {
    const filters = connectRoomFilters(directory, grid);
    filters?.refresh();
    grid.addEventListener('click', event => {
      const button = event.target.closest('[data-room-book]');
      if (button) openCreate(button, filters.read(), button.dataset.roomBook);
    });

    // Search rooms by name & filter free-only; reapplied whenever the grid reloads.
    const search = document.querySelector('#room-search');
    const onlyFree = document.querySelector('#only-free');
    const noResults = document.querySelector('#room-no-results');
    const applyRoomFilters = () => {
      const query = (search?.value || '').trim().toLowerCase();
      const freeOnly = Boolean(onlyFree?.checked);
      const cards = [...grid.querySelectorAll('[data-name]')];
      cards.forEach(card => {
        const matchQuery = !query || card.dataset.name.includes(query);
        const matchFree = !freeOnly || !card.classList.contains('busy');
        card.hidden = !(matchQuery && matchFree);
      });
      if (noResults) {
        noResults.hidden = (!query && !freeOnly) || !cards.length || cards.some(card => !card.hidden);
      }
    };
    search?.addEventListener('input', applyRoomFilters);
    onlyFree?.addEventListener('change', applyRoomFilters);
    new MutationObserver(applyRoomFilters).observe(grid, { childList: true });
  }
}

if (createForm) {
  const roomList = document.querySelector('#roomScrollBox');
  const createFilters = document.querySelector('#createFilters');
  if (createFilters && roomList) picker = connectRoomFilters(createFilters, roomList, true);
  roomList?.addEventListener('click', event => {
    const button = event.target.closest('[data-room]:enabled');
    if (button) {
      if (createError) createError.hidden = true;
      selectRoom(button.dataset.room);
    }
  });
  document.querySelector('#openCreateCard')?.addEventListener('click', event => openCreate(event.currentTarget));
  document.querySelector('#closeCreateBtn')?.addEventListener('click', () => setModal());
  createForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (launch && launch.disabled) return;
    if (launch) launch.disabled = true;
    if (createError) createError.hidden = true;
    try {
      const response = await fetch(createForm.action, {
        method: 'POST',
        body: new FormData(createForm),
        headers: { 'X-CSRFToken': getCsrfToken() },
      });
      if (response.redirected) {
        location.assign(response.url);
        return;
      }
      const result = await response.json();
      if (!response.ok) {
        if (createError) {
          createError.textContent = result.error;
          createError.hidden = false;
        }
        if (response.status === 409 && picker) await picker.refresh();
        return;
      }
      location.assign(result.url);
    } catch (error) {
      if (createError) {
        createError.textContent = 'Couldn’t start the meet. Please try again.';
        createError.hidden = false;
      }
    } finally {
      if (launch) launch.disabled = !roomField?.value;
    }
  });
}

// Meet Detail Card Clicks (Global Delegation)
document.addEventListener('click', async event => {
  const card = event.target.closest('[data-detail-url]');
  if (!card || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;

  const detailBox = document.querySelector('#detailContent');
  if (!detail || !detailBox) return;

  event.preventDefault();
  detailRequest?.abort();
  const request = new AbortController();
  detailRequest = request;
  try {
    const pageVal = stage?.dataset?.page || 'home';
    const query = new URLSearchParams({ page: pageVal });
    const response = await fetch(`${card.dataset.detailUrl}?${query}`, { signal: request.signal });
    if (!response.ok) throw new Error('Meet lookup failed');
    const html = await response.text();
    if (!request.signal.aborted) {
      detailBox.innerHTML = html;
      setModal('detail', card);
      const targetHref = card.dataset.meetHref || card.getAttribute('href');
      if (targetHref) history.replaceState(null, '', targetHref);
    }
  } catch (error) {
    if (!request.signal.aborted) {
      const fallbackHref = card.dataset.meetHref || card.getAttribute('href');
      if (fallbackHref) location.assign(fallbackHref);
    }
  }
});

document.querySelector('#closeDetail')?.addEventListener('click', event => {
  event.preventDefault();
  setModal();
});
document.querySelector('#scrim')?.addEventListener('click', () => setModal());

document.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    const modal = createForm && !createForm.hidden ? createForm : detail;
    if (modal && !modal.hidden) setModal();
  }
});

detail?.addEventListener('submit', event => {
  const prompt = event.target.dataset.confirm;
  if (prompt && !window.confirm(prompt)) event.preventDefault();
});

if (detail && !detail.hidden) setModal('detail');

// --------------------------------------------------------------------------
// Friends Page: Tabs, Search, Status Filters, Copy Handle & Ajak Nongkee
// --------------------------------------------------------------------------
function switchFriendsTab(target) {
  const tabFriendsBtn = document.querySelector('#tabFriendsBtn');
  const tabMeetsBtn = document.querySelector('#tabMeetsBtn');
  const tabFriends = document.querySelector('#tabFriends');
  const tabMeets = document.querySelector('#tabMeets');

  if (target === 'meets') {
    tabMeetsBtn?.classList.add('on');
    tabMeetsBtn?.setAttribute('aria-selected', 'true');
    tabFriendsBtn?.classList.remove('on');
    tabFriendsBtn?.setAttribute('aria-selected', 'false');
    if (tabFriends) tabFriends.hidden = true;
    if (tabMeets) tabMeets.hidden = false;
  } else {
    tabFriendsBtn?.classList.add('on');
    tabFriendsBtn?.setAttribute('aria-selected', 'true');
    tabMeetsBtn?.classList.remove('on');
    tabMeetsBtn?.setAttribute('aria-selected', 'false');
    if (tabFriends) tabFriends.hidden = false;
    if (tabMeets) tabMeets.hidden = true;
  }
}

document.querySelector('#tabFriendsBtn')?.addEventListener('click', () => switchFriendsTab('friends'));
document.querySelector('#tabMeetsBtn')?.addEventListener('click', () => switchFriendsTab('meets'));

// Friends Search & Status Filter
let activeFriendFilter = 'all';
function applyFriendFilters() {
  const q = (document.querySelector('#friendSearchInput')?.value || '').trim().toLowerCase();
  document.querySelectorAll('#friendsGrid [data-friend-state]').forEach(card => {
    const state = card.dataset.friendState || '';
    const hay = card.dataset.friendSearch || '';
    const matchState = activeFriendFilter === 'all' || state === activeFriendFilter;
    const matchQuery = !q || hay.includes(q);
    card.hidden = !(matchState && matchQuery);
  });
}

document.querySelector('#friendSearchInput')?.addEventListener('input', applyFriendFilters);
document.querySelectorAll('[data-friend-filter]').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('[data-friend-filter]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeFriendFilter = btn.dataset.friendFilter || 'all';
    applyFriendFilters();
  });
});

// Copy @username button
document.querySelector('#copyHandleBtn')?.addEventListener('click', async function() {
  const handle = this.dataset.handle || '';
  try {
    await navigator.clipboard.writeText(handle);
    const prev = this.textContent;
    this.textContent = 'Tersalin!';
    setTimeout(() => { this.textContent = prev; }, 1600);
  } catch (e) {}
});

// Global click handlers for Ajak Nongkee, copy buttons, and modal dismissal
document.addEventListener('click', async event => {
  const copyBtn = event.target.closest('[data-copy-text]');
  if (copyBtn) {
    try {
      await navigator.clipboard.writeText(copyBtn.dataset.copyText || '');
      const prev = copyBtn.textContent;
      copyBtn.textContent = 'Tersalin!';
      setTimeout(() => { copyBtn.textContent = prev; }, 1500);
    } catch (e) {}
    return;
  }
  const ajakBtn = event.target.closest('[data-invite-user]');
  if (ajakBtn) {
    const target = ajakBtn.dataset.inviteUser;
    const titleInput = document.querySelector('#newTitle');
    if (titleInput) titleInput.value = `Nongkee bareng @${target}`;
    openCreate(ajakBtn);
    return;
  }
  if (event.target.closest('#closeDetail, #closeCreateBtn')) {
    setModal();
  }
});

// --------------------------------------------------------------------------
// Topbar Profile Pop-up Dropdown Menu (View Profile, Settings, Sign out)
// --------------------------------------------------------------------------
function initProfileDropdown() {
  const btn = document.querySelector('#profileMenuBtn');
  const menu = document.querySelector('#profileDropdown');
  if (!btn || !menu) return;

  const setOpen = (open) => {
    menu.hidden = !open;
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  };

  btn.addEventListener('click', (e) => {
    e.stopPropagation();
    setOpen(menu.hidden);
  });

  document.addEventListener('click', (e) => {
    if (!menu.hidden && !e.target.closest('#profileMenuWrap')) setOpen(false);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !menu.hidden) setOpen(false);
  });
}

// Script dimuat dengan `defer`, jadi DOM sudah siap. Cukup dipanggil sekali: kalau dipanggil dua kali,
// tombol punya dua listener yang membuka lalu langsung menutup menu dalam satu klik.
initProfileDropdown();

// Language preference (default: 'en', optional 'id' in Settings)
(function initLanguage() {
  const dict = {
    en: { my_profile: 'My Profile', language: 'Language', rooms_title: 'Empty Classrooms', only_free: 'Free rooms only' },
    id: { my_profile: 'Profil Saya', language: 'Bahasa', rooms_title: 'Katalog Kelas Kosong', only_free: 'Hanya ruang kosong' }
  };
  function applyLang(lang) {
    const t = dict[lang] || dict.en;
    document.querySelectorAll('[data-i18n]').forEach(el => {
      const key = el.dataset.i18n;
      if (t[key]) el.textContent = t[key];
    });
    document.querySelectorAll('[data-lang-btn]').forEach(btn => {
      const active = btn.dataset.langBtn === lang;
      btn.style.background = active ? 'var(--brand)' : '';
      btn.style.color = active ? '#fff' : '';
    });
  }
  const saved = localStorage.getItem('nongkee_lang') || 'en';
  applyLang(saved);
  document.addEventListener('click', e => {
    const btn = e.target.closest('[data-lang-btn]');
    if (!btn) return;
    const lang = btn.dataset.langBtn;
    localStorage.setItem('nongkee_lang', lang);
    applyLang(lang);
  });
})();
