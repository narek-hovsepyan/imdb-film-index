const byId = id => document.getElementById(id);
const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
const format = value => value.toLocaleString('en-US');
const actors = new Map();
const directors = new Map();
const entries = films.map((film, id) => {
  if (!directors.has(film.director)) directors.set(film.director, []);
  directors.get(film.director).push(id);
  for (const name of new Set(film.cast)) {
    if (!actors.has(name)) actors.set(name, []);
    actors.get(name).push(id);
  }
  return {name: film.title, group: 'Movies', id};
});
for (const name of actors.keys()) entries.push({name, group: 'Actors'});
for (const name of directors.keys()) entries.push({name, group: 'Directors'});
const roles = {Actors: actors, Directors: directors};
const order = films.map((_, id) => id).sort((a, b) =>
  films[b].rating - films[a].rating || films[b].votes - films[a].votes || a - b);
const rank = new Map(order.map((id, index) => [id, index + 1]));
const metricLabels = {rating: 'IMDb rating', votes: 'Votes', runtime: 'Runtime'};
const scaleMax = {rating: 10, votes: Math.max(...films.map(f => f.votes)), runtime: Math.max(...films.map(f => f.runtime))};
let group = 'All';
let limit = 12;
function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
function row(name, info, action) {
  const button = node('button', name, 'result');
  button.append(node('span', info));
  button.onclick = action;
  return button;
}
function select(entry) {
  const params = new URLSearchParams();
  if (entry.group === 'Movies') params.set('film', entry.id);
  else params.set(entry.group === 'Actors' ? 'actor' : 'director', entry.name);
  history.pushState(null, '', '?' + params);
  detail(true);
}
function filmRow(id) {
  const f = films[id];
  const title = f.alias && normalize(f.alias) !== normalize(f.title) ? f.title + ' (' + f.alias + ')' : f.title;
  return row(title, (f.year ?? 'Year unavailable') + ' · ' + f.rating.toFixed(1) + '/10', () => select(entries[id]));
}
function metrics(items) {
  const box = node('div', undefined, 'metrics');
  for (const [value, label] of items) {
    const cell = node('div');
    cell.append(node('strong', value), node('span', label));
    box.append(cell);
  }
  return box;
}
function votePlot(ids) {
  const figure = node('figure', undefined, 'context-chart');
  figure.append(node('h3', 'Audience votes and IMDb rating'));
  const plot = byId('vote-template').content.cloneNode(true);
  const marks = plot.querySelector('#film-points');
  const points = marks.querySelectorAll('use');
  for (const id of ids) {
    const mark = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    mark.setAttribute('cx', points[id].getAttribute('x'));
    mark.setAttribute('cy', points[id].getAttribute('y'));
    mark.setAttribute('r', '3.4');
    mark.style.cssText = 'fill:#a23c17; stroke:#fff; stroke-width:0.6; opacity:1';
    mark.append(document.createElementNS('http://www.w3.org/2000/svg', 'title'));
    mark.firstChild.textContent = films[id].title + ' · ' + films[id].rating + '/10 · ' + format(films[id].votes) + ' votes';
    points[id].parentNode.append(mark);
  }
  const svg = plot.querySelector('svg');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', ids.length + ' selected films highlighted against the full collection by vote count and rating.');
  figure.append(plot, node('figcaption', 'Orange marks the selection. Gray shows all 1,000 films. The vote axis uses a logarithmic scale.'));
  return figure;
}
function benchmarks(film) {
  const section = node('section', undefined, 'benchmarks');
  section.append(node('h3', 'Where this film stands'), node('p', 'Share of collection films at or below this value, including ties.'));
  for (const [key, label] of Object.entries(metricLabels)) {
    const percent = films.filter(f => f[key] <= film[key]).length * 100 / films.length;
    const line = node('div');
    const meter = node('meter');
    meter.max = 100;
    meter.value = percent;
    meter.setAttribute('aria-label', label);
    line.append(node('span', label), meter, node('b', percent.toFixed(1) + '%'));
    section.append(line);
  }
  return section;
}
function filmography(ids) {
  const section = node('section');
  const picker = node('select');
  picker.id = 'film-sort';
  const label = node('label', 'Compare films by');
  label.htmlFor = picker.id;
  for (const [key, title] of Object.entries(metricLabels)) {
    const option = node('option', title);
    option.value = key;
    picker.append(option);
  }
  const list = node('div');
  function draw() {
    const key = picker.value;
    const sorted = [...ids].sort((a,b) => films[b][key] - films[a][key] || rank.get(a) - rank.get(b));
    list.replaceChildren(...sorted.map(id => {
      const f = films[id];
      const value = key === 'runtime' ? f.runtime + ' min' : key === 'rating' ? f.rating.toFixed(1) + '/10' : format(f.votes) + ' votes';
      const button = row(f.title, value, () => select(entries[id]));
      const meter = node('meter');
      meter.max = scaleMax[key];
      meter.value = f[key];
      meter.setAttribute('aria-hidden','true');
      button.append(meter);
      button.classList.add('ranked-film');
      return button;
    }));
  }
  picker.onchange = draw;
  section.append(node('h3', 'Films in the collection'), label, picker, list);
  draw();
  return section;
}
function detail(focus = false) {
  const target = byId('details');
  target.replaceChildren();
  const params = new URLSearchParams(location.search);
  const id = params.get('film');
  const role = params.has('director') ? 'Directors' : 'Actors';
  const name = params.get(role === 'Directors' ? 'director' : 'actor');
  const box = node('article', undefined, 'panel');
  if (id !== null && /^\d+$/.test(id) && films[Number(id)]) {
    const f = films[Number(id)];
    box.append(node('p', 'MOVIE · ' + (f.year ?? 'Year unavailable'), 'kicker'), node('h2', f.title),
      metrics([[f.rating.toFixed(1), 'IMDb rating / 10'], [format(f.votes), 'Votes'], [f.runtime + ' min', 'Runtime']]),
      node('p', f.alias && f.alias !== f.title ? f.alias + ' · ' + f.overview : f.overview), node('p', f.genres.join(' · ')),
      node('p', 'Production countries · ' + (f.countries.join(', ') || 'Unmatched in the country source')),
      node('p', 'Collection rank · #' + rank.get(Number(id))), benchmarks(f), votePlot([Number(id)]),
      row(f.director, 'Director profile', () => select({group: 'Directors', name: f.director})),
      node('p', 'Metascore · ' + (f.meta === null ? 'Unavailable' : f.meta + ' / 100')), node('h3', 'Listed cast'));
    for (const name of f.cast) box.append(row(name, 'Actor statistics', () => select({group:'Actors', name})));
  } else if (roles[role].has(name)) {
    const ids = roles[role].get(name);
    const total = key => ids.reduce((sum, i) => sum + films[i][key], 0);
    const inTop = cutoff => ids.filter(i => rank.get(i) <= cutoff).length;
    box.append(node('p', role === 'Actors' ? 'ACTOR' : 'DIRECTOR', 'kicker'), node('h2', name),
      metrics([[ids.length, 'Listed films'], [(total('rating') / ids.length).toFixed(2), 'Mean film rating / 10'], [format(total('votes')), 'Votes across films']]),
      metrics([[inTop(10), 'Films in the top 10'], [inTop(20), 'Films in the top 20'], [Math.round(total('runtime') / ids.length) + ' min', 'Mean runtime']]),
      node('p', 'Collection ranks use IMDb rating, then vote count. The top 20 includes the top 10.' +
        (role === 'Actors' ? ' Actor counts use the four cast credits per film.' : '')),
      votePlot(ids), filmography(ids));
  } else return;
  target.append(box);
  if (focus) target.focus();
}
function render() {
  const query = normalize(byId('query').value);
  const matches = entries.filter(e => (group === 'All' || e.group === group) && (normalize(e.name).includes(query) || (e.group === 'Movies' && normalize(films[e.id].alias).includes(query))));
  if (query) matches.sort((a,b) => Number(normalize(b.name) === query) - Number(normalize(a.name) === query) ||
    Number(normalize(b.name).startsWith(query)) - Number(normalize(a.name).startsWith(query)) || a.name.localeCompare(b.name));
  byId('status').textContent = matches.length ? 'Showing ' + Math.min(limit, matches.length) + ' of ' + format(matches.length) + ' matches' : 'No matches. Try another title, actor, or director.';
  byId('results').replaceChildren(...matches.slice(0, limit).map(e => e.group === 'Movies' ? filmRow(e.id) :
    row(e.name, (e.group === 'Actors' ? 'Actor' : 'Director') + ' · ' + roles[e.group].get(e.name).length + ' films', () => select(e))));
  byId('more').hidden = matches.length <= limit;
}
function resetResults() {
  limit = 12;
  if (location.search) history.replaceState(null, '', location.pathname);
  detail();
  render();
}
byId('query').oninput = resetResults;
for (const button of document.querySelectorAll('.filters button')) button.onclick = () => {
  group = button.textContent;
  for (const b of button.parentNode.children) b.setAttribute('aria-pressed', String(b === button));
  resetResults();
};
byId('more').onclick = () => { limit += 24; render(); };
window.addEventListener('popstate', () => detail());
render();
detail();
