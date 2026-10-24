import os
import stat
import tempfile
import unittest
from pathlib import Path

from payz.card_vault import CardVault, detect_brand, validate_pan


# Well-known Luhn-valid test PANs (not real cards).
VISA = "4111111111111111"
MC = "5555555555554444"
AMEX = "378282246310005"


class BrandTests(unittest.TestCase):
    def test_detect_visa_mc_amex(self):
        self.assertEqual(detect_brand(VISA), "visa")
        self.assertEqual(detect_brand(MC), "mastercard")
        self.assertEqual(detect_brand(AMEX), "amex")

    def test_reject_bad_luhn(self):
        with self.assertRaises(ValueError):
            validate_pan("4111111111111112")

    def test_reject_unknown_brand(self):
        with self.assertRaises(ValueError):
            detect_brand("6011111111111117")  # discover-ish


class VaultTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.v = CardVault(self.root)

    def test_add_list_bind_remove_public_only(self):
        pub = self.v.add(VISA, exp_month=12, exp_year=2030, cvc="123", holder="Test")
        self.assertEqual(pub.brand, "visa")
        self.assertEqual(pub.last4, "1111")
        listed = self.v.list_public()
        self.assertEqual(len(listed), 1)
        self.assertNotIn("pan", listed[0])
        self.assertNotIn("cvc", listed[0])
        self.assertTrue(listed[0]["active"])
        blob = (self.root / f"{pub.id}.json").read_text()
        self.assertIn(VISA, blob)  # on disk for host
        self.assertEqual(stat.S_IMODE(os.stat(self.root / f"{pub.id}.json").st_mode), 0o600)
        pub2 = self.v.add(AMEX, exp_month=1, exp_year=2029, cvc="1234", make_active=False)
        self.assertEqual(pub2.brand, "amex")
        self.assertEqual(self.v.active_id(), pub.id)
        self.v.bind(pub2.id)
        self.assertEqual(self.v.active_id(), pub2.id)
        self.v.remove(pub.id)
        ids = {c["id"] for c in self.v.list_public()}
        self.assertNotIn(pub.id, ids)
        self.assertIn(pub2.id, ids)

    def test_host_secret_has_pan_public_does_not(self):
        pub = self.v.add(MC, exp_month=6, exp_year=2028, cvc="321")
        sec = self.v.host_secret(pub.id)
        self.assertEqual(sec["pan"], MC)
        self.assertEqual(sec["cvc"], "321")
        self.assertEqual(pub.as_dict().get("pan", None), None)

    def test_amex_cvc_length(self):
        with self.assertRaises(ValueError):
            self.v.add(AMEX, exp_month=1, exp_year=2030, cvc="12")


if __name__ == "__main__":
    unittest.main()
