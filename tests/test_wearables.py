from __future__ import annotations

import unittest

from lobby.wearables import equip, load_manifest, unequip, validate_manifest


class WearableTests(unittest.TestCase):
    def test_runtime_manifest_is_valid(self):
        validate_manifest(load_manifest())

    def test_server_rejects_unowned_and_incompatible_items(self):
        manifest = load_manifest()
        with self.assertRaises(PermissionError):
            equip([], {}, "founder_badge", "aria", manifest)
        with self.assertRaises(ValueError):
            equip(["aria_trail_placeholder"], {}, "aria_trail_placeholder", "orin", manifest)

    def test_same_slot_replaces_old_item_and_unequip_validates_slot(self):
        manifest = {
            "items": {
                "a": {"slot": "head", "compatible_characters": ["*"]},
                "b": {"slot": "head", "compatible_characters": ["aria"]},
            }
        }
        equipped = equip(["a", "b"], {}, "a", "aria", manifest)
        equipped = equip(["a", "b"], equipped, "b", "aria", manifest)
        self.assertEqual(equipped, {"head": "b"})
        self.assertEqual(unequip(equipped, "head"), {})
        with self.assertRaises(ValueError):
            unequip({}, "weapon")


if __name__ == "__main__":
    unittest.main()

