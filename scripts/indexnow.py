"""Send the site's address list to IndexNow (Bing, Yandex, Seznam, Naver).

    python scripts/indexnow.py https://www.momentumclips.com

Reads the live sitemap, checks the key file is served, then posts the list once.
Google does not take part in IndexNow: it reads the sitemap through Search Console.
Run it again after new films or pages go live. Exit code 0 means the list was accepted.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.utils.seo import INDEXNOW_KEY  # noqa: E402

AGENT = {'User-Agent': 'Mozilla/5.0 (compatible; site-indexnow)'}


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=40) as answer:
        return answer.status, answer.read().decode('utf-8', 'replace')


def main(site):
    site = site.rstrip('/')
    host = site.split('://', 1)[1]
    key_address = f'{site}/{INDEXNOW_KEY}.txt'
    status, body = fetch(key_address)
    if status != 200 or body.strip() != INDEXNOW_KEY:
        print('The key file is not served yet:', key_address, status)
        return 1
    print('key file served: yes')

    _, xml = fetch(site + '/sitemap.xml')
    addresses = [loc for loc in re.findall(r'<loc>([^<]*)</loc>', xml) if loc.startswith(site + '/')]
    if not addresses:
        print('The sitemap lists no addresses.')
        return 1
    payload = json.dumps({'host': host, 'key': INDEXNOW_KEY, 'keyLocation': key_address,
                          'urlList': addresses}).encode('utf-8')
    request = urllib.request.Request('https://api.indexnow.org/indexnow', data=payload, method='POST',
                                     headers={'Content-Type': 'application/json; charset=utf-8', **AGENT})
    try:
        with urllib.request.urlopen(request, timeout=40) as answer:
            status = answer.status
    except urllib.error.HTTPError as error:
        print('IndexNow refused the list:', error.code, error.read().decode('utf-8', 'replace')[:300])
        return 1
    print('addresses sent:', len(addresses))
    for address in addresses:
        print('  ', address)
    print('IndexNow answered:', status, '(200 and 202 both mean accepted)')
    return 0 if status in (200, 202) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'https://www.momentumclips.com'))
