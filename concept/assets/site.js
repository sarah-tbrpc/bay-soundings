// Bay Soundings concept: menu, filters, search, share, copy credit, subscribe mock.
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // Mobile menu
  const toggle = $('.menu-toggle');
  const nav = $('#site-nav');
  if (toggle && nav) {
    const setNav = (open) => { toggle.setAttribute('aria-expanded', String(open)); nav.classList.toggle('open', open); };
    toggle.addEventListener('click', () => setNav(toggle.getAttribute('aria-expanded') !== 'true'));
    // the panel lies over the page, so a tap outside it or Escape closes it
    document.addEventListener('click', (e) => { if (!e.target.closest('.site-header')) setNav(false); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && nav.classList.contains('open') && $('#lang-menu')?.hidden !== false) { setNav(false); toggle.focus(); }
    });
  }

  // Section page topic chips
  const chips = $$('.chip');
  const filterList = $('[data-filter-list]');
  if (chips.length && filterList) {
    const empty = filterList.parentElement.querySelector('.empty');
    const apply = (topic) => {
      chips.forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.topic === topic)));
      let shown = 0;
      $$('[data-topics]', filterList).forEach((li) => {
        const ok = !topic || li.dataset.topics.split('|').includes(topic);
        li.hidden = !ok;
        if (ok) shown++;
      });
      if (empty) empty.hidden = shown > 0;
    };
    chips.forEach((c) => c.addEventListener('click', () => apply(c.dataset.topic)));
    $$('[data-reset]').forEach((b) => b.addEventListener('click', () => apply('')));
  }

  // Events calendar: one month at a time
  const months = $$('.cal-month');
  if (months.length) {
    const title = $('.cal-title');
    const [prev, next] = $$('[data-cal]');
    let i = months.findIndex((t) => !t.hidden);
    const show = () => {
      months.forEach((t, k) => { t.hidden = k !== i; });
      title.textContent = months[i].dataset.title;
      prev.disabled = i === 0;
      next.disabled = i === months.length - 1;
    };
    [prev, next].forEach((b) => b.addEventListener('click', () => { i += Number(b.dataset.cal); show(); }));
    show();
  }

  // Language menu: drives GTranslate's hidden widget, as the tbrpc.org header does.
  // Order: GTranslate's own function, then its select, then Google's cookie and a reload.
  const langBtn = $('.lang-btn');
  const langMenu = $('#lang-menu');
  if (langBtn && langMenu) {
    const opts = $$('[data-lang]', langMenu);
    const show = (c) => {
      const pick = opts.find((a) => a.dataset.lang === c);
      if (!pick) return;
      opts.forEach((a) => a.toggleAttribute('aria-current', a === pick));
      $('.lang-name', langBtn).textContent = pick.textContent;
      $('.lang-code', langBtn).textContent = c.slice(0, 2).toUpperCase();
    };
    const setMenu = (open) => { langBtn.setAttribute('aria-expanded', String(open)); langMenu.hidden = !open; };
    const setLang = (c) => {
      const sel = $('select.gt_selector');
      if (typeof window.doGTranslate === 'function') window.doGTranslate(`en|${c}`);
      else if (sel) { sel.value = `en|${c}`; sel.dispatchEvent(new Event('change')); }
      else {
        document.cookie = c === 'en' ? 'googtrans=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/' : `googtrans=/en/${c};path=/`;
        location.reload();
      }
    };
    langBtn.addEventListener('click', () => setMenu(langMenu.hidden));
    langMenu.addEventListener('click', (e) => {
      const a = e.target.closest('[data-lang]');
      if (!a) return;
      e.preventDefault();
      show(a.dataset.lang);
      setMenu(false);
      langBtn.focus();
      setLang(a.dataset.lang);
    });
    document.addEventListener('click', (e) => { if (!e.target.closest('.lang')) setMenu(false); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !langMenu.hidden) { setMenu(false); langBtn.focus(); } });
    const saved = document.cookie.match(/(?:^|; )googtrans=\/en\/([^;]+)/);
    if (saved) show(decodeURIComponent(saved[1]));
  }

  // All-stories search
  const searchList = $('[data-search-list]');
  if (searchList) {
    const q = $('#q');
    const sec = $('#sec');
    const count = $('.result-count');
    const empty = searchList.parentElement.querySelector('.empty');
    const run = () => {
      const terms = q.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
      let shown = 0;
      $$('.list-item', searchList).forEach((li) => {
        const ok = terms.every((t) => li.dataset.search.includes(t)) && (!sec.value || li.dataset.section === sec.value);
        li.hidden = !ok;
        if (ok) shown++;
      });
      count.textContent = `${shown} ${shown === 1 ? 'story' : 'stories'}`;
      empty.hidden = shown > 0;
    };
    const params = new URLSearchParams(location.search);
    if (params.get('q')) q.value = params.get('q');
    q.addEventListener('input', run);
    sec.addEventListener('change', run);
    $$('[data-reset]').forEach((b) => b.addEventListener('click', () => { q.value = ''; sec.value = ''; run(); q.focus(); }));
    run();
  }

  // Share
  $$('[data-share]').forEach((b) => b.addEventListener('click', async () => {
    const data = { title: document.title, url: location.href };
    if (navigator.share) { try { await navigator.share(data); } catch (_) {} return; }
    await navigator.clipboard?.writeText(location.href);
    b.textContent = 'Link copied';
    setTimeout(() => { b.textContent = 'Share'; }, 2500);
  }));

  // Copy reprint credit
  $$('[data-copy]').forEach((b) => b.addEventListener('click', async () => {
    const text = document.getElementById(b.dataset.copy).textContent;
    const status = b.parentElement.querySelector('.form-status');
    try {
      await navigator.clipboard.writeText(text);
      status.textContent = 'Credit line copied.';
    } catch (_) {
      status.textContent = 'Select the credit line above and copy it.';
    }
  }));

  // Subscribe (mock)
  $$('.subscribe-form').forEach((f) => f.addEventListener('submit', (e) => {
    e.preventDefault();
    const input = f.querySelector('input[type=email]');
    const status = f.querySelector('.form-status');
    if (!input.value || !input.checkValidity()) {
      status.textContent = 'Enter an email address like name@example.com.';
      input.setAttribute('aria-invalid', 'true');
      input.focus();
      return;
    }
    input.removeAttribute('aria-invalid');
    status.textContent = 'Concept only: signup is not connected yet. On the finished site this adds you to the list.';
  }));
})();
