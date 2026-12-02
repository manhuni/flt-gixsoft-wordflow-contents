import unittest

from ipa_validator import SYMBOLS, regenerate, validate


class IpaValidatorTests(unittest.TestCase):
    def status(self, ipa, accent="en-US"):
        return validate("example", accent, ipa)["validation_status"]

    def test_high_risk_symbols_use_explicit_code_points(self):
        cases = {
            "ɥ": ("U+0265", "[ɥi]", "en-US", "INVALID_PHONEME"),
            "ɯ": ("U+026F", "[ɯ]", "en-US", "INVALID_PHONEME"),
            "ɹ": ("U+0279", "/ɹɛd/", "en-US", "UNVERIFIED"),
            "ɐ": ("U+0250", "[ɐ]", "en-GB", "UNVERIFIED"),
            "ʌ": ("U+028C", "/kʌp/", "en-US", "UNVERIFIED"),
            "ɒ": ("U+0252", "/lɒt/", "en-GB", "UNVERIFIED"),
            "ɜ": ("U+025C", "/bɜːd/", "en-GB", "UNVERIFIED"),
            "ʍ": ("U+028D", "/ʍɛn/", "en-US", "UNVERIFIED"),
            "ɾ": ("U+027E", "[ˈbɛɾɚ]", "en-US", "UNVERIFIED"),
            "ʃ": ("U+0283", "/ʃi/", "en-US", "UNVERIFIED"),
            "ʒ": ("U+0292", "/ˈmɛ.ʒɚ/", "en-US", "UNVERIFIED"),
            "ŋ": ("U+014B", "/sɪŋ/", "en-US", "UNVERIFIED"),
            "θ": ("U+03B8", "/θɪn/", "en-US", "UNVERIFIED"),
            "ð": ("U+00F0", "/ðɪs/", "en-US", "UNVERIFIED"),
        }
        for symbol, (code, ipa, accent, expected) in cases.items():
            with self.subTest(symbol=symbol):
                self.assertEqual(SYMBOLS[symbol].code_point, code)
                self.assertEqual(self.status(ipa, accent), expected)

    def test_unicode_errors_preserve_original_and_character_position(self):
        for ipa, char, code in (("/rɛd/", "r", "U+0072"), ("/Si/", "S", "U+0053"),
                                ("/gɛt/", "g", "U+0067"), ("/ɡo：/", "：", "U+FF1A"),
                                ("/ɑ\u200b/", "\u200b", "U+200B")):
            with self.subTest(ipa=ipa):
                result = validate("red", "en-US", ipa)
                self.assertEqual(result["validation_status"], "INVALID_CHARACTER")
                self.assertEqual(result["original_ipa"], ipa)
                issue = result["validation_errors"][0]
                self.assertEqual(issue["code_points"], [code])
                self.assertEqual(ipa[issue["position"]], char)

    def test_structure_and_accent(self):
        for ipa in ("ɹɛd", "/ɹɛd]", "/ˈˌɹɛd/", "/ɹˈɛd/", "/tːin/", "/dɛn../",
                    "/dɛn t/", "/ɛːː/", "[ʰtɑp]", "[tɑ̩p]", "[t͡sɑp]"):
            with self.subTest(ipa=ipa):
                self.assertEqual(self.status(ipa), "INVALID_STRUCTURE")
        for ipa in ("[tʰɑp]", "[bɑ̃ˑ]", "[t͡ʃɑp]", "[bʌtn̩]", "/ˈsɪ.stəm/"):
            with self.subTest(ipa=ipa):
                self.assertEqual(self.status(ipa), "UNVERIFIED")
        for ipa, accent in (("/ɡəʊ/", "en-US"), ("/ɡoʊ/", "en-GB"), ("/kɑɹ/", "en-GB"),
                            ("/bɜːd/", "en-US"), ("/lɒt/", "en-US"), ("/ŋeɪ/", "en-US"),
                            ("/ɐ/", "en-US"), ("/bɛɾɚ/", "en-US"), ("[y]", "en-US")):
            with self.subTest(ipa=ipa):
                self.assertEqual(self.status(ipa, accent), "INVALID_PHONEME")
        self.assertEqual(self.status("[rɛd]"), "REVIEW_REQUIRED")

    def test_reference_matching_and_context_stay_distinct(self):
        # In-memory fixture validates behavior only; no production attribution is implied.
        references = {
            "en-US": {"source": "US test fixture", "entries": {"sing": ["/sɪŋ/"], "go": ["/ɡoʊ/"]}},
            "en-GB": {"source": "GB test fixture", "entries": {"go": ["/ɡəʊ/"]}},
        }
        for accent, ipa in (("en-US", "/ɡoʊ/"), ("en-GB", "/ɡəʊ/")):
            result = validate("go", accent, ipa, references)
            self.assertEqual(result["validation_status"], "VALID")
            self.assertEqual(result["reference_source"], f"{accent[-2:]} test fixture")
        self.assertEqual(validate("sing", "en-US", "/sɪn/", references)["validation_status"],
                         "PRONUNCIATION_MISMATCH")
        self.assertEqual(validate("sing", "en-US", "/sɪŋ/", references, context=True)["validation_status"],
                         "UNVERIFIED")

    def test_regeneration_rechecks_and_stops_after_two_attempts(self):
        attempts = []

        def generate(result):
            attempts.append(result)
            return "/gɛt/" if len(attempts) == 1 else "/ɡɛt/"

        result = regenerate("get", "en-US", "/GeT/", generate)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(result["validation_status"], "UNVERIFIED")
        self.assertEqual(result["original_ipa"], "/GeT/")
        self.assertEqual(result["ipa"], "/ɡɛt/")


if __name__ == "__main__":
    unittest.main()
