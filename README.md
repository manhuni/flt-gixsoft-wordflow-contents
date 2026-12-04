# WordFlow English Content

Repo này là nguồn nội dung đang chạy của WordFlow. Sửa JSON trên GitHub rồi merge vào `main`. GitHub Actions tự phát hành bản nội dung mới. WordFlow **1.0.0+4** tải được gói mới mà không cần cập nhật APK hay AAB.

## Nội dung nằm ở đâu

| Cần sửa | File |
|---|---|
| Từ, nghĩa và ví dụ | [content/words](content/words), mỗi từ một file. Xem [meeting.json](content/words/meeting.json) |
| Liên kết giữa các node | [content/links.json](content/links.json) |
| Chủ đề | [content/topics.json](content/topics.json) |
| Danh mục 609 mục học và bài đọc của 25 chương | [content/life-topic-coverage.tsv](content/life-topic-coverage.tsv) |
| Cụm diễn đạt, ghi chú và so sánh | [content](content) |

Mỗi **nghĩa** trong `senses` là một node. Link nối hai ID nghĩa, ví dụ `sn_meeting_1` và `sn_schedule_1`. File SQLite và manifest ở thư mục gốc do workflow tạo.

Các ví dụ và bài đọc nằm trong `examples` của nghĩa tương ứng. Khi sửa câu, cập nhật `target`, IPA toàn câu và các mục có cùng `example_id` trong `content/example-translations.json`. Mỗi ví dụ hoặc bài đọc cần đúng một bản dịch tiếng Việt, Tây Ban Nha, Pháp và Đức. Mỗi nghĩa mới cũng cần ít nhất một bản dịch ở cả bốn ngôn ngữ trong `content/translations.json`. Chạy `python tools/publish.py --check` trước khi commit. App từ bản 39 đọc bản dịch ngữ cảnh và tải gói content mới mà không cần cập nhật APK. Khi sửa bản dịch tiếng Việt của một mục trong danh sách, cập nhật cả `translations.json` và hàng tham chiếu trong bảng danh mục.

## Kiểm tra IPA

- Mỗi từ và ví dụ cần `ipa_accent` và `ipa` có cặp dấu bao đầy đủ. Validator hỗ trợ `en-US`, `en-GB`, phiên âm âm vị `/…/` và phiên âm ngữ âm `[…]`. Kho hiện dùng hồ sơ Anh Mỹ.
- Kiểm tra một mục bằng `python tools/ipa_validator.py --accent en-US sing "/sɪŋ/"`. Thêm `--context` để kiểm tra câu. Pipeline chặn ký tự, cấu trúc, âm vị và sai lệch đã xác định, đồng thời in vị trí và mã Unicode.
- `VALID` cần khớp nguồn độc lập theo đúng accent. `UNVERIFIED` đã qua kiểm tra cấu trúc và âm vị nhưng chưa có đối chiếu độc lập. Nguồn tham chiếu Anh Mỹ hiện có trong `tools/ipa_references.json`, trích từ CMUdict theo commit cố định và kèm giấy phép. Bảng `ipa_validation` trong SQLite lưu trạng thái và bản IPA gốc.

## Sửa bằng giao diện GitHub

1. Mở [thư mục từ](content/words). Nhấn **Go to file** và gõ tên từ như `meeting.json`.
2. Chọn biểu tượng bút chì để sửa file. Nếu cần sửa cả từ lẫn link, tạo một nhánh rồi chỉnh cả hai file trên nhánh đó trước khi mở pull request.
3. Ghi commit message, tạo pull request vào `main` và kiểm tra job **validate**. Nếu job báo lỗi, mở log để tìm ID hoặc tên file cần sửa.
4. Merge pull request. Vào [Actions](https://github.com/manhuni/flt-gixsoft-wordflow-contents/actions/workflows/publish.yml), chọn run **Publish live WordFlow content** mới nhất và chờ job **publish** xanh.
5. Mở [manifest](wordflow_core_en.manifest.json) để thấy `version` tăng. Trên app, bấm **Settings → Offline → Check for updates**. Khi thấy thông báo tải xong, đóng hẳn app rồi mở lại. Kiểm tra version trong **Settings → Offline**.

## Cách CRUD

- **Lĩnh vực trên app**. Thêm hoặc đổi tên lĩnh vực trong [topics.json](content/topics.json). Gán `topic_ids` cho các từ trong `content/words`. Hai lĩnh vực liên quan khi cùng chứa một từ hoặc các nghĩa của chúng nối với nhau trong [links.json](content/links.json). Khi xóa lĩnh vực, gỡ ID khỏi `topic_ids` của các từ trong cùng PR. Sau khi tải bản nội dung mới, kiểm tra tại **drawer → Fields**.
- Để đề xuất bổ sung nội dung chung, mở **Settings** rồi chọn **Support** trong mục **About** để soạn email.

- **Thêm từ:** trong `content/words`, chọn **Add file → Create new file**. Dùng tên như `weekly_review.json`. Sao cấu trúc [meeting.json](content/words/meeting.json), tạo ID từ, nghĩa và ví dụ duy nhất, rồi thay nội dung. Thêm ít nhất một liên kết trong [links.json](content/links.json) nếu muốn đi tới nghĩa đó từ bản đồ.
- **Thêm nghĩa hoặc ví dụ:** thêm một object trong `senses` hoặc `examples` của đúng nghĩa. `target` phải có nguyên văn và đúng chữ hoa/thường trong `sentence`. Tránh dùng lại ID từ record khác.
- **Sửa:** đổi chữ, định nghĩa, ví dụ hoặc link tại chỗ và giữ nguyên ID. ID nghĩa được dùng trong mục đã lưu và lịch sử của người dùng.
- **Xóa:** xóa ví dụ khỏi mảng `examples`. Khi xóa nghĩa hoặc từ, tìm từng ID `sn_...` trên GitHub và gỡ các link, variant của cụm diễn đạt, ghi chú hoặc so sánh tham chiếu tới ID đó trong cùng PR. Mục lưu cũ trỏ tới một nghĩa đã xóa sẽ không còn mở được. Nếu chỉ cần sửa sai, giữ ID và cập nhật record.
- **Hoàn tác:** revert commit sửa nội dung rồi merge. Workflow sẽ phát hành nội dung đã khôi phục với version mới để app nhận được.

## Dùng Git từ máy

Sau khi clone repo và tạo nhánh, sửa các file nguồn rồi chạy `python tools/publish.py --check` với Python 3.10+. Lệnh kiểm tra JSON, tham chiếu giữa các record và tính toàn vẹn SQLite, không sửa file phát hành. Commit và push nhánh, sau đó mở pull request.

Nếu publish thất bại, gói đã phát hành trước đó vẫn dùng được. Xem log, sửa nguồn rồi merge lại. Nếu lỗi tạm thời, chạy lại workflow từ Actions. Chi tiết trường dữ liệu ở [SCHEMA.md](SCHEMA.md).

## Thêm link, ảnh, audio, video và PDF

1. Mở `content/words/<word>.json`. Trong `senses[]`, tìm đúng nghĩa. Đặt `resources` trên nghĩa đó để hiện dưới định nghĩa, hoặc trên đúng mục trong `examples[]` để hiện dưới đoạn In Context.
2. Mỗi tài nguyên có dạng `{"kind":"pdf","title":"Tên tài liệu","url":"https://example.org/handout.pdf"}`. Thay URL minh họa bằng URL HTTPS công khai, ổn định, có quyền sử dụng. Các loại hỗ trợ là `link`, `image`, `audio`, `video`, `pdf`. Chọn URL mở được trong trình duyệt hoặc ứng dụng phù hợp trên thiết bị. Xem ví dụ đầy đủ trong [canopy.json](content/words/canopy.json).
3. Chạy `python tools/publish.py --check`, commit/push JSON nguồn rồi merge vào `main`. Workflow tự tạo SQLite và manifest cùng phiên bản. Để sửa hoặc gỡ, cập nhật mảng rồi thực hiện lại các bước trên. Schema hiện tại giữ nguyên.
4. WordFlow từ 1.0.24 hiển thị tài nguyên khi nhận pack. Bản cũ vẫn đọc định nghĩa, bản dịch và ví dụ. Media bên ngoài cần kết nối mạng khi mở.
