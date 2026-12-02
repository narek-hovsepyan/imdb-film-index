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
  render();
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
function filmography(ids) {
  const section = node('section', undefined, 'credits-box');
  const picker = node('select');
  picker.id = 'film-sort';
  const label = node('label', 'Sort filmography by');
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
const titles = {rating: 'IMDb rating', votes: 'Audience votes', runtime: 'Runtime'};
function display(value, key) {
  return key === 'rating' ? value.toFixed(2) : key === 'votes' ? Math.round(value).toLocaleString('en-US') : format(value) + ' min';
}
function quantile(values, p) {
  const sorted = [...values].sort((a,b) => a-b);
  const at = (sorted.length-1)*p;
  return sorted[Math.floor(at)] + (sorted[Math.ceil(at)] - sorted[Math.floor(at)])*(at%1);
}
function card(title, subtitle) {
  const el = node('section', undefined, 'card');
  el.append(node('h3', title));
  if (subtitle) el.append(node('p', subtitle));
  return el;
}
function chart(src, alt) {
  const img = node('img',undefined,'plot');
  img.src=src;
  img.alt=alt;
  return img;
}
function bar(label, value, fraction) {
  const el = node('div',undefined,'comparison');
  const track = node('div',undefined,'track');
  const fill = node('i');
  fill.style.width = Math.min(100,Math.max(0,fraction*100))+'%';
  track.append(fill);
  el.append(node('span',label),node('b',value),track);
  return el;
}
function link(label, key, value) {
  const el=node('a',label);
  el.href='?'+new URLSearchParams({[key]:value});
  return el;
}
function profileHeader(type,title,description,stats) {
  const header=node('div',undefined,'profile-hero');
  header.append(node('div',type,'eyebrow'),node('h2',title,'profile-title'),node('p',description),metrics(stats));
  return header;
}
function comparisonPanel(id) {
  const f=films[id];
  const panel=card('How does this film compare?','Switch the reference group to compare the same film against different peers.');
  const picker=node('select'); picker.id='peer-group';
  const choices=[['all','Whole collection'],['g:'+f.genres[0],f.genres[0]+' as first genre']];
  if (f.year) choices.push(['d:'+Math.floor(f.year/10)*10,'Released in the '+Math.floor(f.year/10)*10+'s']);
  for(const [value,name] of choices){ const option=node('option',name); option.value=value; picker.append(option); }
  const label=node('label','Reference group','control');label.htmlFor=picker.id;label.append(picker);
  const view=node('div');
  function draw() {
    const key=picker.value;
    const peers=films.filter(p=>key==='all' || (key.startsWith('g:') ? p.genres[0]===f.genres[0] : p.year && Math.floor(p.year/10)===Math.floor(f.year/10)));
    const plot=node('div',undefined,'peer-distribution');
    plot.append(chart(analysis.cohorts[key],'Rating, runtime, and vote distributions for the selected reference group.'));
    const scales=[['rating',7.5,9.5],['runtime',0,340],['votes',4.3,6.5]];
    scales.forEach(([metric,min,max],i)=>{
      const value=metric==='votes' ? Math.log10(f[metric]) : f[metric];
      const mark=node('i');mark.style.left=(6+90*(value-min)/(max-min))+'%';
      mark.style.top=(3+i*33.83)+'%';mark.title=titles[metric]+' · '+display(f[metric],metric);plot.append(mark);
    });
    view.replaceChildren(plot,node('small',peers.length+' films in this group, including this film. White lines mark the selected film.'));
    for (const key of Object.keys(titles)) {
      const values=peers.map(p=>p[key]);
      const pct=values.filter(v=>v<=f[key]).length/values.length;
      view.append(bar(titles[key]+' · group median '+display(quantile(values,.5),key),(100*pct).toFixed(1)+'%',pct));
    }
    view.append(node('small','Percentages show the share of peers at or below this film’s value. Ties are included.'));
  }
  picker.onchange=draw;panel.append(label,view);draw();
  return panel;
}
function doubleFeature(id) {
  const film=films[id];
  const el=card('Double feature','Choose another film to compare. The initial match shares genre labels and has a similar runtime.');
  const others=order.filter(i=>i!==id);
  const shared=i=>films[i].genres.filter(g=>film.genres.includes(g)).length;
  const initial=[...others].sort((a,b)=>shared(b)-shared(a) ||
    Math.abs(films[a].runtime-film.runtime)-Math.abs(films[b].runtime-film.runtime) || rank.get(a)-rank.get(b))[0];
  const label=node('label','Compare with','control');
  const pick=node('select');
  pick.id='compare-film';label.htmlFor=pick.id;
  for(const i of others.sort((a,b)=>(films[a].alias || films[a].title).localeCompare(films[b].alias || films[b].title))){
    const f=films[i]; const option=node('option',(f.alias || f.title)+' · '+(f.year || 'year unavailable'));
    option.value=i;pick.append(option);
  }
  pick.value=initial;label.append(pick);
  const view=node('div');
  function draw(){
    const other=films[Number(pick.value)];
    const legend=node('div',undefined,'duo-legend');
    legend.append(node('span',film.alias || film.title),node('span',other.alias || other.title));
    view.replaceChildren(legend);
    for (const [key,title] of Object.entries(titles)){
      const graph=node('div',undefined,'duo-row');
      graph.append(node('b',title));
      const max=key==='rating'?10:Math.max(film[key],other[key]);
      for(const f of [film,other]){
        const row=node('div');
        const track=node('i');
        const fill=node('i');fill.style.width=100*f[key]/max+'%';track.append(fill);
        row.append(track,node('span',display(f[key],key)));graph.append(row);
      }
      view.append(graph);
    }
    view.append(node('small','Rating bars use a 10-point scale. Runtime and vote bars share a scale within each pair.'));
  }
  pick.onchange=draw;el.append(label,view);draw();
  return el;
}

function filmDashboard(id) {
  const f=films[id];
  const title=f.alias || f.title;
  const wrap=node('div');
  const meta=[f.year || 'Year unavailable',f.genres.join(' / '),f.countries.join(', ')].filter(Boolean).join(' · ');
  wrap.append(profileHeader('Movie · '+meta,title,f.overview,[
    ['#'+rank.get(id),'Collection rank'],[f.rating.toFixed(1),'IMDb rating / 10'],[format(f.votes),'Votes'],[f.runtime+' min','Runtime']
  ]));
  const grid=node('div',undefined,'grid profile-grid');
  const right=node('div',undefined,'card-stack');
  const scores=card('Audience and critic scores','Both scores are shown on a 100-point scale.');
  scores.append(bar('IMDb audience',Math.round(f.rating*10)+'/100',f.rating/10));
  if(f.meta!==null){
    scores.append(bar('Metascore',f.meta+'/100',f.meta/100));
    const gap=Math.round(f.rating*10)-f.meta;
    scores.append(node('p',gap===0?'The two scores are equal.':(gap>0?'Audience score':'Critic score')+' is '+Math.abs(gap)+' points higher.'));
  } else scores.append(node('p','The CSV has no Metascore for this film.'));
  const credits=card('People behind the film');
  credits.append(node('p','Director'),link(f.director,'director',f.director),node('p','Listed cast'));
  const cast=node('div',undefined,'link-list');
  for(const name of f.cast) cast.append(link(name,'actor',name));
  credits.append(cast);
  if(title!==f.title) credits.append(node('small','CSV title · '+f.title));
  right.append(scores,credits);
  grid.append(comparisonPanel(id),right);
  wrap.append(grid,doubleFeature(id));
  return wrap;
}
function frequencies(values) {
  const counts = new Map();
  for(const value of values) counts.set(value,(counts.get(value)||0)+1);
  return [...counts.entries()].sort((a,b)=>b[1]-a[1] || a[0].localeCompare(b[0]));
}
function personDashboard(role,name) {
  const ids=roles[role].get(name);
  const movies=ids.map(i=>films[i]);
  const votes=movies.reduce((s,f)=>s+f.votes,0);
  const scores=movies.map(f=>f.rating);
  const avg=scores.reduce((a,b)=>a+b,0)/ids.length;
  const weighted=movies.reduce((s,f)=>s+f.votes*f.rating,0)/votes;
  const best=ids.reduce((a,b)=>rank.get(a)<rank.get(b)?a:b);
  const wrap=node('div');
  const years=movies.map(f=>f.year).filter(Boolean);
  const time=years.length ? (Math.min(...years)===Math.max(...years)?Math.min(...years):Math.min(...years)+'–'+Math.max(...years)) : 'Year unavailable';
  wrap.append(profileHeader((role==='Actors'?'Actor':'Director')+' · '+time,name,
    'Highest-ranked credit: '+(films[best].alias||films[best].title)+' (#'+rank.get(best)+' in the collection).',
    [[ids.length,'Listed films'],[avg.toFixed(2),'Mean IMDb rating'],[format(votes),'Votes across films'],[display(quantile(movies.map(f=>f.runtime),.5),'runtime'),'Median runtime']]));
  const grid=node('div',undefined,'grid profile-grid');
  const career=card('Career in the collection');
  if(ids.length>1){
    career.append(chart(analysis.careers[ids.join(',')],'Selected film ratings by release year. Larger dots indicate more votes.'),
      node('small','Each dot is a dated film. Larger dots have more votes. The dashed line marks the collection median rating.'));
    if(years.length<ids.length)career.append(node('small',(ids.length-years.length)+' credit lacks a usable release year.'));
  } else {
    career.append(node('p','One listed credit. Compare its rating, runtime and votes with its peers.'),link(films[best].title,'film',best));
  }
  const genres=card('Genre signature','Share of listed films carrying each genre.');
  for (const [g,c] of frequencies(movies.flatMap(f=>f.genres)).slice(0,5)) genres.append(bar(g,c+' / '+ids.length,c/ids.length));
  grid.append(career,genres);
  const spread=card('Performance profile');
  spread.append(bar('Equal-weight mean',avg.toFixed(2)+'/10',avg/10),bar('Vote-weighted mean',weighted.toFixed(2)+'/10',weighted/10),
    node('p','Middle 50% of ratings: '+quantile(scores,.25).toFixed(2)+'–'+quantile(scores,.75).toFixed(2)+'. The weighted mean gives more influence to films with more votes.'));
  const ranks=card('Top-list presence','The top 20 includes the top 10. Films are ranked by rating, then by votes.');
  for(const cutoff of [10,20,100]){
    const count=ids.filter(i=>rank.get(i)<=cutoff).length;
    ranks.append(bar('Top '+cutoff,count+' of '+ids.length+' credits',count/ids.length));
  }
  grid.append(spread,ranks);
  wrap.append(grid);
  const collab=card(role==='Actors'?'Directors on these credits':'Frequent cast credits');
  const collaborators=role==='Actors' ? movies.map(f=>f.director) : movies.flatMap(f=>[...new Set(f.cast)].filter(n=>n!==name));
  const links=node('div',undefined,'link-list');
  for(const [person,count] of frequencies(collaborators).slice(0,5))links.append(link(person+' · '+count,role==='Actors'?'director':'actor',person));
  collab.append(links);
  if (ids.length===1) wrap.append(comparisonPanel(ids[0]));
  wrap.append(collab,filmography(ids),node('small','Statistics cover this collection. Actor profiles use the four cast names listed per film.'));
  return wrap;
}
function detail(focus=false) {
  const target=byId('details');
  target.replaceChildren();
  const p=new URLSearchParams(location.search);
  const id=p.get('film');
  if(id!==null && /^\d+$/.test(id) && films[Number(id)])target.append(filmDashboard(Number(id)));
  else {
    const role=p.has('director')?'Directors':'Actors';
    const name=p.get(role==='Directors'?'director':'actor');
    if(roles[role].has(name))target.append(personDashboard(role,name));
    else if(id!==null || name!==null)target.append(node('p','Profile unavailable. Search above to find a film or person.'));
  }
  if(focus && target.childElementCount)target.focus();
}

function render() {
  const query = normalize(byId('query').value);
  const chosen = byId('details').childElementCount > 0;
  const browsing = !chosen && (query || group !== 'All');
  byId('discover').hidden = Boolean(chosen || browsing);
  if (!browsing) {
    byId('status').textContent = '';
    byId('results').replaceChildren();
    byId('more').hidden = true;
    return;
  }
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
  if (location.search) history.pushState(null, '', location.pathname);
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
window.addEventListener('popstate', () => { detail(); render(); });
detail();
render();
