"""Fail closed: only existing publisher-bound network or explicit referral URLs."""
from urllib.parse import urlsplit, parse_qs
from html import escape

AWIN_ID = '2520915'
IMPACT_ID = '5929369'

def identity(url):
    try:
        u = urlsplit(url or '')
        if u.scheme != 'https' or not u.hostname or u.username or u.password:
            return None
        q = parse_qs(u.query)
        if u.hostname in ('www.awin1.com', 'awin1.com'):
            mid = (q.get('awinmid') or q.get('mid') or [''])[0]
            pub = (q.get('awinaffid') or q.get('id') or [''])[0]
            return ('Awin', mid) if mid.isdigit() and pub == AWIN_ID and u.path in ('/cread.php','/awclick.php') else None
        parts = u.path.strip('/').split('/')
        if len(parts) >= 4 and parts[0:2] == ['c', IMPACT_ID] and all(x.isdigit() for x in parts[2:4]):
            return ('Impact', parts[3])
        if q.get('ref') and u.hostname in ('www.dynavap.com','app.viktor.com'):
            return ('Referral', u.hostname)
    except (ValueError, AttributeError):
        pass
    return None

def merchant_link(p):
    url = (p or {}).get('link')
    return url if identity(url) else None

def offer_link(o, p=None):
    """An exact offer URL takes priority when its publisher and merchant match.
    Missing offer URL uses only the registry's tracking link for that merchant."""
    base = merchant_link(p)
    candidate = (o or {}).get('link')
    i = identity(candidate)
    if i and (not base or identity(base) == i or
              ((p or {}).get('network') == 'Awin+Impact' and i[0] == 'Awin')):
        return candidate
    return base

def button(url, label='Visit website', cls='affiliate-shop'):
    if not url:
        return '<span class="affiliate-unavailable">Shopping link unavailable</span>'
    return f'<a class="{cls}" href="{escape(url, quote=True)}" rel="sponsored nofollow noopener" target="_blank">{escape(label)} ↗</a>'
