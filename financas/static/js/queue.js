/* A fila atualiza apenas o resultado, preservando foco e preferências de leitura. */
(() => {
  'use strict';
  const panel = document.getElementById('queue-live-panel');
  const pause = document.querySelector('[data-queue-pause]');
  const status = document.getElementById('queue-update-status');
  const announcement = document.getElementById('queue-announcement');
  if (!panel || !pause) return;
  let paused = false;
  let timer;
  let controller;
  let revision = 0;
  const summary = element => [element.querySelector('.queue-status')?.textContent, element.querySelector('.queue-position')?.textContent, element.querySelector('.last-called')?.textContent, element.querySelector('.queue-error')?.textContent].filter(Boolean).join(' ').replace(/\s+/g, ' ').trim();
  let previous = summary(panel);
  const schedule = () => {
    clearTimeout(timer);
    if (!paused && !document.hidden) timer = setTimeout(update, 5000);
  };
  const update = async () => {
    const request = ++revision;
    controller?.abort();
    controller = new AbortController();
    const currentController = controller;
    let timedOut = false;
    const deadline = setTimeout(() => { timedOut = true; currentController.abort(); }, 15000);
    panel.setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(location.href, { cache: 'no-store', signal: currentController.signal, headers: { 'X-Requested-With': 'XMLHttpRequest' } });
      if (!response.ok) throw new Error('Falha na consulta');
      const next = new DOMParser().parseFromString(await response.text(), 'text/html').getElementById('queue-live-panel');
      if (!next) throw new Error('Resultado indisponível');
      if (paused || document.hidden || request !== revision) return;
      next.querySelectorAll('[role="alert"]').forEach(alert => alert.removeAttribute('role'));
      if (panel.innerHTML !== next.innerHTML) panel.replaceChildren(...next.childNodes);
      const current = summary(panel);
      if (current !== previous) { announcement.textContent = current; previous = current; }
      status.textContent = 'Atualizações automáticas a cada 5 segundos.';
    } catch (error) {
      if (request === revision && !paused && (error.name !== 'AbortError' || timedOut)) status.textContent = 'Não foi possível atualizar a fila. Tentaremos novamente automaticamente.';
    } finally {
      clearTimeout(deadline);
      if (request === revision) { panel.setAttribute('aria-busy', 'false'); schedule(); }
    }
  };
  pause.addEventListener('click', () => {
    paused = !paused;
    revision++;
    controller?.abort();
    panel.setAttribute('aria-busy', 'false');
    pause.setAttribute('aria-pressed', String(paused));
    pause.textContent = paused ? 'Retomar atualizações' : 'Pausar atualizações';
    status.textContent = paused ? 'Atualizações pausadas. Retome para consultar sua posição atual.' : 'Atualizações retomadas.';
    if (paused) clearTimeout(timer); else update();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { revision++; clearTimeout(timer); controller?.abort(); panel.setAttribute('aria-busy', 'false'); }
    else if (!paused) update();
  });
  schedule();
})();
