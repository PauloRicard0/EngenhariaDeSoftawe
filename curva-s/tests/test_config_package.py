import tempfile
import unittest
from pathlib import Path

import config_package as package
from app import (equipment_data, structure_data, task_data, validate_config,
                 validate_structure_dependencies)
from storage import Store


class ConfigurationTransfer(unittest.TestCase):
    def test_review_apply_repeat_and_detect_tampering(self):
        validators = (validate_config, structure_data, validate_structure_dependencies,
                      task_data, equipment_data)
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'test.sqlite3')
            with store.db() as db:
                incoming = package.export(db, store, 'test')
            incoming['contents']['config']['organization'] = 'Outra oficina'
            with store.db(True) as db:
                def review():
                    return package.review(db, store, incoming, validators, {}, '2026-11-25')

                with self.assertRaises(ValueError):
                    review()
                incoming['checksum'] = package.digest(incoming['contents'])
                preview, changes = review()
                self.assertTrue(preview['changed'])
                self.assertNotEqual(store.config(db)[0]['organization'], 'Outra oficina')
                package.apply(db, changes)
                self.assertEqual(package.export(db, store, 'again')['checksum'], incoming['checksum'])
                self.assertFalse(review()[0]['changed'])
