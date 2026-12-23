#!/usr/bin/env python3
"""Write the Content-Security-Policy meta tag into every HTML page.

  python3 scripts/apply-csp.py          update all pages (run after editing or generating pages)
  python3 scripts/apply-csp.py --check  fail if a page is missing the tag or its hashes are stale

Inline scripts are allowed by hash only, so any edit to one needs a re-run. CI runs --check.
"""
import base64
import hashlib
import html
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLARITY = 'https://*.clarity.ms'  # https://learn.microsoft.com/clarity/setup-and-installation/clarity-csp
CHARSET = '<meta charset="utf-8">'
TAG_RE = re.compile(re.escape(CHARSET) + r'<meta http-equiv="Content-Security-Policy" content="[^"]*">')
# Element contents that the browser treats as raw text, so tags inside them are not real tags.
SCRIPT_RE = re.compile(r'<script\b([^>]*)>(.*?)</script>', re.S | re.I)


def inline_hashes(page):
    hashes = []
    for attrs, body in SCRIPT_RE.findall(page):
        if re.search(r'\bsrc=', attrs) or 'application/ld+json' in attrs or not body:
            continue
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        source = f"'sha256-{digest}'"
        if source not in hashes:
            hashes.append(source)
    return hashes


def policy(page):
    return '; '.join([
        "default-src 'self'",
        ' '.join(["script-src 'self'", *inline_hashes(page), CLARITY]),
        "style-src 'self' 'unsafe-inline'",
        f"img-src 'self' data: {CLARITY} https://c.bing.com",
        f"connect-src 'self' {CLARITY} https://c.bing.com",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
    ])


def apply(page, name):
    page = TAG_RE.sub(CHARSET, page, count=1)
    if CHARSET not in page:
        raise SystemExit(f'{name}: {CHARSET} not found')
    tag = f'<meta http-equiv="Content-Security-Policy" content="{html.escape(policy(page), quote=False)}">'
    return page.replace(CHARSET, CHARSET + tag, 1)


def main():
    check = '--check' in sys.argv[1:]
    stale = []
    for path in sorted(ROOT.rglob('*.html')):
        name = path.relative_to(ROOT).as_posix()
        old = path.read_bytes().decode('utf-8')
        new = apply(old, name)
        if new != old:
            stale.append(name)
            if not check:
                path.write_bytes(new.encode('utf-8'))
    if check and stale:
        print('CSP is missing or out of date. Run: python3 scripts/apply-csp.py')
        print('\n'.join(stale))
        return 1
    print(f'{len(stale)} page(s) ' + ('stale' if check else 'updated'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
