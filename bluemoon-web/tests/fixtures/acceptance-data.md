# Bộ dữ liệu chuẩn kiểm thử cục bộ (Local Acceptance Test Fixtures)

**Dự án:** Hệ thống quản lý và thu phí chung cư BlueMoon (`BlueMoon AMS Web v1.0`)  
**Học phần:** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ:** 20261 · **Nhóm:** 20  
**Phiên bản đối chiếu:** Commit nền `2cc07a7` · **Mốc kiểm thử:** 15/12/2026  
**Môi trường chuẩn của tài liệu:** Local (Windows, Python, SQLite, Chrome/Uvicorn loopback, `unittest` & `TestClient`)  
**Tài liệu tham chiếu:** `05-kiem-thu.md` · `05A-test-cases.md` · `bluemoon-web/app/db/seed.py`

Tài liệu này quy định cách khởi tạo/đặt lại dữ liệu cô lập trên môi trường cục bộ (local), tài khoản mẫu, bộ dữ liệu đầu vào (`DI-01`–`DI-14`), kết quả đầu ra chuẩn (`DO-01`–`DO-10`) và các sai lệch baseline (`BM-01`–`BM-03`) trên commit `2cc07a7`. Các hạng mục thuộc môi trường bàn giao/vận hành (`DI-15`, `TC-27`, `TC-28`) được ghi chú tách biệt để không lẫn với kết quả kiểm thử local.

---

## 1. Quy trình khởi tạo và đặt lại dữ liệu chuẩn trên local

### 1.1. Kiểm thử tự động local (`unittest` & Starlette `TestClient`)
* Mỗi ca kiểm thử (hoặc mỗi biến thể độc lập trong cùng một ca) khởi tạo thư mục tạm cô lập qua `tempfile.mkdtemp()`, gồm tệp SQLite tạm, thư mục sao lưu tạm và kho chứng từ tạm.
* Khởi tạo lược đồ và nạp dữ liệu mẫu từ `seed.py` (tương đương `init_db(seed_data=True, ...)`) cho từng ca trước khi chạy, sau đó xóa thư mục tạm khi kết thúc ca.
* Không dùng chung tệp CSDL giữa các ca có ghi dữ liệu hoặc kiểm tra tổng quỹ/công nợ để tránh cộng dồn giao dịch từ ca trước.

### 1.2. Kiểm thử thủ công / Smoke trình duyệt trên local (`Chrome` + `Uvicorn` loopback)
1. Dừng tiến trình máy chủ `Uvicorn` đang chạy trên local.
2. Xóa tệp CSDL demo local (hoặc trỏ biến môi trường CSDL sang đường dẫn tệp SQLite mới) cùng các tệp chứng từ/sao lưu tạm phát sinh từ lượt chạy trước.
3. Khởi động lại ứng dụng local trên địa chỉ loopback để hệ thống dựng lại CSDL và nạp dữ liệu mẫu ban đầu từ `seed.py`.
4. Dùng hồ sơ trình duyệt tách biệt cho từng lượt smoke/kiểm tra giao diện để tránh lưu vết phiên/cookie cũ.

### 1.3. Tài khoản mẫu chuẩn trên local (`seed.py`)
Tất cả tài khoản mẫu dùng mật khẩu chung: **`BlueMoon@2026`**

| Tên đăng nhập (`username`) | Vai trò (`role`) | Ngữ cảnh & Phạm vi dữ liệu liên kết | Mục đích kiểm thử local |
| --- | --- | --- | --- |
| `admin_bqt` | `ADMIN_BQT` | Quản trị tài khoản, căn/hộ/nhân khẩu, danh mục phí, duyệt phiếu đề xuất, thông báo/nội quy, báo cáo hành chính, nhật ký và sao lưu/phục hồi | Kiểm thử quyền quản trị (9 mục menu smoke), duyệt đề xuất, phát hiện xung đột, nhật ký và sao lưu/phục hồi SQLite |
| `thuquy` | `THU_QUY` | Lập kỳ tính phí, thu phí tại quầy/nhanh, đối soát chuyển khoản, chốt sổ công nợ & báo cáo tài chính (CCCD bị che khi tra cứu theo vai trò thủ quỹ) | Kiểm thử phép tính `Decimal`, chống trùng, thu một phần/thu bù, chốt sổ và che thông tin nhạy cảm |
| `cudan1201` | `CU_DAN` | Hộ `H1201`, căn `1201` (diện tích $85,50\text{ m}^2$) | Kiểm thử xem công nợ/biên lai hộ mình, gửi chuyển khoản, gửi đề xuất kèm chứng từ và chặn truy cập chéo hộ |
| `cudan1202` | `CU_DAN` | Hộ `H1202` (độc lập với `H1201`) | Kiểm thử cô lập phạm vi hai hộ, chặn tải chứng từ chéo hộ và khóa tài khoản sau 5 lần đăng nhập sai |

---

## 2. Bộ dữ liệu đầu vào chuẩn (`DI-01` – `DI-14` và ghi chú `DI-15`)

| Mã | Đối tượng / Phân hệ | Thiết lập dữ liệu đầu vào và bối cảnh thực thi trên local | Ca kiểm thử áp dụng |
| --- | --- | --- | --- |
| **DI-01** | Tài khoản & phiên | `admin_bqt` và `thuquy` đang hoạt động; hai cư dân thuộc hộ `H1201` và `H1202`. Tài khoản đăng ký mới `nhom20_qa` dùng mật khẩu mạnh và xác nhận khớp. | `TC-01`–`TC-04`, `TC-06`, `SM-01`–`SM-02` |
| **DI-02** | Căn hộ & diện tích | Hộ `H1201`, căn `1201`, diện tích $85,50\text{ m}^2$. Thêm căn thử bằng mã mới, tầng hợp lệ và diện tích dương; ca sai dùng mã trùng hoặc diện tích $\le 0$. | `TC-05`, `TC-12`, `E2E-01` |
| **DI-03** | Lịch cư trú | Trên cùng nhân khẩu, lập hồ sơ từ `05/12/2026` đến `15/12/2026`. Thử khoảng trùng `10/12–18/12/2026`, gia hạn đến `20/12/2026` và kết thúc sớm theo ngày hợp lệ. | `TC-07`, `AT-08` |
| **DI-04** | Lô nhập hàng loạt | Một dòng căn mới hợp lệ và một dòng sai tầng hoặc trùng mã căn; dùng cả mẫu `.csv` và `.xlsx` trên bộ dữ liệu riêng. | `TC-08`, `AT-02`, `AT-08` |
| **DI-05** | Hiệu lực lập kỳ | Hộ `H1201` hoạt động, chưa có hóa đơn các tháng `11/2026–01/2027`. Phí quản lý $7.000\text{ đ/m}^2$ hiệu lực `01/12–31/12/2026`; khoản A hiệu lực `01/11–30/11/2026`; khoản B hiệu lực từ `01/01/2027`. Tất cả là phí bắt buộc đang hoạt động. | `TC-11`, `TC-12` |
| **DI-06** | Thanh toán & quỹ | Hóa đơn bắt buộc $598.500\text{ đ}$. Thử chuyển khoản $200.000\text{ đ}$ với mã tham chiếu duy nhất; thử nộp $398.501\text{ đ}$ khi dư nợ còn $398.500\text{ đ}$; đóng góp quỹ tự nguyện $100.000\text{ đ}$ ở ca riêng. | `TC-15`, `TC-17`, `TC-18`, `AT-03` |
| **DI-07** | Thống kê quỹ tháng 11 | Sáu khoản quỹ xác nhận trong tháng `11/2026`: $300.000$, $200.000$, $1.000.000$, $200.000$, $250.000$ và $500.000\text{ đ}$. Có $800.000\text{ đ}$ xác nhận trong tháng `10/2026`, một khoản xác nhận lúc `00:00` ngày `01/12/2026` theo giờ nghiệp vụ và một khoản chờ đối soát trong tháng `11/2026`. | `TC-20`, `SM-06`, `E2E-01` |
| **DI-08** | Báo cáo cư trú / cử tri | Tập nhân khẩu gồm người đủ 18 tuổi đúng ngày tham chiếu, người chưa đủ 18 tuổi và người thiếu ngày sinh. | `TC-22`, `AT-04`, `AT-05` |
| **DI-09** | Phiếu đề xuất | Hộ `H1201` gửi đề xuất sửa hồ sơ kèm tệp PDF hợp lệ; BQT sửa trực tiếp cùng trường trên hồ sơ gốc sau lúc gửi để kiểm tra xung đột. | `TC-09`, `TC-10`, `AT-06`, `E2E-02` |
| **DI-10** | Sao lưu & phục hồi local | Trước bản sao lưu `B1`: tạo phiếu cho `H1201` kèm tệp PDF `A`, lưu mã phiếu và `SHA-256(A)`. Sau `B1`: tạo căn thử và phiếu khác kèm tệp `B`. Phục hồi vào đích thử tách biệt trên local có CSDL và kho chứng từ trống. | `TC-25`, `AT-04`–`AT-06`, `E2E-03` |
| **DI-11** | Quy mô mẫu local | Bổ sung 500 căn hộ và 500 hộ hoạt động (`HS0001`–`HS0500`), diện tích $80\text{ m}^2$ trên CSDL thử nghiệm local. | `TC-26`, `AT-07` |
| **DI-12** | Lịch sử đơn giá | Phí quản lý mức $7.000\text{ đ/m}^2$ đã dùng phát hành hóa đơn tháng `12/2026` cho `H1201`; sau đó ghi nhận mức mới $8.000\text{ đ/m}^2$ từ `16/12/2026` (kết thúc mức cũ `15/12/2026`) trên cùng loại phí; tháng `01/2027` chưa có hóa đơn. | `TC-11`, `TC-12` |
| **DI-13** | Thu đồng thời trên local | Hóa đơn `DO-03` đã nộp $200.000\text{ đ}$, còn $398.500\text{ đ}$; hai phiên thủ quỹ độc lập gửi đồng thời hai yêu cầu thu tiền mặt trên cùng hóa đơn: biến thể 1 ($150.000\text{ đ}$ và $200.000\text{ đ}$), biến thể 2 ($300.000\text{ đ}$ và $300.000\text{ đ}$). | `TC-17` |
| **DI-14** | Chốt kỳ & thu bù | Kỳ thử có hóa đơn `DO-03` ($598.500\text{ đ}$, đã nộp $200.000\text{ đ}$) và một khoản chuyển khoản $50.000\text{ đ}$ đang chờ. Thử chốt khi còn khoản chờ, từ chối khoản chờ, chốt kỳ rồi thu bù $100.000\text{ đ}$. | `TC-19`, `AT-03`, `AT-05` |
| **DI-15** | *(Ngoài phạm vi local — môi trường bàn giao)* | Bản triển khai có HTTPS, MySQL qua TLS, bộ tải 1.000 hộ, lịch sử 5 năm, 200 phiên đồng thời, UAT/SUS, RPO/RTO và theo dõi uptime 7 ngày. Không coi là điều kiện bắt buộc của lượt kiểm thử local. | `TC-27`, `TC-28` *(chờ bàn giao)* |

---

## 3. Dữ liệu đầu ra chuẩn để đối chiếu (`DO-01` – `DO-10`)

| Mã | Hạng mục đối chiếu | Giá trị và trạng thái chuẩn kỳ vọng |
| --- | --- | --- |
| **DO-01** | Đăng ký & phê duyệt | Trạng thái chuyển từ `PENDING` $\rightarrow$ `ACTIVE`; hiển thị menu đúng theo vai trò và phạm vi hộ được gán. |
| **DO-02** | Phí quản lý căn `1201` | $85,50 \times 7.000 = \mathbf{598.500\text{ đ}}$ (`598500.00`). |
| **DO-03** | Thu một phần | Sau xác nhận $200.000\text{ đ}$: đã nộp **$\mathbf{200.000\text{ đ}}$**, còn nợ **$\mathbf{398.500\text{ đ}}$**, trạng thái hóa đơn một phần (`PARTIAL`). |
| **DO-04** | Tổng quỹ tháng `11/2026` | **$\mathbf{2.450.000\text{ đ}}$** trên cả bộ lọc một tháng, bộ lọc khoảng `11/2026–11/2026` và CSV; loại trừ khoản tháng `10/2026`, mốc `00:00` ngày `01/12` và khoản chờ đối soát. |
| **DO-05** | CSV báo cáo tài chính | `UTF-8` có `BOM`, nhãn kỳ đúng, gồm phí bắt buộc, quỹ tự nguyện và hộ còn nợ; số liệu khớp màn hình với cùng bộ lọc. |
| **DO-06** | Lô nhập mẫu | Khớp số dòng hợp lệ và lỗi; xác nhận nhập lưu đúng dòng hợp lệ và ghi một mục lịch sử nhập. |
| **DO-07** | Báo cáo cư trú / cử tri | Liệt kê người đủ tuổi theo ngày tham chiếu, đánh dấu trường hợp thiếu ngày sinh cần xác minh và che trường nhạy cảm khi loại báo cáo yêu cầu. |
| **DO-08** | Phục hồi bản sao `B1` | Trên đích phục hồi, phiếu trước `B1` mở/tải được tệp `A` khớp `SHA-256(A)`; căn và phiếu phát sinh sau `B1` không có trong dữ liệu phục hồi. |
| **DO-09** | Giá theo kỳ sau điều chỉnh | Hóa đơn tháng `12` đã phát hành giữ **$7.000\text{ đ/m}^2$** và **$\mathbf{598.500\text{ đ}}$**; hóa đơn tháng `01` mới dùng **$8.000\text{ đ/m}^2$** và **$\mathbf{684.000\text{ đ}}$**. |
| **DO-10** | Bản chốt & thu bù | Bản chốt giữ **$\mathbf{598.500\text{ đ}}$ phải thu**, **$\mathbf{200.000\text{ đ}}$ đã thu** và **$\mathbf{398.500\text{ đ}}$ còn nợ**; sau thu bù $100.000\text{ đ}$, hóa đơn còn **$\mathbf{298.500\text{ đ}}$** và đã thu hiện hành là **$\mathbf{300.000\text{ đ}}$**. |
| **DO-11** | Thu đồng thời trên cùng hóa đơn (`DI-13`) | **Biến thể 1 ($150.000\text{ đ}$ + $200.000\text{ đ}$):** Hai giao dịch xác nhận và hai biên lai riêng; đã thu **$\mathbf{550.000\text{ đ}}$**, còn **$\mathbf{48.500\text{ đ}}$** (`PARTIAL`). **Biến thể 2 ($300.000\text{ đ}$ + $300.000\text{ đ}$):** Một giao dịch $300.000\text{ đ}$ có biên lai, yêu cầu còn lại bị từ chối theo dư nợ tại thời điểm ghi; đã thu **$\mathbf{500.000\text{ đ}}$**, còn **$\mathbf{98.500\text{ đ}}$** (`PARTIAL`). |

---

## 4. Sai lệch đã xác nhận trên mã nguồn nền (`2cc07a7` – local)

| Mã lỗi | Ca liên quan | Thành phần / Luồng | Hiện trạng trên `2cc07a7` | Hành vi chuẩn kỳ vọng sau khi sửa |
| --- | --- | --- | --- | --- |
| **BM-01** | `TC-20`, `SM-06`, `E2E-01` | Báo cáo thống kê quỹ theo tháng (`report_service.py`) | Lọc một tháng cộng gộp cả $800.000\text{ đ}$ của tháng `10/2026` (ra `3.250.000 đ` thay vì `2.450.000 đ`). | Màn hình và CSV cho cùng **$\mathbf{2.450.000\text{ đ}}$** (`DO-04`) ở cả hai cách lọc tháng `11/2026`. |
| **BM-02** | `TC-12`, `E2E-01` | Xem trước / lập kỳ (`billing_service.py`) | Chỉ lọc trạng thái hoạt động, chưa lọc ngày hiệu lực nên chưa loại khoản có hiệu lực ở kỳ sau (`2027-01-01`). | Chỉ áp dụng khoản thu có hiệu lực bao phủ kỳ được chọn. |
| **BM-03** | `TC-17` | Ghi nhận thu phí (`billing_service.py` / API thu) | Kiểm tra hóa đơn cùng hộ nhưng chưa chặn khi loại phí khai báo không khớp loại phí trên hóa đơn. | Từ chối yêu cầu lệch loại phí, giữ nguyên hóa đơn, giao dịch và biên lai. |

---

## 5. Bộ kiểm thử nghiệm thu độc lập cho tài chính & tranh chấp ghi thu (`PL-20`)

* **Tệp kiểm thử:** `bluemoon-web/tests/test_finance_acceptance.py`
* **Mốc đối chiếu tích hợp:** `main@179b302` (`PL-04` tại `f7e7ba2`, `PL-06` tại `199f3c4`) kết hợp `work/nam/finance-core@59c7257` (`PL-17` tại `96b0913`, `PL-18` tại `59c7257`). Mốc nền `2cc07a7` ở Mục 4 và sổ `tests/report/README.md` vẫn giữ nguyên tách biệt theo `05A-test-cases.md` §1.3.
* **Nguyên tắc cô lập:** Mỗi ca (`TC-11`, `TC-12`, `TC-16`, `TC-17`, `TC-20`) và từng biến thể độc lập (gồm từng cặp thu đồng thời của `DI-13`) khởi tạo một thư mục tạm riêng qua `tempfile.TemporaryDirectory()` với tệp SQLite tạm sạch (`init_db()`), xóa sạch sau khi kết thúc.
* **Yêu cầu báo cáo kết quả:** Mỗi ca kiểm thử phải đối chiếu trực tiếp các giá trị nghiệp vụ (`Decimal` chuỗi, trạng thái hóa đơn, biên lai, số bản ghi CSDL, nhật ký, thông báo, nội dung CSV `UTF-8 BOM`) và **in kết quả kiểm chứng theo từng mã `TC`** ra stdout thay vì chỉ kiểm tra mã HTTP.

| Mã TC / Lỗi | Fixture đầu vào | Chuẩn đầu ra & bất biến bắt buộc phải kiểm chứng |
| --- | --- | --- |
| **TC-11** | `DI-05`, `DI-12` | Tạo phí hợp lệ, từ chối giá âm/`NaN`/ngày ngược; phát hành `12/2026` cho `H1201` ra `598.500 đ` (`DO-02`), từ chối sửa hồi tố và mốc giá đè kỳ đã phát hành; lưu hai mốc `7000.00` (đến `2026-12-15`) và `8000.00` (từ `2026-12-16`) mà hóa đơn `12/2026` vẫn giữ `85.50 m² × 7000.00 = 598500.00`. |
| **TC-12** (`BM-02`) | `DI-02`, `DI-05`, `DI-12` | (1) Cô lập `DI-05`: `11/2026` chỉ chọn Khoản A, `12/2026` chỉ chọn phí quản lý (`598500.00`, `DO-02`), `01/2027` chỉ chọn Khoản B; chỉ định riêng A hoặc B khi phát hành `12/2026` bị từ chối và không tạo hóa đơn (`BM-02`). (2) Kỳ chưa lập có hai mức giá: `12/2026` dùng giá `01/12` (`598500.00`), `01/2027` dùng giá `01/01` (`684000.00`). (3) Điều chỉnh giữa kỳ `DI-12`: phát hành lại `12/2026` bị từ chối (`409`), `01/2027` dùng `8000.00` ra `684000.00` kèm `previous_debt = 398500.00` (`DO-09`). |
| **TC-16** | `DI-02`, `DI-06` | Thu tiền mặt `200000.00` trên hóa đơn `12/2026` (`598500.00`): biên lai khớp `receipt_code`, hộ `H1201`, khoản phí, `amount = 200000.00`, `status = CONFIRMED`, `invoice_remaining = 398500.00`; hóa đơn chuyển `PARTIAL` (`DO-03`); thu tiếp `398500.00` chuyển `PAID` (`598500.00`). |
| **TC-17** (`BM-03`) | `DO-03`, `DI-06`, `DI-13` | (1) Dữ liệu sai trên `DO-03`: từ chối vượt nợ (`398501`), `0`, `-1`, **lệch loại phí bắt buộc (`BM-03`)**, sai hộ, thiếu `invoice_id`; xác nhận `invoices`, `payments`, `audit_logs`, `notifications` và báo cáo tài chính giữ nguyên. (2) Tranh chấp `DI-13` trên DB cô lập riêng cho mỗi biến thể với 2 kết nối `thuquy` chồng lấn: Biến thể 1 (`150k + 200k`) tạo 2 biên lai, đã thu `550000.00`, còn `48500.00`; Biến thể 2 (`300k + 300k`) tạo 1 biên lai, yêu cầu thứ 2 bị từ chối theo dư nợ `98500.00`, đã thu `500000.00`, còn `98500.00` (`DO-11`). |
| **TC-20** (`BM-01`) | `DI-07` | Trên dữ liệu `seed.py` cộng thêm `120000.00` lúc `2026-12-01 00:00:00` (`CONFIRMED`) và `75000.00` tháng `11/2026` (`PENDING_RECONCILIATION`): bộ lọc `billing_month=2026-11`, khoảng `from_month=2026-11&to_month=2026-11` và cả hai tệp CSV `UTF-8 BOM` cùng trả `voluntary_total = 2450000.00` (`DO-04`, `DO-05`), loại trừ `800000.00` tháng `10/2026` (`BM-01`), mốc `00:00` ngày `01/12` và khoản chờ đối soát. |

---

## 6. Bộ kiểm thử nghiệm thu độc lập cho phân quyền chéo hộ & ba vai trò (`PL-27`)

* **Tệp kiểm thử:** `bluemoon-web/tests/test_access_acceptance.py`
* **Mốc đối chiếu tích hợp:** `main@f3f0484` (bao gồm `PL-08` tại `d629f6a`, `PL-09` tại `c08af77` và `PL-22` tại `a291557`).
* **Nguyên tắc cô lập:** Mỗi hàm kiểm thử chạy trong một thư mục tạm và tệp SQLite riêng biệt (`tempfile.TemporaryDirectory()` + `init_db()`), đối chiếu trực tiếp hai hộ mẫu `H1201` (`cudan1201`) – `H1202` (`cudan1202`) cùng ba vai trò `ADMIN_BQT` (`admin_bqt`), `THU_QUY` (`thuquy`) và `CU_DAN`, đồng thời in dòng tổng kết theo từng nhóm `TC`.
* **Nguyên tắc không rò rỉ dữ liệu nhạy cảm:** Mọi phản hồi từ chối (`401`/`403`) phải xác nhận phần thân JSON/bytes không chứa CCCD gốc, số điện thoại, mã biên lai, số tiền hóa đơn, nội dung/chứng từ ticket hay `password_hash` của đối tượng ngoài phạm vi.

| Nhóm TC / UC | Phạm vi đối chiếu | Điều kiện đạt bắt buộc |
| --- | --- | --- |
| **TC-02, TC-03, TC-04** (`UC001–004`, `NFR-02`, `PL-08`) | Phiên, khóa tài khoản & quản trị tài khoản | Khách chưa đăng nhập bị chặn (`401`); `cudan1205` (`PENDING`) không đăng nhập được; sai 5 lần tự khóa + sinh cảnh báo `LOCK_ACCOUNT`; đổi mật khẩu & đăng xuất thu hồi phiên cũ (`401`); chỉ `ADMIN_BQT` được duyệt/sửa `/api/accounts` và không thể làm mất BQT cuối; không lộ `password_hash`. |
| **TC-05, TC-06** (`UC005–007`, `PL-09`) | Hồ sơ hộ, nhân khẩu & che CCCD | `ADMIN_BQT` thấy đủ 12 số CCCD của `H1201`/`H1202`; `THU_QUY` chỉ thấy CCCD đã che (`********xxxx`) và không thấy `id_number_hash`; `CU_DAN` chỉ đọc được hộ mình, tra chéo `H1202` bị `403` không lộ dữ liệu và bị chặn thao tác ghi/nhập liệu. |
| **TC-06, TC-15** (`UC012–014`) | Khoản nợ, hóa đơn, chuyển khoản, biên lai & báo cáo | `CU_DAN` chỉ xem hóa đơn/giao dịch/biên lai hộ mình; tra chéo hộ hoặc gửi chuyển khoản lên hóa đơn hộ khác bị `403` (không lộ mã biên lai/số tiền/mã tham chiếu); `THU_QUY` xem được báo cáo tài chính (`200`) nhưng bị chặn báo cáo hành chính (`403`); `CU_DAN` bị chặn ghi thu, đối soát, chốt sổ và báo cáo. |
| **TC-09, TC-10** (`UC008–009`, `PL-22`) | Ticket & chứng từ đính kèm | Chủ hộ gửi và `ADMIN_BQT` xem được chi tiết + tải chứng từ PDF (`Cache-Control: private, no-store`); cư dân hộ khác và `THU_QUY` bị `403` khi xem danh sách/chi tiết/tải tệp (không lộ byte PDF hay nội dung đề xuất); chỉ `ADMIN_BQT` được xử lý ticket và phát hiện xung đột. |
| **TC-24** (`UC019–020`, `NFR-02`) | Nhật ký, cảnh báo `ACCESS_DENIED` & sao lưu | `THU_QUY` và `CU_DAN` bị `403` trên `/api/audit-logs*` và `/api/backups*` (không lộ bản ghi); các lượt truy cập chéo bị từ chối sinh cảnh báo `ACCESS_DENIED` (`is_alert=1`); `ADMIN_BQT` lọc và xác nhận cảnh báo tạo bản ghi `ALERT_HANDLED` mới mà giữ nguyên bản ghi gốc. |
