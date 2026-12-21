from resources.lib import sweet, ct, joj, stvr, ta3, nova, markiza, prima, ocko, retro, lux, vantage, senzi, tivio

CHANNELS = dict(ct.CHANNELS)
CHANNELS.update(joj.CHANNELS)
CHANNELS.update(stvr.CHANNELS)
CHANNELS.update(ta3.CHANNELS)
CHANNELS.update(nova.CHANNELS)
CHANNELS.update(markiza.CHANNELS)
CHANNELS.update(prima.CHANNELS)
CHANNELS.update(prima.HBO_CHANNELS)
CHANNELS.update(ocko.CHANNELS)
CHANNELS.update(retro.CHANNELS)
CHANNELS.update(lux.CHANNELS)
CHANNELS.update(vantage.CHANNELS)
CHANNELS.update(senzi.CHANNELS)
CHANNELS.update(tivio.CHANNELS)
TELKUJ_CHANNELS = dict(CHANNELS)

def load_sweet(profile, force=False):
    sweet.load(profile, force)
    CHANNELS.clear()
    CHANNELS.update(TELKUJ_CHANNELS)
    CHANNELS.update(sweet.CHANNELS)


def group(channel):
    if channel in sweet.CHANNELS:
        return 'SWEET.TV'
    if channel in retro.CHANNELS:
        return 'Retro Music TV'
    if channel in lux.CHANNELS:
        return 'TV LUX'
    if channel in vantage.CHANNELS:
        return 'Vantage'
    if channel in senzi.CHANNELS:
        return 'Senzi'
    if channel in tivio.CHANNELS:
        return 'Tivio'
    if channel in ocko.CHANNELS:
        return 'Óčko'
    if channel in prima.HBO_CHANNELS:
        return 'HBO'
    if channel in prima.CHANNELS:
        return 'Prima'
    if channel in markiza.CHANNELS:
        return 'Markiza'
    if channel in nova.CHANNELS:
        return 'Nova'
    if channel in ta3.CHANNELS:
        return 'TA3'
    return 'Česká televize' if channel in ct.CHANNELS else ('STVR' if channel in stvr.CHANNELS else 'JOJ Group')


def resolve(channel, joj_quality='0', stvr_format='0', ct_quality='0', joj_source='0'):
    if channel in sweet.CHANNELS:
        return sweet.resolve(channel)
    if channel in ct.CHANNELS:
        return ct.resolve(channel, ct_quality), 'video/mpeg'
    if channel in joj.CHANNELS:
        return joj.resolve(channel, joj_quality, joj_source), 'application/vnd.apple.mpegurl'
    if channel in stvr.CHANNELS:
        return stvr.resolve(channel, stvr_format)
    if channel in ta3.CHANNELS:
        return ta3.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in nova.CHANNELS:
        return nova.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in markiza.CHANNELS:
        return markiza.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in prima.HBO_CHANNELS:
        return prima.resolve_hbo(channel)
    if channel in prima.CHANNELS:
        return prima.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in ocko.CHANNELS:
        return ocko.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in retro.CHANNELS:
        return retro.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in lux.CHANNELS:
        return lux.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in vantage.CHANNELS:
        return vantage.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in senzi.CHANNELS:
        return senzi.resolve(channel), 'application/vnd.apple.mpegurl'
    if channel in tivio.CHANNELS:
        return tivio.resolve(channel), 'application/vnd.apple.mpegurl'
    raise ValueError('Neznáma stanica.')
