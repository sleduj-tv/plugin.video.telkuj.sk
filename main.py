import json
import sys
import os
import xml.etree.ElementTree as ET
from urllib.error import HTTPError, URLError
import xbmcaddon
import xbmcvfs
from urllib.parse import urlencode, parse_qs
import xbmc
import xbmcgui
import xbmcplugin
from resources.lib.channels import CHANNELS, resolve, load_sweet

from resources.lib import epg, sweet, joj, prima
from resources.lib.export import prepare, logo_path, export_playlist

ADDON = xbmcaddon.Addon()
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo('path'))
BASE = sys.argv[0]
HANDLE = int(sys.argv[1])

def error_message(exc):
    if isinstance(exc, HTTPError):
        return 'HTTP chyba zdroja: ' + str(exc.code)
    if isinstance(exc, (URLError, TimeoutError)):
        return 'Pripojenie k zdroju zlyhalo: ' + str(exc)
    if isinstance(exc, ET.ParseError):
        return 'Zdroj EPG nevrátil platné XML: ' + str(exc)
    if isinstance(exc, OSError):
        return 'Chyba súboru alebo systému: ' + str(exc)
    return type(exc).__name__ + ': ' + str(exc)


def export_folder(setting):
    value = ADDON.getSetting(setting).strip()
    return xbmcvfs.translatePath(value) if value else PROFILE


def run():
    m3u_folder = export_folder('m3u_folder')
    epg_folder = export_folder('epg_folder')
    sweet.configure(ADDON.getSetting('sweet_region'))
    args = parse_qs(sys.argv[2].lstrip('?'))
    channel = args.get('channel', [''])[0]
    action = args.get('action', [''])[0]
    if action:
        dialog = xbmcgui.Dialog()
        try:
            prepare(PROFILE)
            if action in ('epg', 'export'):
                load_sweet(PROFILE)
            if action == 'epg':
                epg.refresh(PROFILE, force=True, folder=epg_folder)
                dialog.ok('Telkuj.sk', 'EPG aktualizované: '+epg.path(PROFILE, epg_folder))
            elif action == 'guide':
                if channel.startswith('sweet_'):
                    load_sweet(PROFILE)
                dialog.textviewer(CHANNELS.get(channel, 'EPG'), epg.schedule(PROFILE, channel, epg_folder) or 'Program nie je dostupný. Aktualizuj EPG.')
            elif action == 'export':
                try:
                    epg.refresh(PROFILE, folder=epg_folder)
                except Exception as exc:
                    xbmc.log('[Telkuj.sk] EPG: ' + str(exc), xbmc.LOGERROR)
                    dialog.ok('Telkuj.sk', 'EPG: ' + error_message(exc) + '\nM3U sa vytvorí aj bez aktualizácie EPG.')
                path = export_playlist(PROFILE, ADDON_PATH, m3u_folder, epg_folder)
                dialog.ok('Telkuj.sk', 'M3U playlist bol vytvorený:\n' + path + '\nEPG: ' + epg.path(PROFILE, epg_folder) + '\nV IPTV Simple Client vyber lokálny M3U súbor.')
            elif action == 'paths':
                dialog.ok('Telkuj.sk', 'Logá:\n' + prepare(PROFILE) + '\nPlaylist:\n' + os.path.join(m3u_folder, 'telkuj.m3u') + '\nEPG:\n' + epg.path(PROFILE, epg_folder))
        except Exception as exc:
            xbmc.log('[Telkuj.sk] ' + action + ': ' + str(exc), xbmc.LOGERROR)
            dialog.ok('Telkuj.sk', error_message(exc))
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    if not channel:
        category = args.get('category', [''])[0]
        if category not in ('telkuj', 'sweet'):
            xbmcplugin.setPluginCategory(HANDLE, 'Telkuj.sk')
            logo = os.path.join(ADDON_PATH, 'icon.png')
            for label, params, folder in (
                ('Telkuj.sk kanály', {'category': 'telkuj'}, True),
                ('SWEET.TV – TV zadarmo', {'category': 'sweet'}, True),
                ('Generovať EPG', {'action': 'epg'}, False),
                ('Generovať M3U playlist', {'action': 'export'}, False),
            ):
                item = xbmcgui.ListItem(label=label)
                item.setArt({'thumb': logo, 'icon': logo})
                xbmcplugin.addDirectoryItem(HANDLE, BASE + '?' + urlencode(params), item, folder)
            xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)
            return
        xbmcplugin.setPluginCategory(HANDLE, 'Telkuj.sk kanály' if category == 'telkuj' else 'SWEET.TV – TV zadarmo')
        if category == 'sweet':
            try:
                load_sweet(PROFILE)
            except Exception as exc:
                xbmc.log('[Telkuj.sk] SWEET.TV catalogue: ' + error_message(exc), xbmc.LOGERROR)
                xbmcgui.Dialog().ok('SWEET.TV', error_message(exc))
                xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
                return
        xbmcplugin.setContent(HANDLE, 'videos')
        programmes = epg.current(PROFILE, epg_folder)
        channels = {k: v for k, v in CHANNELS.items() if k not in sweet.CHANNELS}
        if category == 'telkuj' and not prima.hbo_enabled():
            channels = {k: v for k, v in channels.items() if k not in prima.HBO_CHANNELS}
        for key, name in channels.items():
            programme = programmes.get(key)
            title = programme.findtext('title', '') if programme is not None else (sweet.NOW.get(key, '') if category == 'sweet' else '')
            label = name + (' — [COLOR yellow]' + title + '[/COLOR]' if title else '')
            item = xbmcgui.ListItem(label=label)
            if programme is not None:
                item.setInfo('video', {'title': name + ' — ' + title, 'plot': programme.findtext('desc', '')})
            item.addContextMenuItems([('TV program', 'RunPlugin(' + BASE + '?' + urlencode({'action':'guide','channel':key}) + ')')])
            item.setProperty('IsPlayable', 'true')
            logo = logo_path(key, PROFILE, ADDON_PATH) or os.path.join(ADDON_PATH, 'icon.png')
            item.setArt({'thumb': logo, 'icon': logo, 'poster': logo, 'landscape': logo})
            xbmcplugin.addDirectoryItem(HANDLE, BASE + '?' + urlencode({'channel': key}), item, False)
        xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)
        return
    try:
        if channel.startswith('sweet_'):
            load_sweet(PROFILE)
        joj_source = ADDON.getSetting('joj_source')
        joj_quality = ADDON.getSetting('joj_quality')
        new_joj = joj.uses_new_source(channel, joj_source)
        if new_joj and not xbmc.getCondVisibility('System.HasAddon(inputstream.adaptive)'):
            raise ValueError('Pre nový zdroj JOJ nainštaluj a povoľ InputStream Adaptive alebo vyber pôvodný zdroj.')
        stream, mime = resolve(channel, joj_quality, ADDON.getSetting('stvr_format'), ADDON.getSetting('ct_quality'), joj_source)
        item = xbmcgui.ListItem(label=CHANNELS[channel], path=stream)
        if mime == 'application/dash+xml':
            if not xbmc.getCondVisibility('System.HasAddon(inputstream.adaptive)'):
                raise ValueError('Pre MPD nainštaluj a povoľ InputStream Adaptive alebo vyber M3U8 v nastaveniach.')
            item.setProperty('inputstream', 'inputstream.adaptive')
        if prima.is_hbo(channel):
                    item.setProperty('inputstream.adaptive.manifest_type', 'mpd')
                    item.setProperty('inputstream.adaptive.drm_legacy',
                                     'org.w3.clearkey|' + prima.license_key(channel))

        if new_joj:
            item.setProperty('inputstream', 'inputstream.adaptive')
            item.setProperty('inputstream.adaptive.stream_selection_type', 'fixed-res')
            item.setProperty('inputstream.adaptive.config', json.dumps({
                'resolution_limit': joj.RESOLUTIONS.get(joj_quality, '1920x1080')}))
        item.setMimeType(mime)
        item.setContentLookup(False)
        xbmcplugin.setResolvedUrl(HANDLE, True, item)
    except Exception as exc:
        xbmc.log('[Telkuj.sk] Resolver failed: ' + type(exc).__name__, xbmc.LOGERROR)
        message = str(exc) if isinstance(exc, ValueError) and type(exc) is ValueError else 'Nepodarilo sa získať vysielanie. Skontroluj pripojenie a dostupnosť stanice.'
        xbmcgui.Dialog().ok('Telkuj.sk', message)
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())

if __name__ == '__main__':
    run()
