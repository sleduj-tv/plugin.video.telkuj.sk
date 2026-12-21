import json
import re
import xbmc
import xbmcaddon
from urllib.parse import quote, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

CHANNELS = {'prima': 'Prima', 'prima_cool': 'Prima Cool', 'prima_zoom': 'Prima Zoom', 'prima_love': 'Prima Love', 'prima_max': 'Prima Max', 'prima_krimi': 'Prima Krimi', 'prima_news': 'CNN Prima NEWS', 'prima_star': 'Prima Star', 'prima_show': 'Prima Show', 'prima_sport': 'Prima Sport'}
PRODUCTS = {'prima': 'id-p111013', 'prima_cool': 'id-p111014', 'prima_zoom': 'id-p111015', 'prima_love': 'id-p111016', 'prima_max': 'id-p111017', 'prima_krimi': 'id-p432829', 'prima_news': 'id-p650443', 'prima_star': 'id-p846043', 'prima_show': 'id-p899572', 'prima_sport': 'id-p2490737'}
ENDPOINT = 'https://api.play-backend.iprima.cz/api/v1/products/'
API_PROXY = 'http://srv2.tivif.eu/proxy.php?url='
HEADERS = {'Accept': 'application/vnd.apple.mpegurl, */*', 'Referer': 'https://www.iprima.cz/'}
LOCAL_PORT = 48650  # lokalny server zo service.py (rewrite HLS playlistu)
ALLOWED_HOST_SUFFIXES = ('.cra.cz', '.iprima.cz')


def _log(message):
    xbmc.log('[Telkuj.sk][Prima] ' + message, xbmc.LOGINFO)


def _probe(url, stage, method='GET', read_body=True):
    # Do not log URLs, query strings, response bodies, or keys.
    try:
        with urlopen(Request(url, headers=HEADERS, method=method), timeout=5) as response:
            _log('%s: HTTP %s (%s)' % (stage, response.getcode(), method))
            if method == 'GET' and read_body:
                return response.geturl(), response.read(256 * 1024).decode('utf-8-sig', errors='replace')
    except HTTPError as exc:
        _log('%s: HTTP %d (%s)' % (stage, exc.code, method))
    except (OSError, ValueError) as exc:
        _log('%s: %s (%s)' % (stage, type(exc).__name__, method))
    return None


def diagnose_manifest(url, use_proxy=False):
    # Manifest a segmenty sa kontroluju priamo, AES kluc cez proxy ak je zapnuta.
    result = _probe(url, 'Manifest 1')
    if not result:
        return
    base, body = result
    for _ in range(2):
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if not lines or lines[0] != '#EXTM3U':
            _log('Manifest: invalid HLS response')
            return
        variant = next((lines[i + 1] for i, line in enumerate(lines[:-1])
                        if line.startswith('#EXT-X-STREAM-INF:') and not lines[i + 1].startswith('#')), None)
        if not variant:
            break
        result = _probe(urljoin(base, variant), 'Secondary manifest')
        if not result:
            return
        base, body = result
    else:
        _log('Manifest: nesting limit reached')
        return
    key = next((re.search(r'URI="([^"]+)"', line) for line in lines
                if line.startswith('#EXT-X-KEY:') and 'URI="' in line), None)
    if key:
        key_url = urljoin(base, key.group(1))
        if use_proxy:
            key_url = _proxy_url(key_url)
        _probe(key_url, 'AES key (status only)', 'GET', read_body=False)
    segment = next((line for line in lines if not line.startswith('#')), None)
    if segment:
        _probe(urljoin(base, segment), 'First segment (HEAD only)', 'HEAD')


def _proxy_url(url):
    return API_PROXY + quote(url, safe='')


def _api_url(url, addon):
    if not addon.getSettingBool('prima_use_proxy'):
        return url
    return _proxy_url(url)


def _fetch_text(url):
    with urlopen(Request(url, headers=HEADERS), timeout=10) as response:
        return response.geturl(), response.read(512 * 1024).decode('utf-8-sig', errors='replace')


def is_allowed_source(url):
    parts = urlsplit(url)
    host = (parts.hostname or '').lower()
    return parts.scheme in ('http', 'https') and host.endswith(ALLOWED_HOST_SUFFIXES)


def _best_variant(lines):
    best, best_bw = None, -1
    for i, line in enumerate(lines[:-1]):
        if not line.startswith('#EXT-X-STREAM-INF:') or lines[i + 1].startswith('#'):
            continue
        match = re.search(r'BANDWIDTH=(\d+)', line)
        bandwidth = int(match.group(1)) if match else 0
        if bandwidth > best_bw:
            best, best_bw = lines[i + 1], bandwidth
    return best


def build_playlist(master_url):
    """Nacita (priamo) master + media playlist, segmenty spravi absolutne
    a URI AES kluca prepise cez proxy. Vrati text media playlistu."""
    base, body = _fetch_text(master_url)
    for _ in range(2):
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if not lines or lines[0] != '#EXTM3U':
            raise ValueError('Prima: neplatny HLS playlist.')
        variant = _best_variant(lines)
        if not variant:
            break
        base, body = _fetch_text(urljoin(base, variant))
    else:
        raise ValueError('Prima: prilis vela vnorenych playlistov.')

    def fix_uri(match, proxy):
        absolute = urljoin(base, match.group(1))
        return 'URI="%s"' % (_proxy_url(absolute) if proxy else absolute)

    out = []
    for line in lines:
        if line.startswith('#EXT-X-KEY:'):
            line = re.sub(r'URI="([^"]+)"', lambda m: fix_uri(m, True), line)
        elif line.startswith('#EXT-X-MAP:'):
            line = re.sub(r'URI="([^"]+)"', lambda m: fix_uri(m, False), line)
        elif not line.startswith('#'):
            line = urljoin(base, line)
        out.append(line)
    return '\n'.join(out) + '\n'


def _local_stream(stream):
    """Prepne prehravanie na lokalny server (service.py); ak nebezi, vrati povodnu URL."""
    base = 'http://127.0.0.1:%d' % LOCAL_PORT
    try:
        with urlopen(base + '/health', timeout=1) as response:
            if response.getcode() == 200:
                return base + '/prima.m3u8?u=' + quote(stream, safe='')
    except (OSError, ValueError):
        pass
    _log('Lokalny server nebezi, AES kluc nepojde cez proxy (restartuj Kodi).')
    return stream


def parse_response(data):
    if not isinstance(data, dict) or data.get('error') or data.get('isBlocked'):
        raise ValueError('Prima: API odmietlo vysielanie.')
    candidates = []
    for item in data.get('streamInfos') or []:
        if not isinstance(item, dict) or item.get('drm') or item.get('isBlocked'):
            continue
        url = item.get('url')
        if not isinstance(url, str):
            continue
        parsed = urlsplit(url)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname:
            continue
        path = parsed.path.lower()
        if not path.endswith('.m3u8'):
            continue
        quality = str(item.get('quality', '')).lower()
        score = 3 if path.endswith('hd.m3u8') else (0 if path.endswith('lq.m3u8') else (2 if quality in ('hd', '1080p', '720p') else 1))
        candidates.append((score, url))
    if not candidates:
        raise ValueError('Prima: dostupny HLS stream sa nenasiel.')
    return max(candidates, key=lambda x: x[0])[1].replace('|', '%7C')


def prefer_hd(url):
    """Try the public HD sibling only for an LQ playlist returned by the API."""
    parts = urlsplit(url)
    if not parts.path.endswith('lq.m3u8'):
        return url
    hd = urlunsplit(parts._replace(path=parts.path[:-len('lq.m3u8')] + 'hd.m3u8'))
    try:
        request = Request(hd, headers={'Accept': 'application/vnd.apple.mpegurl, */*', 'Referer': 'https://www.iprima.cz/'})
        with urlopen(request, timeout=5) as response:
            if response.read(1024).lstrip(b'\xef\xbb\xbf \r\n\t').startswith(b'#EXTM3U'):
                return hd
    except (OSError, URLError):
        pass
    return url


def resolve(channel):
    if channel not in PRODUCTS:
        raise ValueError('Neznama stanica Prima.')
    addon = xbmcaddon.Addon()
    url = _api_url(ENDPOINT + PRODUCTS[channel] + '/play', addon)
    diagnostic = addon.getSettingBool('prima_diagnostics')
    try:
        with urlopen(Request(url, headers={'Accept': 'application/json'}), timeout=15) as response:
            if diagnostic:
                _log('Play API: HTTP %s' % response.getcode())
            stream = parse_response(json.load(response))
        stream = prefer_hd(stream)
        use_proxy = addon.getSettingBool('prima_use_proxy')
        if diagnostic:
            diagnose_manifest(stream, use_proxy)
        if use_proxy:
            stream = _local_stream(stream)
        return stream
    except HTTPError as exc:
        if diagnostic:
            _log('Play API: HTTP %d' % exc.code)
        if exc.code in (401, 403, 451):
            raise ValueError('Prima: pristup k vysielaniu bol odmietnuty (HTTP %d).' % exc.code) from None
        raise


HBO_CHANNELS = {'hbo': 'HBO', 'hbo2': 'HBO 2', 'hbo3': 'HBO 3'}
HBO_STREAMS = {
    'hbo': ('https://prima-ott-live-prot.ssl.cdn.cra.cz/origin/play/prima/hbo_adria/manifest.mpd',
            'abc1b07a5e6f91233c70d6c4eedd5547:aed48e9dff54614d86f517fd1c0c6db2'),
    'hbo2': ('https://prima-ott-live-prot.ssl.cdn.cra.cz/origin/play/prima/hbo_adria2/manifest.mpd',
             '9b7a5257d6b29498766ff016d723660f:00c2540730181d13a3e7b07a4e8f98d8'),
    'hbo3': ('https://prima-ott-live-prot.ssl.cdn.cra.cz/origin/play/prima/hbo_adria3/manifest.mpd',
             'ddf14b14886b354e34dbc8e4a6b76fb6:4a4834e71082db20a8863d226c2ae7d4'),
}


def hbo_enabled():
    return xbmcaddon.Addon().getSettingBool('hbo_enabled')


def is_hbo(channel):
    return channel in HBO_CHANNELS


def license_key(channel):
    entry = HBO_STREAMS.get(channel)
    return entry[1] if entry else None


def diagnose_mpd(url):
    result = _probe(url, 'MPD')
    if not result:
        return
    _log('MPD: %s' % ('ok' if '<MPD' in result[1] else 'missing MPD element'))


def resolve_hbo(channel):
    """Vrati (mpd_url, mime). Kluc sa cita zvlast cez license_key()."""
    entry = HBO_STREAMS.get(channel)
    if not entry:
        raise ValueError('Neznama HBO stanica.')
    if xbmcaddon.Addon().getSettingBool('prima_diagnostics'):
        diagnose_mpd(entry[0])
    return entry[0], 'application/dash+xml'
