# SPDX-License-Identifier: MPL-2.0
"""Prevent iPhone icon transparency from reaching App Store uploads."""
import json
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PhoneIconChecks(unittest.TestCase):
    def test_phone_icons_have_no_alpha_channel_or_transparency_chunk(self):
        catalog = ROOT / 'PhoneSupport/Assets.xcassets'
        folders = sorted(catalog.glob('*.appiconset'))
        self.assertTrue({'AppIcon.appiconset', 'AppIconStore.appiconset'} <= {f.name for f in folders})
        for folder in folders:
            images = json.loads((folder / 'Contents.json').read_text())['images']
            self.assertTrue(images, folder.name)
            for image in images:
                file = folder / image['filename']
                with self.subTest(icon=file.name):
                    self.assert_opaque_icon(file.read_bytes())

    def assert_opaque_icon(self, data):
        if data.startswith(b'\xff\xd8\xff'):
            return  # JPEG has no alpha channel.
        self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'), 'Expected PNG or JPEG icon')
        self.assertIn(data[25], (0, 2), 'PNG must use opaque grayscale or RGB')
        offset = 8
        while offset < len(data):
            length = struct.unpack('>I', data[offset:offset + 4])[0]
            self.assertNotEqual(data[offset + 4:offset + 8], b'tRNS', 'Icon must not declare transparency')
            offset += length + 12
        self.assertEqual(offset, len(data))
