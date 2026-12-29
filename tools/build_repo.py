"""Build the Kodi repository artifacts of Day-Anger.

A Kodi repository is a folder laid out like this:

    addons.xml                                 the index every box reads
    addons.xml.gz / addons.xml.sha256          the index as served (<info>/<checksum>)
    addons/<addon-id>/addon.xml                the manifest of each add-on
    addons/<addon-id>/<addon-id>-<ver>.zip     the archive Kodi installs
    addons/<addon-id>/<id>-<ver>.zip.sha256    its hash (<hashes>sha256)
    addons/<addon-id>/<path from <assets>>     the art Kodi shows in the list
    addons/<addon-id>/changelog-<ver>.txt      the update note

The add-ons themselves live in their own projects: --addon points at the
folder holding the add-on's addon.xml (its project root, or the add-on
folder inside a project).  The project's own build_zip.py builds the
archive; the --dev suffix (-rN) a builder adds to the archive name is
dropped here, because Kodi asks for <id>-<version>.zip only.  Without
--addon only the repository add-on and the index are built.

Run: python tools/build_repo.py [--addon ../context.addtolib]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
ADDONS_DIR = os.path.join(ROOT, 'addons')
REPO_ADDON_ID = 'repository.dayanger'
REPO_ADDON_DIR = os.path.join(ROOT, REPO_ADDON_ID)


def _identity(addon_xml: str) -> tuple:
    """The id and the version a manifest declares."""
    with open(addon_xml, encoding='utf-8') as stream:
        text = stream.read()
    addon = re.search(r'<addon\b[^>]*\bid="([^"]+)"', text)
    version = re.search(r'<addon\b[^>]*\bversion="([^"]+)"', text)
    if not addon or not version:
        raise SystemExit('build_repo: no id/version in %s' % addon_xml)
    return addon.group(1), version.group(1)


def _version(addon_xml: str) -> str:
    return _identity(addon_xml)[1]


def _copy(source: str, destination: str) -> None:
    parent = os.path.dirname(destination)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(source, 'rb') as src, open(destination, 'wb') as dst:
        dst.write(src.read())


def _assets(addon_root: str) -> list:
    """Relative paths of the art the manifest's <assets> element names.

    Kodi builds the URL of an asset as <artdir>/<id>/<path from the manifest>
    (AddonInfoBuilder: additive to assetBasePath), so the file has to be
    published under the same relative path: resources/media/icon.png stays
    resources/media/icon.png, not icon.png.
    """
    root = ET.parse(os.path.join(addon_root, 'addon.xml')).getroot()
    out = []
    for assets in root.findall(
            './extension[@point="xbmc.addon.metadata"]/assets'):
        for node in assets:
            text = (node.text or '').strip()
            if text:
                out.append(text)
    return out


def _copy_assets(addon_root: str, target: str) -> None:
    for rel in _assets(addon_root):
        source = os.path.join(addon_root, rel)
        if os.path.isfile(source):
            _copy(source, os.path.join(target, rel))


def _write_hash(path: str) -> None:
    """Write <archive>.sha256 next to the archive.

    The repository directory declares <hashes>sha256</hashes>: Kodi reads the
    hash from the response header of the archive or, when the host sends
    none (GitHub Pages), from this file.  Written as bytes, so the newline
    stays LF on Windows too.
    """
    with open(path, 'rb') as stream:
        digest = hashlib.sha256(stream.read()).hexdigest()
    with open(path + '.sha256', 'wb') as stream:
        stream.write((digest + '\n').encode('ascii'))


def _zip_addon(source: str, addon_id: str, out: str) -> None:
    """Zip an add-on folder the way Kodi wants it: the folder comes first.

    Built exactly like the add-on archive itself (build_zip.py): a ZipInfo
    entry for the folder and Windows entry metadata for the files (DOS
    create_system, Windows attributes), so the archive is the same whichever
    machine built it.
    """
    # deflated like every other add-on archive of the repository
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED,
                         compresslevel=9) as archive:
        folder = zipfile.ZipInfo(addon_id + '/')
        folder.create_system = 0
        archive.writestr(folder, b'')
        for dirpath, dirnames, filenames in os.walk(source):
            dirnames[:] = sorted(dirnames)
            for name in sorted(filenames):
                if name.lower().endswith('.zip'):
                    continue  # a built archive never ships inside the add-on
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, source).replace(os.sep, '/')
                info = zipfile.ZipInfo.from_file(full, addon_id + '/' + rel)
                info.create_system = 0
                info.external_attr = 0x81B60000
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(full, 'rb') as stream:
                    data = stream.read()
                archive.writestr(info, data,
                                 compress_type=zipfile.ZIP_DEFLATED,
                                 compresslevel=9)


def _latest_zip(directory: str, addon_id: str, version: str) -> str:
    """The archive the builder produced for this id and version.

    Prefer the exact <id>-<version>.zip; a builder that always appends its
    own rN (build_zip of script.elementum.torrentapi) leaves only suffixed
    archives, so the freshest one of those is taken and renamed later.
    """
    exact = os.path.join(directory, '%s-%s.zip' % (addon_id, version))
    if os.path.isfile(exact):
        return exact
    prefix = '%s-%s-' % (addon_id, version)
    candidates = [os.path.join(directory, name)
                  for name in os.listdir(directory)
                  if name.startswith(prefix) and name.endswith('.zip')]
    if not candidates:
        raise SystemExit('build_repo: no archive for %s %s in %s'
                         % (addon_id, version, directory))
    return max(candidates, key=os.path.getmtime)


def _project_of(addon_root: str) -> str:
    """The folder that holds build_zip.py of this add-on project."""
    if os.path.isfile(os.path.join(addon_root, 'build_zip.py')):
        return addon_root
    parent = os.path.dirname(addon_root)
    if os.path.isfile(os.path.join(parent, 'build_zip.py')):
        return parent
    raise SystemExit('build_repo: no build_zip.py for %s' % addon_root)


def _build_addon(addon_root: str) -> None:
    addon_id, version = _identity(os.path.join(addon_root, 'addon.xml'))
    project = _project_of(addon_root)
    # the add-on archive is built by its own script - one builder per format
    subprocess.run(
        [sys.executable, os.path.join(project, 'build_zip.py')],
        check=True, cwd=project,
    )
    built = _latest_zip(os.path.join(project, 'Target'), addon_id, version)
    target = os.path.join(ADDONS_DIR, addon_id)
    if os.path.isdir(target):
        shutil.rmtree(target)  # drop the artifacts of earlier versions
    os.makedirs(target)
    archive = os.path.join(target, '%s-%s.zip' % (addon_id, version))
    _copy(built, archive)
    _write_hash(archive)
    _copy(os.path.join(addon_root, 'addon.xml'), os.path.join(target, 'addon.xml'))
    _copy_assets(addon_root, target)
    changelog = os.path.join(addon_root, 'changelog.txt')
    if os.path.isfile(changelog):
        _copy(changelog, os.path.join(target, 'changelog-%s.txt' % version))


def _build_repository_addon() -> None:
    version = _version(os.path.join(REPO_ADDON_DIR, 'addon.xml'))
    target = os.path.join(ADDONS_DIR, REPO_ADDON_ID)
    os.makedirs(target, exist_ok=True)
    archive = os.path.join(target, '%s-%s.zip' % (REPO_ADDON_ID, version))
    _zip_addon(REPO_ADDON_DIR, REPO_ADDON_ID, archive)
    _write_hash(archive)
    _copy(os.path.join(REPO_ADDON_DIR, 'addon.xml'), os.path.join(target, 'addon.xml'))
    _copy_assets(REPO_ADDON_DIR, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--addon',
        default=None,
        help='path to an add-on project to publish (omit to build only '
             'the repository add-on and the index)',
    )
    args = parser.parse_args()
    if args.addon:
        addon_root = os.path.abspath(args.addon)
        if not os.path.isfile(os.path.join(addon_root, 'addon.xml')):
            raise SystemExit('build_repo: not an add-on project: %s' % addon_root)
        _build_addon(addon_root)

    _build_repository_addon()

    sys.path.insert(0, TOOLS)
    import gen_index
    gen_index.main()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
