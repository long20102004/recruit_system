"""Chương 2: Phân tích và thiết kế hệ thống (bám bố cục chương 2 của template.pdf).

Nguồn đối chiếu: docs/diagrams/notes/02_KichBan/KB-M*.md, entity/service trong backend/*-service.
"""
from __future__ import annotations

from .model import Chapter, Section, P, UL, OL, Table, Figure, diag


def uc_spec(name: str, actor: str, pre: str, post: str, steps: list[str], exc: list[str]) -> Table:
    """Bảng đặc tả use case theo mẫu: Tên / Actor / Tiền điều kiện / Hậu điều kiện / Kịch bản chính / Ngoại lệ."""
    return Table(f"Đặc tả use case: {name}", [], [
        ["Tên use case", name],
        ["Actor", actor],
        ["Tiền điều kiện", pre],
        ["Hậu điều kiện", post],
        ["Kịch bản chính", "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))],
        ["Ngoại lệ", "\n".join(exc)],
    ], [0.22, 0.78])


def attr_table(cls: str, rows: list[list[str]]) -> Table:
    return Table(f"Thuộc tính lớp {cls}", ["Thuộc tính", "Kiểu dữ liệu", "Ràng buộc", "Mô tả"], rows,
                 [0.24, 0.2, 0.22, 0.34])


def contract(name: str, pre: list[str], post: list[str]) -> list:
    return [Section(f"Hợp đồng {name}", level=3),
            P("**Tiền điều kiện:**", indent=False), UL(pre),
            P("**Hậu điều kiện:**", indent=False), UL(post)]


def method(name: str, steps: list[str]) -> list:
    return [Section(f"Phương thức {name}", level=3), OL(steps)]


# =====================================================================================================================
REQUIREMENTS = [
    Section("Định nghĩa yêu cầu"),
    Section("Tổng quan", level=2),
    P("HireLens có bốn tác nhân: **Khách** (chưa đăng nhập) xem việc làm và công ty; **Ứng viên** quản lý CV, tìm "
      "việc, ứng tuyển và luyện phỏng vấn; **Nhà tuyển dụng** quản lý hồ sơ công ty, tin tuyển dụng và đơn ứng tuyển; "
      "**Quản trị viên** kiểm duyệt công ty, tin đăng, quản lý người dùng, mẫu CV, ngân hàng câu hỏi và phân quyền. "
      "Ngoài ra ba dịch vụ AI (trích xuất CV, đối sánh, chấm phỏng vấn) là tác nhân hệ thống được backend gọi qua HTTP."),
    P("Mỗi tài khoản thuộc một trong ba loại: ứng viên, công ty hoặc hệ thống. Người dùng đăng ký bằng email (hoặc đăng nhập Google) rồi chọn "
      "loại tài khoản ở lần đầu; nhà tuyển dụng còn có trang đăng ký riêng. Quyền thao tác được cấp theo **màn hình và hành động** cho từng vai trò, "
      "một người có thể có nhiều vai trò (mục 2.5.4). Trong một công ty, chủ công ty mời thành viên và gán vai trò cho họ."),
    Section("Yêu cầu chức năng", level=2),
    Table("Yêu cầu chức năng cho Ứng viên",
          ["Nhóm chức năng", "Yêu cầu"],
          [
              ["Tài khoản", "Đăng ký, đăng nhập (mật khẩu hoặc Google), quên mật khẩu, đổi thông tin, cài đặt thông báo"],
              ["Quản lý CV", "Tối đa 5 CV; tải CV PDF/DOCX để AI trích xuất; tạo CV từ mẫu; sửa theo từng mục; đặt CV chính; tải tệp; xoá"],
              ["Tìm việc", "Tìm và lọc tin; xem chi tiết việc, công ty; lưu tin; theo dõi công ty"],
              ["Việc phù hợp", "Xem danh sách việc được đối sánh với CV chính, kèm điểm, kỹ năng khớp, kỹ năng thiếu và giải thích"],
              ["Ứng tuyển", "Chọn CV gửi kèm, viết thư giới thiệu; theo dõi trạng thái đơn; rút đơn"],
              ["Phỏng vấn", "Tạo phiên luyện tập theo tin, trả lời câu hỏi, xem điểm, ý đạt và ý còn thiếu"],
              ["Thông báo", "Nhận thông báo trong ứng dụng theo thời gian thực và qua email"],
          ], [0.25, 0.75]),
    Table("Yêu cầu chức năng cho Nhà tuyển dụng",
          ["Nhóm chức năng", "Yêu cầu"],
          [
              ["Tài khoản", "Đăng ký nhà tuyển dụng kèm thông tin công ty; đăng nhập (mật khẩu hoặc Google)"],
              ["Công ty", "Nộp giấy phép kinh doanh để được duyệt; cập nhật hồ sơ, logo, ảnh bìa"],
              ["Thành viên", "Mời thành viên qua email, gán và thu hồi vai trò, gỡ thành viên; tạo vai trò riêng của công ty"],
              ["Tin tuyển dụng", "Tạo, sửa, đăng, đóng, gia hạn tin; xem thống kê"],
              ["Đơn ứng tuyển", "Xem danh sách, chi tiết, CV gửi kèm; chuyển trạng thái (xem xét, phỏng vấn, tuyển, từ chối); đánh giá, ghi chú"],
              ["Xếp hạng", "Chạy đối sánh các đơn của một JD, xem điểm và lý do"],
              ["Kết quả phỏng vấn", "Xem kết quả phỏng vấn của ứng viên được mời"],
          ], [0.25, 0.75]),
    Table("Yêu cầu chức năng cho Quản trị viên",
          ["Nhóm chức năng", "Yêu cầu"],
          [
              ["Người dùng", "Xem danh sách, khoá / mở khoá tài khoản, gán vai trò, gửi liên kết đặt lại mật khẩu, thêm quản trị viên"],
              ["Công ty", "Duyệt, từ chối (kèm lý do), khoá / mở khoá; xem giấy phép"],
              ["Tin tuyển dụng", "Xem, khoá / mở khoá tin vi phạm"],
              ["Mẫu CV", "Tạo mẫu cấu hình hoặc nhập mẫu Word; ẩn/hiện, đặt mặc định, xoá mẫu chưa dùng"],
              ["Ngân hàng câu hỏi", "Quản lý câu hỏi phỏng vấn và barem chấm"],
              ["Phân quyền", "Quản lý menu, màn hình, vai trò và ma trận vai trò × màn hình × hành động"],
          ], [0.25, 0.75]),
    Section("Yêu cầu phi chức năng", level=2),
    Table("Yêu cầu phi chức năng",
          ["Nhóm", "Yêu cầu"],
          [
              ["Hiệu năng", "Trang thường phản hồi dưới 2 giây; trích xuất một CV vài giây trên GPU; đối sánh 300 CV dưới 2 giây trên GPU"],
              ["Bảo mật", "JWT, phân quyền theo màn hình và hành động ở API; tệp CV lưu bucket private, chỉ tải qua link ký tạm; không ghi nội dung CV vào log"],
              ["Tin cậy", "Sự kiện thông báo ghi vào outbox cùng giao dịch nghiệp vụ, không mất khi RabbitMQ tạm ngừng"],
              ["Mở rộng", "Mỗi dịch vụ triển khai, mở rộng độc lập; dịch vụ AI chạy trên máy GPU riêng"],
              ["Khả dụng", "Giao diện tiếng Việt, hiển thị tốt trên máy tính và điện thoại"],
          ], [0.2, 0.8]),
]

# =====================================================================================================================
USE_CASES = [
    Section("Mô hình chức năng"),
    Section("Biểu đồ use case", level=2),
    Section("Biểu đồ use case tổng quan", level=3),
    P("Hình 2.1 vẽ ba tác nhân dùng hệ thống sau khi đăng nhập: Ứng viên, Nhà tuyển dụng và Quản trị viên. Mỗi tác nhân "
      "có một use case đăng nhập riêng, kế thừa use case Đăng nhập; các chức năng của tác nhân là use case mở rộng "
      "(extend) use case đăng nhập đó tại điểm mở rộng cùng tên, nghĩa là chỉ dùng được sau khi đã đăng nhập đúng vai trò. "
      "Đăng xuất và Xem thông báo dùng chung cho cả ba tác nhân. Ứng viên và Nhà tuyển dụng tự đăng ký tài khoản; tài khoản "
      "quản trị viên do quản trị viên cấp cao (SUPER_ADMIN) tạo. Các mục a) đến h) trình bày biểu đồ use case chi tiết và "
      "bảng đặc tả của từng chức năng trọng tâm."),
    Figure("UC0", "Biểu đồ use case tổng quan hệ thống HireLens", diag("01_UseCase/UC0.png"), layout="landscape"),

    # a) M1
    Section("a) Đăng ký, đăng nhập và chọn vai trò", level=3),
    P("Use case này mô tả cách một khách tạo tài khoản bằng email và mật khẩu, đăng nhập, rồi chọn dùng hệ thống với "
      "vai trò ứng viên hoặc nhà tuyển dụng ở lần đầu. Người chọn nhà tuyển dụng phải khai thông tin công ty; công ty mới ở trạng thái nháp và "
      "chỉ đăng được tin sau khi nộp giấy phép và được duyệt. Nhà tuyển dụng cũng có thể khai cả tài khoản và công ty trên một trang đăng ký riêng, "
      "hoặc vào công ty có sẵn bằng lời mời."),
    Figure("UC-M1", "Biểu đồ use case chi tiết: Đăng ký, đăng nhập và chọn vai trò", diag("01_UseCase/UC-M1.png")),
    uc_spec("Đăng ký, đăng nhập và chọn vai trò",
            "Khách; sau khi đăng nhập là Thành viên",
            "Người dùng chưa đăng nhập. Với đăng ký: email chưa tồn tại trong hệ thống. Với đăng nhập: tài khoản đã tồn tại, đã xác thực email và đang hoạt động.",
            "Tài khoản được lưu với mật khẩu băm BCrypt; loại tài khoản được chọn (`roleChosen = true`) và vai trò mặc định được gán; hồ sơ ứng viên, hoặc công ty ở trạng thái DRAFT, được tạo; JWT hợp lệ được lưu ở trình duyệt; người dùng ở trang chủ theo vai trò.",
            ["Khách chọn **Đăng ký** trên trang chủ.",
             "Hệ thống hiển thị form đăng ký gồm email và mật khẩu (8–100 ký tự, gồm cả chữ và số).",
             "Khách nhập email, mật khẩu và bấm **Tạo tài khoản**.",
             "Hệ thống kiểm tra dữ liệu, kiểm tra email chưa được dùng, băm mật khẩu, lưu tài khoản và gửi email chứa liên kết xác thực.",
             "Người dùng mở liên kết trong email; hệ thống xác thực email, cấp JWT và chuyển đến trang **Chọn vai trò**.",
             "Người dùng chọn **Ứng viên**, hoặc chọn **Nhà tuyển dụng** và nhập thông tin công ty (tên, số điện thoại, mô hình hoạt động, quy mô, ngành nghề, website, giới thiệu), đồng ý điều khoản.",
             "Hệ thống lưu loại tài khoản, gán vai trò mặc định (nhà tuyển dụng là chủ công ty) và cấp JWT mới. Ở yêu cầu đầu tiên tới recruitment-service, hệ thống tạo hồ sơ ứng viên, hoặc tạo công ty ở trạng thái DRAFT từ thông tin đã khai.",
             "Hệ thống chuyển đến trang chủ ứng viên `/candidate` hoặc trang chủ nhà tuyển dụng `/recruiter`."],
            ["1a. Nguồn ngoại lệ: người dùng đã có tài khoản → chọn **Đăng nhập**, nhập email và mật khẩu (hoặc đăng nhập Google); nếu đã chọn vai trò thì hệ thống chuyển thẳng tới bước 8.",
             "1b. Nguồn thay thế: khách chọn **Đăng ký nhà tuyển dụng** → nhập thông tin tài khoản và công ty trên một trang; sau khi xác thực email thì chuyển thẳng tới trang chủ nhà tuyển dụng, bỏ qua bước 6.",
             "1c. Nguồn thay thế: khách mở liên kết mời vào công ty → đăng ký hoặc đăng nhập đúng email được mời rồi chấp nhận; người dùng thành thành viên của công ty với các vai trò trong lời mời.",
             "1a.1. Nguồn ngoại lệ: sai email hoặc mật khẩu → Hệ thống báo thông tin đăng nhập không đúng.",
             "1a.2. Nguồn ngoại lệ: tài khoản bị khoá → Hệ thống từ chối đăng nhập và hiển thị lý do khoá.",
             "1a.3. Nguồn ngoại lệ: email chưa được xác thực → Hệ thống từ chối đăng nhập và cho phép gửi lại email xác thực.",
             "4a. Nguồn ngoại lệ: email đã được đăng ký → Hệ thống báo “Email đã được đăng ký” và giữ nguyên form.",
             "4b. Nguồn ngoại lệ: email sai định dạng hoặc mật khẩu không đạt quy tắc → Form chặn gửi và đánh dấu trường lỗi.",
             "5a. Nguồn ngoại lệ: liên kết xác thực hết hạn hoặc đã dùng → Hệ thống báo liên kết không hợp lệ và cho phép gửi lại.",
             "6a. Nguồn ngoại lệ: chọn nhà tuyển dụng nhưng thiếu thông tin công ty hoặc chưa đồng ý điều khoản → Hệ thống báo lỗi ở trường tương ứng (HTTP 400).",
             "6b. Nguồn ngoại lệ: tên công ty đã có → Hệ thống báo trùng (HTTP 409) và hướng dẫn nhờ công ty mời."]),

    # b) M2
    Section("b) Tải lên và xác nhận CV", level=3),
    P("Use case này mô tả cách ứng viên tải một CV có sẵn (PDF hoặc DOCX) để hệ thống tự trích xuất thông tin bằng AI, "
      "rồi rà soát, chỉnh sửa và xác nhận hồ sơ. CV đã xác nhận được dùng để đối sánh và ứng tuyển."),
    Figure("UC-M2", "Biểu đồ use case chi tiết: Tải lên và xác nhận CV", diag("01_UseCase/UC-M2.png")),
    uc_spec("Tải lên và xác nhận CV",
            "Ứng viên; hệ thống phụ: dịch vụ trích xuất CV (cv-extraction-ai)",
            "Ứng viên đã đăng nhập, có hồ sơ ứng viên và đang có ít hơn 5 CV. Ứng viên đang ở trang **Hồ sơ / CV**.",
            "Tệp CV được lưu trên kho R2 (bucket private); dữ liệu trích xuất và phần ứng viên sửa được lưu; CV ở trạng thái đã phân tích (`COMPLETED`). Nếu là CV chính, dữ liệu được đồng bộ sang dịch vụ đối sánh.",
            ["Ứng viên chọn **Tải CV mới**.",
             "Hệ thống hiển thị vùng kéo thả tệp và ô nhập tên CV.",
             "Ứng viên chọn hoặc kéo thả tệp CV.",
             "Hệ thống kiểm tra số CV, định dạng và nội dung tệp, đọc văn bản và gửi sang dịch vụ trích xuất.",
             "Hệ thống lưu tệp lên R2, lưu dữ liệu trích xuất và hiển thị form **Kiểm tra** đã điền sẵn các mục: thông tin cá nhân, mục tiêu, học vấn, kinh nghiệm, dự án, kỹ năng, chứng chỉ, ngoại ngữ.",
             "Ứng viên rà soát, sửa các trường cần thiết và bấm **Xác nhận hồ sơ**.",
             "Hệ thống kiểm tra dữ liệu, lưu hồ sơ, đồng bộ họ tên và số điện thoại sang identity-service, đồng bộ CV chính sang dịch vụ đối sánh.",
             "Hệ thống báo **Đã xác nhận hồ sơ** và hiển thị CV trong danh sách."],
            ["4a. Nguồn ngoại lệ: ứng viên đã có 5 CV → Hệ thống báo mỗi ứng viên chỉ có tối đa 5 CV, không nhận tệp.",
             "4b. Nguồn ngoại lệ: tệp không phải PDF/DOCX, tệp rỗng, hỏng hoặc quá 10 trang → Hệ thống báo tệp không hợp lệ (HTTP 400).",
             "4c. Nguồn ngoại lệ: tệp không có lớp chữ (dưới 50 ký tự, ví dụ CV scan) → Hệ thống báo cần OCR (HTTP 422).",
             "4d. Nguồn ngoại lệ: dịch vụ trích xuất chưa sẵn sàng, quá thời gian hoặc trả dữ liệu sai → Hệ thống báo thử lại sau (HTTP 502/503) và không tạo CV rỗng.",
             "7a. Nguồn ngoại lệ: trường bắt buộc rỗng hoặc sai định dạng → Hệ thống đánh dấu trường lỗi và yêu cầu sửa."]),

    # c) M3
    Section("c) Đối sánh CV với việc làm và ứng tuyển", level=3),
    P("Use case này mô tả cách ứng viên xem danh sách việc làm được xếp hạng theo mức phù hợp với CV chính, xem chi tiết "
      "một tin và nộp đơn ứng tuyển bằng CV đã chọn cùng thư giới thiệu."),
    Figure("UC-M3", "Biểu đồ use case chi tiết: Đối sánh CV với việc làm, xem chi tiết việc và ứng tuyển", diag("01_UseCase/UC-M3.png")),
    uc_spec("Đối sánh CV với việc làm và ứng tuyển",
            "Ứng viên; hệ thống phụ: dịch vụ đối sánh (cvmatch-ai)",
            "Ứng viên đã đăng nhập, có CV chính đã phân tích. Hệ thống có tin tuyển dụng đang tuyển (`PUBLISHED`).",
            "Kết quả đối sánh được lưu vào `matching_results`; đơn ứng tuyển mới được tạo với trạng thái `SUBMITTED`, gắn đúng CV đã chọn, và xuất hiện trong mục Đơn ứng tuyển của ứng viên.",
            ["Ứng viên chọn menu **Việc phù hợp**.",
             "Hệ thống kiểm tra CV chính đã phân tích, gửi yêu cầu đối sánh CV với các JD đang mở sang dịch vụ đối sánh và lưu kết quả.",
             "Hệ thống hiển thị danh sách việc theo điểm giảm dần, kèm mức phù hợp, kỹ năng khớp và kỹ năng thiếu; giải thích chi tiết được tải khi ứng viên mở xem.",
             "Ứng viên chọn một tin.",
             "Hệ thống hiển thị chi tiết tin: mô tả, yêu cầu, trách nhiệm, quyền lợi, kỹ năng bắt buộc và ưu tiên, thông tin công ty, nút **Ứng tuyển**.",
             "Ứng viên bấm **Ứng tuyển**.",
             "Hệ thống hiển thị hộp thoại chọn CV (mặc định CV chính) và ô thư giới thiệu.",
             "Ứng viên chọn CV, nhập thư giới thiệu (tuỳ chọn) và bấm **Gửi hồ sơ**.",
             "Hệ thống kiểm tra tin còn mở, ứng viên chưa ứng tuyển tin này, CV thuộc ứng viên; tạo đơn trạng thái `SUBMITTED` và ghi lịch sử trạng thái.",
             "Hệ thống báo nộp hồ sơ thành công."],
            ["2a. Nguồn ngoại lệ: ứng viên chưa có CV đã phân tích → Hệ thống hiển thị hướng dẫn tải CV kèm nút **Tải CV**.",
             "2b. Nguồn ngoại lệ: dịch vụ đối sánh không phản hồi → Hệ thống hiển thị danh sách ở chế độ dự phòng (không có điểm) và thông báo lỗi tải việc phù hợp.",
             "5a. Nguồn ngoại lệ: tin không tồn tại → Hệ thống báo không tìm thấy tin tuyển dụng.",
             "9a. Nguồn ngoại lệ: tin đã đóng, hết hạn hoặc bị khoá → Hệ thống báo tin không còn nhận hồ sơ, không tạo đơn.",
             "9b. Nguồn ngoại lệ: ứng viên đã ứng tuyển tin này → Hệ thống báo đã ứng tuyển (HTTP 409).",
             "9c. Nguồn ngoại lệ: CV không thuộc ứng viên hoặc chưa phân tích → Hệ thống từ chối và yêu cầu chọn CV khác."]),

    # d) M4
    Section("d) Ôn tập và chấm phỏng vấn", level=3),
    P("Use case này mô tả cách ứng viên tạo một phiên luyện phỏng vấn theo tin tuyển dụng, trả lời từng câu hỏi và nhận "
      "điểm cùng nhận xét do dịch vụ chấm phỏng vấn trả về."),
    Figure("UC-M4", "Biểu đồ use case chi tiết: Ôn tập và chấm phỏng vấn", diag("01_UseCase/UC-M4.png")),
    uc_spec("Ôn tập và chấm phỏng vấn",
            "Ứng viên; hệ thống phụ: dịch vụ chấm phỏng vấn (interview-ai)",
            "Ứng viên đã đăng nhập; ngân hàng câu hỏi có câu kèm barem cho kỹ năng của tin; ứng viên đang ở trang chi tiết tin.",
            "Phiên phỏng vấn và các câu trả lời được lưu; mỗi câu đã gửi có kết quả chấm; khi mọi câu đã chấm, phiên chuyển `COMPLETED` và có bảng tổng kết.",
            ["Ứng viên bấm **Ôn tập phỏng vấn** ở trang chi tiết tin.",
             "Hệ thống mở trang **Luyện phỏng vấn** với nút **Bắt đầu phiên** và danh sách tối đa 5 phiên gần đây.",
             "Ứng viên bấm **Bắt đầu phiên**.",
             "Hệ thống lấy ngữ cảnh ứng viên và tin, chọn tối đa 6 câu phù hợp kỹ năng và cấp bậc, lưu phiên trạng thái `CREATED` và hiển thị câu đầu tiên cùng chủ đề, độ khó.",
             "Ứng viên nhập câu trả lời (tối đa 4.000 ký tự) và bấm **Gửi & nhận đánh giá**.",
             "Hệ thống lưu câu trả lời, lấy barem và đáp án tham khảo, gọi dịch vụ chấm; lưu kết quả và chuyển phiên sang `IN_PROGRESS`.",
             "Hệ thống hiển thị điểm trên thang 10, độ phủ barem, ý đã đạt, ý cần bổ sung và nhận xét.",
             "Ứng viên bấm **Câu tiếp theo** và lặp lại bước 5–7 cho các câu còn lại.",
             "Khi câu cuối được chấm, hệ thống chuyển phiên sang `COMPLETED` và hiển thị tổng kết."],
            ["2a. Nguồn ngoại lệ: không tải được danh sách phiên gần đây → Hệ thống báo lỗi, vẫn cho bắt đầu phiên mới.",
             "4a. Nguồn ngoại lệ: tin không tồn tại hoặc không có câu hỏi phù hợp → Hệ thống báo lỗi, không tạo phiên.",
             "5a. Nguồn ngoại lệ: câu trả lời rỗng → Hệ thống nhắc **Hãy nhập câu trả lời**, không gửi.",
             "6a. Nguồn ngoại lệ: phiên đã hoàn thành (ví dụ ở tab khác) → Hệ thống báo phiên đã kết thúc (HTTP 409).",
             "6b. Nguồn ngoại lệ: câu không có barem (HTTP 422) hoặc dịch vụ chấm lỗi (HTTP 502/503) → Hệ thống báo lỗi, giữ câu hiện tại để thử lại."]),

    # e) M5
    Section("e) Đăng tin tuyển dụng", level=3),
    P("Use case này mô tả cách nhà tuyển dụng tạo tin tuyển dụng mới, lưu nháp hoặc đăng ngay. Tin đăng được đồng bộ "
      "sang dịch vụ đối sánh để ứng viên phù hợp nhìn thấy trong mục Việc phù hợp."),
    Figure("UC-M5", "Biểu đồ use case chi tiết: Nhà tuyển dụng đăng tin tuyển dụng", diag("01_UseCase/UC-M5.png")),
    uc_spec("Đăng tin tuyển dụng",
            "Nhà tuyển dụng (có quyền `COM_JOBS:EDIT`)",
            "Nhà tuyển dụng đã đăng nhập và có hồ sơ nhà tuyển dụng gắn với một công ty. Để đăng ngay, công ty phải ở trạng thái hoạt động (`ACTIVE`).",
            "Tin mới được lưu ở trạng thái `DRAFT` hoặc `PUBLISHED`, kèm kỹ năng bắt buộc và ưu tiên; dịch vụ đối sánh nhận dữ liệu JD (Luồng B).",
            ["Nhà tuyển dụng mở **Tin tuyển dụng** và chọn **Tạo tin mới**.",
             "Hệ thống hiển thị form gồm: tiêu đề, mô tả, yêu cầu, trách nhiệm, hình thức làm việc, địa điểm, cấp bậc, mức lương, số năm kinh nghiệm, số lượng tuyển, quyền lợi, hạn nộp, kỹ năng bắt buộc, kỹ năng ưu tiên, số câu phỏng vấn mặc định.",
             "Nhà tuyển dụng nhập thông tin.",
             "Nhà tuyển dụng chọn **Lưu nháp** hoặc **Đăng tin**.",
             "Hệ thống kiểm tra dữ liệu; nếu đăng tin thì kiểm tra công ty đang hoạt động.",
             "Hệ thống lưu tin, gắn kỹ năng, ghi thời điểm đăng nếu `PUBLISHED`, và phát sự kiện đồng bộ JD sang dịch vụ đối sánh.",
             "Hệ thống báo thành công và hiển thị tin trong danh sách kèm trạng thái."],
            ["5a. Nguồn ngoại lệ: thiếu tiêu đề, mô tả hoặc dữ liệu sai định dạng → Hệ thống đánh dấu trường lỗi.",
             "5b. Nguồn ngoại lệ: công ty chưa được duyệt hoặc đang bị khoá → Hệ thống không cho đăng, chỉ cho lưu nháp.",
             "6a. Nguồn ngoại lệ: đồng bộ sang dịch vụ đối sánh lỗi → Tin vẫn được lưu; hệ thống thử lại có giãn cách ở nền."]),

    # f) M6
    Section("f) Xử lý đơn ứng tuyển", level=3),
    P("Use case này mô tả cách nhà tuyển dụng xem danh sách đơn của một tin, xếp hạng các đơn bằng AI, xem CV gửi kèm và "
      "chuyển trạng thái đơn. Mỗi lần chuyển trạng thái được ghi lịch sử và ứng viên nhận thông báo."),
    Figure("UC-M6", "Biểu đồ use case chi tiết: Nhà tuyển dụng xử lý đơn ứng tuyển", diag("01_UseCase/UC-M6.png")),
    uc_spec("Xử lý đơn ứng tuyển",
            "Nhà tuyển dụng (có quyền `COM_APPLICATIONS:EDIT`); hệ thống phụ: dịch vụ đối sánh",
            "Nhà tuyển dụng đã đăng nhập; tin thuộc công ty của nhà tuyển dụng có ít nhất một đơn.",
            "Trạng thái đơn được cập nhật theo đúng biểu đồ trạng thái; lịch sử trạng thái được ghi; sự kiện thông báo cho ứng viên được ghi vào outbox cùng giao dịch.",
            ["Nhà tuyển dụng mở **Đơn ứng tuyển** và chọn một tin.",
             "Hệ thống hiển thị danh sách đơn kèm trạng thái, điểm phù hợp (nếu đã đối sánh) và bộ lọc.",
             "Nhà tuyển dụng bấm **Xếp hạng bằng AI**.",
             "Hệ thống gửi yêu cầu xếp hạng JD với các CV của những đơn đã nộp (CV và JD đã được đồng bộ sang dịch vụ đối sánh từ trước); với tối đa 300 đơn, mọi đơn đều được chấm. Hệ thống lưu điểm, mức phù hợp và cờ cảnh báo rồi sắp xếp lại danh sách.",
             "Nhà tuyển dụng chọn một đơn để xem chi tiết.",
             "Hệ thống hiển thị thông tin ứng viên, thư giới thiệu, CV gửi kèm (link ký tạm), kết quả đối sánh, lịch sử trạng thái.",
             "Nhà tuyển dụng chọn trạng thái mới (Đang xem xét, Mời phỏng vấn, Đã tuyển hoặc Từ chối) và nhập ghi chú.",
             "Hệ thống kiểm tra quyền sở hữu tin và tính hợp lệ của bước chuyển, cập nhật trạng thái, ghi lịch sử và sự kiện thông báo.",
             "Hệ thống báo thành công và cập nhật giao diện; ứng viên nhận thông báo trong ứng dụng và email."],
            ["4a. Nguồn ngoại lệ: dịch vụ đối sánh lỗi → Hệ thống báo lỗi, danh sách giữ thứ tự cũ.",
             "6a. Nguồn ngoại lệ: ứng viên chưa có tệp CV → Hệ thống báo ứng viên chưa tải tệp CV.",
             "8a. Nguồn ngoại lệ: tin không thuộc công ty của nhà tuyển dụng → Hệ thống báo không tìm thấy đơn (HTTP 404).",
             "8b. Nguồn ngoại lệ: bước chuyển không hợp lệ (ví dụ từ Đã tuyển sang Đang xem xét, hoặc đơn ứng viên đã rút) → Hệ thống báo không thể chuyển trạng thái.",
             "8c. Nguồn ngoại lệ: chọn trùng trạng thái hiện tại → Hệ thống báo đơn đã ở trạng thái này."]),

    # g) M7
    Section("g) Kiểm duyệt công ty", level=3),
    P("Use case này mô tả cách quản trị viên xem hồ sơ công ty chờ duyệt cùng giấy phép kinh doanh, rồi duyệt hoặc từ chối "
      "kèm lý do. Chỉ công ty đã duyệt mới đăng được tin."),
    Figure("UC-M7", "Biểu đồ use case chi tiết: Quản trị viên kiểm duyệt công ty", diag("01_UseCase/UC-M7.png")),
    uc_spec("Kiểm duyệt công ty",
            "Quản trị viên (có quyền `SYS_COMPANIES:EDIT`)",
            "Quản trị viên đã đăng nhập; có công ty ở trạng thái chờ duyệt (`PENDING`).",
            "Công ty chuyển sang `ACTIVE` (kèm thời điểm duyệt) hoặc `REJECTED` (kèm lý do); thao tác được ghi nhật ký; nhà tuyển dụng của công ty nhận thông báo.",
            ["Quản trị viên mở **Kiểm duyệt công ty**.",
             "Hệ thống hiển thị danh sách công ty chờ duyệt.",
             "Quản trị viên chọn một công ty.",
             "Hệ thống hiển thị thông tin công ty, mã số thuế, người gửi, giấy phép kinh doanh (link ký tạm) và hai nút **Duyệt**, **Từ chối**.",
             "Quản trị viên bấm **Duyệt**, hoặc bấm **Từ chối** và nhập lý do.",
             "Hệ thống kiểm tra công ty vẫn đang chờ duyệt, cập nhật trạng thái, ghi nhật ký quản trị và sự kiện thông báo.",
             "Hệ thống báo thành công và bỏ công ty khỏi danh sách chờ."],
            ["5a. Nguồn ngoại lệ: từ chối nhưng không nhập lý do → Hệ thống yêu cầu nhập lý do từ chối.",
             "6a. Nguồn ngoại lệ: công ty đã được quản trị viên khác xử lý → Hệ thống báo công ty đã được xử lý trước đó (HTTP 409) và yêu cầu tải lại danh sách."]),

    # h) M8
    Section("h) Tạo CV từ mẫu", level=3),
    P("Use case này mô tả cách ứng viên tạo CV mới không cần tệp có sẵn: chọn một mẫu CV do quản trị viên cung cấp, điền "
      "nội dung theo từng mục, và nhận tệp PDF do hệ thống sinh theo mẫu."),
    Figure("UC-M8", "Biểu đồ use case chi tiết: Ứng viên tạo CV từ mẫu", diag("01_UseCase/UC-M8.png")),
    uc_spec("Tạo CV từ mẫu",
            "Ứng viên",
            "Ứng viên đã đăng nhập, đang có ít hơn 5 CV; có ít nhất một mẫu CV đang hiển thị.",
            "CV mới được tạo gắn với mẫu đã chọn; nội dung được lưu; tệp PDF sinh từ mẫu được lưu trên R2 và tải được từ danh sách CV.",
            ["Ứng viên chọn **Tạo CV từ mẫu** ở trang Hồ sơ / CV.",
             "Hệ thống hiển thị danh sách mẫu đang hiển thị kèm ảnh xem trước.",
             "Ứng viên chọn một mẫu và nhập tên CV.",
             "Hệ thống kiểm tra số CV và trạng thái mẫu, tạo CV trống gắn mẫu và mở trình soạn CV.",
             "Ứng viên điền các mục: thông tin cá nhân, mục tiêu, học vấn, kinh nghiệm, dự án, kỹ năng, chứng chỉ, ngoại ngữ, giải thưởng.",
             "Ứng viên bấm **Lưu**.",
             "Hệ thống lưu nội dung, sinh PDF theo mẫu (mẫu cấu hình: HTML → PDF; mẫu Word: điền DOCX rồi chuyển PDF qua Gotenberg) và lưu tệp lên R2.",
             "Hệ thống báo lưu thành công và hiển thị CV trong danh sách."],
            ["4a. Nguồn ngoại lệ: đã có 5 CV → Hệ thống báo đã đạt giới hạn.",
             "4b. Nguồn ngoại lệ: mẫu vừa bị ẩn → Hệ thống báo mẫu không khả dụng và yêu cầu chọn mẫu khác.",
             "7a. Nguồn ngoại lệ: sinh PDF lỗi → Nội dung CV vẫn được lưu; hệ thống báo chưa sinh được tệp PDF để ứng viên thử lưu lại."]),

    Section("Biểu đồ hoạt động", level=2),
    P("Biểu đồ hoạt động mô tả luồng xử lý của từng use case trọng tâm theo làn của tác nhân: người dùng (Candidate, HR) "
      "và System, trong đó System gộp giao diện, backend và các dịch vụ AI. Mỗi lời gọi từ người dùng sang System là một "
      "mũi tên ngang; các nhánh rẽ ứng với ngoại lệ đã đặc tả ở mục 2.2.1, phần lớn quay lại bước nhập liệu sau khi người dùng "
      "đóng thông báo lỗi."),
    Figure("ACT-M1", "Biểu đồ hoạt động: Đăng ký, đăng nhập và chọn vai trò", diag("10_HoatDong/ACT-M1.png")),
    Figure("ACT-M2", "Biểu đồ hoạt động: Tải lên và xác nhận CV", diag("10_HoatDong/ACT-M2.png")),
    Figure("ACT-M3", "Biểu đồ hoạt động: Đối sánh CV với việc làm, xem chi tiết việc và ứng tuyển", diag("10_HoatDong/ACT-M3.png")),
    Figure("ACT-M4", "Biểu đồ hoạt động: Ôn tập và chấm phỏng vấn", diag("10_HoatDong/ACT-M4.png")),
    Figure("ACT-M5", "Biểu đồ hoạt động: Nhà tuyển dụng đăng tin tuyển dụng", diag("10_HoatDong/ACT-M5.png")),
    Figure("ACT-M6", "Biểu đồ hoạt động: Nhà tuyển dụng xử lý đơn ứng tuyển", diag("10_HoatDong/ACT-M6.png")),
]

# =====================================================================================================================
STRUCTURE = [
    Section("Mô hình hoá cấu trúc"),
    Section("Xác định lớp, thuộc tính và hoạt động", level=2),
    P("Từ các kịch bản ở mục 2.2, nhóm trích các danh từ là đối tượng nghiệp vụ cần lưu trữ, sau đó gộp, loại "
      "bỏ các danh từ chỉ thuộc tính hoặc giao diện để ra các lớp thực thể (hình dưới đây). Phần này trình bày chi tiết mười lớp cốt lõi "
      "kèm thuộc tính và hoạt động chính; các lớp phụ trợ được tóm tắt ở cuối mục. Kiểu dữ liệu ghi theo Java (Integer, "
      "String, BigDecimal, LocalDateTime, enum), PK là khoá chính, FK là khoá ngoại."),
    Figure("TT", "Biểu đồ trích lớp thực thể từ kịch bản", diag("03_TrichThucThe/TT.png")),

    Section("User", level=3),
    P("Lớp User đại diện cho mọi tài khoản đăng nhập: ứng viên, nhà tuyển dụng và quản trị viên. Lớp thuộc identity-service."),
    attr_table("User", [
        ["id", "Integer", "PK", "Mã người dùng"],
        ["email", "String", "Unique, Required", "Email đăng nhập"],
        ["passwordHash", "String", "Required", "Mật khẩu băm BCrypt (chuỗi ngẫu nhiên nếu chỉ đăng nhập Google)"],
        ["passwordSet", "boolean", "Required (mặc định true)", "Người dùng đã tự đặt mật khẩu hay chưa"],
        ["fullName", "String", "Optional", "Họ tên"],
        ["phone", "String", "Optional", "Số điện thoại"],
        ["dateOfBirth", "LocalDate", "Optional", "Ngày sinh"],
        ["gender", "Gender", "Optional", "Giới tính (MALE, FEMALE, OTHER)"],
        ["accountType", "AccountType", "Required (mặc định CANDIDATE)", "Loại tài khoản (CANDIDATE, COMPANY, SYSTEM)"],
        ["companyId", "Integer", "Optional", "Công ty của tài khoản COMPANY; khác cơ sở dữ liệu nên không dùng FK"],
        ["emailVerifiedAt", "LocalDateTime", "Optional", "Thời điểm xác thực email"],
        ["roleChosen", "boolean", "Required (mặc định false)", "Đã chọn loại tài khoản ở lần đầu hay chưa"],
        ["status", "UserStatus", "Required (mặc định ACTIVE)", "Trạng thái tài khoản (ACTIVE, INACTIVE, BANNED – bị khoá)"],
        ["lockedReason, lockedAt", "String, LocalDateTime", "Optional", "Lý do và thời điểm khoá"],
        ["googleSub", "String", "Optional, Unique", "Mã định danh tài khoản Google"],
        ["sessionsValidAfter", "LocalDateTime", "Optional", "JWT phát hành trước thời điểm này bị thu hồi"],
        ["createdAt, updatedAt", "LocalDateTime", "", "Thời điểm tạo, cập nhật"],
    ]),
    P("Hoạt động: `register()`, `login()`, `chooseRole(accountType, company)`, `updateProfile()`, `changePassword()`, `lock(reason)`, "
      "`unlock()`, `revokeSessions()`.", indent=False),

    Section("CandidateProfile", level=3),
    P("Lớp CandidateProfile lưu hồ sơ nghề nghiệp của ứng viên ở recruitment-service, liên kết 1–1 với User qua `userId`."),
    attr_table("CandidateProfile", [
        ["id", "Integer", "PK", "Mã hồ sơ ứng viên"],
        ["userId", "Integer", "Unique, Required", "Liên kết tới User (khác cơ sở dữ liệu nên không dùng FK)"],
        ["headline", "String", "Optional", "Chức danh mong muốn"],
        ["summary", "String", "Optional", "Tóm tắt bản thân"],
        ["address, dateOfBirth", "String, LocalDate", "Optional", "Địa chỉ, ngày sinh"],
        ["yearsOfExperience", "BigDecimal", "Optional", "Số năm kinh nghiệm"],
        ["educationLevel", "String", "Optional", "Trình độ học vấn cao nhất"],
        ["openForJob", "boolean", "Required", "Đang tìm việc"],
        ["createdAt, updatedAt", "LocalDateTime", "", "Thời điểm tạo, cập nhật"],
    ]),
    P("Hoạt động: `getMainCv()`, `updateSummary()`, `followCompany(company)`, `saveJob(job)`.", indent=False),

    Section("CvDocument", level=3),
    P("Lớp CvDocument đại diện cho một CV của ứng viên (tối đa 5 CV mỗi ứng viên). Nội dung CV lưu ở lớp CvData dạng "
      "trường – giá trị; tệp gốc và tệp sinh từ mẫu lưu trên R2, lớp chỉ giữ khoá đối tượng."),
    attr_table("CvDocument", [
        ["id", "Integer", "PK", "Mã CV"],
        ["candidateId", "Integer", "FK, Required", "Ứng viên sở hữu"],
        ["title", "String", "Required", "Tên CV do ứng viên đặt"],
        ["main", "boolean", "Required (mặc định false)", "CV chính, dùng cho đối sánh; mỗi ứng viên đúng một CV chính"],
        ["templateId", "Integer", "FK, Optional", "Mẫu CV đã dùng (nếu tạo từ mẫu)"],
        ["generatedPdfKey", "String", "Optional", "Khoá R2 của PDF sinh từ mẫu"],
        ["generatedAt", "LocalDateTime", "Optional", "Thời điểm sinh PDF gần nhất"],
        ["createdAt, updatedAt", "LocalDateTime", "", "Thời điểm tạo, cập nhật"],
    ]),
    P("Hoạt động: `upload(file)`, `createBlank(title, template)`, `confirm(profile)`, `setMain()`, `regeneratePdf()`, "
      "`download()`, `delete()`.", indent=False),

    Section("Company", level=3),
    P("Lớp Company đại diện cho doanh nghiệp đăng tin. Công ty phải được quản trị viên duyệt mới đăng được tin."),
    attr_table("Company", [
        ["id", "Integer", "PK", "Mã công ty"],
        ["name, legalName, displayName", "String", "name Required", "Tên giao dịch, tên pháp lý, tên hiển thị"],
        ["taxCode", "String", "Optional", "Mã số thuế; đổi mã số thuế đưa công ty về chờ duyệt"],
        ["industry, companySize, companyType", "String", "Optional", "Ngành, quy mô, loại hình"],
        ["foundedYear", "Integer", "Optional", "Năm thành lập"],
        ["city, headquarters, officeAddress", "String", "Optional", "Thành phố, trụ sở, địa chỉ văn phòng"],
        ["contactEmail, contactPhone, website", "String", "Optional", "Thông tin liên hệ"],
        ["description, whyWorkHere, perks, techStack", "String", "Optional", "Giới thiệu, lý do nên làm việc, phúc lợi, công nghệ"],
        ["logoKey, coverKey", "String", "Optional", "Khoá R2 (bucket public) của logo, ảnh bìa"],
        ["licenseFileUrl", "String", "Optional", "Khoá R2 (bucket private) của giấy phép kinh doanh"],
        ["status", "CompanyStatus", "Required", "DRAFT, PENDING, ACTIVE, REJECTED, LOCKED"],
        ["rejectReason", "String", "Optional", "Lý do từ chối"],
        ["submittedAt, approvedAt", "LocalDateTime", "Optional", "Thời điểm gửi duyệt, được duyệt"],
    ]),
    P("Hoạt động: `register()`, `updateProfile()`, `submitForReview()`, `approve()`, `reject(reason)`, `lock()`, `unlock()`.",
      indent=False),

    Section("Job", level=3),
    P("Lớp Job đại diện cho tin tuyển dụng của một công ty, gồm danh sách kỹ năng bắt buộc và ưu tiên (lớp JobSkill)."),
    attr_table("Job", [
        ["id", "Integer", "PK", "Mã tin"],
        ["company", "Company", "FK, Required", "Công ty đăng tin"],
        ["createdById", "Integer", "Required", "Người tạo tin"],
        ["title", "String", "Required", "Tiêu đề"],
        ["description, requirements, responsibilities, benefits", "String", "description Required", "Mô tả, yêu cầu, trách nhiệm, quyền lợi"],
        ["employmentType, workLocation, level", "String", "Optional", "Hình thức, địa điểm, cấp bậc"],
        ["salaryMin, salaryMax, currency", "BigDecimal, String", "Optional (mặc định VND)", "Khoảng lương"],
        ["experienceRequired", "BigDecimal", "Optional", "Số năm kinh nghiệm yêu cầu"],
        ["headcount", "Integer", "Optional", "Số lượng tuyển"],
        ["deadline, postedAt", "LocalDateTime", "Optional", "Hạn nộp, thời điểm đăng"],
        ["status", "JobStatus", "Required (mặc định DRAFT)", "DRAFT, PUBLISHED, CLOSED, EXPIRED, LOCKED"],
        ["lockReason, lockNote, lockedAt, lockedBy", "String, LocalDateTime, Integer", "Optional", "Thông tin khoá tin của quản trị viên"],
        ["defaultInterviewQuestions", "Integer", "Mặc định 5", "Số câu hỏi phỏng vấn mặc định"],
    ]),
    P("Hoạt động: `create()`, `update()`, `publish()`, `close()`, `renew(deadline)`, `lock(reason)`, `unlock()`, "
      "`isOpenForApplications()`.", indent=False),

    Section("JobApplication", level=3),
    P("Lớp JobApplication là lớp liên kết giữa ứng viên và tin tuyển dụng, lưu CV đã gửi kèm, thư giới thiệu và trạng "
      "thái xử lý. Mỗi ứng viên chỉ có một đơn cho một tin."),
    attr_table("JobApplication", [
        ["id", "Integer", "PK", "Mã đơn"],
        ["candidate", "CandidateProfile", "FK, Required", "Ứng viên"],
        ["job", "Job", "FK, Required", "Tin ứng tuyển; (job, candidate) là duy nhất"],
        ["cvId", "Integer", "Optional", "CV đã chọn gửi kèm"],
        ["status", "ApplicationStatus", "Required (mặc định SUBMITTED)", "SUBMITTED, REVIEWING, INTERVIEW, HIRED, REJECTED, WITHDRAWN"],
        ["coverLetter", "String", "Optional", "Thư giới thiệu"],
        ["appliedAt", "LocalDateTime", "Required", "Thời điểm nộp"],
        ["interviewSessionId, interviewCompletedAt", "Integer, LocalDateTime", "Optional", "Phiên phỏng vấn được mời và thời điểm hoàn thành"],
        ["reviewRating, reviewNote", "Integer, String", "Optional", "Đánh giá, ghi chú nội bộ của nhà tuyển dụng"],
    ]),
    P("Hoạt động: `apply(job, cv)`, `transitionStatus(next, note)`, `withdraw()`, `saveNote(rating, note)`, `history()`.",
      indent=False),

    Section("MatchingResult", level=3),
    P("Lớp MatchingResult lưu kết quả đối sánh giữa một CV và một JD do dịch vụ cvmatch-ai trả về, dùng cho cả hai chiều "
      "(JD → CV cho nhà tuyển dụng, CV → JD cho ứng viên)."),
    attr_table("MatchingResult", [
        ["id", "Integer", "PK", "Mã kết quả"],
        ["candidate, cvId, job", "CandidateProfile, Integer, Job", "FK, Required", "Cặp CV – JD được đối sánh"],
        ["overallScore", "BigDecimal", "Required", "Điểm tổng 0–100"],
        ["semanticScore, skillsScore, experienceScore", "BigDecimal", "Optional", "Điểm thành phần"],
        ["matchedSkills, missingSkills", "List<String>", "Optional (JSON)", "Kỹ năng khớp, kỹ năng thiếu"],
        ["explanation", "String", "Optional", "Giải thích kết quả"],
        ["band, flags, capApplied", "String, List<String>, Boolean", "Optional", "Mức phù hợp, cờ cảnh báo, có bị chặn trần điểm"],
        ["direction, rankPosition, runId", "String, Integer, String", "Optional", "Chiều đối sánh, thứ hạng, mã lần chạy"],
        ["modelName, modelVersion, engine", "String", "Required", "Phiên bản mô hình và cấu hình, để tái lập"],
    ]),
    P("Hoạt động: `refreshForCandidate(cv)`, `refreshForJob(job)`, `explain()`.", indent=False),

    Section("InterviewSession và InterviewQuestion", level=3),
    P("Lớp InterviewSession là một phiên luyện phỏng vấn của ứng viên theo một tin, gồm danh sách câu hỏi có thứ tự "
      "(InterviewSessionQuestion). Lớp InterviewQuestion là câu hỏi trong ngân hàng, đi kèm barem (EvaluationRubric)."),
    attr_table("InterviewSession", [
        ["id", "Integer", "PK", "Mã phiên"],
        ["candidateId, candidateUserId", "Integer", "Required", "Ứng viên"],
        ["jobId, jobTitle", "Integer, String", "Optional", "Tin dùng làm ngữ cảnh"],
        ["applicationId, recruiterUserId", "Integer", "Optional", "Đơn và nhà tuyển dụng nếu là phiên được mời"],
        ["status", "SessionStatus", "Required (mặc định CREATED)", "CREATED, IN_PROGRESS, COMPLETED"],
        ["startedAt, completedAt", "LocalDateTime", "Optional", "Thời điểm bắt đầu, hoàn thành"],
    ]),
    attr_table("InterviewQuestion", [
        ["id", "Integer", "PK", "Mã câu hỏi"],
        ["questionText", "String", "Required", "Nội dung câu hỏi"],
        ["skill, topic, seniority, difficulty", "String", "Optional", "Kỹ năng, chủ đề, cấp bậc, độ khó"],
        ["referenceAnswer", "String", "Optional", "Đáp án tham khảo dùng cho BERTScore"],
        ["maxScore", "BigDecimal", "Mặc định 10", "Điểm tối đa"],
        ["active, reviewed, archived", "boolean", "Required", "Đang dùng, đã duyệt, đã lưu trữ"],
    ]),
    P("Hoạt động: `createSession(job)`, `selectQuestions(context)`, `submitAndEvaluate(question, answer)`, `complete()`, "
      "`summary()`.", indent=False),

    Section("EvaluationResult", level=3),
    P("Lớp EvaluationResult lưu kết quả chấm một câu trả lời (InterviewResponse)."),
    attr_table("EvaluationResult", [
        ["id", "Integer", "PK", "Mã kết quả"],
        ["response", "InterviewResponse", "FK, Unique", "Câu trả lời được chấm"],
        ["predictedScore", "BigDecimal", "Required", "Điểm dự đoán thang 0–10"],
        ["bertscorePrecision, bertscoreRecall", "BigDecimal", "Optional", "Thành phần BERTScore"],
        ["coverageScore", "BigDecimal", "Optional", "Độ phủ barem"],
        ["strengths, missingPoints", "List<String>", "Optional (JSON)", "Ý đã đạt, ý còn thiếu"],
        ["feedback", "String", "Optional", "Nhận xét"],
        ["scoringMode, scoringModelVersion", "String", "Required", "Chế độ chấm, phiên bản mô hình"],
        ["humanScore", "BigDecimal", "Optional", "Điểm người chấm, dùng để hiệu chỉnh"],
    ]),

    Section("Notification", level=3),
    P("Lớp Notification (notification-service) lưu thông báo trong ứng dụng; mỗi thông báo sinh từ một sự kiện RabbitMQ."),
    attr_table("Notification", [
        ["id", "Long", "PK", "Mã thông báo"],
        ["userId", "Integer", "Required", "Người nhận"],
        ["eventId", "String", "Required; (eventId, userId) Unique", "Mã sự kiện, dùng chống trùng khi nhận lại"],
        ["type, category", "NotificationType, String", "Required", "Loại thông báo (trạng thái đơn, mời phỏng vấn, duyệt công ty…)"],
        ["title, body, link", "String", "title Required", "Nội dung và đường dẫn mở"],
        ["data", "Map<String, Object>", "Optional (JSON)", "Dữ liệu kèm theo"],
        ["readAt, createdAt", "Instant", "readAt Optional", "Thời điểm đọc, tạo"],
    ]),
    P("Hoạt động: `markRead()`, `markAllRead(user)`, `countUnread(user)`, `stream(user)`.", indent=False),

    Section("CvTemplate", level=3),
    P("Lớp CvTemplate là mẫu CV do quản trị viên tạo: mẫu cấu hình (bố cục, màu, phông, các mục) hoặc mẫu Word nhập từ tệp DOCX."),
    attr_table("CvTemplate", [
        ["id", "Integer", "PK", "Mã mẫu"],
        ["name", "String", "Required", "Tên mẫu"],
        ["type", "CvTemplateType", "Required", "CONFIG (cấu hình) hoặc DOCX (nhập từ Word)"],
        ["status", "CvTemplateStatus", "Required (mặc định ACTIVE)", "Hiển thị hoặc ẩn; mẫu đã dùng chỉ được ẩn, không xoá"],
        ["defaultTemplate", "boolean", "Required", "Mẫu mặc định"],
        ["config", "CvTemplateConfig", "Optional (JSON)", "Cấu hình bố cục với mẫu CONFIG"],
        ["docxKey, previewPdfKey, thumbnailKey", "String", "Optional", "Khoá R2 của tệp Word, PDF xem trước, ảnh thu nhỏ"],
    ]),
    P("Hoạt động: `create()`, `importDocx(file)`, `preview()`, `hide()`, `show()`, `setDefault()`, `delete()`.", indent=False),

    Section("Các lớp phụ trợ", level=3),
    Table("Các lớp phụ trợ trong hệ thống",
          ["Nhóm", "Các lớp"],
          [
              ["Phân quyền (identity)", "Role, Menu, Screen, ActionType, NotificationPreference, AuditLog"],
              ["Thành phần CV", "CvData (trường – giá trị của nội dung CV)"],
              ["Thành phần tin", "Skill, JobSkill"],
              ["Nhà tuyển dụng – công ty", "CompanyRegistration, CompanyInvitation (identity); RecruiterProfile, CompanyFollower (recruitment)"],
              ["Quy trình ứng tuyển", "ApplicationStatusHistory, ApplicationNote, SavedJob"],
              ["Đối sánh", "MatchCvLink, MatchJdLink (ánh xạ mã CV, JD sang mã trong cvmatch)"],
              ["Phỏng vấn", "InterviewSessionQuestion, InterviewResponse, EvaluationRubric, ModelVersion"],
              ["Thông báo và tích hợp", "EmailDelivery, OutboxEvent"],
          ], [0.32, 0.68]),

    Section("Tạo sơ đồ lớp", level=2),
    P("Sơ đồ lớp pha phân tích tổng quan ở cuối mục này thể hiện toàn hệ thống: các lớp thực thể đã xác định ở mục 2.3.1 "
      "cùng quan hệ giữa chúng. Do hệ thống tách thành nhiều dịch vụ, quan hệ giữa lớp ở hai dịch vụ khác nhau (ví dụ "
      "User và CandidateProfile) là quan hệ logic qua mã định danh, không phải khoá ngoại cơ sở dữ liệu."),
    P("**Quan hệ hợp thành (composition):** đối tượng con chỉ tồn tại trong phạm vi đối tượng cha.", indent=False),
    UL([
        "**CandidateProfile – CvDocument (1 – 0..5)**: mỗi CV thuộc đúng một ứng viên; xoá ứng viên thì xoá CV.",
        "**CvDocument – CvData (1 – n)**: nội dung từng mục của CV chỉ có nghĩa trong CV đó.",
        "**Company – Job (1 – n)**: tin tuyển dụng gắn với công ty đăng tin.",
        "**Job – JobSkill (1 – n)**: danh sách kỹ năng bắt buộc, ưu tiên của tin.",
        "**InterviewSession – InterviewSessionQuestion (1 – n) – InterviewResponse (1 – 0..1) – EvaluationResult (1 – 0..1)**: câu trả lời và kết quả chấm thuộc một câu trong một phiên.",
        "**JobApplication – ApplicationStatusHistory (1 – n)**: lịch sử trạng thái của đơn.",
    ]),
    P("**Lớp liên kết (association class):** biểu diễn quan hệ nhiều – nhiều có thuộc tính riêng.", indent=False),
    UL([
        "**JobApplication** (CandidateProfile – Job): đơn ứng tuyển, lưu CV gửi kèm, thư giới thiệu, trạng thái.",
        "**MatchingResult** (CvDocument – Job): điểm và giải thích đối sánh.",
        "**SavedJob** (CandidateProfile – Job) và **CompanyFollower** (CandidateProfile – Company): tin đã lưu, công ty đang theo dõi.",
        "**UserRole** (User – Role): vai trò được gán cho người dùng; một người có nhiều vai trò.",
        "**RoleScreenAction** (Role – Screen – ActionType): ma trận vai trò × màn hình × hành động.",
    ]),
    P("**Quan hệ với kiểu liệt kê:** các enum AccountType, UserStatus, CompanyStatus, JobStatus, ApplicationStatus, SessionStatus, "
      "CvTemplateType, NotificationType ràng buộc các giá trị trạng thái và vai trò hợp lệ; các bước chuyển giữa giá trị "
      "trạng thái được mô tả ở mục 2.4.2."),
    Figure("AN-ALL", "Sơ đồ lớp hệ thống – pha phân tích", diag("05_LopPhanTich/AN-ALL.png")),
]

# =====================================================================================================================
BEHAVIOUR = [
    Section("Mô hình hoá hành vi"),
    Section("Biểu đồ tuần tự", level=2),
    P("Biểu đồ tuần tự mô tả tương tác giữa tác nhân, lớp giao diện, lớp điều khiển, lớp thực thể và dịch vụ AI theo "
      "trình tự thời gian cho các use case đã đặc tả ở mục 2.2.1."),
    Section("a) Đăng ký, đăng nhập và chọn vai trò", level=3),
    P("Biểu đồ mô tả luồng từ khi khách gửi form đăng ký, identity-service lưu tài khoản và cấp JWT, tới khi người dùng chọn "
      "vai trò và hồ sơ tương ứng được tạo ở recruitment-service."),
    Figure("SEQ-M1", "Biểu đồ tuần tự: Đăng ký, đăng nhập và chọn vai trò", diag("11_TuanTu/SEQ-M1.png")),
    Section("b) Tải lên và xác nhận CV", level=3),
    P("Biểu đồ mô tả luồng tải tệp, đọc văn bản, gọi cv-extraction-ai, lưu tệp lên R2, hiển thị form kiểm tra và lưu hồ sơ "
      "khi ứng viên xác nhận."),
    Figure("SEQ-M2", "Biểu đồ tuần tự: Tải lên và xác nhận CV", diag("11_TuanTu/SEQ-M2.png")),
    Section("c) Đối sánh CV với việc làm và ứng tuyển", level=3),
    P("Biểu đồ mô tả lát cắt ứng tuyển của use case: ứng viên chọn việc và bấm Ứng tuyển, `ApplicationService` kiểm tra JD "
      "và đơn trùng rồi tạo `JobApplication`. Phần đối sánh (recruitment-service gọi cvmatch-ai, lưu `matching_results`) được "
      "trình bày ở biểu đồ hoạt động của use case này, còn xử lý bên trong dịch vụ đối sánh ở mục 3.4 (chương 3)."),
    Figure("SEQ-M3", "Biểu đồ tuần tự: Đối sánh CV với việc làm, xem chi tiết việc và ứng tuyển", diag("11_TuanTu/SEQ-M3.png")),
    Section("d) Ôn tập và chấm phỏng vấn", level=3),
    P("Biểu đồ mô tả luồng tạo phiên, chọn câu hỏi, gửi câu trả lời, interview-service gọi interview-ai chấm và lưu kết quả."),
    Figure("SEQ-M4", "Biểu đồ tuần tự: Ôn tập và chấm phỏng vấn", diag("11_TuanTu/SEQ-M4.png")),
    Section("e) Đăng tin tuyển dụng", level=3),
    P("Biểu đồ mô tả luồng nhà tuyển dụng gửi form, recruitment-service kiểm tra công ty, lưu tin và phát sự kiện đồng bộ sang "
      "cvmatch-ai sau khi giao dịch hoàn tất."),
    Figure("SEQ-M5", "Biểu đồ tuần tự: Nhà tuyển dụng đăng tin tuyển dụng", diag("11_TuanTu/SEQ-M5.png")),
    Section("f) Xử lý đơn ứng tuyển", level=3),
    P("Biểu đồ mô tả luồng chuyển trạng thái đơn, ghi lịch sử và ghi sự kiện vào outbox; tiến trình nền đẩy sự kiện lên "
      "RabbitMQ để notification-service gửi thông báo cho ứng viên."),
    Figure("SEQ-M6", "Biểu đồ tuần tự: Nhà tuyển dụng xử lý đơn ứng tuyển", diag("11_TuanTu/SEQ-M6.png")),

    Section("Biểu đồ trạng thái", level=2),
    P("Biểu đồ trạng thái mô tả vòng đời của các đối tượng có trạng thái nghiệp vụ, gồm các trạng thái có thể có và sự kiện "
      "gây ra chuyển trạng thái. Các bước chuyển được kiểm tra ở tầng service (ví dụ `ApplicationServiceImpl.transitionStatus`), "
      "bước chuyển không hợp lệ bị từ chối."),
    Section("a) Đơn ứng tuyển", level=3),
    P("Đơn được tạo ở **Đã nộp** (SUBMITTED). Nhà tuyển dụng chuyển sang **Đang xem xét** (REVIEWING), **Mời phỏng vấn** "
      "(INTERVIEW) hoặc **Từ chối** (REJECTED); từ Đang xem xét có thể sang Mời phỏng vấn, **Đã tuyển** (HIRED) hoặc Từ chối; "
      "từ Mời phỏng vấn sang Đã tuyển hoặc Từ chối. Ứng viên rút đơn (WITHDRAWN) khi đơn chưa kết thúc. Đã tuyển, Từ chối và "
      "Đã rút là trạng thái kết thúc."),
    Figure("ST-APP", "Biểu đồ trạng thái: Đơn ứng tuyển", diag("04_TrangThai/ST-APP.png")),
    Section("b) Tin tuyển dụng", level=3),
    P("Tin được tạo ở **Nháp** (DRAFT) hoặc đăng ngay ở **Đang tuyển** (PUBLISHED) nếu công ty hoạt động. Tin đang tuyển "
      "có thể **Đã đóng** (CLOSED) do nhà tuyển dụng hoặc **Hết hạn** (EXPIRED) khi qua hạn nộp; gia hạn đưa tin về Đang tuyển. "
      "Quản trị viên **Khoá** (LOCKED) tin vi phạm; tin bị khoá chỉ được quản trị viên mở lại."),
    Figure("ST-JOB", "Biểu đồ trạng thái: Tin tuyển dụng", diag("04_TrangThai/ST-JOB.png")),
    Section("c) Công ty", level=3),
    P("Công ty ở **Nháp** (DRAFT) khi nhà tuyển dụng đang điền hồ sơ, chuyển **Chờ duyệt** (PENDING) khi gửi duyệt. Quản "
      "trị viên duyệt (ACTIVE) hoặc từ chối (REJECTED, kèm lý do); công ty bị từ chối sửa và gửi lại. Công ty hoạt động có "
      "thể bị **Khoá** (LOCKED); đổi mã số thuế đưa công ty về Chờ duyệt."),
    Figure("ST-COMPANY", "Biểu đồ trạng thái: Công ty", diag("04_TrangThai/ST-COMPANY.png")),
    Section("d) Trạng thái giao diện theo chức năng", level=3),
    P("Ngoài vòng đời đối tượng, nhóm vẽ thêm biểu đồ trạng thái giao diện cho bốn chức năng M1–M4: mỗi trạng thái là một "
      "màn hình hoặc thông báo, mỗi bước chuyển là một thao tác của người dùng hoặc kết quả trả về từ hệ thống."),
    Figure("ST-M1", "Biểu đồ trạng thái giao diện: Đăng ký, đăng nhập và chọn vai trò", diag("04_TrangThai/ST-M1.png")),
    Figure("ST-M2", "Biểu đồ trạng thái giao diện: Tải lên và xác nhận CV", diag("04_TrangThai/ST-M2.png")),
    Figure("ST-M3", "Biểu đồ trạng thái giao diện: Đối sánh CV với việc làm, xem chi tiết việc và ứng tuyển", diag("04_TrangThai/ST-M3.png")),
    Figure("ST-M4", "Biểu đồ trạng thái giao diện: Ôn tập và chấm phỏng vấn", diag("04_TrangThai/ST-M4.png")),

    Section("Biểu đồ giao tiếp", level=2),
    P("Biểu đồ giao tiếp pha phân tích thể hiện cùng tương tác với biểu đồ tuần tự nhưng nhấn mạnh liên kết giữa các đối "
      "tượng; các thông điệp được đánh số theo thứ tự."),
    Figure("CO-M1", "Biểu đồ giao tiếp: Đăng ký, đăng nhập và chọn vai trò", diag("06_GiaoTiep/CO-M1.png")),
    Figure("CO-M2", "Biểu đồ giao tiếp: Tải lên và xác nhận CV", diag("06_GiaoTiep/CO-M2.png")),
    Figure("CO-M3", "Biểu đồ giao tiếp: Đối sánh CV với việc làm, xem chi tiết việc và ứng tuyển", diag("06_GiaoTiep/CO-M3.png")),
    Figure("CO-M4", "Biểu đồ giao tiếp: Ôn tập và chấm phỏng vấn", diag("06_GiaoTiep/CO-M4.png")),
]

# =====================================================================================================================
ARCHITECTURE = [
    Section("Kiến trúc tổng thể"),
    Section("Lựa chọn kiến trúc", level=2),
    P("Hệ thống dùng **kiến trúc microservice** ở mức hệ thống và **kiến trúc phân tầng** bên trong mỗi dịch vụ. Mỗi miền "
      "nghiệp vụ (định danh, tuyển dụng, phỏng vấn, thông báo) là một dịch vụ Spring Boot có cơ sở dữ liệu riêng; ba mô-đun "
      "AI là dịch vụ Python (FastAPI) riêng."),
    P("Lý do lựa chọn: thứ nhất, dịch vụ AI cần phần cứng khác (GPU), thư viện khác (PyTorch, llama.cpp) và nhịp phát triển "
      "khác backend, nên tách riêng giúp triển khai và thay mô hình mà không ảnh hưởng nghiệp vụ. Thứ hai, mỗi dịch vụ mở rộng "
      "và khởi động lại độc lập; lỗi ở dịch vụ thông báo không làm hỏng luồng ứng tuyển. Thứ ba, mỗi dịch vụ sở hữu dữ liệu "
      "của mình (mẫu *database per service*), dịch vụ khác chỉ truy cập qua API, giảm phụ thuộc lược đồ. Đánh đổi là phải xử "
      "lý giao tiếp mạng và nhất quán dữ liệu giữa dịch vụ; hệ thống giải quyết bằng gọi HTTP có thử lại và mẫu "
      "*transactional outbox* cho sự kiện (mục 2.5.5)."),
    Table("Các dịch vụ của hệ thống",
          ["Dịch vụ", "Cổng", "Trách nhiệm"],
          [
              ["api-gateway", "8080", "Điểm vào duy nhất cho giao diện, định tuyến theo đường dẫn"],
              ["identity-service", "8081", "Người dùng, đăng nhập, JWT, phân quyền, cài đặt thông báo, nhật ký hoạt động"],
              ["recruitment-service", "8082", "Công ty, tin tuyển dụng, CV, mẫu CV, đơn ứng tuyển, đối sánh, lưu trữ tệp"],
              ["interview-service", "8083", "Ngân hàng câu hỏi, phiên luyện phỏng vấn, kết quả chấm"],
              ["notification-service", "8084", "Nhận sự kiện từ RabbitMQ, lưu thông báo, gửi email, đẩy SSE"],
              ["cv-extraction-ai", "8001", "Trích xuất CV (Qwen3-1.7B + LoRA, llama.cpp)"],
              ["cvmatch-ai", "8003", "Đối sánh CV – việc làm (BGE-M3, PostgreSQL + pgvector)"],
              ["interview-ai", "8000", "Chấm câu trả lời phỏng vấn (BERTScore + barem + Ridge)"],
          ], [0.24, 0.1, 0.66]),

    Section("Phân tầng hệ thống", level=2),
    P("Theo chiều dọc, một yêu cầu đi qua bảy tầng. Mỗi tầng chỉ gọi tầng ngay dưới nó qua giao diện đã định nghĩa; tầng "
      "dưới không biết tầng trên. Hình ở cuối mục minh hoạ các tầng."),
    Section("Tầng giao diện (Presentation – client)", level=3),
    P("Ứng dụng một trang viết bằng **React 19 + TypeScript**, đóng gói bằng Vite. Mã nguồn chia thành `pages` (màn hình theo "
      "mã Figma C01–C14, R01–R11, AD01–AD06), `components` (thành phần dùng chung như header, thẻ việc làm, bảng dữ liệu), "
      "`context` (trạng thái đăng nhập, quyền, thông báo), `hooks` và `api/client.ts`. Lớp `client.ts` gắn JWT vào mọi yêu cầu, "
      "bóc vỏ `BaseResponse` để trả dữ liệu cho màn hình và chuyển lỗi thành thông báo. Menu, màn hình và nút được ẩn/hiện "
      "theo tập quyền nhận từ API `/api/auth/me`; việc ẩn chỉ phục vụ trải nghiệm, quyền thật vẫn kiểm tra ở backend."),
    Section("Tầng cổng API (Gateway)", level=3),
    P("**api-gateway** dùng Spring Cloud Gateway Server MVC, là điểm vào duy nhất: định tuyến theo tiền tố đường dẫn "
      "(`/api/auth/**`, `/api/account/**` → identity; `/api/jobs/**`, `/api/cvs/**`, `/api/applications/**` → recruitment; "
      "`/api/interviews/**` → interview; `/api/notifications/**` → notification), cấu hình CORS và giữ kết nối dài cho luồng SSE. "
      "Gateway không chứa nghiệp vụ và không đọc cơ sở dữ liệu."),
    Section("Tầng điều khiển (Controller)", level=3),
    P("Mỗi dịch vụ có các lớp `@RestController` như `AuthController`, `CvController`, `JobsController`, `ApplicationsController`, "
      "`MatchingController`, `InterviewController`, `NotificationController`. Tầng này nhận HTTP, kiểm tra dữ liệu đầu vào bằng "
      "Bean Validation (`@Valid`), khai báo quyền cần có bằng `@PreAuthorize(\"hasAuthority('...')\")`, gọi service và bọc kết quả "
      "trong `BaseResponse`. Các controller `Internal*Controller` chỉ phục vụ gọi giữa dịch vụ, được bảo vệ bằng "
      "`InternalAccessFilter`. Lỗi nghiệp vụ (`ApiException`, `BusinessException`) được `GlobalExceptionHandler` chuyển thành "
      "mã HTTP và thông điệp thống nhất."),
    Section("Tầng nghiệp vụ (Service)", level=3),
    P("Giao diện `service` và lớp cài đặt `service.impl` (ví dụ `CvServiceImpl`, `ApplicationServiceImpl`, `JobServiceImpl`, "
      "`CompanyServiceImpl`, `InterviewServiceImpl`) chứa toàn bộ quy tắc nghiệp vụ: giới hạn 5 CV, kiểm tra quyền sở hữu dữ "
      "liệu (tin này có thuộc công ty của bạn không), máy trạng thái đơn, tin, công ty, gọi dịch vụ AI và ghi sự kiện. Mỗi "
      "phương thức thay đổi dữ liệu chạy trong một giao dịch `@Transactional`; sự kiện thông báo được ghi vào outbox trong "
      "chính giao dịch đó. DTO dạng lớp Lombok tách cấu trúc dữ liệu trao đổi khỏi thực thể, tránh lộ trường nội bộ."),
    Section("Tầng truy cập dữ liệu (Repository và Entity)", level=3),
    P("Thực thể JPA (`entity`) ánh xạ bảng; giao diện `repository` kế thừa `JpaRepository` của Spring Data, khai báo truy vấn "
      "theo tên phương thức hoặc `@Query` (ví dụ `countByCandidateId`, `findByJobIdAndCandidateId`). Lược đồ được quản lý bằng "
      "**Flyway** (tệp `V*__*.sql`), mỗi lần khởi động dịch vụ tự áp dụng phiên bản còn thiếu."),
    Section("Tầng tích hợp", level=3),
    P("Gồm các thành phần nói chuyện với hệ thống bên ngoài, đặt sau giao diện để tầng service không phụ thuộc chi tiết kỹ thuật: "
      "`StorageService` / `R2StorageService` (Cloudflare R2 qua S3 API, sinh link ký tạm); client HTTP tới dịch vụ khác "
      "(`IdentityServiceClient`, `RecruitmentServiceClient`, `InterviewServiceClient`) và tới dịch vụ AI; `OutboxWriter` và "
      "`OutboxRelay` (RabbitMQ); `CvRenderService` (sinh PDF từ mẫu, gọi Gotenberg với mẫu Word). Mô-đun `common` chứa các "
      "thành phần dùng chung: bảo mật JWT (`JwtService`, `JwtAuthenticationFilter`, `SecurityUtils`), `BaseResponse`, xử lý lỗi, outbox."),
    Section("Tầng dịch vụ AI", level=3),
    P("Ba dịch vụ FastAPI chạy trên máy GPU: **cv-extraction-ai** (mô hình sinh Qwen3-1.7B + LoRA qua llama.cpp), "
      "**cvmatch-ai** (BGE-M3, BM25, BERTScore) và **interview-ai** (BERTScore + barem + Ridge). Mỗi dịch vụ tự chia tầng API "
      "(`api`), xử lý (`core`, `retrieve`, `rerank`…) và lưu trữ riêng; backend chỉ biết hợp đồng JSON qua HTTP. Chi tiết ở chương 3."),
    Section("Tầng dữ liệu", level=3),
    P("Bốn cơ sở dữ liệu MySQL 8.4 (identity, recruitment, interview, notification); PostgreSQL 16 + pgvector cho cvmatch; "
      "**Redis** làm bộ nhớ đệm quyền và thông tin người dùng (60 giây); **RabbitMQ** làm kênh sự kiện; **Cloudflare R2** lưu "
      "tệp (bucket private cho CV, giấy phép; bucket public cho logo, ảnh bìa)."),
    Figure("A1", "Biểu đồ kiến trúc phân tầng của hệ thống", diag("00_KienTruc/A1.png")),

    Section("Tổ chức package", level=2),
    P("Mỗi dịch vụ Spring Boot tổ chức package theo tầng: `controller`, `service` / `service.impl`, `repository`, `entity`, "
      "`enums`, `dto`, `config`, `security`, `client`; recruitment-service có thêm `cvtemplate` (mẫu CV), `storage` (R2), "
      "`extraction` (đọc PDF/DOCX) và `service.cvmatch` (đồng bộ, gọi đối sánh). Mô-đun Maven `common` được mọi dịch vụ phụ "
      "thuộc. Hai hình dưới đây là sơ đồ gói của các chức năng M1–M4 và sơ đồ gói tổng quan theo dịch vụ."),
    Figure("PKG", "Sơ đồ gói các chức năng M1–M4", diag("12_Goi/PKG.png")),
    Figure("PKG-SVC", "Sơ đồ gói tổng quan theo dịch vụ", diag("12_Goi/PKG-SVC.png")),

    Section("Phân quyền", level=2),
    P("Hệ thống phân quyền theo vai trò (RBAC) với đơn vị quyền là **màn hình × hành động**, ví dụ `COM_JOBS:EDIT` là thêm và sửa ở màn tin tuyển dụng "
      "của công ty. Mỗi API khai báo quyền cần có: đọc cần `VIEW`, thêm và sửa cần `EDIT`, xoá cần `DELETE`. Một người có nhiều vai trò và quyền là hợp của "
      "các vai trò đó. Vai trò, menu, màn hình và ma trận lưu trong identity-service và sửa được trên giao diện."),
    Table("Phạm vi của vai trò",
          ["Phạm vi", "Ví dụ", "Ai quản lý"],
          [
              ["Mặc định", "SUPER_ADMIN, ADMIN (chủ công ty), CANDIDATE; cấp tự động theo loại tài khoản", "Quản trị viên hệ thống"],
              ["Hệ thống", "Vai trò dùng chung cho các công ty, ví dụ HR", "Quản trị viên hệ thống"],
              ["Công ty", "Vai trò do một công ty tự tạo", "Công ty đó"],
          ], [0.18, 0.52, 0.3]),
    P("JWT chỉ chứa định danh và thời điểm phát hành; loại tài khoản, công ty, vai trò và quyền được đọc lại ở mỗi yêu cầu qua bộ nhớ đệm Redis 60 giây. "
      "Khi vai trò hoặc ma trận thay đổi qua giao diện, bộ nhớ đệm bị xoá nên thay đổi có hiệu lực ở yêu cầu kế tiếp mà không cần đăng nhập lại. Tài khoản "
      "bị khoá bị từ chối; JWT phát hành trước mốc `sessionsValidAfter` của người dùng bị coi là đã thu hồi."),
    P("Ngoài quyền theo màn hình, tầng service kiểm tra phạm vi dữ liệu: thành viên thấy dữ liệu của cả công ty mình, dữ liệu của công ty khác được trả như không "
      "tồn tại (HTTP 404). Trong công ty, người không phải chủ chỉ cấp được quyền mình đang có, và công ty phải còn ít nhất một chủ đang hoạt động. Lời mời "
      "thành viên gửi qua email, có hiệu lực 7 ngày và dùng một lần."),
    Section("Tích hợp các mô-đun AI và thông báo", level=2),
    UL([
        "**Gọi đồng bộ qua HTTP**: recruitment-service gọi cv-extraction-ai khi tải CV, gọi cvmatch-ai khi đối sánh; interview-service gọi interview-ai khi chấm. Lỗi AI được chuyển thành HTTP 502/503 rõ ràng, không tạo dữ liệu giả.",
        "**Đồng bộ dữ liệu đối sánh**: sau khi giao dịch lưu CV hoặc tin tuyển dụng hoàn tất, sự kiện `CvChanged` / `JobChanged` kích hoạt `CvMatchSync` đẩy dữ liệu sang cvmatch-ai (Luồng A cho CV, Luồng B cho JD); lỗi tạm thời được thử lại có giãn cách, nội dung không đổi thì không gửi lại (so mã băm nội dung).",
        "**Thông báo qua RabbitMQ**: dịch vụ nghiệp vụ ghi sự kiện vào bảng `outbox_events` cùng giao dịch; `OutboxRelay` định kỳ đẩy lên exchange `hirelens.events` có xác nhận của broker (publisher confirms, mandatory); notification-service nhận, chống trùng theo mã sự kiện, lưu thông báo, gửi email và đẩy SSE tới trình duyệt. Tin nhắn lỗi lặp lại được chuyển vào hàng đợi chết (DLQ).",
    ]),
    Figure("SEQ-NOTIF", "Biểu đồ tuần tự: Gửi thông báo qua outbox và RabbitMQ", diag("11_TuanTu/SEQ-NOTIF.png")),
]

# =====================================================================================================================
CLASS_DESIGN = [
    Section("Thiết kế lớp và phương thức"),
    Section("Xác định ràng buộc và hợp đồng", level=2),
    P("Hợp đồng định nghĩa tiền điều kiện mà bên gọi phải bảo đảm và hậu điều kiện mà phương thức bảo đảm sau khi chạy "
      "thành công. Nếu tiền điều kiện không thoả, phương thức ném `ApiException` với mã HTTP tương ứng và không thay đổi dữ "
      "liệu (giao dịch bị huỷ). Ngoài hợp đồng từng phương thức, hệ thống giữ các **bất biến** sau:"),
    UL([
        "Mỗi ứng viên có tối đa 5 CV và đúng một CV chính khi có ít nhất một CV.",
        "Mỗi cặp (tin, ứng viên) có tối đa một đơn ứng tuyển.",
        "Chỉ tin `PUBLISHED` nhận đơn; chỉ công ty `ACTIVE` được đăng tin.",
        "Trạng thái đơn, tin, công ty chỉ đổi theo các bước chuyển ở mục 2.4.2.",
        "Mọi sự kiện thông báo được ghi cùng giao dịch với thay đổi nghiệp vụ sinh ra nó (không có thay đổi mà mất thông báo, không có thông báo cho thay đổi bị huỷ).",
        "Tệp private (CV, giấy phép) không bao giờ có URL công khai; chỉ cấp link ký tạm 5 phút cho người có quyền.",
    ]),
    *contract("uploadNew (CvService)",
              ["Người gọi đã đăng nhập, có quyền `CAN_CV:EDIT` và có hồ sơ ứng viên.",
               "Số CV hiện có của ứng viên < 5.",
               "Tệp là PDF hoặc DOCX, không rỗng, PDF tối đa 10 trang, có ít nhất 50 ký tự văn bản.",
               "Dịch vụ trích xuất trả về đối tượng JSON hợp lệ."],
              ["Một CvDocument mới được tạo; nếu là CV đầu tiên thì `main = true`.",
               "Tệp được lưu lên R2 với khoá `cvs/{candidateId}/{cvId}/{uuid}`; CvData lưu dữ liệu trích xuất và trạng thái phân tích.",
               "Nếu dịch vụ trích xuất lỗi thì không có bản ghi CV hay tệp nào được tạo."]),
    *contract("confirm (CvService)",
              ["CV thuộc ứng viên đang đăng nhập.",
               "Họ tên không rỗng; các trường đúng định dạng."],
              ["CvData được cập nhật theo dữ liệu xác nhận; trạng thái phân tích là `COMPLETED`.",
               "Nếu CV gắn mẫu và không có tệp gốc: PDF mới được sinh và thay khoá cũ, tệp cũ bị xoá; nếu sinh PDF lỗi, nội dung vẫn được lưu và kết quả trả kèm thông báo lỗi.",
               "Nếu là CV chính: sự kiện `CvChanged` được phát để đồng bộ sang cvmatch-ai sau khi giao dịch hoàn tất."]),
    *contract("apply (ApplicationService)",
              ["Người gọi có quyền `CAN_APPLICATIONS:EDIT` và có hồ sơ ứng viên.",
               "Tin tồn tại và có `status = PUBLISHED`.",
               "Ứng viên chưa có đơn nào cho tin này.",
               "CV được chọn (nếu có) thuộc ứng viên; không chọn thì dùng CV chính."],
              ["JobApplication mới được tạo với `status = SUBMITTED`, `appliedAt = now()`, gắn CV đã chọn.",
               "Một bản ghi ApplicationStatusHistory (null → SUBMITTED) được tạo với người thao tác là ứng viên."]),
    *contract("updateStatus (ApplicationService)",
              ["Người gọi có quyền `COM_APPLICATIONS:EDIT` và tin của đơn thuộc công ty của người gọi.",
               "Trạng thái mới khác trạng thái hiện tại và là bước chuyển hợp lệ: SUBMITTED → {REVIEWING, INTERVIEW, REJECTED}; REVIEWING → {INTERVIEW, HIRED, REJECTED}; INTERVIEW → {HIRED, REJECTED}."],
              ["`status` của đơn được cập nhật.",
               "Một bản ghi ApplicationStatusHistory (cũ → mới, ghi chú, người thao tác) được tạo.",
               "Một sự kiện `APPLICATION_STATUS` (hoặc `INTERVIEW_INVITE` nếu sang INTERVIEW) cho ứng viên được ghi vào outbox trong cùng giao dịch."]),
    *contract("create (JobService)",
              ["Người gọi có quyền `COM_JOBS:EDIT` và thuộc một công ty.",
               "Tiêu đề, mô tả không rỗng.",
               "Nếu `status = PUBLISHED`: công ty có `status = ACTIVE`."],
              ["Job mới được tạo với `status` = DRAFT (mặc định) hoặc PUBLISHED; nếu PUBLISHED thì `postedAt = now()`.",
               "Các JobSkill bắt buộc và ưu tiên được gắn vào tin.",
               "Sự kiện `JobChanged` được phát để đồng bộ JD sang cvmatch-ai."]),
    *contract("approve / reject (CompanyService)",
              ["Người gọi có quyền `SYS_COMPANIES:EDIT`.",
               "Công ty đang ở `status = PENDING`.",
               "Với `reject`: lý do không rỗng."],
              ["`approve`: `status = ACTIVE`, `approvedAt = now()`, xoá lý do từ chối cũ.",
               "`reject`: `status = REJECTED`, lưu lý do.",
               "Nhật ký quản trị được ghi; sự kiện thông báo được gửi tới mọi nhà tuyển dụng của công ty."]),
    *contract("submitAndEvaluate (InterviewService)",
              ["Phiên thuộc ứng viên đang đăng nhập và chưa `COMPLETED`; nếu là phiên được mời thì lời mời còn hiệu lực.",
               "Câu hỏi thuộc phiên; câu trả lời không rỗng, tối đa 4.000 ký tự; câu chưa ở trạng thái đang chấm.",
               "Câu hỏi có barem và đáp án tham khảo."],
              ["InterviewResponse được lưu với `status = GRADED`; một EvaluationResult được tạo.",
               "Phiên chuyển `IN_PROGRESS` (ghi `startedAt` lần đầu); nếu mọi câu đã chấm thì `COMPLETED` với `completedAt = now()`.",
               "Phiên bị khoá dòng (`lockSession`) trong lúc chấm nên hai yêu cầu đồng thời không làm sai trạng thái."]),
    *contract("relayBatch (OutboxRelay)",
              ["Có sự kiện chưa gửi (`published_at` rỗng) trong `outbox_events`."],
              ["Tối đa 50 sự kiện được khoá bằng `SELECT … FOR UPDATE SKIP LOCKED` (nhiều bản sao dịch vụ không gửi trùng).",
               "Sự kiện được broker xác nhận thì ghi `published_at`; sự kiện bị trả về hoặc không xác nhận thì giữ nguyên để gửi lại ở lượt sau."]),

    Section("Đặc tả phương thức", level=2),
    *method("uploadNew(file, title)", [
        "Lấy hồ sơ ứng viên của người gọi; không có thì trả 400.",
        "Đếm CV của ứng viên; nếu ≥ 5 thì trả 400 “Mỗi ứng viên chỉ có tối đa 5 CV”.",
        "Kiểm tra tên tệp, định dạng, kích thước; đọc văn bản bằng PDFBox (PDF) hoặc Apache POI (DOCX); văn bản dưới 50 ký tự thì trả 422.",
        "Gửi văn bản sang cv-extraction-ai; lỗi kết nối hoặc quá thời gian thì trả 503, lỗi từ dịch vụ hoặc dữ liệu không phải object thì trả 502.",
        "Tạo CvDocument (tên mặc định theo tên tệp nếu không nhập); nếu là CV đầu tiên thì đặt `main = true`.",
        "Tải tệp lên R2 bucket private với khoá `cvs/{candidateId}/{cvId}/{uuid}`, lưu khoá và tên tệp vào CvData.",
        "Lưu dữ liệu trích xuất vào CvData, đặt trạng thái phân tích; trả về CV kèm hồ sơ để giao diện điền form.",
    ]),
    *method("apply(jobId, request)", [
        "Lấy hồ sơ ứng viên của người gọi.",
        "Truy vấn Job theo `jobId`; không có thì trả 404; `status` khác PUBLISHED thì trả 400.",
        "Tìm đơn theo (jobId, candidateId); đã có thì trả 409 “Already applied to this job”.",
        "Xác định CV gửi kèm: CV trong yêu cầu (phải thuộc ứng viên) hoặc CV chính.",
        "Tạo JobApplication với `status = SUBMITTED` và thư giới thiệu; lưu.",
        "Ghi ApplicationStatusHistory (null → SUBMITTED, người thao tác “Ứng viên”).",
        "Trả về đơn vừa tạo.",
    ]),
    *method("updateStatus(id, status, note)", [
        "Truy vấn JobApplication theo `id`; không có thì trả 404.",
        "Kiểm tra tin của đơn thuộc công ty của người gọi; không thì trả 404.",
        "Chuyển chuỗi trạng thái thành enum ApplicationStatus; sai thì trả 400.",
        "Nếu trùng trạng thái hiện tại, hoặc bước chuyển không nằm trong bảng bước chuyển hợp lệ, trả 400 kèm tên hai trạng thái.",
        "Cập nhật `status`, lưu đơn.",
        "Ghi ApplicationStatusHistory (cũ → mới, ghi chú, họ tên người thao tác).",
        "Nếu trạng thái mới là REVIEWING, INTERVIEW, HIRED hoặc REJECTED: ghi sự kiện thông báo cho ứng viên vào outbox (INTERVIEW_INVITE với INTERVIEW, APPLICATION_STATUS với các trạng thái khác).",
        "Trả về chi tiết đơn đã cập nhật.",
    ]),
    *method("create(request) – đăng tin", [
        "Lấy hồ sơ nhà tuyển dụng và công ty của người gọi.",
        "Xác định trạng thái (mặc định DRAFT); nếu PUBLISHED thì kiểm tra công ty ACTIVE, không thì trả lỗi.",
        "Tạo Job từ dữ liệu form (chuẩn hoá chuỗi rỗng thành null, tiền tệ mặc định VND, số năm kinh nghiệm mặc định 0, số câu phỏng vấn mặc định 5); nếu không nhập lương dạng số thì tách từ chuỗi lương.",
        "Nếu PUBLISHED thì đặt `postedAt = now()`.",
        "Lưu Job, gắn kỹ năng bắt buộc và ưu tiên (tạo Skill mới nếu chưa có).",
        "Phát sự kiện `JobChanged` để đồng bộ sang cvmatch-ai sau khi giao dịch hoàn tất.",
        "Trả về tin vừa tạo.",
    ]),
    *method("approve(id) / reject(id, reason) – kiểm duyệt công ty", [
        "Với `reject`: cắt khoảng trắng lý do; rỗng thì trả 400.",
        "Truy vấn Company theo `id`; không có thì trả 404.",
        "Nếu `status` khác PENDING thì trả 409 “Công ty này đã được xử lý trước đó”.",
        "`approve`: đặt ACTIVE, `approvedAt = now()`, xoá lý do cũ. `reject`: đặt REJECTED, lưu lý do.",
        "Lưu Company, ghi nhật ký quản trị (APPROVE_COMPANY / REJECT_COMPANY).",
        "Ghi sự kiện thông báo kết quả kiểm duyệt cho mọi nhà tuyển dụng thuộc công ty.",
        "Trả về thông tin công ty.",
    ]),
    *method("submitAndEvaluate(sessionId, request)", [
        "Khoá dòng phiên theo `sessionId`; kiểm tra phiên thuộc ứng viên và chưa COMPLETED (409 nếu đã xong).",
        "Kiểm tra câu hỏi thuộc phiên (400 nếu không); lấy hoặc tạo InterviewResponse; nếu đang ở trạng thái chờ chấm thì trả 409.",
        "Lưu nội dung trả lời, đặt `status = SUBMITTED`.",
        "Lấy barem và đáp án tham khảo (422 nếu không có barem), gọi interview-ai chấm; lỗi dịch vụ trả 502/503.",
        "Lưu EvaluationResult (điểm, BERTScore, độ phủ, ý đạt, ý thiếu, phiên bản mô hình); đặt câu trả lời `GRADED`.",
        "Đặt phiên IN_PROGRESS; nếu số câu đã chấm bằng số câu của phiên thì đặt COMPLETED và `completedAt`.",
        "Trả về kết quả chấm.",
    ]),

    Section("Biểu đồ lớp chi tiết và API", level=2),
    P("Biểu đồ lớp chi tiết của từng chức năng gồm lớp giao diện (TypeScript), lớp gọi HTTP, RestController, lớp nghiệp vụ, "
      "repository và thực thể, cùng các phương thức đã đặc tả ở trên."),
    Figure("CLS-M1", "Biểu đồ lớp chi tiết: Đăng ký, đăng nhập và chọn vai trò", diag("09_LopChiTiet/CLS-M1.png")),
    Figure("CLS-M2", "Biểu đồ lớp chi tiết: Tải lên và xác nhận CV", diag("09_LopChiTiet/CLS-M2.png")),
    Figure("CLS-M3", "Biểu đồ lớp chi tiết: Đối sánh CV với việc làm, xem chi tiết việc và ứng tuyển", diag("09_LopChiTiet/CLS-M3.png")),
    Figure("CLS-M4", "Biểu đồ lớp chi tiết: Ôn tập và chấm phỏng vấn", diag("09_LopChiTiet/CLS-M4.png")),
    Table("Một số API chính",
          ["Phương thức", "Đường dẫn", "Quyền", "Mô tả"],
          [
              ["POST", "/api/auth/login", "công khai", "Đăng nhập, trả JWT"],
              ["POST", "/api/cvs/documents", "`CAN_CV:EDIT`", "Tải CV mới, AI trích xuất (tối đa 5 CV)"],
              ["PUT", "/api/cvs?cvId=", "`CAN_CV:EDIT`", "Lưu nội dung CV; sinh lại PDF nếu CV tạo từ mẫu"],
              ["GET", "/api/cvs/documents/{id}/file", "`CAN_CV:VIEW`", "Trả link ký tạm tới tệp CV"],
              ["POST", "/api/applications/jobs/{jobId}", "`CAN_APPLICATIONS:EDIT`", "Ứng tuyển, kèm CV đã chọn"],
              ["PATCH", "/api/applications/{id}/status", "`COM_APPLICATIONS:EDIT`", "Chuyển trạng thái đơn"],
              ["POST", "/api/matching/jobs/{jobId}/refresh", "`COM_MATCHING:EDIT` hoặc `SYS_DATA_ACCESS:EDIT`", "Đối sánh các đơn của một JD"],
              ["GET", "/api/notifications/stream", "đăng nhập", "Luồng SSE thông báo mới và số chưa đọc"],
              ["POST", "/api/admin/cv-templates", "`SYS_CV_TEMPLATES:EDIT`", "Tạo mẫu CV cấu hình"],
          ], [0.13, 0.31, 0.28, 0.28]),
]

# =====================================================================================================================
DATABASE = [
    Section("Thiết kế cơ sở dữ liệu"),
    Section("Lược đồ cơ sở dữ liệu", level=2),
    P("Hệ thống áp dụng mẫu **mỗi dịch vụ một cơ sở dữ liệu**. Sơ đồ thiết kế lớp thực thể dưới đây thể hiện cách ánh xạ lớp "
      "sang bảng; các hình tiếp theo là lược đồ của từng cơ sở dữ liệu. Dịch vụ khác chỉ truy cập dữ liệu qua API, không truy "
      "vấn chéo cơ sở dữ liệu; liên kết giữa hai dịch vụ lưu bằng mã định danh (ví dụ `candidate_profiles.user_id`)."),
    Figure("E1", "Sơ đồ thiết kế lớp thực thể (ánh xạ ORM)", diag("07_ThietKeThucThe/E1.png")),
    Table("Các cơ sở dữ liệu và bảng chính",
          ["CSDL", "Bảng chính"],
          [
              ["hirelens_identity (MySQL)", "users, roles, user_roles, menus, screens, screen_routes, screen_actions, action_types, role_screen_actions, company_registrations, company_invitations, company_invitation_roles, notification_preferences, audit_logs, outbox_events"],
              ["hirelens_recruitment (MySQL)", "companies, recruiter_profiles, company_followers, jobs, job_skills, skills, candidate_profiles, "
                                               "cv_documents, cv_data, cv_templates, job_applications, application_status_history, application_notes, "
                                               "saved_jobs, matching_results, match_cv_link, match_jd_link, outbox_events"],
              ["hirelens_interview (MySQL)", "interview_questions, evaluation_rubrics, interview_sessions, interview_session_questions, "
                                             "interview_responses, evaluation_results, model_versions"],
              ["hirelens_notification (MySQL)", "notifications, email_deliveries"],
              ["cvmatch (PostgreSQL + pgvector)", "cv, cv_experience, cv_skill, cv_bullet, cv_bullet_vector, cv_vector, jd, jd_skill, jd_responsibility, "
                                                 "jd_requirement_item, jd_vector, kb_version, skill_ontology, role_title_map, role_distance, "
                                                 "match_run, match_result, rerank_run, rerank_result, bertscore_token_cache"],
          ], [0.3, 0.7]),
    Figure("B1-IDENTITY", "Thiết kế CSDL identity", diag("08_CSDL/B1-IDENTITY.png")),
    Figure("B1-RECRUITMENT", "Thiết kế CSDL recruitment", diag("08_CSDL/B1-RECRUITMENT.png")),
    Figure("B1-INTERVIEW", "Thiết kế CSDL interview", diag("08_CSDL/B1-INTERVIEW.png")),
    Figure("B1-NOTIFICATION", "Thiết kế CSDL notification", diag("08_CSDL/B1-NOTIFICATION.png")),
    Figure("B1-CVMATCH", "Thiết kế CSDL cvmatch (PostgreSQL + pgvector)", diag("08_CSDL/B1-CVMATCH.png")),
    Section("Tối ưu hoá hiệu suất lưu trữ", level=2),
    UL([
        "Nội dung CV lưu dạng trường – giá trị (`cv_data`) kèm JSON hồ sơ, cho phép cấu hình các trường CV mà không đổi lược đồ.",
        "Tệp (CV, giấy phép, ảnh) lưu trên Cloudflare R2; cơ sở dữ liệu chỉ lưu khoá đối tượng. CV và giấy phép ở bucket private, tải qua link ký tạm 5 phút; logo, ảnh bìa ở bucket public phục vụ trực tiếp.",
        "Chỉ mục cho truy vấn thường dùng: đơn theo (job_id, candidate_id) duy nhất, thông báo theo (user_id, created_at), sự kiện outbox chưa gửi theo (published_at, id).",
        "Thông tin người dùng và quyền được đệm trong Redis 60 giây, tránh gọi identity-service ở mọi yêu cầu.",
        "Vector nhúng lưu bằng pgvector; bộ nhớ đệm token BERTScore (RAM và bảng `bertscore_token_cache`, float16) tránh tính lại khi chạy lại cùng tập CV.",
    ]),
]

# =====================================================================================================================
UI = [
    Section("Thiết kế giao diện"),
    Section("Phân tích đối tượng người dùng", level=2),
    UL([
        "**Ứng viên**: thường là sinh viên, người mới đi làm; dùng cả điện thoại và máy tính. Thao tác chính là tải CV, xem việc phù hợp, ứng tuyển và luyện phỏng vấn, nên cần ít bước và chỉ dẫn rõ.",
        "**Nhà tuyển dụng**: làm việc trên máy tính với nhiều đơn cùng lúc; cần bảng dữ liệu có lọc, xếp hạng và thao tác hàng loạt.",
        "**Quản trị viên**: thao tác kiểm duyệt, cấu hình; cần bảng dữ liệu, hộp thoại xác nhận cho thao tác khó hoàn tác.",
    ]),
    Section("Cơ sở thiết kế", level=2),
    P("Giao diện được thiết kế trên Figma trước (bộ màn *HireLens UI Redesign*). Mỗi màn có mã (C01–C14 cho ứng viên, "
      "R01–R11 cho nhà tuyển dụng, AD01–AD06 cho quản trị viên) và được bám theo khi lập trình; các chức năng chưa làm được "
      "đánh dấu “Sắp có” thay vì ẩn. Bảng màu, phông và thành phần dùng chung khai báo một lần trong tệp CSS (`hl.css`)."),
    Section("Nguyên tắc thiết kế", level=2),
    UL([
        "**Nhất quán**: cùng header, cùng kiểu nút, thẻ, bảng, thông báo trên mọi màn của một vai trò.",
        "**Phản hồi rõ ràng**: mọi thao tác có trạng thái đang xử lý, thông báo thành công hoặc lỗi bằng tiếng Việt; lỗi từ backend hiển thị đúng thông điệp.",
        "**Giải thích kết quả AI**: điểm phù hợp luôn đi kèm kỹ năng khớp, kỹ năng thiếu và lý do; điểm phỏng vấn đi kèm ý đạt, ý thiếu.",
        "**Đáp ứng thiết bị**: bố cục co giãn từ điện thoại tới màn hình rộng; ứng viên dùng header, nhà tuyển dụng và quản trị viên dùng thanh bên.",
        "**Theo quyền**: menu, màn hình và nút hiển thị theo tập quyền của người dùng.",
    ]),
    Section("Thiết kế giao diện", level=2),
    P("Một số màn hình chính được trình bày dưới đây; toàn bộ giao diện được trình bày ở chương 4."),
    Figure("M-UI-01", "Giao diện trang chủ ứng viên"),
    Figure("M-UI-03", "Giao diện ứng viên quản lý CV"),
    Figure("M-UI-09", "Giao diện nhà tuyển dụng quản lý đơn ứng tuyển"),
]

# =====================================================================================================================
PHYSICAL = [
    Section("Kiến trúc vật lý"),
    Section("Sơ đồ triển khai", level=2),
    P("Các dịch vụ Java, cơ sở dữ liệu, Redis, RabbitMQ và Gotenberg chạy bằng Docker Compose trên máy chủ ứng dụng. "
      "Ba dịch vụ AI chạy trên máy GPU (RTX 3090) thuê theo giờ; dịch vụ đối sánh trên máy GPU dùng cơ sở dữ liệu "
      "cvmatch ở máy chủ ứng dụng qua đường hầm SSH ngược. Tệp lưu trên Cloudflare R2."),
    Figure("DEP-1", "Sơ đồ triển khai hệ thống", diag("13_TrienKhai/DEP-1.png")),
    Section("Luồng giao tiếp giữa các thành phần", level=2),
    OL([
        "Trình duyệt gọi API Gateway qua HTTPS, kèm JWT.",
        "Gateway định tuyến theo tiền tố đường dẫn tới dịch vụ tương ứng.",
        "Dịch vụ kiểm tra JWT và quyền (đọc qua Redis), xử lý nghiệp vụ, đọc ghi cơ sở dữ liệu riêng.",
        "Dịch vụ gọi dịch vụ AI qua HTTP; ghi sự kiện vào outbox để thông báo qua RabbitMQ.",
        "notification-service đẩy thông báo tới trình duyệt qua SSE và gửi email qua SMTP.",
    ]),
    Section("Kết luận chương"),
    P("Chương 2 đã xác định yêu cầu, đặc tả tám use case trọng tâm, mô hình hoá cấu trúc bằng sơ đồ lớp pha phân tích và "
      "hành vi bằng biểu đồ tuần tự, trạng thái; thiết kế kiến trúc microservice phân tầng, hợp đồng và đặc tả các phương "
      "thức chính, cơ sở dữ liệu, phân quyền và giao diện. Chương 3 trình bày cơ sở lý thuyết và thiết kế ba mô-đun AI."),
]

CH2 = [Chapter("Phân tích và thiết kế hệ thống"),
       *REQUIREMENTS, *USE_CASES, *STRUCTURE, *BEHAVIOUR, *ARCHITECTURE, *CLASS_DESIGN, *DATABASE, *UI, *PHYSICAL]
