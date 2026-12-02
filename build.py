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
from scipy.stats import spearmanr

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

def chart(kind, labels, values):
    fig, ax = plt.subplots(figsize=(5.4, 2.8), layout='constrained')
    color = ['#989f96'] * len(values)
    color[values.index(max(values))] = '#25734f'
    if kind == 'ranking':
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
    return svg(fig)

def svg(fig):
    stream = io.StringIO()
    fig.savefig(stream, format='svg', transparent=True)
    plt.close(fig)
    return '<svg' + stream.getvalue().split('<svg', 1)[1]

years = [f['year'] for f in films if f['year']]
decades = Counter(y//10*10 for y in years)
genres = Counter(g for f in films for g in set(f['genres']))
decade, count = decades.most_common(1)[0]
ranked = genres.most_common(6)
def card(section, title, insight, plot, description, note):
    return (f'<article><p class="kicker">{section}</p><h2>{title}</h2><p>{insight}</p>'
            f'<div role="img" aria-label="{escape(description, quote=True)}">{plot}</div>'
            f'<small>{note}</small></article>')

def runtime_card():
    bands = [(7.6, 7.9), (8.0, 8.4), (8.5, 10.0)]
    groups = [[f['runtime'] for f in films if low <= f['rating'] <= high] for low, high in bands]
    labels = ['7.6–7.9', '8.0–8.4', '8.5+']
    medians = [median(group) for group in groups]
    fig, ax = plt.subplots(figsize=(5.4, 2.8), layout='constrained')
    for i, group in enumerate(groups):
        low, mid, high = quantiles(group, n=4, method='inclusive')
        ax.hlines(i, low, high, color='#95b7a2', linewidth=8)
        ax.scatter(mid, i, s=65, color='#17593e', zorder=3)
        ax.annotate(f'{mid:g}', (mid, i), xytext=(0, 11), textcoords='offset points', ha='center')
    ax.set_yticks(range(len(labels)), [f'{label}\n({len(group)} films)' for label, group in zip(labels, groups)])
    ax.set_ylim(2.6, -.6)
    ax.set_xlabel('Runtime in minutes')
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=6)
    summary = ', '.join(f'{label}: {value:g} minutes' for label,value in zip(labels,medians))
    return card('RUNNING TIME', 'Do higher-rated films run longer?',
                f'The median rises from <b>{medians[0]:g} minutes</b> in the lowest rating band to <b>{medians[-1]:g} minutes</b> in the highest.',
                svg(fig), summary, 'IMDb rating bands · Dot shows the median. Line spans the middle 50% of runtimes.')

def scores_card():
    gaps = [round(f['rating'] * 10) - f['meta'] for f in films if f['meta'] is not None]
    within = sum(abs(gap) <= 10 for gap in gaps)
    fig, ax = plt.subplots(figsize=(5.4, 2.8), layout='constrained')
    edges = range((min(gaps)//5)*5, (max(gaps)//5+2)*5+1, 5)
    ax.hist(gaps, bins=edges, color='#5a876b', edgecolor='white')
    ax.axvline(0, color='#193426', linewidth=1.2, linestyle='--')
    ax.set_xlabel('IMDb score minus Metascore (points)')
    ax.set_ylabel('Films')
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=6)
    insight = f'The two scores are within 10 points for <b>{within} of {len(gaps)} films</b> ({within/len(gaps):.0%}).'
    return card('AUDIENCES & CRITICS', 'How closely do scores agree?', insight, svg(fig),
                f'Distribution of score gaps from {min(gaps)} to +{max(gaps)}. Median gap: {median(gaps):g} points.',
                'IMDb ratings are multiplied by 10. Positive gaps mean audiences scored higher. Only films with both scores are included.')

def directors_card():
    totals = Counter(f['director'] for f in films)
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:5]
    first, second = ranked[:2]
    insight = f'<b>{first[0]}</b> leads with {first[1]} films, just ahead of {second[0]} with {second[1]}.'
    return card('DIRECTOR CREDITS', 'Who directed the most films?', insight,
                chart('ranking', [name for name, n in ranked], [n for name, n in ranked]),
                ', '.join(f'{name}: {n}' for name, n in ranked), 'Film counts use the director credit recorded in each row.')

def votes_plot():
    votes = [f['votes'] for f in films]
    ratings = [f['rating'] for f in films]
    fig, ax = plt.subplots(figsize=(5.4, 3.1), layout='constrained')
    ax.scatter(votes, ratings, s=13, color='#748b80', alpha=.42, linewidth=0, gid='film-points')
    ax.set_xscale('log')
    ax.set_xticks([30000,100000,300000,1000000,2000000], ['30k','100k','300k','1m','2m'])
    ax.set_xlabel('Audience votes · log scale')
    ax.set_ylabel('IMDb rating / 10')
    ax.spines[:].set_visible(False)
    ax.grid(axis='y', alpha=.2)
    ax.set_axisbelow(True)
    return svg(fig)

vote_svg = votes_plot()
def votes_card():
    votes = [f['votes'] for f in films]
    ratings = [f['rating'] for f in films]
    rho = spearmanr(votes, ratings).statistic
    return card('AUDIENCE SIZE', 'Do more votes go with higher ratings?',
                f'The relationship is weakly positive across these films (Spearman rank correlation <b>{rho:+.2f}</b>).',
                vote_svg, f'{len(films)} films. Votes range from {min(votes):,} to {max(votes):,}.',
                f'Each dot is one film. The smallest vote count is {min(votes):,}, so this sample cannot tell us how a 10-vote rating behaves.')

def country_card():
    pairs = [('Japan', 'Japan'), ('United States of America', 'United States')]
    data = [[f['rating'] for f in films if country in f['countries']] for country, _ in pairs]
    avg = [mean(values) for values in data]
    fig, ax = plt.subplots(figsize=(5.4, 3.1), layout='constrained')
    for i, values in enumerate(data):
        distribution = Counter(values)
        xs = sorted(distribution)
        ax.scatter(xs, [i]*len(xs), s=[7+300*distribution[x]/len(values) for x in xs],
                   color='#639278', alpha=.8, linewidth=0)
        ax.plot(avg[i], i+.2, marker='v', color='#18372a')
        ax.text(avg[i], i+.33, f'{avg[i]:.2f}', ha='center')
    ax.set_yticks([0,1], [f'{name}\n({len(values)} films)' for (_, name),values in zip(pairs,data)])
    ax.set_ylim(1.6,-.55)
    ax.set_xlabel('IMDb rating / 10')
    ax.set_xlim(min(f['rating'] for f in films)-.08, max(f['rating'] for f in films)+.08)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    covered = sum(bool(f['countries']) for f in films)
    return card('PRODUCTION COUNTRIES', 'Japan and the U.S. have similar ratings',
                f'Among matched films, Japan averages <b>{avg[0]:.2f}</b> and the United States <b>{avg[1]:.2f}</b> out of 10.',
                svg(fig), f'Japan: {len(data[0])} films, mean {avg[0]:.2f}. United States: {len(data[1])} films, mean {avg[1]:.2f}.',
                f'Dot size shows the share at each rating. Triangles mark means. Co-productions count in each credited country. '
                f'Country coverage: {covered}/{len(films)} films. <a href="https://huggingface.co/datasets/HenryWaltson/TMDB-IMDB-Movies-Dataset">TMDB metadata</a> and <a href="{festival_url}">festival catalog</a>.')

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
<article><p class="kicker">GENRE MIX</p><h2>Most common genres</h2><p><b>{ranked[0][1]/len(films):.1%}</b> of films carry the {ranked[0][0]} label.</p><div role="img" aria-label="Film counts by genre: {dict(ranked)}">{chart('ranking',[g for g,n in ranked],[n for g,n in ranked])}</div><small>Films can have multiple genre labels.</small></article>
{votes_card()}{country_card()}{runtime_card()}{scores_card()}{directors_card()}
<section class="shelf"><div><p class="kicker">AUDIENCE PICKS</p><h2>Highest-rated films</h2></div><ol>'''
for f in sorted(films, key=lambda f:(-f['rating'],-f['votes']))[:5]:
    body += f'<li><a href="search.html?film={films.index(f)}">{escape(f["title"])}</a><span>{f["year"]}</span><b>{f["rating"]:.1f} / 10</b></li>'
body += ('</ol><small>Ranked by IMDb rating, then vote count.</small></section></div>'
         '<section class="explore"><div><h2>Explore a filmography</h2><p>See which films drew the most votes and where they rank in the collection.</p></div>'
         '<a href="search.html">Search the collection</a></section>')
(docs/'index.html').write_text(page('Collection overview','Dashboard',body))
(docs/'films.js').write_text('const films = '+json.dumps(films,ensure_ascii=False)+';')
search = '''<section class="hero"><p class="kicker">COLLECTION SEARCH</p><h1>Explore the credits<span>.</span></h1><p>Compare ratings, votes and runtimes for a movie, actor or director.</p></section>
<section class="searchbox"><label for="query">Search by movie, actor or director</label><input type="search" id="query" placeholder="Type a title or a name" autocomplete="off"><div class="filters" aria-label="Search category"><button aria-pressed="true">All</button><button aria-pressed="false">Movies</button><button aria-pressed="false">Actors</button><button aria-pressed="false">Directors</button></div><div class="examples"><span>Try a profile</span><a href="?film=0">The Shawshank Redemption</a><a href="?director=Christopher+Nolan">Christopher Nolan</a><a href="?actor=Tom+Hanks">Tom Hanks</a></div></section><p id="status" role="status"></p><section id="details" tabindex="-1"></section><div id="results"></div><button id="more" hidden>Show more results</button><template id="vote-template">VOTE_PLOT</template><script src="films.js"></script><script src="search.js"></script>'''
(docs/'search.html').write_text(page('Movie, actor and director search','Search',search.replace('VOTE_PLOT', vote_svg)))
