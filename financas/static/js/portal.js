/* Interações de apresentação do portal. Os serviços e as APIs permanecem os mesmos. */
(() => {
  'use strict';

  const menuButton = document.querySelector('[data-menu-toggle]');
  const navigation = document.getElementById('portal-navigation');
  const closeMenu = () => {
    navigation?.classList.remove('is-open');
    menuButton?.setAttribute('aria-expanded', 'false');
    menuButton?.setAttribute('aria-label', 'Abrir menu de navegação');
  };
  menuButton?.addEventListener('click', () => {
    const open = menuButton.getAttribute('aria-expanded') !== 'true';
    menuButton.setAttribute('aria-expanded', String(open));
    menuButton.setAttribute('aria-label', open ? 'Fechar menu de navegação' : 'Abrir menu de navegação');
    navigation.classList.toggle('is-open', open);
  });
  navigation?.querySelectorAll('a').forEach(link => link.addEventListener('click', closeMenu));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menuButton?.getAttribute('aria-expanded') === 'true') {
      closeMenu();
      menuButton.focus();
    }
  });
  document.querySelectorAll('[data-dismiss-message]').forEach(button => {
    button.addEventListener('click', () => button.closest('.alert').remove());
  });

  const dialog = document.getElementById('tributosModal');
  document.querySelectorAll('[data-open-tributos]').forEach(button => {
    button.addEventListener('click', () => {
      dialog.showModal();
      document.body.classList.add('dialog-open');
    });
  });
  dialog?.querySelector('[data-close-tributos]').addEventListener('click', () => dialog.close());
  dialog?.addEventListener('close', () => document.body.classList.remove('dialog-open'));
  dialog?.addEventListener('click', event => {
    const bounds = dialog.getBoundingClientRect();
    if (event.target === dialog && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) dialog.close();
  });

  const formButtons = [...document.querySelectorAll('[data-form-toggle]')];
  formButtons.forEach(button => {
    button.addEventListener('keydown', event => {
      const index = formButtons.indexOf(button);
      let target;
      if (event.key === 'ArrowDown') target = (index + 1) % formButtons.length;
      if (event.key === 'ArrowUp') target = (index - 1 + formButtons.length) % formButtons.length;
      if (event.key === 'Home') target = 0;
      if (event.key === 'End') target = formButtons.length - 1;
      if (target !== undefined) { event.preventDefault(); formButtons[target].focus(); }
    });
    button.addEventListener('click', () => {
      const open = button.getAttribute('aria-expanded') !== 'true';
      formButtons.forEach(other => {
        const expanded = other === button && open;
        other.setAttribute('aria-expanded', String(expanded));
        document.getElementById(other.getAttribute('aria-controls')).hidden = !expanded;
      });
    });
  });

  const carousel = document.querySelector('.news-carousel');
  if (carousel) {
    const slides = [...carousel.querySelectorAll('.carousel-slide')];
    const track = carousel.querySelector('.carousel-track');
    const dots = carousel.querySelector('.carousel-progress');
    const pause = carousel.querySelector('[data-carousel-pause]');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let index = 0;
    let interval;
    const motionIsReduced = () => reducedMotion.matches || document.documentElement.dataset.reducedMotion === 'true';
    let paused = motionIsReduced();
    let motionPaused = motionIsReduced();
    const show = next => {
      index = (next + slides.length) % slides.length;
      track.style.transform = `translateX(-${index * 100}%)`;
      slides.forEach((slide, number) => {
        slide.setAttribute('aria-hidden', String(number !== index));
        slide.inert = number !== index;
        slide.tabIndex = number === index ? 0 : -1;
        dots.children[number]?.setAttribute('aria-current', String(number === index));
      });
    };
    const stop = () => window.clearInterval(interval);
    const start = () => {
      stop();
      if (!paused && !motionIsReduced() && slides.length > 1 && !document.hidden && !carousel.matches(':hover') && !carousel.contains(document.activeElement)) interval = window.setInterval(() => show(index + 1), 5000);
    };
    const updatePause = () => {
      pause.setAttribute('aria-pressed', String(paused));
      pause.setAttribute('aria-label', paused ? 'Reproduzir destaques' : 'Pausar destaques');
      pause.querySelector('i').className = paused ? 'fa-solid fa-play' : 'fa-solid fa-pause';
    };
    slides.forEach((slide, number) => {
      const dot = document.createElement('button');
      dot.type = 'button';
      dot.setAttribute('aria-label', `Ver destaque ${number + 1}`);
      dot.addEventListener('click', () => { show(number); start(); });
      dots.append(dot);
    });
    carousel.querySelector('[data-carousel-next]').addEventListener('click', () => { show(index + 1); start(); });
    carousel.querySelector('[data-carousel-prev]').addEventListener('click', () => { show(index - 1); start(); });
    pause.addEventListener('click', () => {
      if (motionIsReduced()) return;
      paused = !paused; updatePause(); start();
    });
    carousel.addEventListener('mouseenter', stop);
    carousel.addEventListener('mouseleave', start);
    carousel.addEventListener('focusin', stop);
    carousel.addEventListener('focusout', event => { if (!carousel.contains(event.relatedTarget)) start(); });
    carousel.addEventListener('keydown', event => {
      if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
        event.preventDefault();
        show(index + (event.key === 'ArrowRight' ? 1 : -1));
        // A focused slide must remain visible after keyboard navigation.
        if (slides.includes(event.target)) slides[index].focus();
      }
    });
    const updateMotion = () => {
      const reduce = motionIsReduced();
      if (reduce) { paused = true; motionPaused = true; }
      else if (motionPaused) { paused = false; motionPaused = false; }
      pause.disabled = reduce;
      updatePause();
      if (reduce) pause.setAttribute('aria-label', 'Movimento reduzido: destaques automáticos pausados');
      start();
    };
    document.addEventListener('portal:preferenceschange', updateMotion);
    reducedMotion.addEventListener('change', updateMotion);
    document.addEventListener('visibilitychange', start);
    if (slides.length === 1) { carousel.querySelector('.carousel-controls').hidden = true; dots.hidden = true; }
    show(0);
    updateMotion();
  }

  const agenda = document.getElementById('agenda');
  if (!agenda) return;
  const grid = document.getElementById('calendar-grid');
  const container = document.getElementById('agenda-container');
  const title = document.getElementById('agenda-titulo');
  const emptyTemplate = document.getElementById('agenda-empty-template');
  const itemTemplate = document.getElementById('agenda-item-template');
  const count = document.getElementById('agenda-count');
  const previous = document.getElementById('btn-mes-anterior');
  const next = document.getElementById('btn-mes-proximo');
  const monthTitle = document.getElementById('cal-titulo');
  let month = Number(agenda.dataset.month);
  let year = Number(agenda.dataset.year);
  let selected = agenda.dataset.selectedDate;
  let agendaController;
  const dateLabel = date => new Date(`${date}T12:00:00`).toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', year: 'numeric' });
  const requestJSON = async (path, params, signal) => {
    const url = new URL(path, window.location.origin);
    Object.entries(params).forEach(([key, value]) => url.searchParams.set(key, value));
    const response = await fetch(url, { signal, headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error('Não foi possível consultar a agenda.');
    return response.json();
  };
  const loadAgenda = async date => {
    agendaController?.abort();
    agendaController = new AbortController();
    selected = date;
    grid.querySelectorAll('.dia').forEach(day => {
      const active = day.dataset.date === date;
      day.classList.toggle('active', active);
      day.setAttribute('aria-pressed', String(active));
      day.tabIndex = active ? 0 : -1;
    });
    container.closest('.agenda-info').setAttribute('aria-busy', 'true');
    title.textContent = dateLabel(date);
    count.hidden = true;
    container.textContent = 'Consultando a agenda…';
    try {
      const records = await requestJSON(agenda.dataset.agendaApi, { data: date }, agendaController.signal);
      if (!Array.isArray(records)) throw new Error('Resposta inválida.');
      count.textContent = `${records.length} ${records.length === 1 ? 'obrigação' : 'obrigações'}`;
      count.hidden = !records.length;
      container.closest('.agenda-info').classList.toggle('has-events', records.length > 0);
      container.replaceChildren();
      if (!records.length) {
        container.append(emptyTemplate.content.cloneNode(true));
      }
      records.forEach(item => {
        const article = itemTemplate.content.cloneNode(true);
        article.querySelector('.agenda-item-title').textContent = item.titulo;
        const details = article.querySelector('.agenda-details');
        String(item.descricao || '').split(/\r?\n/).forEach(line => {
          const text = line.replace(/^\s*[-•]\s+/, '').trim();
          if (!text) return;
          const detail = document.createElement('li');
          detail.textContent = text;
          details.append(detail);
        });
        container.append(article);
      });
    } catch (error) {
      if (error.name === 'AbortError') return;
      container.textContent = 'Não foi possível consultar a agenda. Selecione a data para tentar novamente.';
    } finally {
      if (selected === date) container.closest('.agenda-info').removeAttribute('aria-busy');
    }
  };
  grid.addEventListener('click', event => {
    const day = event.target.closest('[data-date]');
    if (day) loadAgenda(day.dataset.date);
  });
  const loadMonth = async (offset, focusDay = null) => {
    const target = new Date(year, month - 1 + offset, 1);
    previous.disabled = next.disabled = true;
    grid.setAttribute('aria-busy', 'true');
    try {
      const data = await requestJSON(agenda.dataset.calendarApi, { mes: target.getMonth() + 1, ano: target.getFullYear() });
      month = Number(data.mes);
      year = Number(data.ano);
      monthTitle.textContent = `${data.mes_nome} de ${year}`;
      grid.querySelectorAll(':scope > :not(.calendar-weekday)').forEach(day => day.remove());
      const datesWithEvents = (data.dias_com_obrigacao || []).map(Number);
      data.dias_mes.forEach(day => {
        if (!day) {
          const blank = document.createElement('span');
          blank.setAttribute('aria-hidden', 'true');
          grid.append(blank);
          return;
        }
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'dia';
        button.textContent = day;
        button.dataset.date = `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
        const hasEvent = datesWithEvents.includes(day);
        const today = Number(data.dia_hoje) === day;
        button.classList.toggle('tem-obrigacao', hasEvent);
        button.classList.toggle('hoje', today);
        button.classList.toggle('active', selected === button.dataset.date);
        button.setAttribute('aria-pressed', String(selected === button.dataset.date));
        button.tabIndex = -1;
        button.setAttribute('aria-label', `${day} de ${data.mes_nome} de ${year}${hasEvent ? ', com obrigação tributária' : ''}`);
        if (today) button.setAttribute('aria-current', 'date');
        grid.append(button);
      });
      const days = [...grid.querySelectorAll('.dia')];
      const dayToFocus = focusDay === null ? (days.find(day => day.dataset.date === selected) || days.find(day => day.classList.contains('hoje')) || days[0]) : days[Math.min(focusDay, days.length) - 1];
      if (dayToFocus) {
        dayToFocus.tabIndex = 0;
        if (focusDay !== null) dayToFocus.focus();
      }
    } catch {
      title.textContent = 'Não foi possível carregar o mês.';
      container.textContent = 'Use as setas do calendário para tentar novamente.';
    } finally {
      previous.disabled = next.disabled = false;
      grid.removeAttribute('aria-busy');
    }
  };
  previous.addEventListener('click', () => loadMonth(-1));
  next.addEventListener('click', () => loadMonth(1));
  grid.addEventListener('keydown', event => {
    const current = event.target.closest('.dia');
    if (!current) return;
    const days = [...grid.querySelectorAll('.dia')];
    const index = days.indexOf(current);
    const weekday = new Date(`${current.dataset.date}T12:00:00`).getDay();
    const offsets = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -weekday, End: 6 - weekday };
    if (event.key in offsets) {
      event.preventDefault();
      const target = days[Math.max(0, Math.min(days.length - 1, index + offsets[event.key]))];
      days.forEach(day => { day.tabIndex = day === target ? 0 : -1; });
      target.focus();
    } else if (event.key === 'PageUp' || event.key === 'PageDown') {
      event.preventDefault();
      if (!previous.disabled) loadMonth(event.key === 'PageUp' ? -1 : 1, index + 1);
    }
  });
  loadAgenda(selected);
})();
