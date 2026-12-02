"""Extract country matches from the HenryWaltson/TMDB-IMDB-Movies-Dataset Parquet snapshot.
Usage: python match_countries.py imdb_top_1000.csv metadata.parquet
"""
import csv
import json
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

def key(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value or '').casefold() if c.isalnum())

with open(sys.argv[1], encoding='utf-8-sig', newline='') as source:
    rows = list(csv.DictReader(source))
aliases = {
    "Oldeuboi":"Oldboy", "Swades: We, the People":"Swades", "Ah-ga-ssi":"The Handmaiden",
    "Taegukgi hwinalrimyeo":"Tae Guk Gi: The Brotherhood of War", "Salinui chueok":"Memories of Murder",
    "Fa yeung nin wah":"In the Mood for Love", "Chung Hing sam lam":"Chungking Express",
    "Dà hóng denglong gaogao guà":"Raise the Red Lantern", "Kaguyahime no monogatari":"The Tale of The Princess Kaguya",
    "Bin-jip":"3-Iron", "Bom Yeoareum Gaeul Gyeoul Geurigo Bom":"Spring, Summer, Fall, Winter... and Spring",
    "Mou gaan dou":"Infernal Affairs", "Yeopgijeogin geunyeo":"My Sassy Girl",
    "Bronenosets Potemkin":"Battleship Potemkin", "Ying xiong":"Hero",
    "Cowboy Bebop: Tengoku no tobira":"Cowboy Bebop: The Movie", "Mulholland Dr.":"Mulholland Drive",
    "Trois couleurs: Bleu":"Three Colors: Blue", "Ang-ma-reul bo-at-da":"I Saw the Devil",
    "Ajeossi":"The Man from Nowhere", "Chugyeokja":"The Chaser", "Gongdong gyeongbi guyeok JSA":"Joint Security Area",
    "Wo hu cang long":"Crouching Tiger, Hidden Dragon", "Dip huet seung hung":"The Killer",
    "Omoide no Mânî":"When Marnie Was There", "Gake no ue no Ponyo":"Ponyo",
    "Kung fu":"Kung Fu Hustle", "Do lok tin si":"Fallen Angels", "Nelyubov":"Loveless",
    "Boksuneun naui geot":"Sympathy for Mr. Vengeance",
}
by_title, by_director = defaultdict(set), defaultdict(set)
for i, r in enumerate(rows):
    by_title[key(r['Series_Title'])].add(i)
    if r['Series_Title'] in aliases:
        by_title[key(aliases[r['Series_Title']])].add(i)
    by_director[key(r['Director'])].add(i)
matches = defaultdict(dict)
cols = ['title','original_title','directors','cast','release_date','runtime','tconst','production_countries']
for batch in pq.ParquetFile(sys.argv[2]).iter_batches(columns=cols, batch_size=8192):
    for m in batch.to_pylist():
        if not m['production_countries'] or not m['tconst']:
            continue
        titles = by_title.get(key(m['title']), set()) | by_title.get(key(m['original_title']), set())
        directors = set().union(*(by_director.get(key(d), set()) for d in (m['directors'] or '').split(', ')))
        for i in titles | directors:
            r = rows[i]
            year = (m['release_date'] or '')[:4]
            same_year = year == r['Released_Year']
            close_year = year.isdigit() and r['Released_Year'].isdigit() and abs(int(year)-int(r['Released_Year'])) <= 1
            cast = {key(n) for n in (m['cast'] or '').split(', ')}
            overlap = len(cast & {key(r[f'Star{j}']) for j in range(1,5)})
            runtime_match = abs(int(r['Runtime'].split()[0]) - (m['runtime'] or 0)) <= 4
            if ((i in titles and (same_year or overlap >= 2) and (i in directors or overlap >= 1 or (same_year and runtime_match)))
                    or (i in directors and close_year and overlap >= 2 and runtime_match)):
                priority = (i in titles, same_year, i in directors, overlap, runtime_match)
                matches[i][m['tconst']] = (priority, m['title'], m['production_countries'].split(', '))

out = []
for i, options in sorted(matches.items()):
    best = max(data[0] for data in options.values())
    finalists = [(k, v) for k,v in options.items() if v[0] == best]
    if len(finalists) == 1:
        imdb_id, (_, alias, countries) = finalists[0]
        out.append(dict(title=rows[i]['Series_Title'], year=rows[i]['Released_Year'], imdb_id=imdb_id, alias=alias, countries=countries))
Path(__file__).with_name('countries.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
print(f'Matched {len(out)} of {len(rows)} films.')
