# Sổ theo dõi kiểm thử cục bộ (Local Test Tracking Log)

**Dự án:** Hệ thống quản lý và thu phí chung cư BlueMoon (`BlueMoon AMS Web v1.0`)  
**Học phần:** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ:** 20261 · **Nhóm:** 20  
**Phiên bản đối chiếu:** Commit nền `2cc07a7` · **Mốc kiểm thử:** 15/12/2026  
**Môi trường thực thi:** Local (Windows, Python 3.12.9, SQLite 3.45.3, Chrome headless / Uvicorn loopback)  
**Tài liệu tham chiếu:** `05-kiem-thu.md` · `05A-test-cases.md` · `acceptance-data.md`

---

## 1. Tổng hợp kết quả kiểm thử local

### 1.1. Tóm tắt theo nhóm thực thi trên local
* **Kiểm thử tích hợp tự động (`python -B -m unittest discover -s tests -v`):** `9/9` hàm đạt (`OK`) trong `11.689s` trên CSDL SQLite tạm cô lập từng ca.
* **Kiểm thử smoke trình duyệt & đối soát số liệu local (`SM-01`–`SM-07`):** `6/7` kịch bản đạt (`SM-01`–`SM-05`, `SM-07`), `1/7` kịch bản lỗi (`SM-06` – lệch tổng quỹ tháng 11/2026 do `BM-01`).
* **Kiểm thử đặc tả chi tiết (`TC-01`–`TC-26`, `E2E-01`–`E2E-03` trên local):** Đã có bằng chứng tự động/smoke cho phần lớn luồng; còn một số bước biên cần bổ sung kiểm chứng trực tiếp trên local (`05A` §2.1–§2.5) và các ca `BM-01`–`BM-03`. Riêng `TC-27`, `TC-28` thuộc môi trường bàn giao/vận hành (HTTPS, MySQL/TLS, tải 200 phiên, dữ liệu 5 năm, UAT/SUS, RPO/RTO, uptime 7 ngày) nên đánh dấu **Ngoài phạm vi local / Chờ bàn giao**.

### 1.2. Thống kê theo nhóm ca kiểm thử
| Nhóm ca kiểm thử | Phân hệ / Phạm vi | Tổng TC | Pass local | Fail local | Chưa đủ bước / Ngoài local | Ghi chú chính |
| --- | --- | :---: | :---: | :---: | :---: | --- |
| **TC-01 – TC-04** | Tài khoản & phiên (`UC001`–`UC004`) | 4 | 4 | 0 | 0 | Khớp `AT-01`, `AT-09`, `SM-01`, `SM-02` |
| **TC-05 – TC-08** | Cư trú & lô nhập (`UC005`–`UC007`) | 4 | 4 | 0 | 0 | Khớp `AT-02`, `AT-08` |
| **TC-09 – TC-10** | Phiếu đề xuất & xung đột (`UC008`–`UC009`) | 2 | 2 | 0 | 0 | Khớp `AT-02`, `AT-06` |
| **TC-11 – TC-14** | Danh mục, giá & lập kỳ (`UC010`–`UC012`) | 4 | 3 | 1 | 0 | `TC-12` dính `BM-02` (chưa lọc ngày hiệu lực khoản thu khi lập kỳ) |
| **TC-15 – TC-19** | Thanh toán, thu đồng thời & chốt (`UC013`–`UC015`) | 5 | 4 | 1 | 0 | `TC-17` dính `BM-03` (chưa chặn lệch loại phí với hóa đơn) |
| **TC-20 – TC-22** | Báo cáo quỹ, tài chính & cư trú (`UC016`) | 3 | 2 | 1 | 0 | `TC-20` / `SM-06` dính `BM-01` (lệch tổng quỹ tháng 11/2026) |
| **TC-23 – TC-25** | Thông báo, nhật ký & phục hồi SQLite (`UC017`–`UC020`) | 3 | 3 | 0 | 0 | Đạt trên SQLite local (`AT-04`–`AT-06`); cần kiểm chứng thêm phục hồi đích tách biệt kèm chứng từ |
| **TC-26 – TC-28** | Quy mô mẫu local & bàn giao vận hành | 3 | 1 | 0 | 2 | `TC-26` đạt (`AT-07`, 500 hộ mẫu); `TC-27`, `TC-28` thuộc môi trường bàn giao |
| **E2E-01 – E2E-03** | Kịch bản liên phân hệ | 3 | 1 | 1 | 1 | `E2E-02` đạt; `E2E-01` vướng `BM-01`/`BM-02`; `E2E-03` chờ xác minh đích riêng kèm chứng từ |

---

## 2. Nhật ký theo dõi chi tiết từng ca kiểm thử trên local

| Mã TC | UC / NFR | Tên ca kiểm thử | Fixture | Bằng chứng hiện có | Trạng thái local | Ghi chú / Bước cần bổ sung trên local |
| --- | --- | --- | --- | --- | :---: | --- |
| **TC-01** | `UC001` | Đăng ký chờ duyệt, đăng nhập trước duyệt & trùng tên | `DI-01` | `AT-01`, `SM-01` | **Pass** | Đạt trên `TestClient` và smoke local. |
| **TC-02** | `UC002` | Đăng nhập, khóa sau 5 lần sai & cảnh báo BQT | `DI-01` | `AT-01`, `AT-09` | **Pass** | Thông báo đăng nhập sai chung, khóa tài khoản và sinh cảnh báo. |
| **TC-03** | `UC003` | Sửa liên hệ, mật khẩu yếu & thu hồi phiên cũ | `DI-01` | `AT-01`, `AT-09` | **Pass** | Đổi mật khẩu hợp lệ thu hồi phiên trên thiết bị còn lại. |
| **TC-04** | `UC004` | Duyệt tài khoản, gán quyền/hộ & giữ BQT cuối | `DI-01` | `AT-01`, `SM-02` | **Pass** | Đạt `DO-01` và chặn thao tác làm mất BQT hoạt động cuối. |
| **TC-05** | `UC005` | Quản lý căn/hộ & giữ nguyên hóa đơn cũ | `DI-02` | `AT-02`, `AT-03` | **Pass** | Chặn mã trùng/diện tích không hợp lệ; hóa đơn cũ giữ số tiền/diện tích cũ. |
| **TC-06** | `UC006` | Phạm vi hộ cư dân & che CCCD cho thủ quỹ | `DI-01` | `AT-02` | **Pass** | Chặn truy cập ngoài phạm vi hộ; che CCCD khi thủ quỹ xem. |
| **TC-07** | `UC005`–`006` | Lịch cư trú, khoảng trùng, gia hạn & kết thúc sớm | `DI-03` | `AT-08` | **Pass** | Báo xung đột khoảng trùng, cập nhật mốc thời gian, trạng thái và bộ lọc. |
| **TC-08** | `UC007` | Nhập lô CSV và `.xlsx` kèm lịch sử nhập | `DI-04` | `AT-02`, `AT-08` | **Pass** | Khớp `DO-06` cho cả CSV và `.xlsx` trên dữ liệu riêng. |
| **TC-09** | `UC008` | Gửi đề xuất có tệp PDF & quyền tải chứng từ | `DI-09` | `AT-02`, `AT-06` | **Pass** | Giữ hồ sơ gốc trước duyệt; người gửi và BQT tải được, hộ khác bị chặn. |
| **TC-10** | `UC009` | Đối chiếu phiếu, phát hiện xung đột & quyết định duyệt | `DI-09` | `AT-02`, `AT-06` | **Pass** | Phát hiện hồ sơ đổi sau lúc gửi, yêu cầu xác nhận và lưu nhật ký. |
| **TC-11** | `UC010` | Danh mục khoản thu, chặn sửa hồi tố & lịch sử giá | `DI-05`, `DI-12` | `AT-03` | **Pass** | Chặn sửa hồi tố đơn giá kỳ đã phát hành; cần chạy đủ bước lịch sử 2 mức giá (`05A` §2.1). |
| **TC-12** | `UC011` | Lập kỳ theo hiệu lực khoản thu & điều chỉnh giữa kỳ | `DI-02`, `DI-05`, `DI-12` | `AT-03`, `SM-03`, Rà mã | **Fail** | Đạt `DO-02` và `DO-09`, nhưng dính **`BM-02`** khi lập kỳ chưa lọc ngày hiệu lực khoản thu. |
| **TC-13** | `UC011` | Phát hành hóa đơn & chặn phát hành lại trùng kỳ | Kỳ & phí mới | `AT-03` | **Pass** | Lần đầu tạo hóa đơn thành công, phát hành lại khi đủ đợt bị từ chối. |
| **TC-14** | `UC012` | Tra cứu hóa đơn nhiều kỳ & mở biên lai | Hóa đơn `DO-03` | `AT-05`, `SM-04` | **Pass** | Lọc khoảng kỳ, xem số đã nộp/còn lại và mở biên lai giao dịch đã xác nhận. |
| **TC-15** | `UC013`–`014` | Chuyển khoản, chống trùng tham chiếu & đối soát | `DI-06` | `AT-03` | **Pass** | Chờ chưa giảm nợ; sau xác nhận có một biên lai và khớp `DO-03`. |
| **TC-16** | `UC014` | Thu tiền mặt tại quầy & mở biên lai | Hóa đơn còn nợ | `AT-03`, `SM-04` | **Pass** | Ghi thu tiền mặt và đối chiếu biên lai trên local. |
| **TC-17** | `UC014`, `NFR-03` | Kiểm tra giới hạn thu, khớp loại phí & thu đồng thời | `DO-03`, `DI-13` | `AT-03`, Rà mã | **Fail** | Chặn thu vượt dư nợ (`398.501 đ`), nhưng dính **`BM-03`**; cần chạy thêm hai biến thể thu đồng thời (`05A` §2.2). |
| **TC-18** | `UC014` | Ghi nhận đóng góp quỹ tự nguyện | `DI-06` (`100.000 đ`) | `AT-03` | **Pass** | Ghi quỹ đúng số tiền và giữ nguyên nghĩa vụ bắt buộc của hộ. |
| **TC-19** | `UC015` | Chốt sổ kỳ thu & thu bù sau chốt | `DI-14` | `AT-03`, `AT-05` | **Pass** | Chặn chốt khi còn khoản chờ; bản chốt giữ `DO-10` khi thu bù $100.000\text{ đ}$ (`05A` §2.3). |
| **TC-20** | `UC016` | Đối chiếu tổng quỹ tháng `11/2026` trên màn hình & CSV | `DI-07` | `SM-06` | **Fail** | Dính **`BM-01`**: lọc một tháng ra `3.250.000 đ` (cộng `800.000 đ` tháng 10) thay vì `2.450.000 đ` (`DO-04`). |
| **TC-21** | `UC016` | Xuất CSV báo cáo tài chính (`UTF-8 BOM`) | Dữ liệu tài chính | `AT-04`, `SM-07` | **Pass** | Đạt `DO-05` về định dạng CSV và BOM UTF-8; đối chiếu đủ với `DO-04` sau khi sửa `BM-01`. |
| **TC-22** | `UC016` | Báo cáo cử tri & chặn thủ quỹ mở báo cáo hành chính | `DI-08` | `AT-04`, `AT-05` | **Pass** | Đạt `DO-07` và chặn quyền xem báo cáo hành chính của thủ quỹ. |
| **TC-23** | `UC017`–`018` | Thông báo theo vai trò, thu hồi & hết hạn | Thông báo mẫu | `AT-04`, `AT-05` | **Pass** | Đúng đối tượng xem được trong thời hạn; ẩn bản hết hạn/thu hồi. |
| **TC-24** | `UC019` | Nhật ký hệ thống & xác nhận xử lý cảnh báo | Sự kiện cảnh báo | `AT-04` | **Pass** | Lưu nhật ký xác nhận xử lý mới và giữ nguyên bản ghi gốc. |
| **TC-25** | `UC020` | Sao lưu tự động & phục hồi SQLite trên local | `DI-10` (`B1`, PDF A) | `AT-04`–`AT-06` | **Pass** | Khôi phục SQLite trên local đạt; cần đối chiếu đầy đủ tệp chứng từ vào đích tách biệt (`05A` §2.5). |
| **TC-26** | `NFR-01` | Quy mô 500 căn/hộ mẫu trên local | `DI-11` | `AT-07` | **Pass** | Đạt ngưỡng trên bộ 500 hộ mẫu tuần tự (`≤ 2s`, `≤ 30s`, `≤ 10s`). |
| **TC-27** | `NFR-02`, `03`, `05` | Cấu hình bàn giao HTTPS, MySQL/TLS & phục hồi | `DI-15` | — | **Ngoài local** | Thuộc môi trường bàn giao/vận hành, không thuộc phạm vi local hiện tại. |
| **TC-28** | `NFR-04`, `05`, `06` | Tải 200 phiên, dữ liệu 5 năm, UAT/SUS, RPO/RTO, uptime | `DI-15` | — | **Ngoài local** | Thuộc môi trường bàn giao/vận hành, không thuộc phạm vi local hiện tại. |
| **E2E-01** | Bốn luồng đề bài | Luồng liên phân hệ trên local | `DI-01`, `DI-02`, `DI-07` | `SM-01`–`SM-07` | **Fail** | Dừng ở bước đối chiếu quỹ tháng 11 (`BM-01`) và điều kiện hiệu lực phí mới (`BM-02`). |
| **E2E-02** | Luồng cư trú | Đề xuất có chứng từ $\rightarrow$ duyệt $\rightarrow$ tra cứu | `DI-09` (`H1201`) | `AT-02`, `AT-06` | **Pass** | Cập nhật đúng hộ, lưu lịch sử và quyền đọc chứng từ. |
| **E2E-03** | Luồng phục hồi | Bản sao `B1` $\rightarrow$ dữ liệu mới $\rightarrow$ phục hồi đích riêng | `DI-10` | `AT-04` | **Chờ ĐK** | Đã kiểm tra SQLite tự động; chờ chạy đủ bước kiểm chứng tệp chứng từ trên đích riêng. |

---

## 3. Sổ theo dõi sai lệch trên local (`2cc07a7`)

| Mã lỗi | Ca liên quan | Mức độ | Mô tả sai lệch trên local | Trạng thái | Tiêu chí đóng trên local |
| --- | --- | :---: | --- | :---: | --- |
| **BM-01** | `TC-20`, `SM-06`, `E2E-01` | **Cao** (`UC016`) | Lọc quỹ theo một tháng cộng thêm `800.000 đ` của tháng 10 (`3.250.000 đ` thay vì `2.450.000 đ`). | **Open** | Màn hình và CSV ở cả hai cách lọc tháng `11/2026` đều cho `2.450.000 đ` (`DO-04`). |
| **BM-02** | `TC-12`, `E2E-01` | **Cao** (`UC011`) | Lập kỳ chưa lọc khoảng ngày hiệu lực nên chưa loại khoản bắt đầu ở kỳ sau (`2027-01-01`). | **Open** | Xem trước và lập kỳ chọn đúng khoản theo ngày hiệu lực (`05A` §2.1). |
| **BM-03** | `TC-17` | **Cao** (`UC014`) | Ghi thu chưa chặn khi loại phí khai báo không khớp loại phí trên hóa đơn. | **Open** | Từ chối yêu cầu lệch loại phí và giữ nguyên hóa đơn, giao dịch, biên lai. |
| **BM-04** | `TC-27` *(bàn giao)* | **Cao** *(nếu dùng MySQL)* | Đường chạy MySQL chưa đồng bộ đầy đủ với SQLite (`seed`, kiểu bản ghi, SQL, backup/restore). | **Open** | Chờ môi trường/mục tiêu bàn giao MySQL nếu triển khai ngoài local. |
| **BM-05** | `TC-20`–`TC-21` | **Trung bình** (`UC016`) | Chưa có dữ liệu chi quỹ đã xác minh thực tế. | **In Progress** | Giữ ghi chú nguồn chi; cập nhật khi có chứng từ từ BQT. |
| **BM-06** | `TC-28` *(bàn giao)* | **Trung bình** (`NFR`) | Các phép đo tải 200 phiên, dữ liệu 5 năm, RPO/RTO, UAT/SUS và uptime 7 ngày chưa có ở lượt local. | **Open** | Thực hiện khi có môi trường bàn giao và phiên nghiệm thu tương ứng. |

---

## 4. Đợt chạy mới (tách biệt với mốc nền `2cc07a7`)

| Ngày | Mã việc | SHA / Nhánh | Môi trường | Tóm tắt kết quả | Báo cáo chi tiết |
| --- | --- | --- | --- | --- | --- |
| 22/12/2026 | `PL-34` | `main@8f18bea` (`work/dung/qa-staging`) | Local Windows, `BLUEMOON_APP_PROFILE=staging`, HTTPS (`https://127.0.0.1:58348`), Python `3.13.12`, SQLite tạm cô lập | **`E2E-01` Pass** (`DO-01`–`DO-05`: `598.500` / `200.000` / `398.500 đ`, biên lai `BL-1169D432`, quỹ T11 API/CSV `2.450.000 đ`). **`E2E-02` Pass** (PDF `SHA-256` khớp, chặn `403` hộ khác/thủ quỹ, xung đột `409` → `APPROVED`). **Probe `3/3` PASS**, cookie đủ `HttpOnly`, `Secure`, `SameSite=Lax`. | [staging-e2e.md](staging-e2e.md) |
