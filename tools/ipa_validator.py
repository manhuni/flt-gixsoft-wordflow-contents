"""Independent IPA validation for WordFlow's English publication profiles."""

from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import unicodedata

VERSION = "1.0.0"
IPA_CHART = "https://www.internationalphoneticassociation.org/content/ipa-chart/handbook-ipa"
ACCENTS = frozenset(("en-US", "en-GB"))
BLOCKING = frozenset(("INVALID_CHARACTER", "INVALID_STRUCTURE", "INVALID_PHONEME",
                      "PRONUNCIATION_MISMATCH", "REVIEW_REQUIRED"))


@dataclass(frozen=True)
class Symbol:
    character: str
    code_point: str
    name: str
    description: str
    category: str
    accents: frozenset
    contextual: bool
    narrow_only: bool


SYMBOLS = {}


def register(entries, category, accents=ACCENTS, *, contextual=False, narrow=False):
    for char, description in entries.items():
        SYMBOLS[char] = Symbol(char, f"U+{ord(char):04X}", unicodedata.name(char),
                               description, category, frozenset(accents), contextual, narrow)


register(dict(zip("pbtdkɡfvszhmnŋlɹjwθðʃʒ", (
    "voiceless bilabial stop", "voiced bilabial stop", "voiceless alveolar stop",
    "voiced alveolar stop", "voiceless velar stop", "voiced velar stop",
    "voiceless labiodental fricative", "voiced labiodental fricative",
    "voiceless alveolar fricative", "voiced alveolar fricative", "voiceless glottal fricative",
    "bilabial nasal", "alveolar nasal", "velar nasal", "alveolar lateral approximant",
    "alveolar approximant", "palatal approximant", "labial-velar approximant",
    "voiceless dental fricative", "voiced dental fricative",
    "voiceless postalveolar fricative", "voiced postalveolar fricative"), strict=True)), "consonant")
register({"ʍ": "voiceless labial-velar approximant"}, "consonant", contextual=True)
register({"ɾ": "alveolar tap", "ʔ": "glottal stop", "ɫ": "velarized lateral approximant",
          "r": "alveolar trill"}, "consonant", contextual=True, narrow=True)
register({"ɥ": "labial-palatal approximant"}, "consonant", (), contextual=True, narrow=True)
register({"i": "close front unrounded", "ɪ": "near-close front unrounded",
          "ɛ": "open-mid front unrounded", "æ": "near-open front unrounded",
          "u": "close back rounded", "ʊ": "near-close back rounded",
          "ɑ": "open back unrounded", "ɔ": "open-mid back rounded",
          "ʌ": "STRUT vowel", "ə": "schwa", "a": "open front unrounded",
          "e": "close-mid front unrounded", "o": "close-mid back rounded"}, "vowel")
register({"ɚ": "rhotic schwa", "ɝ": "stressed rhotic vowel"}, "vowel", ("en-US",))
register({"ɒ": "open back rounded", "ɜ": "open-mid central unrounded"}, "vowel", contextual=True)
register({"ɐ": "near-open central unrounded"}, "vowel", contextual=True, narrow=True)
register({"ɯ": "close back unrounded", "y": "close front rounded"}, "vowel", (),
         contextual=True, narrow=True)
register({"ˈ": "primary stress", "ˌ": "secondary stress"}, "stress", contextual=True)
register({"ː": "long", "ˑ": "half-long"}, "length", contextual=True)
register({"ʰ": "aspirated", "̩": "syllabic", "˞": "rhotic", "̃": "nasalized",
          "̥": "voiceless", "̚": "no audible release"}, "diacritic", contextual=True)
register({"͡": "combining tie above", "͜": "combining tie below"}, "tie", contextual=True)
register({".": "syllable boundary", " ": "word boundary"}, "boundary", contextual=True)
register({"/": "phonemic delimiter", "[": "phonetic opening delimiter",
          "]": "phonetic closing delimiter"}, "delimiter", contextual=True)

DIPHTHONGS = {"en-US": ("aɪ", "aʊ", "ɔɪ", "eɪ", "oʊ"),
              "en-GB": ("aɪ", "aʊ", "ɔɪ", "eɪ", "əʊ", "ɪə", "eə", "ɛə", "ʊə")}
AFFRICATES = ("tʃ", "dʒ")
COMMON_BROAD_VOWELS = frozenset("iɪɛæuʊɑɔʌə")
BROAD_VOWELS = {"en-US": COMMON_BROAD_VOWELS | frozenset("ɚɝ"),
                "en-GB": COMMON_BROAD_VOWELS | frozenset("ɒɜe")}
DIACRITIC_BASES = {"ʰ": frozenset("ptk"), "̩": frozenset("lmnŋɹ"),
                  "˞": frozenset("əɜ"), "̥": frozenset("bdɡvzmnŋlɹwj"),
                  "̚": frozenset("pbtdkɡ")}


def diagnostic(status, ipa, position, length, reason):
    text = ipa[position:position + length]
    return {"status": status, "position": position, "sequence": text,
            "code_points": [f"U+{ord(char):04X}" for char in text], "reason": reason}


def inspect(ipa, accent):
    """Return a diagnostic, or None. Positions are zero-based Unicode code points."""
    if accent not in ACCENTS:
        return diagnostic("INVALID_PHONEME", ipa, 0, 0, "Unsupported or missing accent")
    if len(ipa) < 3 or (ipa[0], ipa[-1]) not in {("/", "/"), ("[", "]")}:
        pos = len(ipa) - 1 if ipa and ipa[0] in "/[" else 0
        return diagnostic("INVALID_STRUCTURE", ipa, pos, 1, "Expected /phonemic/ or [phonetic]")
    narrow = ipa[0] == "["
    end = len(ipa) - 1

    def fail(status, start, reason, length=1):
        return diagnostic(status, ipa, start, length, reason)

    for pos in range(1, end):
        char = ipa[pos]
        symbol = SYMBOLS.get(char)
        if symbol is None or (char == "r" and not narrow):
            return fail("INVALID_CHARACTER", pos, "Unsupported code point in this notation")
        if symbol.category == "delimiter":
            return fail("INVALID_STRUCTURE", pos, "Nested or misplaced delimiter")
        if accent not in symbol.accents or (symbol.narrow_only and not narrow):
            return fail("INVALID_PHONEME", pos, "Sound is outside this accent or transcription profile")

    base = None
    marks = set()
    syllable_nucleus = False
    word_nucleus = False
    stress = None
    stress_position = 0
    primary = False
    word = []
    pos = 1
    while pos < end:
        char = ipa[pos]
        category = SYMBOLS[char].category
        if category in {"vowel", "consonant"}:
            pair = ipa[pos:pos + 2]
            tied = ipa[pos + 1] in "͜͡"
            if tied:
                pair = char + ipa[pos + 2:pos + 3]
                if pair not in AFFRICATES:
                    return fail("INVALID_STRUCTURE", pos, "Tie bar must join an English affricate", 3)
            is_diphthong = pair in DIPHTHONGS[accent]
            is_affricate = pair in AFFRICATES
            size = 3 if tied else 2 if is_diphthong or is_affricate else 1
            if category == "vowel":
                other_accent = "en-GB" if accent == "en-US" else "en-US"
                if pair in DIPHTHONGS[other_accent] and not is_diphthong:
                    return fail("INVALID_PHONEME", pos, "Diphthong belongs to the other accent", 2)
                if not narrow and char not in BROAD_VOWELS[accent] and not is_diphthong:
                    return fail("INVALID_PHONEME", pos, "Vowel requires an accent-specific diphthong")
                if accent == "en-GB" and char in "ɑɔɜ" and not is_diphthong and not narrow and ipa[pos + 1] != "ː":
                    return fail("INVALID_PHONEME", pos, "This British monophthong requires a length mark")
                syllable_nucleus = word_nucleus = True
                stress = None
            base = (char, category)
            word.append((pair if is_affricate or is_diphthong else char, pos))
            marks.clear()
            pos += size
            continue
        if category in {"length", "diacritic"}:
            if base is None or char in marks:
                return fail("INVALID_STRUCTURE", pos, "Mark needs a compatible base and cannot repeat")
            sound, kind = base
            if category == "length" and (kind != "vowel" or marks & {"ː", "ˑ"} or (char == "ˑ" and not narrow)):
                return fail("INVALID_STRUCTURE", pos, "Length must follow a vowel and half-length is phonetic")
            if category == "diacritic":
                allowed = kind == "vowel" if char == "̃" else sound in DIACRITIC_BASES[char]
                if not narrow or not allowed or (char == "˞" and accent != "en-US"):
                    return fail("INVALID_STRUCTURE", pos, "Diacritic is incompatible with the base or profile")
                if char == "̩":
                    word_nucleus = syllable_nucleus = True
                    stress = None
            marks.add(char)
        elif category == "stress":
            if stress or (base is not None and not syllable_nucleus) or pos + 1 == end or SYMBOLS[ipa[pos + 1]].category not in {"vowel", "consonant"}:
                return fail("INVALID_STRUCTURE", pos, "Stress must introduce a syllable with a nucleus")
            if char == "ˈ" and primary:
                return fail("INVALID_STRUCTURE", pos, "More than one primary stress in a word")
            primary |= char == "ˈ"
            stress, stress_position = char, pos
            syllable_nucleus = False
            base = None
        elif category == "boundary":
            if not syllable_nucleus or stress or pos + 1 == end:
                return fail("INVALID_STRUCTURE", pos, "Boundary must separate complete syllables or words")
            if char == " ":
                issue = word_issue(word, accent, narrow, fail)
                if issue:
                    return issue
                word, word_nucleus, primary = [], False, False
            syllable_nucleus = False
            base = None
        else:
            return fail("INVALID_STRUCTURE", pos, "Misplaced tie bar")
        pos += 1
    if stress:
        return fail("INVALID_STRUCTURE", stress_position, "Stress is not followed by a nucleus")
    if not word_nucleus or not syllable_nucleus:
        return fail("INVALID_STRUCTURE", end - 1, "A syllable nucleus is required")
    return word_issue(word, accent, narrow, fail)


def word_issue(word, accent, narrow, fail):
    for i, (phone, pos) in enumerate(word):
        if phone == "ŋ" and i == 0:
            return fail("INVALID_PHONEME", pos, "English words do not begin with ŋ in these profiles")
        if accent == "en-GB" and phone == "ɹ":
            if i + 1 == len(word) or SYMBOLS[word[i + 1][0][0]].category != "vowel":
                return fail("INVALID_PHONEME", pos, "Non-rhotic profile requires a following vowel")
        if narrow and phone == "ɾ" and (
            i == 0 or i + 1 == len(word)
            or (SYMBOLS[word[i - 1][0][0]].category != "vowel"
                and word[i - 1][0] not in {"ɹ", "n"})
            or (SYMBOLS[word[i + 1][0][0]].category != "vowel"
                and word[i + 1][0] not in {"l", "n"})
        ):
            return fail("INVALID_PHONEME", pos, "Tap is outside a supported voiced syllable environment")
    if any(phone == "r" for phone, _ in word):
        pos = next(pos for phone, pos in word if phone == "r")
        return fail("REVIEW_REQUIRED", pos, "An actual trill is a marked variant; confirm its source")
    return None


def load_references(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate(word, accent, ipa, references=None, *, original=None, context=False):
    """Reference data is injected by the caller, independently of content authors."""
    issue = inspect(ipa, accent)
    kind = {"/": "phonemic", "[": "phonetic"}.get(ipa[:1])
    profile = (references or {}).get(accent, {})
    variants = (profile.get("entries") or {}).get(word.casefold()) if not context and kind == "phonemic" else None
    status = issue["status"] if issue else "UNVERIFIED"
    match = "NOT_CHECKED" if issue or not variants else "MATCH"
    if not issue and variants:
        # Printed syllable separators are optional. Stress and symbol identity are retained.
        candidate = ipa.replace(".", "")
        if any(candidate == variant.replace(".", "") for variant in variants):
            status = "VALID"
        else:
            status, match = "PRONUNCIATION_MISMATCH", "MISMATCH"
            issue = diagnostic(status, ipa, 1, len(ipa) - 2,
                               "Transcription differs from all recorded pronunciation variants")
    return {"word": word, "accent": accent, "ipa": ipa,
            "original_ipa": ipa if original is None else original,
            "transcription_type": kind, "validation_status": status,
            "validation_errors": [issue] if issue else [],
            "unicode_validation": "FAIL" if status == "INVALID_CHARACTER" else
                "NOT_CHECKED" if status == "INVALID_STRUCTURE" else "PASS",
            "phoneme_validation": "FAIL" if status == "INVALID_PHONEME" else
                "NOT_CHECKED" if issue and status != "PRONUNCIATION_MISMATCH" else "PASS",
            "reference_source": profile.get("source") if variants else None,
            "reference_match_status": match, "validator_version": VERSION,
            "validated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def regenerate(word, accent, ipa, generate, references=None, *, context=False):
    """Optional authoring hook. Publication never edits submitted transcriptions."""
    original = ipa
    for attempt in range(3):
        result = validate(word, accent, ipa, references, original=original, context=context)
        if result["validation_status"] not in BLOCKING or attempt == 2:
            return result
        ipa = generate(result)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--accent", choices=sorted(ACCENTS), required=True)
    parser.add_argument("--context", action="store_true")
    parser.add_argument("text")
    parser.add_argument("ipa")
    args = parser.parse_args()
    references = load_references(Path(__file__).with_name("ipa_references.json"))
    result = validate(args.text, args.accent, args.ipa, references, context=args.context)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return int(result["validation_status"] in BLOCKING)


if __name__ == "__main__":
    raise SystemExit(main())
