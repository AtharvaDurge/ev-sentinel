(() => {
  const byId = id => document.getElementById(id);
  const sections = ['forecast', 'fault', 'activity', 'details'];
  const menu = byId('choose');
  const hero = document.querySelector('.hero');
  const back = byId('dashboard-back');

  function showView() {
    const route = location.hash.slice(1);
    const selected = sections.includes(route) ? route : '';
    hero.hidden = Boolean(selected);
    menu.hidden = Boolean(selected);
    back.hidden = !selected;
    for (const id of sections) byId(id).hidden = id !== selected;
    window.scrollTo({ top: 0, behavior: 'instant' });
    if (selected) {
      byId(selected).querySelector('h2').focus({ preventScroll: true });
    } else {
      menu.querySelector('.choice').focus({ preventScroll: true });
    }
  }

  window.addEventListener('hashchange', showView);
  showView();

  const scenarios = [
    {
      label: 'See what changes at rush hour',
      values: { month: '2023-02', scope: 'seen', measure: 'busy' },
      section: 'forecast'
    },
    {
      label: 'Review just 1 in 100 sessions',
      values: { quarter: '2021-10', postscope: 'seen', budget: '1' },
      section: 'fault'
    }
  ];

  for (const scenario of scenarios) {
    const available = Object.entries(scenario.values).every(([id, value]) =>
      [...byId(id).options].some(option => option.value === value));
    if (!available) continue;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'scenario';
    button.textContent = scenario.label;
    button.onclick = () => {
      for (const [id, value] of Object.entries(scenario.values)) {
        byId(id).value = value;
      }
      byId(Object.keys(scenario.values)[0]).dispatchEvent(new Event('change'));
    };
    byId(scenario.section).querySelector('.sub').after(button);
  }

  for (const id of ['forecast-insight', 'fault-insight']) {
    byId(id).setAttribute('aria-live', 'polite');
  }
  const grafana = document.createElement('a');
  grafana.href = 'http://localhost:3001/d/ev-sentinel';
  grafana.textContent = 'Open Grafana ↗';
  grafana.className = 'grafana-link';
  grafana.target = '_blank';
  grafana.rel = 'noopener';
  const note = document.createElement('p');
  note.className = 'micro';
  note.textContent = 'Start Grafana.cmd launches the local Grafana charts.';
  byId('details').append(grafana, note);
})();
