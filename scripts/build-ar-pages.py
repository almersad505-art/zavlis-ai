#!/usr/bin/env python3
"""Build standalone Arabic pages (<name>-ar.html) from the Arabic template
inside each bilingual English page, link both with hreflang, and add them to sitemap.xml.
Idempotent: safe to re-run after editing any bilingual English page."""
import re, json, html, os, datetime, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://almersad505-art.github.io/zavlis-ai/'
REVIEWS = sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(ROOT, '*.html'))
                 if not f.endswith('-ar.html') and 'id="content-ar"' in open(f, encoding='utf-8').read())
LD_RE = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
HREFLANG_RE = re.compile(r'\n?<link rel="alternate" hreflang="[^"]+" href="[^"]+">')

def dump(d): return json.dumps(d, ensure_ascii=False, separators=(',', ':'))
def txt(h): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h))).strip()
def attr_esc(s): return html.escape(s, quote=True)

def faq_pairs(t):
    m = re.search(r'<section class="faq".*?</section>', t, re.S)
    return [(txt(q), txt(a)) for q, a in re.findall(r'<details><summary>(.*?)</summary><p>(.*?)</p></details>', m.group(0), re.S)] if m else []

def faq_node(url, lang, qa):
    return {"@type": "FAQPage", "@id": url + "#faq", "inLanguage": lang,
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}

def hreflang(en_url, ar_url):
    return (f'\n<link rel="alternate" hreflang="ar" href="{ar_url}">'
            f'\n<link rel="alternate" hreflang="en" href="{en_url}">'
            f'\n<link rel="alternate" hreflang="x-default" href="{en_url}">')

def ar_links(body):
    def fix(m):
        href = m.group(1)
        if href.startswith(('http', '#', 'mailto:')): return m.group(0)
        path, _, frag = href.partition('#')
        name = path[:-5] if path.endswith('.html') else None
        if name in REVIEWS: new = f'{name}-ar.html'
        elif path.endswith('.html'): new = f'{path}?lang=ar'
        else: return m.group(0)
        return f'href="{new}' + (f'#{frag}' if frag else '') + '"'
    return re.sub(r'href="([^"]+)"', fix, body)

def switch_link(body, target, lang_label):
    return re.sub(r'<button type="button" class="language-switch" data-language="(en|ar)" aria-label="([^"]*)">(.*?)</button>',
                  lambda m: f'<a class="language-switch" href="{target}" hreflang="{lang_label}" aria-label="{m.group(2)}">{m.group(3)}</a>', body, flags=re.S)

def build(name):
    en_path = os.path.join(ROOT, name + '.html'); ar_file = name + '-ar.html'
    s = open(en_path, encoding='utf-8').read()
    en_url, ar_url = BASE + name + '.html', BASE + ar_file
    tm_en = re.search(r'<template id="content-en">(.*?)</template>', s, re.S).group(1)
    tm_ar = re.search(r'<template id="content-ar">(.*?)</template>', s, re.S).group(1)
    root_tag = re.search(r'<html[^>]*>', s).group(0)
    ar_title = html.unescape(re.search(r'data-ar-title="([^"]*)"', root_tag).group(1))
    ar_desc = html.unescape(re.search(r'data-ar-description="([^"]*)"', root_tag).group(1))
    qa_en, qa_ar = faq_pairs(tm_en), faq_pairs(tm_ar)

    # --- English page: hreflang, English-only JSON-LD, switch button -> link to Arabic page
    s = HREFLANG_RE.sub('', s)
    s = re.sub(r'(<link rel="canonical" href="[^"]+">)', lambda m: m.group(1) + hreflang(en_url, ar_url), s, count=1)
    d = json.loads(LD_RE.search(s).group(2))
    for n in d['@graph']:
        if n['@type'] in ('WebPage', 'Article'): n['inLanguage'] = 'en'; n.pop('alternativeHeadline', None)
        if n['@type'] == 'FAQPage' and qa_en: n.clear(); n.update(faq_node(en_url, 'en', qa_en))
    s = LD_RE.sub(lambda m: m.group(1) + dump(d) + m.group(3), s, count=1)
    head_end = s.index('<template id="content-en">')
    s = switch_link(s[:head_end], ar_file, 'ar') + s[head_end:]
    s = re.sub(r'(<template id="content-en">)(.*?)(</template>)', lambda m: m.group(1) + switch_link(m.group(2), ar_file, 'ar') + m.group(3), s, flags=re.S)
    open(en_path, 'w', encoding='utf-8').write(s)

    # --- Arabic page
    head = re.search(r'<head>.*?</head>', s, re.S).group(0)
    head = re.sub(r'<title>.*?</title>', f'<title>{html.escape(ar_title, quote=False)}</title>', head)
    head = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{attr_esc(ar_desc)}">', head)
    head = HREFLANG_RE.sub('', head)
    head = re.sub(r'<link rel="canonical" href="[^"]+">', f'<link rel="canonical" href="{ar_url}">' + hreflang(en_url, ar_url), head)
    head = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{attr_esc(ar_title)}">', head)
    head = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{ar_url}">', head)
    head = head.replace('<meta property="og:type"', '<meta property="og:locale" content="ar_SA">\n<meta property="og:type"', 1)
    h1 = txt(re.search(r'<h1>(.*?)</h1>', tm_ar).group(1))
    crumb = txt(re.findall(r'<span>([^<]*)</span></nav>', tm_ar)[0])
    g = []
    for n in json.loads(LD_RE.search(head).group(2))['@graph']:
        t = n['@type']
        if t == 'WebPage': n = dict(n, **{"@id": ar_url + "#page", "name": ar_title, "url": ar_url, "inLanguage": "ar"})
        elif t == 'BreadcrumbList':
            n = {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "الرئيسية", "item": BASE},
                {"@type": "ListItem", "position": 2, "name": crumb, "item": ar_url}]}
        elif t == 'Article': n = dict(n, **{"@id": ar_url + "#article", "headline": h1, "inLanguage": "ar", "mainEntityOfPage": {"@id": ar_url + "#page"}})
        elif t == 'FAQPage' and qa_ar: n = faq_node(ar_url, 'ar', qa_ar)
        g.append(n)
    head = LD_RE.sub(lambda m: m.group(1) + dump({"@context": "https://schema.org", "@graph": g}) + m.group(3), head, count=1)
    body = switch_link(ar_links(tm_ar), name + '.html?lang=en', 'en')
    page = f'<!doctype html>\n<html lang="ar" dir="rtl">{head}<body><div id="site-shell">{body}</div></body></html>\n'
    open(os.path.join(ROOT, ar_file), 'w', encoding='utf-8').write(page)
    return en_url, ar_url

def sitemap(pairs):
    p = os.path.join(ROOT, 'sitemap.xml'); sm = open(p, encoding='utf-8').read()
    today = datetime.date.today().isoformat()
    for en_url, ar_url in pairs:
        if f'<loc>{ar_url}</loc>' in sm: continue
        m = re.search(r'<url><loc>' + re.escape(en_url) + r'</loc>.*?</url>', sm)
        sm = sm[:m.end()] + f'<url><loc>{ar_url}</loc><lastmod>{today}</lastmod></url>' + sm[m.end():]
    open(p, 'w', encoding='utf-8').write(sm)

if __name__ == '__main__':
    pairs = [build(n) for n in REVIEWS]
    sitemap(pairs)
    print(f'built {len(pairs)} Arabic pages')
