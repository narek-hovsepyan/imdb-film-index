const byId = id => document.getElementById(id);
const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
const format = value => value.toLocaleString('en-US');
const actors = new Map();
const entries = films.map((film, id) => {
  for (const name of new Set(film.cast)) {
    if (!actors.has(name)) actors.set(name, []);
    actors.get(name).push(id);
  }
  return {name: film.title, group: 'Movies', id};
});
for (const name of actors.keys()) entries.push({name, group: 'Actors'});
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
  else params.set('actor', entry.name);
  history.pushState(null, '', '?' + params);
  detail(true);
}
function filmRow(id) {
  const f = films[id];
  return row(f.title, (f.year ?? 'Year unavailable') + ' · ' + f.rating.toFixed(1) + '/10', () => select(entries[id]));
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
function detail(focus = false) {
  const target = byId('details');
  target.replaceChildren();
  const params = new URLSearchParams(location.search);
  const id = params.get('film');
  const actor = params.get('actor');
  const box = node('article', undefined, 'panel');
  if (id !== null && /^\d+$/.test(id) && films[Number(id)]) {
    const f = films[Number(id)];
    box.append(node('p', 'MOVIE · ' + (f.year ?? 'Year unavailable'), 'kicker'), node('h2', f.title),
      metrics([[f.rating.toFixed(1), 'IMDb rating / 10'], [format(f.votes), 'Votes'], [f.runtime + ' min', 'Runtime']]),
      node('p', f.overview), node('p', f.genres.join(' · ') + ' | Directed by ' + f.director),
      node('p', 'Metascore · ' + (f.meta === null ? 'Unavailable' : f.meta + ' / 100')), node('h3', 'Listed cast'));
    for (const name of f.cast) box.append(row(name, 'Actor statistics', () => select({group:'Actors', name})));
  } else if (actors.has(actor)) {
    const ids = actors.get(actor);
    const sorted = [...ids].sort((a,b) => films[b].rating - films[a].rating || films[b].votes - films[a].votes);
    const total = key => ids.reduce((sum, i) => sum + films[i][key], 0);
    box.append(node('p', 'ACTOR', 'kicker'), node('h2', actor),
      metrics([[ids.length, 'Listed films'], [(total('rating') / ids.length).toFixed(2), 'Mean film rating / 10'], [format(total('votes')), 'Votes across films']]),
      node('h3', 'Films in the collection'), node('p', 'Ordered by IMDb rating, then vote count.'));
    for (const i of sorted) box.append(filmRow(i));
  } else return;
  target.append(box);
  if (focus) target.focus();
}
function render() {
  const query = normalize(byId('query').value);
  const matches = entries.filter(e => (group === 'All' || e.group === group) && normalize(e.name).includes(query));
  if (query) matches.sort((a,b) => Number(normalize(b.name) === query) - Number(normalize(a.name) === query) ||
    Number(normalize(b.name).startsWith(query)) - Number(normalize(a.name).startsWith(query)) || a.name.localeCompare(b.name));
  byId('status').textContent = matches.length ? 'Showing ' + Math.min(limit, matches.length) + ' of ' + format(matches.length) + ' matches' : 'No matches. Try another title or actor name.';
  byId('results').replaceChildren(...matches.slice(0, limit).map(e => e.group === 'Movies' ? filmRow(e.id) :
    row(e.name, actors.get(e.name).length + ' listed film(s)', () => select(e))));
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
