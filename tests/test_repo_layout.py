"""Checks of the repository layout and the built artifacts (stdlib only).

Run: python -m unittest discover -s tests
"""
from __future__ import annotations

import hashlib
import gzip
import os
import unittest
import zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ADDON = os.path.join(ROOT, 'repository.dayanger')
PAGES = 'https://day-anger.github.io/repository.dayanger/'


class RepositoryAddonCase(unittest.TestCase):
    def setUp(self):
        self.root = ET.parse(os.path.join(REPO_ADDON, 'addon.xml')).getroot()

    def test_identity(self):
        self.assertEqual(self.root.get('id'), 'repository.dayanger')

    def test_declares_the_pages_index(self):
        dirs = self.root.findall(
            './extension[@point="xbmc.addon.repository"]/dir')
        self.assertEqual(len(dirs), 1)
        directory = dirs[0]
        self.assertEqual(directory.get('minversion'), '21.0.0')
        self.assertEqual(directory.findtext('info'), PAGES + 'addons.xml.gz')
        checksum = directory.find('checksum')
        self.assertEqual(checksum.text, PAGES + 'addons.xml.sha256')
        self.assertEqual(checksum.get('verify'), 'sha256')
        self.assertEqual(directory.findtext('datadir'), PAGES + 'addons/')
        self.assertEqual(directory.findtext('artdir'), PAGES + 'addons/')
        self.assertEqual(directory.findtext('hashes'), 'sha256')

    def test_icon_is_declared_when_present(self):
        icons = self.root.findall(
            './extension[@point="xbmc.addon.metadata"]/assets/icon')
        icon_file = os.path.join(REPO_ADDON, 'icon.png')
        if os.path.isfile(icon_file):
            self.assertEqual([icon.text for icon in icons], ['icon.png'])
        else:
            self.assertEqual(icons, [], 'an icon is declared without a file')


class BuiltArtifactsCase(unittest.TestCase):
    """The tree is checked as built by tools/build_repo.py."""

    def _addons(self):
        addons = os.path.join(ROOT, 'addons')
        self.assertTrue(os.path.isdir(addons), 'repository is not built')
        names = sorted(n for n in os.listdir(addons)
                       if os.path.isdir(os.path.join(addons, n)))
        self.assertTrue(names)
        return addons, names

    def test_the_index_lists_every_addon_and_matches_its_marker(self):
        addons, names = self._addons()
        index = os.path.join(ROOT, 'addons.xml')
        with open(index, 'rb') as stream:
            data = stream.read()
        with open(index + '.gz', 'rb') as stream:
            packed = stream.read()
        self.assertEqual(gzip.decompress(packed), data)
        with open(index + '.sha256', 'rb') as stream:
            marker = stream.read().decode('ascii').strip()
        self.assertEqual(marker, hashlib.sha256(packed).hexdigest())
        ids = [a.get('id') for a in ET.fromstring(data)]
        self.assertEqual(ids, names)
        self.assertIn('repository.dayanger', ids)

    def test_every_addon_folder_carries_the_archive_its_hash_and_art(self):
        addons, names = self._addons()
        for addon_id in names:
            folder = os.path.join(addons, addon_id)
            manifest = ET.parse(os.path.join(folder, 'addon.xml')).getroot()
            version = manifest.get('version')
            archive = os.path.join(
                folder, '%s-%s.zip' % (addon_id, version))
            self.assertTrue(os.path.isfile(archive), archive)
            with open(archive, 'rb') as stream:
                digest = hashlib.sha256(stream.read()).hexdigest()
            with open(archive + '.sha256', encoding='ascii') as stream:
                self.assertEqual(stream.read().strip(), digest)
            # art lives under the same relative path the manifest names
            for assets in manifest.findall(
                    './extension[@point="xbmc.addon.metadata"]/assets'):
                for node in assets:
                    rel = (node.text or '').strip()
                    if rel:
                        self.assertTrue(
                            os.path.isfile(os.path.join(folder, rel)),
                            '%s: declared asset %s is not published'
                            % (addon_id, rel))

    def test_the_addon_folder_holds_only_its_current_version(self):
        addons, names = self._addons()
        for addon_id in names:
            folder = os.path.join(addons, addon_id)
            manifest = ET.parse(os.path.join(folder, 'addon.xml')).getroot()
            archives = sorted(fn for fn in os.listdir(folder)
                              if fn.endswith('.zip'))
            self.assertEqual(
                archives,
                ['%s-%s.zip' % (addon_id, manifest.get('version'))],
                addon_id)

    def test_archives_are_written_with_windows_metadata(self):
        addons, names = self._addons()
        for addon_id in names:
            folder = os.path.join(addons, addon_id)
            manifest = ET.parse(os.path.join(folder, 'addon.xml')).getroot()
            archive = os.path.join(
                folder, '%s-%s.zip' % (addon_id, manifest.get('version')))
            with zipfile.ZipFile(archive) as zf:
                for info in zf.infolist():
                    self.assertEqual(info.create_system, 0, info.filename)
                    if info.is_dir():
                        self.assertEqual(info.external_attr, 0x1800000,
                                         info.filename)
                    else:
                        self.assertEqual(info.external_attr, 0x81B60000,
                                         info.filename)

    def test_the_addon_archive_starts_with_its_folder_and_has_no_dev_files(self):
        addons, names = self._addons()
        for addon_id in names:
            folder = os.path.join(addons, addon_id)
            manifest = ET.parse(os.path.join(folder, 'addon.xml')).getroot()
            archive = os.path.join(
                folder, '%s-%s.zip' % (addon_id, manifest.get('version')))
            with zipfile.ZipFile(archive) as zf:
                names_in_zip = zf.namelist()
            self.assertEqual(names_in_zip[0], addon_id + '/')
            for name in names_in_zip:
                for forbidden in ('tests/', 'AGENTS.md', 'PLAN.md',
                                  'AUDIT_REGISTRY.md', '__pycache__'):
                    self.assertNotIn(forbidden, name,
                                     '%s in %s' % (forbidden, addon_id))


if __name__ == '__main__':
    unittest.main()
