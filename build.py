"""Rebuild the static dashboard: python build.py path/to/imdb_top_1000.csv"""
import csv
import io
import json
import sys
from collections import Counter
from html import escape
from pathlib import Path
from statistics import mean, median, quantiles

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import hashlib
import itertools
import numpy as np
from collections import defaultdict
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter
from urllib.parse import quote

docs = Path(__file__).resolve().parent / 'docs'
with open(sys.argv[1], encoding='utf-8-sig', newline='') as source:
    rows = list(csv.DictReader(source))
metadata = {(m['title'], m['year']): m for m in json.loads(docs.with_name('countries.json').read_text())}
# The festival catalog identifies the combined cut, which the metadata snapshot splits.
festival_url = 'https://www.kviff.com/en/programme/film/31/8241-gangs-of-wasseypur'
metadata[('Gangs of Wasseypur', '2012')] = {'countries': ['India']}
films = []
for r in rows:
    year = r['Released_Year']
    extra = metadata.get((r['Series_Title'], year), {})
    films.append(dict(countries=extra.get('countries', []), alias=extra.get('alias', ''), title=r['Series_Title'], year=int(year) if year.isdigit() else None,
                      genres=r['Genre'].split(', '), director=r['Director'],
                      cast=[r[f'Star{i}'] for i in range(1, 5)], runtime=int(r['Runtime'].split()[0]),
                      rating=float(r['IMDB_Rating']), votes=int(r['No_of_Votes']),
                      meta=int(r['Meta_score']) if r['Meta_score'] else None, overview=r['Overview']))

# Charts are static assets, so profiles work on GitHub Pages and offline.
assets = docs / 'charts'
assets.mkdir(exist_ok=True)
ink, muted, line = '#f5f3ea', '#b0b3c9', '#343751'
orange, violet, mint = '#ff9258', '#b6a3ff', '#72e2c7'
plt.rcParams.update({'font.size': 10, 'text.color': ink, 'axes.labelcolor': muted,
                     'xtick.color': muted, 'ytick.color': muted, 'svg.fonttype':'none',
                     'axes.edgecolor': line, 'font.family':'DejaVu Sans', 'svg.hashsalt':'frame-index'})
def axes(size=(5.4, 2.9)):
    fig, ax = plt.subplots(figsize=size, layout='constrained')
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    return fig, ax

def save(fig, name):
    path = assets / (name + '.svg')
    fig.savefig(path, transparent=True, metadata={'Date': None})
    plt.close(fig)
    return 'charts/' + path.name

def figure(src, alt):
    return f'<img class="plot" src="{escape(src)}" alt="{escape(alt,quote=True)}">'

def plot_card(title, intro, src, alt, note=''):
    return f'<article class="card"><h3>{title}</h3><p>{intro}</p>{figure(src,alt)}<small>{note}</small></article>'

ratings = np.array([f['rating'] for f in films])
votes = np.array([f['votes'] for f in films])
valid = [f for f in films if f['year']]
years = sorted({f['year'] for f in valid})
eras = sorted({y//10*10 for y in years})
n = len(films)
colors = ['#7169aa', violet, mint, orange]
edges = [7.6,8,8.5,9,10.1]
bands = ['7.6–7.9','8.0–8.4','8.5–8.9','9.0+']
def make_hero():
    fig = plt.figure(figsize=(5.2,3.9))
    ax = fig.add_axes([0,0,1,1], aspect='equal')
    # Draw one tile per film in a tilted, undulating filmstrip.
    idx = np.arange(n)
    col = idx//20
    row = idx%20
    x = col + row*.52
    y = row*.61 + 3.7*np.sin(col/7.8) + col*.10
    group = np.digitize(np.sort(ratings),edges[1:-1])
    ax.scatter(x,y,c=[colors[i] for i in group],marker='s',s=15,linewidth=0)
    ax.set(xlim=(-2,61),ylim=(-1,23))
    ax.axis('off')
    return save(fig,'rating-strip')
hero_plot = make_hero()
def make_heatmap():
    tags = [g for g,_ in Counter(g for f in films for g in f['genres']).most_common(7)]
    decades = [e for e in eras if e<2020]
    values = np.array([[sum(g in f['genres'] for f in valid if f['year']//10*10==e) /
                        sum(f['year']//10*10==e for f in valid) for e in decades] for g in tags])
    fig,ax = axes((8.6,3.1))
    cmap = LinearSegmentedColormap.from_list('ink-lilac',['#22253b','#625793','#b7a8f3','#efdefe'])
    ax.imshow(values,aspect='auto',cmap=cmap,vmin=0,vmax=1)
    ax.set_yticks(range(len(tags)),tags)
    ax.set_xticks(range(len(decades)),[str(e)[2:]+'s' for e in decades])
    for (i,j),value in np.ndenumerate(values):
        ax.text(j,i,f'{value:.0%}',ha='center',va='center',fontsize=8,color='#191b2d' if value>.54 else ink)
    return save(fig,'genre-eras')
def concentration():
    ranked = np.sort(votes)[::-1]
    cumulative = np.r_[0,ranked.cumsum()/ranked.sum()*100]
    pct = np.linspace(0,100,len(cumulative))
    fig,ax=axes()
    ax.fill_between(pct,pct,cumulative,color='#5b4461',alpha=.8)
    ax.plot(pct,cumulative,color=orange,lw=3)
    ax.plot([0,100],[0,100],color=muted,ls=':',lw=1)
    at = round(n*.1)
    ax.scatter([10],[cumulative[at]],color=mint,zorder=4)
    ax.annotate(f'{cumulative[at]:.1f}% of votes',(10,cumulative[at]),xytext=(10,5),textcoords='offset points',color=mint)
    ax.set(xlabel='Share of films, most voted first (%)',ylabel='Share of votes (%)',xlim=(0,100),ylim=(0,100))
    return save(fig,'vote-share'), cumulative[at]
def gap_plot():
    rated = [f for f in films if f['meta'] is not None]
    groups = sorted(rated,key=lambda f:round(f['rating']*10)-f['meta'])
    examples = groups[:3]+groups[-3:][::-1]
    gaps = [round(f['rating']*10)-f['meta'] for f in examples]
    fig,ax = axes((5.6,3.25))
    ax.barh(range(6),gaps,color=[mint if g<0 else orange for g in gaps],height=.52)
    ax.set_yticks(range(6),[f['alias'] or f['title'] for f in examples],fontsize=9)
    ax.axvline(0,lw=1,color=muted)
    for i,g in enumerate(gaps):
        ax.text(g + (1 if g>0 else -1),i,f'{g:+}',ha='left' if g>0 else 'right',va='center',fontsize=9)
    ax.set(xlim=(min(gaps)-12,max(gaps)+13),xlabel='IMDb × 10 minus Metascore')
    ax.invert_yaxis()
    return save(fig,'rating-splits'),len(rated)
def era_charts(key, group):
    counts = Counter(g for f in group for g in itertools.combinations(sorted(set(f['genres'])),2))
    pairs = counts.most_common(5)
    fig,ax = axes((5.4,2.9))
    vals = [v for g,v in pairs]
    bars = ax.barh(range(len(pairs)),vals,color=violet,height=.49)
    ax.bar_label(bars,padding=5,color=ink)
    ax.set_yticks(range(len(pairs)),[' + '.join(tag) for tag,v in pairs],fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0,max(vals,default=1)*1.22)
    ax.xaxis.set_visible(False)
    pair_plot = save(fig,'pairs-'+key)
    fig,ax = axes((5.4,2.9))
    nums = [f['runtime'] for f in group]
    bins = np.arange(40,341,15)
    ax.hist(nums,bins=bins,color=mint,rwidth=.82)
    middle = median(nums)
    ax.axvline(middle,color=orange,ls='--',lw=2)
    ax.set(xlabel='Runtime (minutes)',ylabel='Films')
    ax.yaxis.set_major_locator(MaxNLocator(4,integer=True))
    return dict(count=len(group),pair=pair_plot,runtime=save(fig,'length-'+key),median=middle,
                leading=' + '.join(pairs[0][0]) if pairs else '',pairCount=pairs[0][1] if pairs else 0)
era_data = {'all':era_charts('all',films)}
for era in eras:
    era_data[str(era)] = era_charts(str(era),[f for f in valid if f['year']//10*10==era])

# Use identical axes for all peer groups. Client markers use these same limits.
metrics = [('rating','IMDb rating',(7.5,9.5),violet),('runtime','Runtime (min)',(0,340),mint),('votes','Votes (log₁₀)',(4.3,6.5),orange)]
cohorts = {'all':list(range(n))}
for i,f in enumerate(films):
    cohorts.setdefault('g:'+f['genres'][0],[]).append(i)
    if f['year']:
        cohorts.setdefault('d:'+str(f['year']//10*10),[]).append(i)
cohort_meta = {}
for k,ids in cohorts.items():
    fig,axs=plt.subplots(3,1,figsize=(5.8,3.1))
    fig.subplots_adjust(left=.06,right=.96,top=.97,bottom=.12,hspace=.95)
    for ax,(metric,label,limits,color) in zip(axs,metrics):
        a = np.array([films[i][metric] for i in ids])
        if metric=='votes': a=np.log10(a)
        ax.hist(a,bins=np.linspace(*limits,24),color=color,alpha=.85)
        ax.set_xlim(*limits)
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,labelsize=8,pad=1)
        if metric=='votes': ax.set_xticks([4.5,5,5.5,6,6.3],['32k','100k','316k','1m','2m'])
        ax.set_title(label.replace(' (log₁₀)',' · log scale'),loc='left',fontsize=9,pad=1)
    cohort_meta[k]=save(fig,'peers-'+str(len(cohort_meta)))
credit_ids = defaultdict(list)
for i,f in enumerate(films):
    for role,name in [('director',f['director']),*(('actor',a) for a in set(f['cast']))]:
        credit_ids[(role,name)].append(i)
def career_plot(ids, slug):
    dated=[i for i in ids if films[i]['year']]
    fig,ax=axes((5.5,2.8))
    xy=sorted((films[i]['year'], films[i]['rating'],i) for i in dated)
    if xy:
        x,y,film_ids=zip(*xy)
        ax.vlines(x,7.5,y,color='#565079',lw=1.8)
        ax.scatter(x,y,s=[25+100*np.sqrt(films[i]['votes']/max(votes)) for i in film_ids],color=violet,edgecolor='#252639',zorder=3)
        ax.set_xlim(min(x)-1.5,max(x)+1.5)
        ax.xaxis.set_major_locator(MaxNLocator(5,integer=True))
    ax.axhline(np.median(ratings),color=mint,ls='--',lw=1)
    ax.set(ylim=(7.45,9.5),ylabel='IMDb rating',xlabel='Release year')
    ax.grid(axis='y',color=line,lw=.5)
    return save(fig,slug)
person_plots = {}
for ids in sorted({tuple(ids) for ids in credit_ids.values() if len(ids)>1}):
    key=','.join(map(str,ids))
    person_plots[key] = career_plot(ids,'career-'+hashlib.sha1(key.encode()).hexdigest()[:12])
def release_plot():
    period = np.arange(min(years),max(years)+1)
    counts = Counter(f['year'] for f in valid)
    totals = np.array([counts[y] for y in period])
    fig,ax = axes((5.5,2.9))
    ax.bar(period,totals,color='#76689f',width=.85)
    ax.plot(period[2:-2],np.convolve(totals,np.ones(5)/5,mode='valid'),color=orange,lw=2.1)
    ax.set(xlabel='Release year',ylabel='Listed films')
    ax.grid(axis='y',color=line,lw=.5)
    return save(fig,'release-pulse'), counts.most_common(1)[0]

def runtime_ranges():
    tags = ['Animation','Comedy','Drama','Action','War']
    fig,ax = axes()
    for i,tag in enumerate(tags):
        values=[f['runtime'] for f in films if tag in f['genres']]
        lo,mid,hi=np.percentile(values,[25,50,75])
        ax.hlines(i,lo,hi,color=violet,lw=7)
        ax.scatter(mid,i,color=mint,s=54,zorder=3)
        ax.annotate(f'{mid:g}',(hi,i),xytext=(6,0),textcoords='offset points',va='center',fontsize=9)
    ax.set_yticks(range(len(tags)),tags)
    ax.invert_yaxis()
    ax.set(xlabel='Runtime (minutes)',xlim=(75,170))
    return save(fig,'genre-runtimes')

def navigation(active):
    def link(label, url):
        current = ' aria-current="page"' if active==label else ''
        return f'<a href="{url}"{current}>{label}</a>'
    return ('<header><a class="brand" href="index.html"><i aria-hidden="true">✳</i> Frame Index</a>'
            '<nav aria-label="Primary">'+link('Overview','index.html')+link('Search','search.html')+'</nav></header>')
def page(title,active,body):
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#11131d"><title>{title} · Frame Index</title><link rel="stylesheet" href="style.css?v=atlas"></head><body>{navigation(active)}<main>{body}</main><footer>Frame Index <span>IMDb Top 1000 · <a href="https://huggingface.co/datasets/HenryWaltson/TMDB-IMDB-Movies-Dataset">Country metadata</a> · <a href="{festival_url}">Festival record</a></span></footer></body></html>'''
def stat(val,label):
    return f'<div><strong>{val}</strong><span>{label}</span></div>'
def section(label,title):
    return f'<div class="section-head"><p class="eyebrow">{label}</p><h2>{title}</h2></div>'
legend=''.join(f'<span><i style="background:{c}"></i>{label}</span>' for c,label in zip(colors,bands))
hero = f'''<section class="hero"><div><p class="eyebrow">IMDb Top 1000 · {min(years)}—{max(years)}</p><h1>Cinema in<br><em>1,000 frames.</em></h1><p>A century of films, seen through the ratings, the people and the audiences behind them.</p><a class="cta" href="search.html">Explore a film or person</a></div><figure class="strip">{figure(hero_plot,'One square per film, sorted left to right by IMDb rating.')}<figcaption>One square per film · IMDb rating</figcaption><div class="legend">{legend}</div></figure></section>'''
body=hero+'<div class="metrics">'+''.join(stat(a,b) for a,b in [(f'{n:,}','Films'),(len({f["director"] for f in films}),'Listed directors'),(f'{votes.sum()/1e6:.1f}M','Audience votes'),(sum(ratings>=8.5),'Films rated 8.5+')])+'</div>'
body+=section('Across the decades','The changing genre mix')
body+='<article class="card wide"><p>Each cell shows the share of a decade’s films with that genre. Read across a row to follow its changing presence.</p>'+figure(make_heatmap(),'Heatmap showing genre shares in the 1920s through the 2010s. Percentages are printed in each cell.')+'<small>Seven most frequent genres. Films can carry several labels. Full decades with known release years are shown.</small></article>'
options=''.join(f'<option value="{key}">{key+"s" if key!="all" else "All decades"}</option>' for key in era_data)
body+=f'''<section class="era"><div class="toolbar">{section('Decade explorer','Choose an era')}<label>Release period <select id="era">{options}</select></label></div><div class="grid"><article class="card"><h3>Genres on the same bill</h3><p id="pair-note"></p><img id="pair-plot" class="plot" alt="Most frequent pairs of genre labels, with counts."></article><article class="card"><h3>How long is a feature?</h3><p id="runtime-note"></p><img id="runtime-plot" class="plot" alt="Distribution of film runtimes, with the median marked."></article></div></section>'''
body+=section('Audience and critics','Who gets the attention?')
curve,top_share=concentration()
gap,score_count=gap_plot()
body+='<div class="grid">'+plot_card('A small group draws a big crowd',f'The 100 most-voted films account for <b>{top_share:.1f}%</b> of all votes.',curve,'Cumulative vote share ordered from the most to least voted film.','Dotted diagonal shows how votes would accumulate if every film had the same count.')+plot_card('Where scores split','Three of the largest gaps in either direction, on a common 100-point scale.',gap,'Diverging bars for the largest positive and negative gaps between IMDb ratings times ten and Metascore.',f'{score_count} films with both scores. Orange favors the audience score. Mint favors the critic score.')+'</div>'
pairs=Counter((f['director'],a) for f in films for a in set(f['cast']) if a!=f['director'])
release,(peak_year,peak_count)=release_plot()
body+=section('Time on screen','Release patterns and running times')+'<div class="grid">'+plot_card('A century of releases',f'{peak_year} contributes {peak_count} films, a high point in the collection.',release,'Film counts by year with a centered five-year moving average.',f'Bars count releases. The orange line is a five-year moving average. {len(valid)} films have a usable year.')+plot_card('How runtime varies by genre','Compare the typical length and spread across five genres.',runtime_ranges(),'Middle 50% of runtimes and medians for Animation, Comedy, Drama, Action and War.','Each line spans the middle 50%. The dot and label show the median in minutes. Genre groups can overlap.')+'</div>'
body+=section('Recurring credits','Creative partnerships')+'<div class="partners">'
for (director,actor),count in sorted(pairs.items(), key=lambda x:(-x[1],x[0]))[:4]:
    body+=f'<article><b>{count}</b><small>shared films</small><a href="search.html?director={quote(director)}">{escape(director)}</a><span>with <a href="search.html?actor={quote(actor)}">{escape(actor)}</a></span></article>'
body+='</div><p class="fine">Pairs use the CSV’s director and four listed cast credits.</p>'
body+='''<script src="analysis.js?v=atlas"></script><script>
const era=document.getElementById('era');
function showEra(){
 const d=analysis.eras[era.value];
 document.getElementById('pair-note').textContent=d.leading+' appears on '+d.pairCount+' of '+d.count.toLocaleString()+' films.';
 document.getElementById('runtime-note').textContent='Median runtime: '+d.median+' minutes across '+d.count.toLocaleString()+' films.';
 document.getElementById('pair-plot').src=d.pair;
 document.getElementById('runtime-plot').src=d.runtime;
}
era.onchange=showEra;showEra();</script>'''
(docs/'index.html').write_text(page('Cinema in 1,000 frames','Overview',body))
search='''<section class="search-head"><p class="eyebrow">Film and credit explorer</p><h1>In <em>focus.</em></h1><p>Find a title, trace a filmography or see how a film compares with its peers.</p></section>
<section class="searchbox"><label for="query">Search the collection</label><input id="query" type="search" placeholder="Enter a movie, actor or director" autocomplete="off"><div class="filters"><button aria-pressed="true">All</button><button aria-pressed="false">Movies</button><button aria-pressed="false">Actors</button><button aria-pressed="false">Directors</button></div></section>
<p id="status" role="status"></p><div id="results"></div><button id="more" hidden>Show more</button>
<section id="discover"><div class="section-head"><p class="eyebrow">Open a dashboard</p><h2>Featured profiles</h2></div><div class="featured">
<a href="?film=0"><small>Movie</small><strong>The Shawshank Redemption</strong><span>Explore its peer group</span></a><a href="?director=Hayao+Miyazaki"><small>Director</small><strong>Hayao Miyazaki</strong><span>Trace the filmography</span></a><a href="?actor=Cate+Blanchett"><small>Actor</small><strong>Cate Blanchett</strong><span>Compare screen credits</span></a></div></section>
<section id="details" tabindex="-1"></section><script src="films.js?v=atlas"></script><script src="analysis.js?v=atlas"></script><script src="search.js?v=atlas"></script>'''
for profile,src,alt in [
    ('Explore its peer group',cohort_meta['all'],'Collection rating, runtime and vote distributions'),
    ('Trace the filmography',person_plots[','.join(map(str,credit_ids['director','Hayao Miyazaki']))],'Hayao Miyazaki’s ratings by release year'),
    ('Compare screen credits',person_plots[','.join(map(str,credit_ids['actor','Cate Blanchett']))],'Cate Blanchett’s ratings by release year')]:
    search=search.replace(f'<span>{profile}</span>',figure(src,alt)+f'<span>{profile}</span>')
(docs/'search.html').write_text(page('In focus','Search',search))
(docs/'films.js').write_text('const films = '+json.dumps(films,ensure_ascii=False)+';')
(docs/'analysis.js').write_text('const analysis = '+json.dumps({'eras':era_data,'cohorts':cohort_meta,'careers':person_plots})+';')
