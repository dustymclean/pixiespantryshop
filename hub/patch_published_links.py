"""Apply safe affiliate shopping actions to a published Pages checkout without dropping newer merchants/assets."""
import gzip, json, re, sys, html
from pathlib import Path
from affiliate_links import identity, merchant_link, offer_link, button

root = Path(sys.argv[1])
data = json.loads((root/'promotions.json').read_text())
registry = {}
names = {}
missing = []
counts = {}
def count(k): counts[k] = counts.get(k,0)+1
for m in data['merchants']:
    slug = m['page'].rstrip('/').split('/')[-1]
    p = {'name':m['merchant'],'network':m['network'],'link':m.get('tracked_url')}
    registry[slug] = (p,m)
    names[m['merchant'].casefold()] = slug
    m['tracked_url'] = merchant_link(p)
    m['link_status'] = 'tracked' if m['tracked_url'] else 'missing'
    count('merchants')
    if not m['tracked_url']: missing.append({'kind':'merchant','name':m['merchant'],'slug':slug})
    for o in m['offers']:
        count('offers')
        o['link'] = offer_link(o,p)
        o['link_status'] = 'tracked' if o['link'] else 'missing'
        if not o['link']: missing.append({'kind':'offer','name':m['merchant'],'code':o['code']})
(root/'promotions.json').write_text(json.dumps(data,ensure_ascii=False,indent=1))
def shopping(slug, code=None, label='Visit website'):
    p,m = registry.get(slug, ({},{}))
    if code:
        matches=[o for o in m.get('offers',[]) if (o.get('code') or '').casefold()==code.casefold()]
        if matches:
            matches.sort(key=lambda o:o.get('status')!='ACTIVE')
            return button(offer_link(matches[0],p),label)
    return button(merchant_link(p),label)
def edit(path, fn):
    s=path.read_text(); t=fn(s)
    if s!=t: path.write_text(t)
def valid_anchors(s):
    # Existing network links must carry our publisher ID. No plain merchant fallback.
    def fix(m):
        tag,href,body=m.groups()
        if not href.startswith(("https://", "http://")): return m.group(0)
        if not identity(html.unescape(href)):
            count('blocked_untracked_anchors')
            return '<span class="affiliate-unavailable">Shopping link unavailable</span>'
        return m.group(0)
    return re.sub(r'(<a\b(?=[^>]*\brel="[^"]*sponsored)[^>]*?href=")([^"]+)("[^>]*>.*?</a>)',fix,s,flags=re.S)
def table(s, slug=None):
    def tbl(m):
        frag=m.group()
        frag=frag.replace('</tr></thead>','<th>Shop</th></tr></thead>',1)
        def row(r):
            row=r.group()
            if '<th>' in row: return row
            link=re.search(r'href="/promo-codes/([^/]+)/"',row)
            code=re.search(r'<code>(.*?)</code>',row)
            if not code:return row
            code=html.unescape(code.group(1))
            target=slug or (link.group(1) if link else None)
            brand=None
            if not target:
                brand=re.search(r'<td>(.*?)</td>',row,re.S)
                if brand: target=names.get(html.unescape(re.sub('<[^>]+>','',brand.group(1))).strip().casefold())
            if not target and brand:
                aliases={'high tide':'Smoke Cartel','dr. dabber':'Dr.Dabber','orbit mobile':'Orbit Mobile'}
                target=names.get(aliases.get(html.unescape(re.sub('<[^>]+>','',brand.group(1))).strip().casefold(),'').casefold())
            action=shopping(target,code,'Shop now')
            if 'unavailable' in action:count('coupon_rows_missing')
            count('coupon_rows')
            return row[:-5]+'<td>'+action+'</td></tr>'
        return re.sub(r'<tr>.*?</tr>',row,frag,flags=re.S)
    return re.sub(r'<table class="(?:codes|offers)">.*?</table>',tbl,s,flags=re.S)
def add_search(s):
    return s.replace("'<span class=\"go\">View Codes &amp; Deals &rarr;</span></a>';","'<span class=\"go\">View Codes &amp; Deals &rarr;</span></a>'+ '<div class=\"result-shop\">'+(m.u?'<a class=\"affiliate-shop\" href=\"'+esc(m.u)+'\" rel=\"sponsored nofollow noopener\" target=\"_blank\">Visit website ↗</a>':'<span class=\"affiliate-unavailable\">Shopping link unavailable</span>')+'</div>';")
def directory(s):
    def d(m):
        return f'<div class="affiliate-directory-item">{m.group(0)}{shopping(m.group(1))}</div>'
    s=re.sub(r'<a href="/promo-codes/([^/]+)/">[^<]*<span class="n">.*?</span></a>',d,s)
    return add_search(table(valid_anchors(s)))
edit(root/'promo-codes/index.html',directory)
for slug,(p,m) in registry.items():
    path=root/'promo-codes'/slug/'index.html'
    if not path.exists():missing.append({'kind':'missing_page','name':m['merchant']});continue
    def page(s):
        s=valid_anchors(s)
        s=re.sub(r'(<p class="verified">.*?</p>)',lambda x:x.group(0)+'<div class="merchant-shop-primary">'+shopping(slug,label='Visit '+p['name']+' website')+'</div>',s,count=1,flags=re.S)
        s=table(s,slug)
        # Current sales already contain tracked anchors; render them as explicit buttons.
        s=re.sub(r'(<ul class="sales">)(.*?)(</ul>)',lambda x:x.group(1)+re.sub(r'<a href="([^"]+)"([^>]*rel="[^"]*sponsored[^"]*"[^>]*)>(.*?)</a>',lambda y:y.group(3)+' '+button(html.unescape(y.group(1)),'Claim deal'),x.group(2),flags=re.S)+x.group(3),s,flags=re.S)
        return s
    edit(path,page)
for f in (root/'promo-codes').glob('*/index.html'):
    if f.parent.name not in registry:
        # Old alias pages should not receive guessed URLs.
        count('legacy_pages')
        edit(f,valid_anchors)
def home(s):
    return add_search(re.sub(r'<a class="cbox" href="/promo-codes/([^/]+)/">.*?</a>',lambda m:'<div class="featured-code">'+m.group(0)+shopping(m.group(1))+'</div>',valid_anchors(s)))
edit(root/'index.html',home)
for f in [root/x/'index.html' for x in ('mellow-pixie','pixies-pantry','reviewed-by-dusty')]:
    edit(f,lambda s:add_search(valid_anchors(s)).replace('class="go" href="https://','class="affiliate-shop" href="https://'))
ix=json.loads((root/'search-index.json').read_text())
for m in ix: m['u']=merchant_link(registry.get(m['s'],({},{}))[0])
(root/'search-index.json').write_text(json.dumps(ix,ensure_ascii=False,separators=(',',':')))
for f in (root/'awin-deals').glob('*.json.gz'):
    with gzip.open(f,'rt') as file: rows=json.load(file)
    for o in rows:
        count('deal_records')
        if not identity(o.get('url')): missing.append({'kind':'deal','name':o.get('brand'),'id':o.get('id')})
for f in (root/'awin-deals/categories').glob('*/index.html'):
    edit(f,lambda s:valid_anchors(s).replace('>View deal</a>','>Shop deal ↗</a>'))
edit(root/'awin-deals/index.html',lambda s:s.replace("const link=el('a','View deal','shop');link.href=o.url;link.target='_blank';link.rel='sponsored nofollow noopener';actions.append(link);","let tracked=false;try{const u=new URL(o.url);tracked=u.protocol==='https:'&&['www.awin1.com','awin1.com'].includes(u.hostname)&&u.pathname==='/cread.php'&&u.searchParams.get('awinaffid')==='2520915'&&/^\\d+$/.test(u.searchParams.get('awinmid')||'')}catch{}if(tracked){const link=el('a','Shop deal ↗','shop');link.href=o.url;link.target='_blank';link.rel='sponsored nofollow noopener';actions.append(link)}else{actions.append(el('span','Shopping link unavailable','shop-missing'))}"))
# Sponsored display creative URLs are separate from the offer catalog.
ads=json.loads((root/'ads.json').read_text())
for rows in ads['own'].values():
    for a in rows:count('ad_creatives');assert identity(a['h']),a['h']
(root/'site.css').write_text((root/'site.css').read_text()+(Path(__file__).parent/'site.css').read_text().split('/* Affiliate shopping actions')[1].join(['\n/* Affiliate shopping actions','']))
print(json.dumps({'counts':counts,'missing':missing},indent=2))
