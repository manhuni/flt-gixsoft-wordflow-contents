"""Build the SQLite and manifest consumed by WordFlow."""

from __future__ import annotations

from contextlib import closing
import hashlib
import json
import sqlite3
import gzip
from pathlib import Path

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE learning_lesson (
    id TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);

CREATE TABLE content_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE ipa_validation (
  id TEXT PRIMARY KEY,
  word TEXT NOT NULL,
  accent TEXT NOT NULL,
  ipa TEXT NOT NULL,
  original_ipa TEXT NOT NULL,
  transcription_type TEXT NOT NULL,
  validation_status TEXT NOT NULL,
  validation_errors TEXT NOT NULL,
  unicode_validation TEXT NOT NULL,
  phoneme_validation TEXT NOT NULL,
  reference_source TEXT,
  reference_match_status TEXT NOT NULL,
  validator_version TEXT NOT NULL,
  validated_at TEXT NOT NULL
);

CREATE TABLE topic (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL
);

CREATE TABLE lexeme (
  id TEXT PRIMARY KEY,
  text TEXT NOT NULL,
  normalized TEXT NOT NULL,
  type TEXT NOT NULL,
  frequency INTEGER NOT NULL,
  ipa TEXT
);
CREATE INDEX lexeme_normalized ON lexeme (normalized);

CREATE TABLE form (
  lexeme_id TEXT NOT NULL REFERENCES lexeme(id),
  surface TEXT NOT NULL,
  normalized TEXT NOT NULL,
  PRIMARY KEY (lexeme_id, surface)
);
CREATE INDEX form_normalized ON form (normalized);

CREATE TABLE lexeme_topic (
  lexeme_id TEXT NOT NULL REFERENCES lexeme(id),
  topic_id TEXT NOT NULL,
  PRIMARY KEY (lexeme_id, topic_id)
);

CREATE TABLE sense (
  id TEXT PRIMARY KEY,
  lexeme_id TEXT NOT NULL REFERENCES lexeme(id),
  pos TEXT NOT NULL,
  definition TEXT NOT NULL,
  definition_language TEXT NOT NULL,
  cefr TEXT,
  register TEXT NOT NULL,
  rank INTEGER NOT NULL
);
CREATE INDEX sense_lexeme ON sense (lexeme_id);

CREATE TABLE sense_topic (
  sense_id TEXT NOT NULL REFERENCES sense(id),
  topic_id TEXT NOT NULL,
  PRIMARY KEY (sense_id, topic_id)
);

CREATE TABLE example (
  id TEXT PRIMARY KEY,
  sense_id TEXT NOT NULL REFERENCES sense(id),
  sentence TEXT NOT NULL,
  ipa TEXT,
  target_start INTEGER NOT NULL,
  target_end INTEGER NOT NULL,
  cefr TEXT
);
CREATE INDEX example_sense ON example (sense_id);

CREATE TABLE lexical_detail (
  owner_id TEXT PRIMARY KEY,
  payload TEXT NOT NULL
);

CREATE TABLE content_resource (
  id INTEGER PRIMARY KEY,
  sense_id TEXT REFERENCES sense(id),
  example_id TEXT REFERENCES example(id),
  kind TEXT NOT NULL CHECK (kind IN ('link', 'image', 'audio', 'video', 'pdf')),
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  CHECK ((sense_id IS NULL) != (example_id IS NULL))
);

CREATE TABLE relation (
  id TEXT PRIMARY KEY,
  source_sense_id TEXT NOT NULL REFERENCES sense(id),
  target_sense_id TEXT NOT NULL REFERENCES sense(id),
  type TEXT NOT NULL,
  weight REAL NOT NULL,
  reason TEXT NOT NULL,
  usage TEXT,
  provenance TEXT,
  confidence REAL NOT NULL
);
CREATE INDEX relation_source ON relation (source_sense_id, type, weight);
CREATE INDEX relation_target ON relation (target_sense_id);

CREATE TABLE content_access (
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  tier TEXT NOT NULL,
  pack_id TEXT NOT NULL,
  PRIMARY KEY (entity_type, entity_id, pack_id)
);

CREATE TABLE expression_group (
  id TEXT PRIMARY KEY,
  intent_en TEXT NOT NULL,
  description_en TEXT NOT NULL,
  topic_id TEXT,
  level TEXT NOT NULL
);

CREATE TABLE expression_variant (
  group_id TEXT NOT NULL REFERENCES expression_group(id),
  sense_id TEXT NOT NULL REFERENCES sense(id),
  register TEXT NOT NULL,
  intensity TEXT,
  context_en TEXT,
  contrast_en TEXT,
  rank INTEGER NOT NULL,
  access_tier TEXT NOT NULL,
  PRIMARY KEY (group_id, sense_id)
);

CREATE TABLE intent_alias (
  id TEXT PRIMARY KEY,
  group_id TEXT NOT NULL REFERENCES expression_group(id),
  normalized_en TEXT NOT NULL,
  weight REAL NOT NULL
);
CREATE INDEX intent_alias_normalized ON intent_alias (normalized_en);

CREATE TABLE usage_note (
  id TEXT PRIMARY KEY,
  sense_id TEXT NOT NULL REFERENCES sense(id),
  type TEXT NOT NULL,
  title_en TEXT NOT NULL,
  explanation_en TEXT NOT NULL,
  incorrect TEXT,
  correct TEXT,
  exception_en TEXT,
  access_tier TEXT NOT NULL
);
CREATE INDEX usage_note_sense ON usage_note (sense_id);

CREATE TABLE comparison (
  id TEXT PRIMARY KEY,
  left_sense_id TEXT NOT NULL REFERENCES sense(id),
  right_sense_id TEXT NOT NULL REFERENCES sense(id),
  summary_en TEXT NOT NULL,
  left_rule_en TEXT NOT NULL,
  right_rule_en TEXT NOT NULL,
  access_tier TEXT NOT NULL
);

CREATE TABLE translation (
  id TEXT PRIMARY KEY,
  sense_id TEXT NOT NULL REFERENCES sense(id),
  locale TEXT NOT NULL,
  text TEXT NOT NULL,
  rank INTEGER NOT NULL,
  source_id TEXT
);

CREATE TABLE example_translation (
  example_id TEXT NOT NULL REFERENCES example(id),
  locale TEXT NOT NULL,
  text TEXT NOT NULL,
  PRIMARY KEY (example_id, locale)
);

CREATE TABLE pronunciation (
  id TEXT PRIMARY KEY,
  lexeme_id TEXT NOT NULL REFERENCES lexeme(id),
  sense_id TEXT REFERENCES sense(id),
  accent TEXT NOT NULL,
  ipa TEXT,
  audio_asset_id TEXT
);

CREATE TABLE audio_asset (
  id TEXT PRIMARY KEY,
  uri TEXT NOT NULL,
  codec TEXT,
  bytes INTEGER,
  sha256 TEXT,
  duration_ms INTEGER,
  license_id TEXT
);

CREATE TABLE source (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  license TEXT NOT NULL,
  attribution TEXT NOT NULL,
  version TEXT,
  url TEXT
);
"""


def normalize(text: str) -> str:
    return " ".join(text.strip().lower().split())


def code_points(sentence: str, target: str) -> tuple[int, int]:
    """The offsets of the target inside the sentence, in code points."""
    if not target:
        return 0, 0
    index = sentence.find(target)
    if index < 0:
        return 0, 0
    start = len(sentence[:index])
    end = start + len(target)
    return start, end


def build(corpus: dict, output: Path) -> int:
    output.mkdir(parents=True, exist_ok=True)
    pack_file = output / "wordflow_core_en.sqlite"
    if pack_file.exists():
        pack_file.unlink()

    with closing(sqlite3.connect(pack_file)) as connection:
        pack_id, meta = _write_database(connection, corpus)

    digest = hashlib.sha256(pack_file.read_bytes()).hexdigest()
    compressed_file = output / "wordflow_core_en.sqlite.gz"
    with pack_file.open("rb") as source, gzip.open(compressed_file, "wb", compresslevel=9) as target:
        while chunk := source.read(1024 * 1024):
            target.write(chunk)
    compressed_digest = hashlib.sha256(compressed_file.read_bytes()).hexdigest()
    manifest = {
        "packId": pack_id,
        "version": meta["content_version"],
        "schemaVersion": int(meta["schema_version"]),
        "bytes": pack_file.stat().st_size,
        "sha256": digest,
        "downloadFile": "wordflow_core_en.sqlite.gz",
        "compression": "gzip",
        "compressedBytes": compressed_file.stat().st_size,
        "compressedSha256": compressed_digest,
        "locale": "en",
        "license": meta["license"],
        "attribution": meta["attribution"],
        "minAppVersion": "1.0.0",
        "dependencies": [],
    }
    (output / "wordflow_core_en.manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"OK {pack_file} ({manifest['bytes']} bytes)")
    print(f"sha256 {digest}")
    return 0


def _write_database(connection: sqlite3.Connection, corpus: dict) -> tuple[str, dict]:
    connection.executescript(SCHEMA)
    cursor = connection.cursor()

    pack = corpus.get("pack", {})
    pack_id = pack.get("pack_id", "wordflow-core-en")
    meta = {
        "pack_id": pack_id,
        "content_version": corpus.get("content_version", "1.0.0"),
        "schema_version": str(corpus.get("schema_version", 1)),
        "license": pack.get("license", "Authored in-house by GIXSOFT"),
        "attribution": pack.get("attribution", "WordFlow core English content"),
    }
    cursor.executemany(
        "INSERT INTO content_meta (key, value) VALUES (?, ?)",
        list(meta.items()),
    )

    cursor.executemany(
        """INSERT INTO ipa_validation VALUES (
        :id, :word, :accent, :ipa, :original_ipa, :transcription_type,
        :validation_status, :validation_errors, :unicode_validation, :phoneme_validation,
        :reference_source, :reference_match_status, :validator_version, :validated_at
        )""",
        ({**entry, "validation_errors": json.dumps(entry["validation_errors"], ensure_ascii=False)}
         for entry in corpus.get("ipa_validation", [])),
    )

    cursor.executemany(
        "INSERT INTO learning_lesson VALUES (?, ?)",
        ((lesson["id"], json.dumps(lesson, ensure_ascii=False))
         for lesson in corpus.get("learning_lessons", [])),
    )

    for topic in corpus.get("topics", []):
        cursor.execute(
            "INSERT INTO topic (id, name) VALUES (?, ?)",
            (topic["id"], topic["name"]),
        )

    for lexeme in corpus.get("lexemes", []):
        cursor.execute(
            "INSERT INTO lexeme (id, text, normalized, type, frequency, ipa) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                lexeme["id"],
                lexeme["text"],
                normalize(lexeme["text"]),
                lexeme["type"],
                int(lexeme.get("frequency", 100)),
                lexeme.get("ipa"),
            ),
        )
        for surface in lexeme.get("forms", []):
            cursor.execute(
                "INSERT OR IGNORE INTO form (lexeme_id, surface, normalized) "
                "VALUES (?, ?, ?)",
                (lexeme["id"], surface, normalize(surface)),
            )
        for topic_id in lexeme.get("topic_ids", []):
            cursor.execute(
                "INSERT OR IGNORE INTO lexeme_topic (lexeme_id, topic_id) "
                "VALUES (?, ?)",
                (lexeme["id"], topic_id),
            )

    for sense in corpus.get("senses", []):
        cursor.execute(
            "INSERT INTO sense (id, lexeme_id, pos, definition, definition_language, cefr, register, rank) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sense["id"],
                sense["lexeme_id"],
                sense["pos"],
                sense["definition"],
                sense.get("definition_language", "en"),
                sense.get("cefr"),
                sense.get("register", "neutral"),
                int(sense.get("rank", 1)),
            ),
        )

    for entry in [*corpus.get("lexemes", []), *corpus.get("senses", [])]:
        payload = {key: entry[key] for key in ("grammar", "etymology") if key in entry}
        if payload:
            cursor.execute(
                "INSERT INTO lexical_detail (owner_id, payload) VALUES (?, ?)",
                (entry["id"], json.dumps(payload, ensure_ascii=False)),
            )

    for translation in corpus.get("translations", []):
        cursor.execute(
            "INSERT INTO translation (id, sense_id, locale, text, rank) "
            "VALUES (?, ?, ?, ?, ?)",
            (translation["id"], translation["sense_id"], translation["locale"],
             translation["text"], translation.get("rank", 1)),
        )

    for example in corpus.get("examples", []):
        sentence = example["sentence"]
        target = example.get("target") or ""
        start, end = code_points(sentence, target)
        ipa = example.get("ipa")
        # Released clients already add phonemic slashes to the example display.
        if ipa and ipa.startswith("/") and ipa.endswith("/"):
            ipa = ipa[1:-1]
        cursor.execute(
            "INSERT INTO example (id, sense_id, sentence, target_start, target_end, cefr, ipa) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                example["id"],
                example["sense_id"],
                sentence,
                start,
                end,
                example.get("cefr"),
                ipa,
            ),
        )

    cursor.executemany(
        "INSERT INTO example_translation (example_id, locale, text) VALUES (?, ?, ?)",
        [(row["example_id"], row["locale"], row["text"])
         for row in corpus.get("example_translations", [])],
    )

    for field, owner in (("senses", "sense_id"), ("examples", "example_id")):
        cursor.executemany(
            f"INSERT INTO content_resource ({owner}, kind, title, url) VALUES (?, ?, ?, ?)",
            [(entry["id"], item["kind"], item["title"], item["url"])
             for entry in corpus.get(field, []) for item in entry.get("resources", [])],
        )

    for relation in corpus.get("relations", []):
        cursor.execute(
            "INSERT INTO relation (id, source_sense_id, target_sense_id, type, weight, "
            "reason, usage, provenance, confidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                relation["id"],
                relation["source_sense_id"],
                relation["target_sense_id"],
                relation["type"],
                float(relation.get("weight", 0.5)),
                relation.get("reason", ""),
                relation.get("usage"),
                relation.get("provenance"),
                float(relation.get("confidence", 1.0)),
            ),
        )
        cursor.execute(
            "INSERT OR IGNORE INTO content_access (entity_type, entity_id, tier, pack_id) "
            "VALUES ('relation', ?, ?, ?)",
            (relation["id"], relation.get("tier", "free"), pack_id),
        )

    for group in corpus.get("expressions", []):
        cursor.execute(
            "INSERT INTO expression_group (id, intent_en, description_en, topic_id, level) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                group["id"],
                group["intent_en"],
                group["description_en"],
                group.get("topic_id"),
                group.get("level", "B1"),
            ),
        )
        for alias in group.get("aliases", []):
            normalized = normalize(alias)
            digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            alias_id = corpus.get("published_intent_alias_ids", {}).get(
                (group["id"], normalized), f"ia_{group['id']}_{digest}"
            )
            cursor.execute(
                "INSERT INTO intent_alias (id, group_id, normalized_en, weight) "
                "VALUES (?, ?, ?, ?)",
                (alias_id, group["id"], normalized, 1.0),
            )
        for variant in group.get("variants", []):
            cursor.execute(
                "INSERT INTO expression_variant (group_id, sense_id, register, intensity, "
                "context_en, contrast_en, rank, access_tier) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    group["id"],
                    variant["sense_id"],
                    variant.get("register", "neutral"),
                    variant.get("intensity"),
                    variant.get("context_en"),
                    variant.get("contrast_en"),
                    int(variant.get("rank", 1)),
                    variant.get("access_tier", "free"),
                ),
            )

    for note in corpus.get("usage_notes", []):
        cursor.execute(
            "INSERT INTO usage_note (id, sense_id, type, title_en, explanation_en, "
            "incorrect, correct, exception_en, access_tier) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                note["id"],
                note["sense_id"],
                note["type"],
                note["title_en"],
                note["explanation_en"],
                note.get("incorrect"),
                note.get("correct"),
                note.get("exception_en"),
                note.get("access_tier", "free"),
            ),
        )

    for comparison in corpus.get("comparisons", []):
        cursor.execute(
            "INSERT INTO comparison (id, left_sense_id, right_sense_id, summary_en, "
            "left_rule_en, right_rule_en, access_tier) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                comparison["id"],
                comparison["left_sense_id"],
                comparison["right_sense_id"],
                comparison["summary_en"],
                comparison["left_rule_en"],
                comparison["right_rule_en"],
                comparison.get("access_tier", "free"),
            ),
        )

    cursor.execute(
        "INSERT INTO source (id, name, license, attribution, version, url) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            "src_wordflow_core",
            "WordFlow core English content",
            meta["license"],
            meta["attribution"],
            meta["content_version"],
            None,
        ),
    )

    # IPA validation is performed and verified before building; the audit rows
    # are source-side diagnostics and are not needed by the runtime pack.
    cursor.execute("DELETE FROM ipa_validation")
    connection.commit()
    connection.execute("VACUUM")
    broken_reference = cursor.execute("PRAGMA foreign_key_check").fetchone()
    if broken_reference is not None:
        raise ValueError(f"Broken reference: {broken_reference}")
    connection.commit()
    check = cursor.execute("PRAGMA integrity_check").fetchone()
    if not check or check[0] != "ok":
        raise ValueError(f"The pack is broken: {check}")
    return pack_id, meta
