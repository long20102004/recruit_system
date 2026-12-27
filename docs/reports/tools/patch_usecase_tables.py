"""Đổi bảng đặc tả ca sử dụng (Bảng 2.5-2.7) sang khuôn của template: Tên Usecase / Actor / Tiền điều kiện / Hậu điều kiện / Kịch bản chính / Ngoại lệ.

    python3 docs/reports/tools/patch_usecase_tables.py report_v9.docx [report.docx ...]   (ghi đè; chỉ chạy khi bản cũ đã có trong git)
Nội dung lấy từ bảng hiện có; luồng thay thế được gộp vào kịch bản chính hoặc hậu điều kiện.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx_edit import Doc, W, set_rich, unshade_row  # noqa: E402

N, B = False, True


def L(*segs):
    return [(s, b) for s, b in segs]


def exc(num, cause, reply):
    return [(f"{num}. ", N), ("Nguồn ngoại lệ:", B), (f" {cause} → {reply}", N)]


T25 = dict(
    name="Tải lên và xác nhận CV", actor="Ứng viên",
    pre="Ứng viên đã đăng nhập, có hồ sơ cá nhân và đang quản lý ít hơn 5 CV. Tệp tải lên là PDF hoặc DOCX có nội dung văn bản.",
    post="Tải lên thành công: CV được lưu cùng kết quả trích xuất để kiểm tra. Xác nhận thành công: các nội dung đã chỉnh sửa được lưu và CV xuất hiện trong danh sách của ứng viên. CV đầu tiên được chọn làm CV chính và được dùng cho chức năng tìm việc phù hợp; các CV thêm sau là tài liệu riêng trong danh sách.",
    main=[L(("1. Ứng viên chọn tải CV mới, nhập tên và chọn tệp.", N)),
          L(("2. Hệ thống kiểm tra tệp, giới hạn số CV và thực hiện trích xuất; nếu là CV đầu tiên, hệ thống chọn CV đó làm CV chính.", N)),
          L(("3. Hệ thống hiển thị các thông tin đã nhận diện trong biểu mẫu.", N)),
          L(("4. Ứng viên kiểm tra, chỉnh sửa các mục cần thiết và chọn xác nhận.", N)),
          L(("5. Hệ thống kiểm tra dữ liệu, lưu nội dung đã xác nhận và thông báo hoàn tất.", N))],
    exc=[exc("2a", "đã có 5 CV", "Hệ thống thông báo giới hạn và từ chối tạo thêm."),
         exc("2b", "tệp sai định dạng, rỗng, hỏng hoặc PDF vượt quá 10 trang", "Hệ thống yêu cầu chọn tệp hợp lệ."),
         exc("2c", "tệp không có đủ văn bản để trích xuất, chẳng hạn bản quét ảnh", "Hệ thống yêu cầu sử dụng tệp có nội dung văn bản."),
         exc("2d", "trích xuất không hoàn tất hoặc không trả về dữ liệu hợp lệ", "Hệ thống thông báo thử lại; quá trình chưa chuyển sang bước xác nhận."),
         exc("5a", "nội dung xác nhận thiếu trường bắt buộc hoặc sai định dạng", "Hệ thống chỉ rõ trường cần sửa.")])

T26 = dict(
    name="Xem việc làm phù hợp; nộp đơn ứng tuyển", actor="Ứng viên",
    pre="Ứng viên đã đăng nhập. Xem việc phù hợp: có CV chính với dữ liệu phục vụ đối sánh và có tin đang nhận hồ sơ. Nộp đơn: tin còn nhận hồ sơ, ứng viên chưa có đơn cho tin đó và chọn được CV thuộc mình, đáp ứng điều kiện sử dụng.",
    post="Xem việc phù hợp: danh sách tin và thông tin đối sánh được hiển thị. Nộp đơn thành công: một đơn ở trạng thái đã nộp được tạo, lưu mã CV đã chọn và lịch sử ban đầu.",
    main=[L(("Xem việc làm phù hợp:", B)),
          L(("1. Ứng viên mở mục Việc làm phù hợp.", N)),
          L(("2. Hệ thống xếp hạng các tin đang tuyển theo CV chính và hiển thị danh sách.", N)),
          L(("3. Ứng viên mở một tin để đọc nội dung và yêu cầu xem giải thích mức phù hợp.", N)),
          L(("Nộp đơn ứng tuyển:", B)),
          L(("1. Từ trang chi tiết tin, ứng viên chọn ứng tuyển, chọn CV gửi kèm (CV chính hoặc một CV khác) và nhập thư giới thiệu nếu cần.", N)),
          L(("2. Hệ thống kiểm tra điều kiện nhận hồ sơ, đơn đã tồn tại và CV được chọn; nếu CV khác CV chính, hệ thống dùng CV được chọn cho đơn này, còn CV chính vẫn phục vụ danh sách việc làm phù hợp.", N)),
          L(("3. Hệ thống lưu đơn, ghi lịch sử ban đầu và thông báo thành công.", N))],
    exc=[[("Xem việc làm phù hợp:", B)],
         exc("2a", "CV chính chưa đủ dữ liệu để đối sánh", "Hệ thống hướng dẫn ứng viên tạo hoặc hoàn thiện CV."),
         exc("2b", "đối sánh tạm thời không sẵn sàng", "Hệ thống hiển thị danh sách việc làm dự phòng và thông báo danh sách không có điểm phù hợp."),
         [("Nộp đơn ứng tuyển:", B)],
         exc("2a", "tin không tồn tại, đã đóng, hết hạn hoặc bị khóa", "Hệ thống không tạo đơn và thông báo tình trạng tin."),
         exc("2b", "ứng viên đã có đơn cho tin", "Hệ thống thông báo đơn đã tồn tại."),
         exc("2c", "CV gửi kèm không thuộc ứng viên hoặc chưa đủ điều kiện sử dụng", "Hệ thống yêu cầu chọn hoặc hoàn thiện CV.")])

T27 = dict(
    name="Ôn tập và chấm phỏng vấn", actor="Ứng viên",
    pre="Ứng viên đã đăng nhập và đang xem một tin tuyển dụng. Ngân hàng câu hỏi có nội dung phù hợp với tin và có bảng tiêu chí chấm điểm.",
    post="Phiên và các câu trả lời được lưu. Mỗi câu chấm thành công có điểm và phản hồi; phiên hoàn thành khi mọi câu đã có kết quả chấm.",
    main=[L(("1. Ứng viên chọn luyện phỏng vấn từ trang chi tiết tin.", N)),
          L(("2. Hệ thống hiển thị lựa chọn bắt đầu phiên và các phiên gần đây; ứng viên có thể mở một phiên gần đây để tiếp tục trả lời hoặc xem kết quả.", N)),
          L(("3. Ứng viên bắt đầu phiên; hệ thống chọn số câu theo cấu hình của phiên, dựa trên kỹ năng và cấp bậc của tin, rồi hiển thị câu đầu tiên.", N)),
          L(("4. Ứng viên nhập câu trả lời, tối đa 4.000 ký tự, và gửi để nhận đánh giá.", N)),
          L(("5. Hệ thống chấm theo bảng tiêu chí, lưu kết quả và hiển thị điểm trên thang 0–10, các ý đã đạt và nội dung cần bổ sung.", N)),
          L(("6. Ứng viên tiếp tục trả lời các câu còn lại.", N)),
          L(("7. Khi mọi câu đã được chấm, hệ thống hiển thị tổng kết.", N))],
    exc=[exc("2a", "không tải được danh sách phiên gần đây", "Hệ thống thông báo lỗi tại danh sách; ứng viên vẫn có thể bắt đầu phiên mới."),
         exc("3a", "tin không tồn tại hoặc không có câu hỏi phù hợp", "Hệ thống không tạo phiên và thông báo lý do."),
         exc("4a", "câu trả lời rỗng hoặc vượt giới hạn", "Hệ thống yêu cầu chỉnh sửa trước khi gửi."),
         exc("4b", "phiên đã hoàn thành", "Hệ thống từ chối gửi thêm câu trả lời và hiển thị trạng thái hiện tại."),
         exc("5a", "thiếu tiêu chí chấm hoặc chấm không thành công", "Hệ thống thông báo lỗi ở câu hiện tại để ứng viên thử lại.")])

LABELS = ["Tên Usecase", "Actor", "Tiền điều kiện", "Hậu điều kiện", "Kịch bản chính", "Ngoại lệ"]


def patch(path):
    d = Doc(path)
    for num, spec in (("2.5", T25), ("2.6", T26), ("2.7", T27)):
        ci = [i for i, p in enumerate(d.ps) if d.text(p).startswith(f"Bảng {num}:") and i > 300][0]
        d.sub(ci, "Đặc tả ca sử dụng:", "Đặc tả Usecase:")
        t = d.tbl_after(ci)
        rows = d.rows(t)
        assert len(rows) == 7, (num, len(rows))
        unshade_row(rows[0])
        content = [[[(spec["name"], N)]], [[(spec["actor"], N)]], [[(spec["pre"], N)]], [[(spec["post"], N)]], spec["main"], spec["exc"]]
        d.del_rows(t, [5])  # hàng "Luồng thay thế" đã gộp vào kịch bản chính
        rows = d.rows(t)
        for r, (label, lines) in enumerate(zip(LABELS, content)):
            cells = [x for x in rows[r] if x.tag == W + "tc"]
            set_rich(cells[0], [[(label, True)]])
            set_rich(cells[1], lines)
    for i, p in enumerate(d.ps):  # danh mục bảng
        t = d.text(p)
        if t.startswith("Bảng 2.") and "Đặc tả ca sử dụng:" in t and i < 300:
            d.sub(i, "Đặc tả ca sử dụng:", "Đặc tả Usecase:")
    tmp = path + ".tmp"
    d.save(tmp)
    Path(tmp).replace(path)
    print("đã sửa", path)


if __name__ == "__main__":
    for f in sys.argv[1:]:
        patch(f)
