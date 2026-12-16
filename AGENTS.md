# Hướng dẫn làm việc với BlueMoon AMS · Nhóm 20

Hướng dẫn này áp dụng cho toàn repo. Mã sản phẩm Web nằm ở `bluemoon-web/`. Tài liệu nội bộ trong quá trình phát triển nằm ở `docs/`. Đề bài, tài liệu tham khảo, kế hoạch và hồ sơ nộp nằm ở `plan_and_report/`.

## Nguyên tắc thực hiện kế hoạch

- Phát triển tiếp codebase hiện tại. Tái sử dụng các module đang hoạt động và chọn thay đổi nhỏ nhất đủ đáp ứng yêu cầu. Viết lại module hoặc thêm tầng trừu tượng khi có nhu cầu cụ thể của công việc đã giao.
- Chỉ triển khai hạng mục đã được giao hoặc được người dùng yêu cầu. Khi phát hiện việc cần mở rộng tính năng, quy tắc nghiệp vụ hoặc kiến trúc, ghi căn cứ và trình người dùng quyết định trước khi triển khai.
- Kế hoạch Git 8 ngày là kế hoạch gốc đã thống nhất. Chỉ cập nhật trạng thái, tiến độ, vướng mắc, SHA, PR và minh chứng. Mọi thay đổi về mã PL, nội dung, người phụ trách, lịch trình, phụ thuộc, ưu tiên hoặc tiêu chí nghiệm thu cần người dùng phê duyệt.
- Một mã PL có thể gắn với nhiều commit. Chia commit theo các thay đổi có ý nghĩa và truy vết được.
- Sửa và kiểm thử lỗi trong phạm vi hạng mục đang thực hiện. Nếu lỗi đáng kể theo [tiêu chí ghi nhận](plan_and_report/report/issues.md#khi-nào-ghi-nhận), ghi vào nhật ký dù đã xử lý ngay. Ý tưởng cải tiến có căn cứ thực tế được lưu để nhóm cân nhắc.

## Ba file cần đối chiếu

| File | Nội dung cần kiểm tra và cập nhật |
| --- | --- |
| [Kế hoạch phân công Git 8 ngày](plan_and_report/report/BlueMoon_Nhom20_Ke_hoach_Phan_cong_Git_8_ngay.xlsx) | Sheet **Phân công** lưu việc đã định và tiến độ. Sheet **Nhật ký Git** lưu SHA của mốc gốc và SHA gắn với mã PL. Tên file và commit message trong kế hoạch là gợi ý. |
| [Checklist đóng góp Nhóm 20](plan_and_report/report/20261_IT3180_Nhom_20_Checklist.xlsx) | Ghi mọi commit thực tế của thành viên, gồm commit code, tài liệu, ngoài kế hoạch và chưa merge. Giữ ba sheet theo mẫu giảng viên. Để trống dữ liệu thiếu căn cứ và đếm mỗi SHA một lần. |
| [Nhật ký vấn đề](plan_and_report/report/issues.md) | Ghi vấn đề đáng kể, lỗi nghiệp vụ, vướng mắc, quyết định cần xác nhận và ý tưởng có căn cứ. Ghi ngày, tác động, mã PL nếu có, trạng thái sửa, trạng thái kiểm thử và bước tiếp theo. |

Đối chiếu cả ba file khi thực hiện công việc và các thao tác Git liên quan. Dùng **mã PL hoặc mã issue ↔ phạm vi diff ↔ tác giả, SHA/PR ↔ kết quả kiểm thử**. Việc ngoài kế hoạch được ghi theo thực tế. Chỉ sửa những dòng hoặc ô có thông tin mới.

Giữ nguyên cấu trúc, công thức, định dạng và dữ liệu workbook ngoài phạm vi chỉnh sửa. Dùng bản hồ sơ thống nhất của nhóm. Khi nhánh code thiếu ba file, tra bản trên nhánh hồ sơ và ghi mốc đã đối chiếu. Khi workbook xung đột, đọc cả hai bản và gộp theo mã PL, SHA và minh chứng. Giữ các cập nhật hợp lệ của thành viên khác.

## Quy trình và quyền thao tác Git

Chỉ commit, push, merge, viết lại lịch sử, force push, reset làm mất dữ liệu hoặc xóa nhánh khi người dùng đã cho phép thao tác đó.

1. **Trước thao tác**, tra ba file rồi xác định nhánh, mốc `HEAD`, trạng thái worktree và staging, mã PL hoặc issue liên quan. Giữ các thay đổi đang làm của thành viên. Dùng `git status`, `git diff`, `git log` và `git show` để kiểm tra khi cần.
2. **Sau thao tác thay đổi ref, index hoặc worktree**, như pull, fetch, merge, đổi nhánh, rebase, cherry-pick, revert, stash, reset hoặc stage, đối chiếu mốc trước và sau. Rà lại ba file theo các commit, thay đổi và bằng chứng mới. Với lệnh chỉ đọc, cập nhật khi phát hiện thông tin thực tế còn thiếu hoặc sai.
3. **Trước commit**, kiểm tra staged diff bằng `git diff --cached`, mã việc, kết quả kiểm thử và các file đã stage. Kiểm tra author và committer dự kiến bằng `git var GIT_AUTHOR_IDENT` và `git var GIT_COMMITTER_IDENT`. Dùng định danh đã xác nhận cho tác giả và người thực hiện thao tác Git. Khi danh tính không khớp, báo người dùng xác nhận trước khi commit. Loại file khóa tạm Excel `~$` khỏi staged diff.
4. **Sau commit**, đọc SHA, author, committer và diff thực tế. Ghi SHA vào checklist và cập nhật phần việc, issue liên quan. Commit hồ sơ cũng được ghi vào checklist. Nếu SHA của commit hồ sơ vừa được tạo, bổ sung trong lần đồng bộ tiếp theo để tránh phát sinh vòng commit chỉ để ghi SHA.
5. **Khi merge hoặc push**, rà dải commit đưa vào nhánh đích và đối chiếu lại ba file. Chỉ ghi PR và merge SHA đã xác minh. Kiểm tra SHA thuộc lịch sử `main` bằng `git merge-base --is-ancestor <SHA> <ref-main>`. Tính commit non-merge tại mốc thống kê bằng `git shortlog -sne --no-merges <ref-main>`, đối chiếu tác giả/email. Chỉ đánh dấu hoàn thành khi có bằng chứng đạt tiêu chí. Trạng thái `Đã merge main` cần cả bằng chứng hoàn thành và SHA có trên `main`.

## Căn cứ kiểm thử và bàn giao

- Dùng [02 – Phân tích yêu cầu](plan_and_report/report/02-phan-tich-yeu-cau.md) và [03 – Thiết kế](plan_and_report/report/03-thiet-ke.md) để xác định chức năng, quy tắc và thiết kế mục tiêu.
- Dùng [05A – Đặc tả test case](plan_and_report/report/05A-test-cases.md) để xác định bước kiểm và kết quả mong đợi. Ghi kết quả đã chạy, SHA, môi trường và phần còn thiếu vào [05 – Tài liệu kiểm thử](plan_and_report/report/05-kiem-thu.md).
- Cập nhật [05B – Hướng dẫn cài đặt](plan_and_report/report/05B-huong-dan-cai-dat.md) khi thay đổi cách cài, cấu hình hoặc quy trình vận hành.
- Trong checklist, phân biệt số commit với số API, màn hình, bảng và file test tạo mới. Trong nhật ký vấn đề, ghi riêng tình trạng đã sửa và kết quả kiểm thử.
