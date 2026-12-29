"""Regenerate addons.xml, addons.xml.gz and addons.xml.sha256 from
addons/*/addon.xml.

The index is served pre-gzipped (Kodi fetches the `.gz` and decompresses it
itself) and its sha256 is published next to it: the repository add-on
declares `<checksum verify="sha256">`, so Kodi checks the digest of the
index before reading it.

Run: python tools/gen_index.py
"""
from __future__ import annotations

import gzip
import hashlib
import os
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS_DIR = os.path.join(ROOT, 'addons')
INDEX_PATH = os.path.join(ROOT, 'addons.xml')


def main() -> None:
    root = ET.Element('addons')
    for addon_id in sorted(os.listdir(ADDONS_DIR)):
        addon_xml = os.path.join(ADDONS_DIR, addon_id, 'addon.xml')
        if not os.path.isfile(addon_xml):
            continue
        root.append(ET.parse(addon_xml).getroot())
    ET.indent(root)
    data = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        + ET.tostring(root, encoding='unicode')
        + '\n'
    ).encode('utf-8')
    with open(INDEX_PATH, 'wb') as f:
        f.write(data)
    # mtime=0: the same index gives the same archive on every build
    packed = gzip.compress(data, compresslevel=9, mtime=0)
    with open(INDEX_PATH + '.gz', 'wb') as f:
        f.write(packed)
    with open(INDEX_PATH + '.sha256', 'wb') as f:
        f.write((hashlib.sha256(packed).hexdigest() + '\n').encode('ascii'))
    print('wrote %s (+ .gz, .sha256) (%d addons)' % (INDEX_PATH, len(root)))


if __name__ == '__main__':
    main()
