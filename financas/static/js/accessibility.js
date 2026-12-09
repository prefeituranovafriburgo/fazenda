/* Preferências locais, aplicadas antes da pintura para evitar flashes de tema. */
(() => {
  'use strict';
  const root = document.documentElement;
  const storageKey = 'fazenda-accessibility-v1';
  const defaults = { theme: 'system', size: 100, contrast: false, links: false, spacing: false, font: false, motion: false };
  const dark = window.matchMedia('(prefers-color-scheme: dark)');
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const normalize = value => {
    const source = value && typeof value === 'object' ? value : {};
    const clean = { ...defaults };
    if (['light', 'dark', 'system'].includes(source.theme)) clean.theme = source.theme;
    if ([100, 125, 150, 175, 200].includes(source.size)) clean.size = source.size;
    ['contrast', 'links', 'spacing', 'font', 'motion'].forEach(key => { clean[key] = source[key] === true; });
    return clean;
  };
  let preferences = { ...defaults };
  let storageAvailable = true;
  try { preferences = normalize(JSON.parse(localStorage.getItem(storageKey))); } catch { storageAvailable = false; }
  const effectiveMotion = () => preferences.motion || motion.matches;
  const apply = () => {
    root.dataset.theme = preferences.theme === 'system' ? (dark.matches ? 'dark' : 'light') : preferences.theme;
    root.dataset.bsTheme = root.dataset.theme;
    root.dataset.themePreference = preferences.theme;
    root.style.fontSize = `${preferences.size}%`;
    root.dataset.largeText = String(preferences.size >= 150);
    root.dataset.contrast = preferences.contrast ? 'high' : 'normal';
    root.dataset.links = String(preferences.links);
    root.dataset.spacing = String(preferences.spacing);
    root.dataset.readableFont = String(preferences.font);
    root.dataset.reducedMotion = String(effectiveMotion());
    root.classList.add('js-ready');
    document.dispatchEvent(new CustomEvent('portal:preferenceschange', { detail: { ...preferences, reduceMotion: effectiveMotion() } }));
  };
  apply();
  dark.addEventListener('change', () => { if (preferences.theme === 'system') apply(); });
  motion.addEventListener('change', apply);
  document.addEventListener('DOMContentLoaded', () => {
    const panel = document.getElementById('accessibility-panel');
    const status = document.getElementById('accessibility-status');
    // Mantém a sequência de Tab dentro da janela, inclusive nas extremidades.
    document.querySelectorAll('dialog').forEach(dialog => dialog.addEventListener('keydown', event => {
      if (event.key !== 'Tab') return;
      const controls = [...dialog.querySelectorAll('a[href],button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex="0"]')].filter(control => control.getClientRects().length && !control.closest('[hidden],[inert]'));
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (!first) { event.preventDefault(); return; }
      if (event.shiftKey && (document.activeElement === first || !controls.includes(document.activeElement))) {
        event.preventDefault(); last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault(); first.focus();
      }
    }));
    let opener;
    let announcement;
    const announce = message => {
      clearTimeout(announcement);
      status.textContent = '';
      announcement = setTimeout(() => { status.textContent = message; }, 50);
    };
    const sync = () => {
      panel.querySelectorAll('[name="portal-theme"]').forEach(input => { input.checked = input.value === preferences.theme; });
      panel.querySelectorAll('[data-preference]').forEach(input => { input.checked = preferences[input.dataset.preference]; });
      document.getElementById('a11y-text-size').textContent = `${preferences.size}%`;
      panel.querySelector('[data-text-size="-25"]').disabled = preferences.size <= 100;
      panel.querySelector('[data-text-size="25"]').disabled = preferences.size >= 200;
      const names = { system: 'Automático', light: 'Claro', dark: 'Escuro' };
      const icons = { system: 'fa-circle-half-stroke', light: 'fa-sun', dark: 'fa-moon' };
      document.querySelectorAll('[data-theme-cycle]').forEach(button => {
        button.setAttribute('aria-label', `Tema: ${names[preferences.theme]}. Alterar tema`);
        button.querySelector('[data-theme-label]').textContent = names[preferences.theme];
        button.querySelector('[data-theme-icon]').className = `fa-solid ${icons[preferences.theme]}`;
      });
      document.getElementById('a11y-storage-note').textContent = storageAvailable ? 'Suas preferências ficam salvas apenas neste navegador.' : 'O armazenamento está indisponível. Os ajustes valem para esta página.';
      document.querySelector('meta[name="theme-color"]')?.setAttribute('content', root.dataset.theme === 'dark' ? '#0d1825' : '#004c99');
    };
    const save = message => {
      try { localStorage.setItem(storageKey, JSON.stringify(preferences)); storageAvailable = true; } catch { storageAvailable = false; }
      apply();
      sync();
      if (message) announce(message);
    };
    document.querySelectorAll('[data-a11y-open]').forEach(control => control.addEventListener('click', event => {
      if (typeof panel.showModal !== 'function') return;
      event.preventDefault();
      opener = control;
      sync();
      panel.showModal();
      document.body.classList.add('a11y-open');
      document.getElementById('a11y-title').focus();
    }));
    panel.querySelector('[data-a11y-close]').addEventListener('click', () => panel.close());
    panel.addEventListener('close', () => {
      document.body.classList.remove('a11y-open');
      opener?.focus();
    });
    panel.addEventListener('click', event => {
      const bounds = panel.getBoundingClientRect();
      if (event.target === panel && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) panel.close();
    });
    panel.querySelectorAll('[name="portal-theme"]').forEach(input => input.addEventListener('change', () => {
      preferences.theme = input.value;
      save(`Tema ${input.value === 'system' ? 'automático' : input.value === 'dark' ? 'escuro' : 'claro'} ativado.`);
    }));
    panel.querySelectorAll('[data-preference]').forEach(input => input.addEventListener('change', () => {
      preferences[input.dataset.preference] = input.checked;
      save();
    }));
    panel.querySelectorAll('[data-text-size]').forEach(button => button.addEventListener('click', () => {
      preferences.size = Math.min(200, Math.max(100, preferences.size + Number(button.dataset.textSize)));
      save(); // O output anuncia o novo valor, sem duplicar a leitura.
    }));
    panel.querySelector('[data-a11y-reset]').addEventListener('click', () => {
      preferences = { ...defaults };
      save('Preferências restauradas. Tema automático e texto em 100%.');
    });
    document.querySelectorAll('[data-theme-cycle]').forEach(button => button.addEventListener('click', () => {
      const themes = ['system', 'light', 'dark'];
      preferences.theme = themes[(themes.indexOf(preferences.theme) + 1) % themes.length];
      save(`Tema ${preferences.theme === 'system' ? 'automático' : preferences.theme === 'dark' ? 'escuro' : 'claro'} ativado.`);
    }));
    window.addEventListener('storage', event => {
      if (event.key !== storageKey && event.key !== null) return;
      try { preferences = normalize(JSON.parse(event.newValue)); } catch { preferences = { ...defaults }; }
      apply(); sync();
    });
    document.addEventListener('portal:preferenceschange', sync);
    sync();

    const guideLinks = [...document.querySelectorAll('.accessibility-toc a[href^="#"]')];
    if (guideLinks.length) {
      const headings = guideLinks.map(link => document.querySelector(link.getAttribute('href')));
      let scheduled = false;
      const highlightSection = () => {
        scheduled = false;
        const header = document.querySelector('.portal-header');
        const limit = Math.max(innerHeight * .35, (header?.getBoundingClientRect().bottom || 0) + 48);
        let active = 0;
        headings.forEach((heading, index) => {
          if (heading && heading.getBoundingClientRect().top <= limit) active = index;
        });
        guideLinks.forEach((link, index) => {
          if (index === active) link.setAttribute('aria-current', 'location');
          else link.removeAttribute('aria-current');
        });
      };
      const scheduleHighlight = () => {
        if (!scheduled) { scheduled = true; requestAnimationFrame(highlightSection); }
      };
      window.addEventListener('scroll', scheduleHighlight, { passive: true });
      window.addEventListener('resize', scheduleHighlight);
      document.addEventListener('portal:preferenceschange', scheduleHighlight);
      highlightSection();
    }

    // O salto para o menu também funciona quando a navegação móvel está fechada.
    document.querySelectorAll('.skip-link').forEach(link => link.addEventListener('click', event => {
      const target = document.querySelector(link.getAttribute('href'));
      if (!target) return;
      event.preventDefault();
      if (target.id === 'portal-navigation') {
        target.classList.add('is-open');
        const toggle = document.querySelector('[data-menu-toggle]');
        toggle.setAttribute('aria-expanded', 'true');
        toggle.setAttribute('aria-label', 'Fechar menu de navegação');
      }
      target.focus();
      target.scrollIntoView({ block: 'start', behavior: 'instant' });
    }));
    document.querySelectorAll('a[target="_blank"]').forEach(link => {
      if (/nova (aba|guia)/i.test(`${link.textContent} ${link.getAttribute('aria-label') || ''}`)) return;
      if (link.hasAttribute('aria-label')) {
        link.setAttribute('aria-label', `${link.getAttribute('aria-label')} (abre em nova aba)`);
      } else {
        const hint = document.createElement('span');
        hint.className = 'visually-hidden';
        hint.textContent = ' (abre em nova aba)';
        link.append(hint);
      }
    });
  });
})();
