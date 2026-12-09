# Định dạng nội dung WordFlow

Các file nguồn là JSON UTF-8. Xem [meeting.json](content/words/meeting.json) để có mẫu đầy đủ. ID của từng loại phải duy nhất trong repo.

## Từ, nghĩa và ví dụ

- Từ có `id` dạng `lx_...`, `text`, `type` là `WORD`, `PHRASE` hoặc `IDIOM`, và mảng `senses`. `ipa` là phát âm, `forms` là biến thể và `topic_ids` lấy ID từ [topics.json](content/topics.json).
- Nghĩa có `id` dạng `sn_...`, `pos`, `definition`, `rank`, và mảng `examples`. `cefr` dùng mức `A1` đến `C2`. `register` mô tả văn phong.
- Ví dụ có `id` dạng `ex_...`, `sentence`, và `target` là đoạn cần tô đậm. Ví dụ đã nằm trong đúng nghĩa nên không cần nhập thêm `sense_id`.

## Liên kết

Thêm object trong [links.json](content/links.json). Ví dụ về cấu trúc:

```json
{
  "id": "rl_weekly_review_meeting",
  "source_sense_id": "sn_weekly_review_1",
  "target_sense_id": "sn_meeting_1",
  "type": "TOPIC",
  "weight": 0.7,
  "reason": "A weekly review may take place in a meeting.",
  "tier": "free"
}
```

Chỉ dùng ID nghĩa đã tồn tại, và hai đầu phải khác nhau. `weight` nằm từ 0 đến 1. `tier` là `free` hoặc `premium`. Các loại link gồm `SYNONYM`, `ANTONYM`, `COLLOCATION`, `PHRASAL_VERB`, `IDIOM`, `INFLECTION`, `DERIVATION`, `WORD_FAMILY`, `HYPERNYM`, `HYPONYM`, `CONTEXTUAL`, `TOPIC`, `PARAPHRASE`, `COMMON_CONFUSION`, `GRAMMAR_PATTERN`.

## Tham chiếu khác

- [expressions.json](content/expressions.json) dùng `variants[].sense_id` để trỏ tới các nghĩa.
- [usage-notes.json](content/usage-notes.json) dùng `sense_id`.
- [comparisons.json](content/comparisons.json) dùng `left_sense_id` và `right_sense_id`.

Giữ `schema_version` trong [pack.json](content/pack.json) ở mức app đang hỗ trợ. Phiên bản nội dung do workflow tăng tự động.

### Translations by meaning

Edit `content/translations.json`. Give each row a unique `id`, the existing
`sense_id`, a lowercase BCP 47 `locale` such as `es` or `pt-br`, translated
`text`, and an optional positive `rank` (default 1). Add a separate row for
each alternative. Delete a row to remove a translation. Keep definitions in the
sense record and use `definition_language` for their source language
(default `en`). Keep examples under the sense they illustrate.

Run `python tools/publish.py --check`, commit the editable files, and push to
`main` to trigger publication. WordFlow downloads the new pack through its
normal content update flow.

### Example pronunciation

The optional `ipa` field on an example contains the full English transcription
in US IPA, without surrounding slashes. Keep paragraph breaks as `\n\n` and
update the transcription when the example text changes. Existing transcriptions
were generated with eSpeak NG and can be corrected directly in the word file.

### Example and reading translations

Edit `content/example-translations.json` by `example_id`. Each row has the
example ID, a lowercase language tag as `locale`, and the full translated
`text`. Preserve paragraph breaks as `\n\n`. The publisher requires Vietnamese
(`vi`), Spanish (`es`), French (`fr`), and German (`de`) for every sense and
every example. If you remove an example, remove its translation rows as well.

The multilingual backfill used [Argos Translate](https://github.com/argosopentech/argos-translate)
models for initial drafts, with sampled editorial corrections. Keep edits
tied to the original meaning and check idioms and domain terminology in context.

### Ngữ pháp và từ nguyên đã duyệt

Thêm ghi chú vào [reviewed-lexical-details.json](content/reviewed-lexical-details.json),
dùng ID từ hoặc ID nghĩa hiện có. `grammar.inflections` chứa biến thể theo nhóm.
Dùng ID nghĩa khi khả năng đếm, tính chuyển tác, cấu trúc hoặc văn phong phụ
thuộc vào nghĩa. Giữ nguyên `forms` và các ghi chú gốc trong file từ.

`etymology` chỉ thuộc ID từ. Cần có `status`, `explanation_en` và ít nhất một
nguồn có `title`, URL HTTPS và `accessed_at`. Chỉ đưa giả thuyết có nguồn vào
gói. Metadata chưa duyệt vẫn nằm trong nguồn gốc nhưng không xuất ra bảng
`lexical_detail`. App cũ tiếp tục dùng các bảng đã có.

Kiểm tra phần bổ sung bằng `python tools/check_additive.py <published-ref>`
và `python tools/publish.py --check` trước khi push.

## Learning library

The eight files in `content/learning/` contain independently editable lessons by area. Each lesson has a stable `id`, an `area` matching its filename, a CEFR `level` from A1 to C2, a positive display `order`, a `title`, a `summary`, at least two `sections` with `heading` and `text`. Keep practice prompts and answers out of the library. Listening lessons require a `transcript`. Pronunciation and speaking lessons may include one for playback with the Android speech engine.

Attach translations and accent-specific IPA directly to the English field with a sibling annotation object. The supported fields are `title_annotations`, `summary_annotations`, and `transcript_annotations` on the lesson, and `heading_annotations` and `text_annotations` within a section. Each annotation requires complete `translations` for `vi`, `es`, `fr`, and `de`, plus `ipa` for both `us` and `uk`. Write each transcription between a single pair of slashes. Keep annotations in sync with their source text.

To add a lesson, copy an existing record from the relevant area, give it a new ID, place it at the intended order, and write original reference material with examples explained in context. Keep existing IDs when correcting a lesson so app references remain stable. Run `python tools/publish.py --check` before committing. The publish workflow includes the lesson table in the regular offline pack. Apps with the learning library can download the resulting pack through Offline Content.
