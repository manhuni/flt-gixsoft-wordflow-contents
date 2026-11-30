# The shape of one part of the corpus

Every worker writes **one** file: `tool/content_pipeline/source/part_<N>.json`.
The file is raw UTF-8 JSON (no markdown fence, no comment, no BOM).

The merge script (`tool/content_pipeline/merge_parts.py`) reads the parts,
checks them and writes `tool/content_pipeline/source/wordflow_core_en.json`.
The pack script (`tool/content_pipeline/build_pack.py`) turns that file into the
SQLite pack of the app and into the manifest.

## The keys of the file

```json
{
  "part": 1,
  "lexemes":      [ ... ],
  "senses":       [ ... ],
  "examples":     [ ... ],
  "relations":    [ ... ],
  "expressions":  [ ... ],
  "usage_notes":  [ ... ],
  "comparisons":  [ ... ]
}
```

### lexemes

```json
{
  "id": "lx_deadline",
  "text": "deadline",
  "type": "WORD",
  "frequency": 700,
  "ipa": "/ˈdɛdlaɪn/",
  "forms": ["deadlines"],
  "topic_ids": ["topic_work"]
}
```

* `id` is `lx_` + the slug of the word.
* `type` is `WORD`, `PHRASE` or `IDIOM`.
* `frequency` is 1 (rare) to 1000 (very common).
* `ipa` is the IPA of the word between slashes, with the stress mark.
* `forms` holds the other surface forms of the word (plural, third person,
  verb forms). Only the forms that really exist.

### senses

```json
{
  "id": "sn_deadline_1",
  "lexeme_id": "lx_deadline",
  "pos": "noun",
  "definition": "the time by which something must be finished",
  "cefr": "B1",
  "register": "neutral",
  "rank": 1
}
```

* `id` is `sn_` + the slug of the word + `_` + the number of the meaning.
* The meaning number 1 always exists for every word of the plan.
* `rank` 1 is the usual meaning of the word.
* `cefr` is `A2`, `B1`, `B2` or `C1`.
* `register` is `neutral`, `formal` or `informal`.
* The definition is one clear sentence, without the word itself in it when it
  can be avoided, in plain English at the level of the word.

### examples

```json
{
  "id": "ex_deadline_1",
  "sense_id": "sn_deadline_1",
  "sentence": "We missed the deadline for the report.",
  "target": "deadline",
  "cefr": "B1"
}
```

* `id` is `ex_` + the slug of the word + `_` + the number of the example.
* `target` is the exact piece of the sentence that shows the meaning. The
  merge script finds it and writes the offsets. **The target must appear in
  the sentence exactly as it is written.**
* The sentence is a normal sentence a person would say, at the level of the
  word, with no name of a real person and no private detail.

### relations

```json
{
  "id": "rl_make__decision__COLLOCATION",
  "source_sense_id": "sn_make_1",
  "target_sense_id": "sn_decision_1",
  "type": "COLLOCATION",
  "weight": 0.8,
  "reason": "make a decision",
  "usage": "We need to make a decision today.",
  "provenance": "wordflow-core-en",
  "tier": "free"
}
```

* `id` is `rl_` + the slug of the source + `__` + the slug of the target +
  `__` + the type.
* `type` is one of `SYNONYM`, `ANTONYM`, `COLLOCATION`, `PHRASAL_VERB`,
  `IDIOM`, `INFLECTION`, `DERIVATION`, `WORD_FAMILY`, `HYPERNYM`, `HYPONYM`,
  `CONTEXTUAL`, `TOPIC`, `PARAPHRASE`, `COMMON_CONFUSION`, `GRAMMAR_PATTERN`.
* `weight` is a number from 0 to 1. A strong connection is above 0.6.
* `reason` is a short label of the connection, at most six words.
* `usage` is one sentence that shows the connection in a real sentence.
* `tier` is `free` or `premium`. **At most one connection in seven is
  `premium`**: the free user always receives useful connections.
* No connection points at itself. The same source, target and type never
  appear twice.
* A connection may point at the meaning number 1 of any word of the plan.
  A meaning number above 1 only exists for the words you own.

### expressions

An expression group is one intention with several ways of saying it.

```json
{
  "id": "eg_very_tired",
  "intent_en": "to say that you are very tired",
  "description_en": "Four everyday ways to say that you are extremely tired.",
  "topic_id": "topic_daily",
  "level": "B1",
  "aliases": ["very tired", "extremely tired", "so tired"],
  "variants": [
    {
      "sense_id": "sn_tired_1",
      "register": "neutral",
      "intensity": "medium",
      "context_en": "I am tired, but I still have work to finish.",
      "contrast_en": "Use exhausted for a stronger feeling, after a long day.",
      "rank": 1,
      "access_tier": "free"
    }
  ]
}
```

* `id` is `eg_` + the slug of the intention.
* `aliases` are the ways a user would type the intention. They are written in
  lower case.
* Every variant points at a sense that exists (`sn_<slug>_1` of any word, or
  any sense of a word you own).
* The variants are ordered from the most usual to the least usual.
* `register` is `neutral`, `formal` or `informal`.
* `intensity` is `low`, `medium` or `high`.
* `contrast_en` says how the variant differs from the others.
* `access_tier` is `free` or `premium`. The first variant is always `free`.

### usage_notes

A note explains one rule of English: a collocation, a grammar pattern, a
preposition, a register, a confusing pair.

```json
{
  "id": "un_make_decision_1",
  "sense_id": "sn_decision_1",
  "type": "COLLOCATION",
  "title_en": "make a decision, not do a decision",
  "explanation_en": "English pairs decision with make. The verb do is used with different nouns.",
  "incorrect": "We need to do a decision this week.",
  "correct": "We need to make a decision this week.",
  "exception_en": "In casual speech some people say do a decision, but it is not standard.",
  "access_tier": "free"
}
```

* `id` is `un_` + the slug + `_` + the number.
* `type` is `COLLOCATION`, `GRAMMAR_PATTERN`, `PREPOSITION`, `REGISTER` or
  `CONFUSION`.
* `incorrect` and `correct` are optional. When they are there, `incorrect`
  is the wrong way and `correct` is the right way.
* `exception_en` is optional: the case where the rule does not hold.
* `access_tier` is `free` or `premium`.

### comparisons

Two meanings that people mix up, side by side.

```json
{
  "id": "cp_raise_1",
  "left_sense_id": "sn_raise_1",
  "right_sense_id": "sn_lift_1",
  "summary_en": "raise and lift are not the same verb.",
  "left_rule_en": "raise moves something upwards and needs an object.",
  "right_rule_en": "lift is used when you take something off the ground.",
  "access_tier": "free"
}
```

* `id` is `cp_` + the slug of the pair + `_` + the number.
* `access_tier` is `free` or `premium`.

## The rules that are checked

The merge script refuses a part that breaks one of these rules:

1. Every id is unique in the whole corpus.
2. Every `lexeme_id`, `sense_id` and `source_sense_id`/`target_sense_id`
   points at a record that exists.
3. No connection points at itself and no pair of senses is connected twice
   with the same type.
4. `weight` is between 0 and 1.
5. The `target` of an example appears in its sentence.
6. A definition, a title, an explanation and a summary are never empty.
7. The IPA of a word is not empty and has a slash at both ends.
8. Every word of the plan that you own has at least one sense, at least one
   example and at least one connection to another sense.
9. The tier of every record is `free` or `premium`.
