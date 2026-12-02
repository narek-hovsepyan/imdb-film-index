"""Rebuild the static dashboard: python build.py path/to/imdb_top_1000.csv"""
import csv
import io
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

docs = Path(__file__).resolve().parent / 'docs'
with open(sys.argv[1], encoding='utf-8-sig', newline='') as source:
    rows = list(csv.DictReader(source))
films = []
for r in rows:
    year = r['Released_Year']
    films.append(dict(title=r['Series_Title'], year=int(year) if year.isdigit() else None,
                      genres=r['Genre'].split(', '), director=r['Director'],
                      cast=[r[f'Star{i}'] for i in range(1, 5)], runtime=int(r['Runtime'].split()[0]),
                      rating=float(r['IMDB_Rating']), votes=int(r['No_of_Votes']),
                      meta=int(r['Meta_score']) if r['Meta_score'] else None, overview=r['Overview']))

def chart(kind, labels, values):
    fig, ax = plt.subplots(figsize=(5.4, 2.8), layout='constrained')
    color = ['#989f96'] * len(values)
    color[values.index(max(values))] = '#25734f'
    if kind == 'genres':
        bars = ax.barh(labels, values, color=color, height=.62)
        ax.invert_yaxis()
        ax.bar_label(bars, padding=5, fontsize=10)
        ax.set_xlim(0, max(values)*1.13)
        ax.xaxis.set_visible(False)
    else:
        ax.bar(labels, values, color=color, width=.72, zorder=2)
        ax.set_xticks(labels[::2], [str(x) for x in labels[::2]])
        ax.yaxis.set_major_locator(MaxNLocator(4, integer=True))
        ax.grid(axis='y', color='#dae1d9')
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=6, colors='#39463e')
    stream = io.StringIO()
    fig.savefig(stream, format='svg', transparent=True)
    plt.close(fig)
    return '<svg' + stream.getvalue().split('<svg', 1)[1]

years = [f['year'] for f in films if f['year']]
decades = Counter(y//10*10 for y in years)
genres = Counter(g for f in films for g in set(f['genres']))
decade, count = decades.most_common(1)[0]
ranked = genres.most_common(6)
def nav(active):
    return '<header><a class="brand" href="index.html"><b aria-hidden="true">▥</b> Frame Index</a><nav aria-label="Main">' + ''.join(
        f'<a href="{url}" ' + ('aria-current="page"' if label == active else '') + f'>{label}</a>'
        for url,label in [('index.html','Dashboard'),('search.html','Search')]) + '</nav></header>'
def page(title, active, body):
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · Frame Index</title><link rel="stylesheet" href="style.css"></head><body>{nav(active)}<main>{body}</main><footer>Frame Index <span>Source · IMDb Top 1000 CSV snapshot</span></footer></body></html>'''
def stat(value, label):
    return f'<div><strong>{value}</strong><span>{label}</span></div>'
metrics = ''.join(stat(*metric) for metric in [(f'{len(films):,}','Films in collection'),(f"{mean(f['rating'] for f in films):.2f}",'Mean IMDb rating / 10'),(f"{median(f['runtime'] for f in films):g} min",'Median runtime')])
body = f'''<section class="hero"><p class="kicker">COLLECTION OVERVIEW</p><h1>Cinema by the numbers<span>.</span></h1><p>A portrait of the IMDb Top 1000, from {min(years)} to {max(years)}.</p></section>
<div class="metrics">{metrics}</div><div class="grid"><article><p class="kicker">RELEASE HISTORY</p><h2>Films by decade</h2><p>The {decade}s lead with <b>{count} films</b> in the collection.</p><div role="img" aria-label="Film counts by decade: {dict(sorted(decades.items()))}">{chart('decades',sorted(decades),[decades[d] for d in sorted(decades)])}</div><small>Grouped by release year · {len(years):,} valid years</small></article>
<article><p class="kicker">GENRE MIX</p><h2>Most common genres</h2><p><b>{ranked[0][1]/len(films):.1%}</b> of films carry the {ranked[0][0]} label.</p><div role="img" aria-label="Film counts by genre: {dict(ranked)}">{chart('genres',[g for g,n in ranked],[n for g,n in ranked])}</div><small>Films can have multiple genre labels.</small></article></div>
<section class="shelf"><div><p class="kicker">AUDIENCE PICKS</p><h2>Highest-rated films</h2></div><ol>'''
from html import escape
for f in sorted(films, key=lambda f:(-f['rating'],-f['votes']))[:5]:
    body += f'<li><a href="search.html?film={films.index(f)}">{escape(f["title"])}</a><span>{f["year"]}</span><b>{f["rating"]:.1f} / 10</b></li>'
body += '</ol><small>Ranked by IMDb rating, then vote count.</small></section>'
(docs/'index.html').write_text(page('Collection overview','Dashboard',body))
(docs/'films.js').write_text('const films = '+json.dumps(films,ensure_ascii=False)+';')
search = '''<section class="hero"><p class="kicker">COLLECTION SEARCH</p><h1>Explore the credits<span>.</span></h1><p>Look up a film or find statistics for an actor listed in a film’s four cast credits.</p></section>
<section class="searchbox"><label for="query">Search by movie title or actor name</label><input type="search" id="query" placeholder="Try Spirited Away or Tom Hanks" autocomplete="off"><div class="filters" aria-label="Search category"><button aria-pressed="true">All</button><button aria-pressed="false">Movies</button><button aria-pressed="false">Actors</button></div></section><p id="status" role="status"></p><section id="details" tabindex="-1"></section><div id="results"></div><button id="more" hidden>Show more results</button><script src="films.js"></script><script src="search.js"></script>'''
(docs/'search.html').write_text(page('Movie and actor search','Search',search))
