import os
from urllib.parse import urlencode
from resources.lib.channels import CHANNELS
from resources.lib import sweet, prima

BASE = 'plugin://plugin.video.telkuj.sk/'
LOGO_NAMES = {'CH_1': 'ct1', 'CH_2': 'ct2', 'CH_4': 'ct4', 'CH_24': 'ct24', 'CH_5': 'ctdart', 'joj': 'joj', 'plus': 'plus', 'wau': 'wau', 'joj_news': 'joj24', 'stvr_1': 'stv1', 'stvr_2': 'stv2', 'stvr_3': 'spravy', 'stvr_15': 'stv3', 'ta3': 'ta3', 'nova': 'nova', 'nova_fun': 'novafun', 'nova_lady': 'novalady', 'nova_gold': 'novagold', 'nova_cinema': 'novacinema', 'nova_action': 'novaaction', 'nova_tn': 'tnlive'}

LOGO_NAMES.update({'markiza': 'markiza', 'markiza_doma': 'doma', 'markiza_dajto': 'dajto', 'markiza_krimi': 'krimi', 'markiza_klasik': 'klasik', 'markiza_tn': 'markizatnlive'})

LOGO_NAMES.update({'prima': 'prima', 'prima_cool': 'primacool', 'prima_zoom': 'primazoom', 'prima_love': 'primalove', 'prima_max': 'primamax', 'prima_krimi': 'primakrimi', 'prima_news': 'primanews', 'prima_star': 'primastar', 'prima_show': 'primashow', 'prima_sport': 'primasport'})

LOGO_NAMES.update({'hbo': 'hbo', 'hbo2': 'hbo2', 'hbo3': 'hbo3'})

LOGO_NAMES.update({'ocko': 'ocko', 'ocko_star': 'ockostar', 'ocko_expres': 'ockoexpres'})

LOGO_NAMES.update({'retro': 'retro',
 'lux': 'lux',
 'vantage_music': 'vantagemusic',
 'vantage_base': 'vantagebase',
 'vantage_rock': 'vantagerock',
 'vantage_classic': 'vantageclassic',
 'vantage_dance': 'vantagedance',
 'senzi': 'senzi',
 'ballcasterz': 'ballcasterz',
 'dvtv_extra': 'dvtvextra'})

LOGO_NAMES.update({'family': 'jojfamily', 'jojko': 'jojko', 'cs_mystery': 'csmystery'})

def prepare(profile):
    logos = os.path.join(profile, 'logos')
    os.makedirs(logos, exist_ok=True)
    return logos

def logo_path(channel, profile, addon):
    for folder in (prepare(profile), os.path.join(addon, 'resources', 'logos')):
        path = os.path.join(folder, LOGO_NAMES.get(channel, channel) + '.png')
        if os.path.isfile(path):
            return path
    return sweet.LOGOS.get(channel, '')

def export_playlist(profile, addon, folder=None, epg_folder=None):
    prepare(profile)
    folder = folder or profile
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'telkuj.m3u')
    epg_file = os.path.join(epg_folder or profile, 'telkuj.xml').replace('\\', '/')
    lines = ['#EXTM3U x-tvg-url="' + epg_file.replace('"', '%22') + '"']
    hbo = prima.hbo_enabled()
    for channel, name in CHANNELS.items():
        if channel in prima.HBO_CHANNELS and not hbo:
            continue
        logo = logo_path(channel, profile, addon)
        art = ' tvg-logo="' + logo.replace('\\', '/').replace('"', '%22') + '"' if logo else ''
        lines.append('#EXTINF:-1 tvg-id="' + channel + '" tvg-name="' + name + '"' + art + ',' + name)
        if channel in prima.HBO_CHANNELS:
            lines.append('#KODIPROP:inputstream=inputstream.adaptive')
            lines.append('#KODIPROP:inputstream.adaptive.manifest_type=mpd')
            lines.append('#KODIPROP:inputstream.adaptive.license_type=org.w3.clearkey')
            lines.append('#KODIPROP:inputstream.adaptive.license_key=' + prima.license_key(channel))
        lines.append(BASE + '?' + urlencode({'channel': channel}))
    with open(path + '.tmp', 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    os.replace(path + '.tmp', path)
    return path
