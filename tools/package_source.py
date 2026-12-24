"""Build deployment ZIP from an explicit allowlist."""
import argparse
import json
from pathlib import Path
import zipfile

FILES = (
    'README.md', 'requirements.txt', 'config.example.json', 'main.py',
    'runtime_common.py', 'install.cmd', 'start.bat', 'run_proxy_vista_py36.bat',
    'run_proxy_wmc.bat', 'epg/align_m3u.py', 'channel_list/validate_current.py',
    'add_virtual_wmc_tuners.ps1', 'fix_virtual_hdhr_registry.ps1',
    'prefer_virtual_wmc_tuners.ps1', 'register_virtual_bda_filters.ps1',
    'repair_hdhr_port.ps1', 'vista_helper/VistaGuideImport.cs',
    'vista_helper/bin/HDHRProxyWMC-VistaGuideImport.exe',
    'hdhr_proxy/__init__.py', 'hdhr_proxy/channel_directory.py',
    'hdhr_proxy/channel_layout.py', 'hdhr_proxy/config.py',
    'hdhr_proxy/discovery.py', 'hdhr_proxy/guide_match.py',
    'hdhr_proxy/hardware.py', 'hdhr_proxy/http_server.py',
    'hdhr_proxy/http_utils.py', 'hdhr_proxy/m3u_parser.py',
    'hdhr_proxy/mxf.py', 'hdhr_proxy/parent_watchdog.py',
    'hdhr_proxy/probe.py', 'hdhr_proxy/streamer.py',
    'hdhr_proxy/tuner_types.py', 'hdhr_proxy/vista_guide.py',
    'hdhr_proxy/xmltv.py', 'hdhr_proxy/dsmcc.py', 'hdhr_proxy/dvb_eit.py', 'hdhr_proxy/ts_probe.py',
)

def build(root, output):
    root = Path(root).resolve()
    output = Path(output).resolve()
    config = json.loads((root / 'config.example.json').read_text(encoding='utf-8'))
    if any(config.get(k) for k in ('m3u_url','xmltv_url','channel_mapping','hls_base_url','m3u_files','m3u_urls')) or config.get('m3u_file') != 'playlists/channels.m3u':
        raise ValueError('Non-generic sample config')
    for name in FILES:
        source = root / name
        if not source.is_file() or source.is_symlink() or root not in source.resolve().parents:
            raise ValueError('Missing or unsafe source: ' + name)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(str(output), 'w', zipfile.ZIP_DEFLATED) as z:
        for name in FILES:
            z.write(str(root / name), name)
        z.writestr('playlists/README.txt', 'Place your own authorized M3U/M3U8 here.\n')
    with zipfile.ZipFile(str(output)) as z:
        assert set(z.namelist()) == set(FILES) | {'playlists/README.txt'}
        assert z.testzip() is None
    return output

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True)
    p.add_argument('--root', default=str(Path(__file__).resolve().parents[1]))
    args = p.parse_args()
    print(build(args.root, args.output))
