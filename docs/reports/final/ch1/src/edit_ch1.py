"""Content revision of chapter 1 (after the review of 2026-12-04).

Imported by build_ch1.py after extraction; works on the python-docx Document `d`.
New references [31]-[36] are listed in ../tai_lieu_tham_khao_bo_sung.md.
"""
from __future__ import annotations

import copy

from docx.oxml.ns import qn

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def apply(d):
    body = d.element.body

    def text(e):
        return "".join("\t" if t.tag == qn("w:tab") else (t.text or "")
                       for t in e.iter(qn("w:t"), qn("w:tab")) if t.getparent().tag == qn("w:r"))

    def pars():
        return [e for e in body if e.tag == qn("w:p")]

    def find(prefix):
        hits = [p for p in pars() if text(p).startswith(prefix)]
        assert len(hits) == 1, (prefix, len(hits))
        return hits[0]

    def set_text(p, s):
        runs = [r for r in p.findall(qn("w:r")) if r.find(qn("w:t")) is not None]
        for r in runs[1:]:
            p.remove(r)
        t = runs[0].find(qn("w:t"))
        t.text = s
        t.set(XML_SPACE, "preserve")

    def strip_bookmarks(p):
        for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
            for b in p.findall(qn(tag)):
                p.remove(b)
        return p

    def set_heading(p, num, title):
        ts = p.findall(".//" + qn("w:t"))
        assert len(ts) >= 2, text(p)
        ts[0].text, ts[1].text = num, title
        for extra in ts[2:]:
            extra.text = ""

    def set_lead(p, lead, rest):
        runs = [r for r in p.findall(qn("w:r")) if r.find(qn("w:t")) is not None]
        for r in runs[2:]:
            p.remove(r)
        runs[0].find(qn("w:t")).text = lead
        runs[1].find(qn("w:t")).text = " " + rest
        for r in runs[:2]:
            r.find(qn("w:t")).set(XML_SPACE, "preserve")

    def after(anchor, *new):
        for e in new:
            anchor.addnext(e)
            anchor = e
        return anchor

    def before(anchor, *new):
        for e in new:
            anchor.addprevious(e)

    # ------------------------------------------------------------ templates
    T_BODY = copy.deepcopy(find("Hệ thống tuyển dụng trực tuyến là môi trường"))
    T_LEAD = copy.deepcopy(find("Chuẩn bị hồ sơ:"))
    T_H2 = copy.deepcopy(find("1.2\tKhảo sát"))
    T_H3 = copy.deepcopy(find("1.4.1\tTrích xuất"))
    T_CAP = copy.deepcopy(find("Bảng 1.1:"))
    T_NOTE = copy.deepcopy(find("Nguồn: Tổng hợp"))
    TBL_OLD = find("Bảng 1.1:").getnext()
    assert TBL_OLD.tag == qn("w:tbl")
    T_TBL = copy.deepcopy(TBL_OLD)

    def body_p(s):
        p = strip_bookmarks(copy.deepcopy(T_BODY))
        set_text(p, s)
        return p

    def lead_p(lead, rest):
        p = strip_bookmarks(copy.deepcopy(T_LEAD))
        set_lead(p, lead, rest)
        return p

    def h2(num, title):
        p = strip_bookmarks(copy.deepcopy(T_H2))
        set_heading(p, num, title)
        return p

    def h3(num, title):
        p = strip_bookmarks(copy.deepcopy(T_H3))
        set_heading(p, num, title)
        return p

    def cap(s):
        p = strip_bookmarks(copy.deepcopy(T_CAP))
        set_text(p, s)
        return p

    def note(s):
        p = strip_bookmarks(copy.deepcopy(T_NOTE))
        set_text(p, s)
        return p

    def make_table(header, rows, widths):
        """N-column table cloned from table 1.1 (keeps its borders and header shading)."""
        tbl = copy.deepcopy(T_TBL)
        trs = tbl.findall(qn("w:tr"))
        hdr_tpl, row_tpl = trs[0], trs[1]
        for tr in trs:
            tbl.remove(tr)
        grid = tbl.find(qn("w:tblGrid"))
        for gc in grid.findall(qn("w:gridCol")):
            grid.remove(gc)
        for i, w in enumerate(widths):
            grid.insert(i, grid.makeelement(qn("w:gridCol"), {qn("w:w"): str(w)}))
        tblw = tbl.find(qn("w:tblPr")).find(qn("w:tblW"))
        if tblw is not None:
            tblw.set(qn("w:w"), str(sum(widths)))
            tblw.set(qn("w:type"), "dxa")

        def build(tpl, vals):
            tr = copy.deepcopy(tpl)
            cells = tr.findall(qn("w:tc"))
            first = cells[0]
            for tc in cells:
                tr.remove(tc)
            for s, w in zip(vals, widths):
                tc = copy.deepcopy(first)
                ps = tc.findall(qn("w:p"))
                for extra in ps[1:]:
                    tc.remove(extra)
                set_text(ps[0], s)
                tcw = tc.find(qn("w:tcPr")).find(qn("w:tcW"))
                if tcw is not None:
                    tcw.set(qn("w:w"), str(w))
                    tcw.set(qn("w:type"), "dxa")
                tr.append(tc)
            return tr

        tbl.append(build(hdr_tpl, header))
        for vals in rows:
            tbl.append(build(row_tpl, vals))
        return tbl

    # =========================================================== 1.1
    p = find("Trong quy trình này, CV mô tả")
    set_text(p, "Trong quy trình này, CV mô tả kỹ năng, kinh nghiệm và học vấn của ứng viên; tin tuyển dụng, hay bản mô "
                "tả công việc (Job Description – JD), nêu yêu cầu của vị trí. Khi xem xét mức độ phù hợp, người dùng cần "
                "đối chiếu hai nguồn thông tin này. Với ngành công nghệ thông tin, việc đối chiếu gặp ba khó khăn chính.")
    after(p,
          lead_p("Hình thức đa dạng:",
                 "CV không có cấu trúc cố định. Cùng một thông tin có thể nằm trong bảng, cột bên hoặc đoạn mô tả; nội "
                 "dung thường xen tiếng Việt, tiếng Anh và tên công nghệ. Một mục kinh nghiệm gồm nhiều trường lồng nhau "
                 "như công ty, chức danh, thời gian và mô tả công việc."),
          lead_p("Nhiều cách gọi cho cùng một nội dung:",
                 "Một kỹ năng có thể được viết là “React”, “ReactJS” hoặc “React.js”; các tên viết tắt như “CI/CD” hay "
                 "“OOP” có thể xuất hiện ở dạng đầy đủ. Một yêu cầu trong JD cũng có thể được CV thể hiện bằng câu mô tả "
                 "công việc thay vì tên kỹ năng."),
          lead_p("Khác biệt giữa khai báo và bằng chứng:",
                 "Một kỹ năng có thể chỉ được liệt kê trong mục kỹ năng, hoặc được thể hiện qua công việc đã làm và dự "
                 "án. Hai trường hợp này có giá trị làm căn cứ khác nhau khi nhà tuyển dụng xem xét hồ sơ."),
          body_p("Ví dụ, một JD yêu cầu “ReactJS, xây dựng RESTful API và CI/CD”. CV thứ nhất ghi “React.js” ở mục kỹ "
                 "năng và mô tả dự án “thiết kế các API cho hệ thống đặt vé, cấu hình GitHub Actions để tự động kiểm thử "
                 "và triển khai”. CV thứ hai chỉ liệt kê “ReactJS, RESTful API, CI/CD” ở mục kỹ năng. Phép so khớp từ "
                 "khóa nguyên văn thấy CV thứ hai khớp đủ ba cụm từ, còn CV thứ nhất gần như không khớp cụm nào, dù CV thứ "
                 "nhất có bằng chứng rõ hơn. Để xử lý những trường hợp như vậy, hệ thống cần đọc được cấu trúc CV, quy các "
                 "cách gọi về cùng một kỹ năng và so sánh nội dung theo ý nghĩa. Đây là các nhiệm vụ của xử lý ngôn ngữ "
                 "tự nhiên."))

    # =========================================================== 1.2
    set_text(find("Đề tài khảo sát các trang chức năng"),
             "Đề tài khảo sát các trang chức năng và tài liệu hướng dẫn công khai của TopCV, ITviec và LinkedIn. TopCV "
             "là nền tảng tuyển dụng đa ngành tại Việt Nam, ITviec tập trung vào việc làm công nghệ thông tin, còn "
             "LinkedIn kết hợp mạng nghề nghiệp với tìm việc. Bảng 1.1 so sánh các chức năng ghi nhận được với HireLens "
             "theo cùng một bộ tiêu chí: ba tiêu chí đầu thuộc quy trình ứng tuyển, bốn tiêu chí sau liên quan trực "
             "tiếp đến các chức năng xử lý nội dung của đề tài.")
    set_text(find("Bảng 1.1:"), "Bảng 1.1: So sánh chức năng của các nền tảng khảo sát và HireLens")
    KGN = "Không ghi nhận"
    tbl1 = make_table(
        ["Tiêu chí", "TopCV", "ITviec", "LinkedIn", "HireLens"],
        [
            ["Tìm việc", "Tìm việc theo bộ lọc.", "Phân loại việc làm IT theo kỹ năng, chuyên môn, cấp bậc và địa điểm.",
             "Tìm theo mô tả, tinh chỉnh bằng bộ lọc; lưu việc làm.",
             "Tìm kiếm tin; danh sách việc làm sắp theo mức phù hợp với CV chính."],
            ["Chọn hồ sơ khi ứng tuyển", "Chọn CV đã tạo hoặc tải tệp; bổ sung thư giới thiệu.", KGN, KGN,
             "Chọn một trong các CV đã lưu."],
            ["Gửi đơn", "Ứng tuyển trên nền tảng.", KGN,
             "Ứng tuyển trên nền tảng hoặc chuyển tới trang của doanh nghiệp.",
             "Gửi đơn và theo dõi trạng thái xử lý."],
            ["Đọc CV thành trường thông tin", KGN, KGN, KGN, "Có; ứng viên kiểm tra và xác nhận trước khi lưu."],
            ["Gợi ý việc làm theo hồ sơ", KGN, KGN, "Gợi ý vai trò theo sở thích và trình độ của người dùng.",
             "Có; kèm điểm phù hợp."],
            ["Giải thích mức phù hợp", KGN, KGN, KGN,
             "Kỹ năng khớp, yêu cầu còn thiếu và căn cứ trong CV."],
            ["Luyện phỏng vấn", KGN, KGN, KGN, "Chấm câu trả lời theo tiêu chí, kèm nhận xét."],
        ],
        [1700, 1700, 1800, 1800, 2071])
    TBL_OLD.addprevious(tbl1)
    body.remove(TBL_OLD)
    set_text(find("Nguồn: Tổng hợp"),
             "Nguồn: Tổng hợp từ các trang chức năng và hướng dẫn của TopCV [26], ITviec [27] và LinkedIn [28]. "
             "“Không ghi nhận” nghĩa là nguồn đã khảo sát không đề cập chức năng; điều này không khẳng định nền tảng "
             "không hỗ trợ chức năng đó.")
    set_text(find("Kết quả khảo sát cho thấy"),
             "Ba tiêu chí đầu cho thấy các nền tảng tổ chức quy trình theo cùng trình tự: tìm việc, xem chi tiết tin, "
             "chọn hồ sơ và gửi đơn. HireLens giữ trình tự này. Cách phân nhóm việc làm theo kỹ năng, chuyên môn, cấp "
             "bậc và địa điểm của ITviec được tham khảo khi thiết kế các trường yêu cầu của tin tuyển dụng. Việc cho "
             "phép chọn CV đã tạo hoặc tải tệp mới dẫn đến yêu cầu quản lý nhiều CV cho mỗi ứng viên.")
    set_text(find("Trên quy trình đó, đề tài tập trung"),
             "Ở bốn tiêu chí sau, nguồn khảo sát chỉ ghi nhận chức năng gợi ý việc làm của LinkedIn và không mô tả căn "
             "cứ của gợi ý. Đây là nhóm chức năng HireLens tập trung xây dựng: đọc CV thành trường thông tin để người "
             "dùng kiểm tra, trình bày căn cứ đối sánh và phản hồi khi luyện phỏng vấn. Khảo sát giới hạn ở các chức "
             "năng được công bố; vì vậy nội dung khảo sát không được dùng để suy luận về thuật toán nội bộ hoặc kết "
             "luận về chất lượng AI của các nền tảng tham khảo.")

    # =========================================================== 1.3 (new) related approaches
    old13 = find("1.3\tHướng giải quyết")
    before(old13,
           h2("1.3", "Các hướng tiếp cận liên quan"),
           body_p("Mục này tổng hợp các hướng tiếp cận đã được nghiên cứu cho ba bài toán của đề tài, hạn chế của từng "
                  "hướng và nội dung HireLens kế thừa. Cơ sở lý thuyết của các phương pháp được sử dụng trình bày ở "
                  "mục 3.2."),
           h3("1.3.1", "Trích xuất thông tin CV"),
           body_p("Các hệ thống trích xuất CV ban đầu sử dụng quy tắc và biểu thức chính quy. Cách này hiệu quả với "
                  "các trường có mẫu cố định như email hoặc số điện thoại nhưng khó bao quát nhiều bố cục khác nhau. Yu "
                  "và cộng sự xử lý CV theo hai lượt: lượt đầu chia CV thành các khối theo loại thông tin, lượt sau "
                  "trích trường chi tiết trong từng khối bằng mô hình HMM hoặc SVM; mô hình phân tầng này đạt F-score "
                  "cao hơn mô hình không xét cấu trúc phân cấp của CV [31]. Hướng nhận dạng thực thể có tên (Named "
                  "Entity Recognition – NER) xác định các đoạn văn bản như tên công ty hoặc chức danh, nhưng cần dữ "
                  "liệu gán nhãn ở mức token và thêm bước ghép các thực thể thành mục kinh nghiệm hoàn chỉnh."),
           body_p("Mô hình ngôn ngữ lớn có thể sinh trực tiếp đối tượng JSON lồng nhau theo lược đồ, nhờ đó giảm bước "
                  "ghép thực thể. Đổi lại, mô hình có thể sinh nội dung không có trong văn bản nguồn [24]. Khi mô hình "
                  "được gọi qua API của bên thứ ba, nội dung CV cũng được gửi ra ngoài hệ thống. HireLens kế thừa cách "
                  "chia CV thành các nhóm thông tin của hướng phân tầng, sử dụng mô hình sinh có cấu trúc chạy trên máy "
                  "chủ do nhóm quản lý và bổ sung bước hậu kiểm theo văn bản nguồn."),
           h3("1.3.2", "Đối sánh CV với công việc"),
           body_p("Freire và de Castro phân loại các hệ gợi ý trong tuyển dụng trực tuyến thành các nhóm dựa trên nội "
                  "dung, lọc cộng tác, dựa trên tri thức và lai [32]. Lọc cộng tác cần lịch sử tương tác giữa người "
                  "dùng và tin tuyển dụng. Các mô hình học sâu cho bài toán phù hợp giữa người và công việc (person–job "
                  "fit), chẳng hạn mạng nơ-ron xét đến năng lực của Qin và cộng sự, học biểu diễn yêu cầu công việc và "
                  "kinh nghiệm ứng viên từ dữ liệu tuyển dụng thực tế quy mô lớn [33]. Hai hướng này phụ thuộc vào dữ "
                  "liệu tương tác hoặc kết quả tuyển dụng mà một hệ thống mới chưa có."),
           body_p("Trong nhóm dựa trên nội dung, BM25 so khớp từ vựng và nhận biết chính xác tên công nghệ, chứng chỉ, "
                  "nhưng bỏ sót những cách diễn đạt khác [6]. Mô hình mã hóa hai nhánh (bi-encoder) như Sentence-BERT "
                  "biểu diễn mỗi văn bản bằng một vector, cho phép tính trước vector và so sánh nhanh bằng cosine [34]. "
                  "Mô hình mã hóa chéo (cross-encoder) đưa cả cặp văn bản vào một mô hình; Nogueira và Cho dùng BERT "
                  "theo cách này để xếp hạng lại và cải thiện đáng kể kết quả trên tập MS MARCO, nhưng mô hình phải "
                  "chạy lại cho từng cặp [35]. Do chênh lệch chi phí, các hệ thống tìm kiếm thường dùng tầng truy hồi "
                  "nhanh để chọn tập kết quả tiềm năng, sau đó mới áp dụng phép so sánh chi tiết."),
           body_p("HireLens thuộc nhóm dựa trên nội dung và kế thừa cấu trúc hai tầng này. Tầng truy hồi kết hợp BM25, "
                  "vector BGE-M3 [4] và độ phủ kỹ năng. Tầng xếp hạng lại sử dụng các đặc trưng có thể giải thích, "
                  "trong đó BERTScore [5] so khớp token có ngữ cảnh giữa trách nhiệm trong JD và mô tả kinh nghiệm "
                  "trong CV."),
           h3("1.3.3", "Chấm câu trả lời ngắn tự động"),
           body_p("Burrows và cộng sự chia các nghiên cứu chấm câu trả lời ngắn tự động thành các giai đoạn ánh xạ khái "
                  "niệm, trích xuất thông tin, dựa trên kho ngữ liệu và học máy, cùng xu hướng chuẩn hóa việc đánh giá "
                  "[36]. Mohler và cộng sự kết hợp nhiều độ đo tương đồng ngữ nghĩa với căn chỉnh đồ thị phụ thuộc, rồi "
                  "dùng học máy để dự đoán điểm từ các đặc trưng đó [25]. Hạn chế chung của độ đo tương đồng là một câu "
                  "trả lời dùng nhiều từ của đáp án vẫn có thể sai về kiến thức. HireLens kế thừa hướng kết hợp đặc "
                  "trưng tương đồng với mô hình hồi quy học từ nhãn điểm, đồng thời bổ sung bộ tiêu chí chấm có danh "
                  "sách ngộ nhận cho từng câu hỏi."),
           body_p("Như vậy, HireLens không đề xuất mô hình hoặc thuật toán mới. Phần việc của đồ án nằm ở việc lựa chọn "
                  "và điều chỉnh các phương pháp đã có cho CV ngành công nghệ thông tin, xây dựng dữ liệu, tri thức và "
                  "quy tắc xử lý đi kèm, rồi tích hợp chúng vào quy trình tuyển dụng."))

    # =========================================================== 1.4 problems and approach (old 1.3)
    set_heading(old13, "1.4", "Các bài toán cần giải quyết và hướng tiếp cận")
    intro14 = find("HireLens tổ chức ba chức năng hỗ trợ")
    set_text(intro14,
             "Từ các khó khăn ở mục 1.1, HireLens xác định ba bài toán xử lý nội dung gắn với ba hoạt động: chuẩn bị "
             "hồ sơ, tìm việc hoặc xem xét hồ sơ, và luyện phỏng vấn. Bảng 1.2 tóm tắt đầu vào, đầu ra, thách thức "
             "chính và hướng tiếp cận của từng bài toán. Quan hệ tích hợp giữa ba mô-đun và các dịch vụ nghiệp vụ được "
             "thể hiện ở Hình 3.1.")
    for pre in ("Chuẩn bị hồ sơ:", "Tìm việc và xem xét hồ sơ:", "Luyện phỏng vấn:"):
        body.remove(find(pre))
    tbl2 = make_table(
        ["Bài toán", "Đầu vào", "Đầu ra", "Thách thức chính", "Hướng tiếp cận"],
        [
            ["Trích xuất thông tin CV", "Văn bản của tệp CV dạng PDF hoặc DOCX.",
             "Hồ sơ có cấu trúc theo lược đồ JSON để ứng viên kiểm tra.",
             "Bố cục đa dạng; trường lồng nhau; nguy cơ sinh thông tin không có trong CV.",
             "Qwen3-1.7B tinh chỉnh bằng QLoRA; hậu kiểm theo văn bản nguồn; chuẩn hóa kỹ năng."],
            ["Đối sánh CV với công việc", "CV đã xác nhận và JD.",
             "Danh sách xếp hạng, điểm phù hợp và giải thích.",
             "Nhiều cách gọi kỹ năng; phân biệt khai báo với bằng chứng; chưa có dữ liệu tương tác.",
             "Truy hồi kết hợp BM25, BGE-M3 và độ phủ kỹ năng; xếp hạng lại bằng các đặc trưng, gồm BERTScore; đồ "
             "thị tri thức kỹ năng."],
            ["Chấm câu trả lời luyện phỏng vấn", "Câu hỏi, đáp án tham khảo, bộ tiêu chí và câu trả lời.",
             "Điểm 0–10, ý đã đạt, ý còn thiếu và nhận xét.",
             "Câu trả lời tương đồng cao vẫn có thể sai; chưa có điểm do chuyên gia chấm.",
             "Đặc trưng tương đồng (BERTScore hoặc từ vựng), độ phủ tiêu chí và hồi quy Ridge."],
        ],
        [1500, 1650, 1750, 2000, 2171])
    after(intro14,
          cap("Bảng 1.2: Các bài toán xử lý nội dung và hướng tiếp cận của HireLens"),
          tbl2,
          body_p("Trong Bảng 1.2, Qwen3-1.7B, QLoRA, BGE-M3, BM25, BERTScore và hồi quy Ridge là các mô hình và phương "
                 "pháp có sẵn. Trên cơ sở đó, đồ án thực hiện các nội dung sau."),
          lead_p("Dữ liệu:",
                 "chuẩn bị dữ liệu huấn luyện và 174 CV đánh giá theo lược đồ CV của hệ thống; xây dựng bộ câu hỏi "
                 "phỏng vấn, bộ tiêu chí chấm và 390 câu trả lời có nhãn điểm thuộc 30 câu hỏi."),
          lead_p("Quy trình xử lý:",
                 "hậu kiểm kết quả trích xuất theo văn bản nguồn; đồ thị tri thức 1.710 kỹ năng dùng để chuẩn hóa tên "
                 "gọi; bộ đặc trưng xếp hạng lại cùng quy tắc giới hạn điểm khi thiếu kỹ năng bắt buộc; công thức kết "
                 "hợp điểm hồi quy với độ phủ tiêu chí khi chấm câu trả lời."),
          lead_p("Khả năng giải thích:",
                 "kết quả đối sánh kèm kỹ năng khớp, yêu cầu còn thiếu và mục kinh nghiệm làm căn cứ; kết quả chấm kèm "
                 "ý đã đạt, ý còn thiếu và ngộ nhận cần lưu ý."),
          lead_p("Tích hợp hệ thống:",
                 "đưa ba mô-đun vào quy trình của ứng viên và nhà tuyển dụng, có bước để người dùng kiểm tra kết quả "
                 "và cơ chế xử lý khi dịch vụ AI không sẵn sàng."))
    set_text(find("Đánh giá trích xuất CV xem xét độ đúng"),
             "Trong tên đề tài, BERTScore là phương pháp so sánh ngữ nghĩa ở mức token, được dùng ở hai mô-đun: làm "
             "đặc trưng trách nhiệm công việc khi xếp hạng lại và làm đặc trưng tương đồng trong chế độ chấm ngữ "
             "nghĩa. Phạm vi của đồ án là xây dựng và tích hợp các thành phần này, không nhằm chứng minh BERTScore tốt "
             "hơn các phương pháp khác. Thực nghiệm ở Chương 3 đo độ đúng của trích xuất CV và sai số của điểm chấm so "
             "với nhãn tổng hợp theo bộ tiêu chí ở chế độ từ vựng. Với đối sánh, thực nghiệm kiểm tra hành vi của "
             "BERTScore trong các tình huống thay đổi nội dung và đo thời gian xử lý. Chất lượng xếp hạng trên tập cặp "
             "CV–JD có nhãn mức phù hợp độc lập và mức đóng góp riêng của BERTScore chưa được đánh giá; vì vậy báo cáo "
             "không đưa ra kết luận về hai nội dung này.")

    # =========================================================== 1.5 method rationale (old 1.4)
    set_heading(find("1.4\tCơ sở lựa chọn"), "1.5", "Cơ sở lựa chọn phương pháp xử lý nội dung")
    set_text(find("Phương pháp xử lý được lựa chọn theo yêu cầu"),
             "Mục này trình bày lý do lựa chọn phương pháp cho từng bài toán ở Bảng 1.2. Cơ chế xử lý, tham số và kết "
             "quả thực nghiệm được trình bày ở Chương 3.")

    # 1.5.1
    set_heading(find("1.4.1\tTrích xuất"), "1.5.1", "Trích xuất thông tin CV")
    p1 = find("Trích xuất thông tin CV là quá trình chuyển")
    set_text(p1, "Lược đồ CV của HireLens gồm nhiều nhóm thông tin lồng nhau, trong khi bố cục CV không cố định. Quy "
                 "tắc và biểu thức chính quy chỉ phù hợp với các trường có mẫu rõ; NER cần thêm bước ghép thực thể "
                 "thành từng mục. Mô hình sinh có cấu trúc tạo trực tiếp đối tượng theo lược đồ nên phù hợp hơn với "
                 "yêu cầu này.")
    p2 = find("HireLens sử dụng mô hình ngôn ngữ Qwen3-1.7B")
    set_text(p2, "Đề tài chọn Qwen3-1.7B [3], một mô hình kích thước nhỏ hỗ trợ cả tiếng Việt và tiếng Anh, để chạy "
                 "trên máy GPU thuê cùng các dịch vụ AI khác và giữ nội dung CV trên máy chủ do nhóm quản lý. Mô hình "
                 "nền chưa được huấn luyện cho lược đồ và quy ước trường của hệ thống, nên được tinh chỉnh bằng dữ liệu "
                 "CV của đồ án. QLoRA giữ mô hình gốc ở dạng lượng tử hóa 4 bit và chỉ huấn luyện các ma trận hạng thấp "
                 "bổ sung, nhờ đó giảm bộ nhớ cần thiết và cho phép huấn luyện trên một GPU [14].")
    after(p2, body_p("Mô hình sinh có thể tạo giá trị không xuất hiện trong CV [24]. Bước hậu kiểm vì vậy đối chiếu "
                     "từng giá trị với văn bản nguồn và loại các giá trị không tìm được căn cứ trước khi đưa kết quả cho "
                     "người dùng kiểm tra. Tên kỹ năng sau đó được chuẩn hóa bằng bộ tri thức kỹ năng. Chương 3 đánh giá "
                     "riêng ảnh hưởng của tinh chỉnh và của hậu kiểm."))

    # 1.5.2
    set_heading(find("1.4.2\tĐối sánh"), "1.5.2", "Đối sánh CV với công việc")
    q1 = find("Đối sánh CV với công việc là quá trình")
    set_text(q1, "Đối sánh CV với JD có thể thực hiện ở ba mức. So khớp từ vựng như BM25 xét các từ xuất hiện trực "
                 "tiếp, nhận biết chính xác tên công nghệ và chứng chỉ nhưng không nhận ra cách diễn đạt khác [6]. "
                 "Vector toàn văn như của BGE-M3 nhận ra nội dung gần nghĩa và có thể tính trước để truy hồi nhanh [4], "
                 "nhưng nén cả văn bản thành một vector nên không chỉ ra phần nào của CV đáp ứng yêu cầu nào. So khớp "
                 "token có ngữ cảnh như BERTScore ghép mỗi token của văn bản tham chiếu với token gần nghĩa nhất trong "
                 "văn bản còn lại [5]. Cách ghép này cho biết một trách nhiệm trong JD được mục kinh nghiệm nào bao "
                 "phủ, nhưng chi phí tăng theo số cặp token cần so sánh.")
    set_text(find("Quy trình đối sánh gồm hai bước"),
             "Do khác biệt về chi phí, HireLens chia đối sánh thành hai tầng. Tầng truy hồi dùng BM25, vector toàn "
             "văn, độ phủ kỹ năng và độ tương đồng giữa trách nhiệm với mục kinh nghiệm để chọn một tập kết quả từ toàn "
             "bộ CV hoặc tin tuyển dụng. Tầng xếp hạng lại chỉ áp dụng BERTScore trên tập đã chọn, đồng thời lưu đệm "
             "biểu diễn token để dùng lại cho nhiều JD. Đề tài không dùng mô hình mã hóa chéo ở tầng này vì mô hình đó "
             "cho một điểm chung cho mỗi cặp văn bản, không chỉ ra từ hoặc cụm từ làm căn cứ; BERTScore dùng lại biểu "
             "diễn token của BGE-M3 đã có trong hệ thống. Lựa chọn này dựa trên yêu cầu giải thích và tài nguyên triển "
             "khai; đồ án chưa so sánh chất lượng xếp hạng giữa hai cách.")
    set_text(find("BGE-M3 được sử dụng để biểu diễn nội dung"),
             "Tên kỹ năng được quy về mã thống nhất bằng đồ thị tri thức kỹ năng; đồ thị lưu thêm quan hệ cha–con và "
             "cùng nhóm để giải thích các trường hợp khớp một phần. Khi tính độ phủ kỹ năng, kỹ năng có bằng chứng "
             "trong kinh nghiệm hoặc dự án nhận mức cao hơn kỹ năng chỉ có trong danh sách khai báo. Điểm phù hợp tổng "
             "hợp các đặc trưng về kỹ năng, trách nhiệm, vai trò và kinh nghiệm theo trọng số thiết kế.")
    set_text(find("Để nhận diện kỹ năng nhất quán"),
             "Độ tương đồng ngữ nghĩa cho biết mức gần nhau về nội dung giữa CV và JD, không xác nhận ứng viên thành "
             "thạo kỹ năng hay đáp ứng yêu cầu. Trọng số và ngưỡng hiện được chọn theo thiết kế và bộ tình huống kiểm "
             "tra; việc hiệu chỉnh chúng cần dữ liệu có nhãn mức phù hợp.")

    # 1.5.3
    set_heading(find("1.4.3\tChấm câu trả lời"), "1.5.3", "Chấm câu trả lời luyện phỏng vấn")
    set_text(find("Chấm câu trả lời luyện phỏng vấn dựa trên"),
             "Độ tương đồng giữa câu trả lời và đáp án tham khảo không đồng nghĩa với tính đúng của kiến thức. Ví dụ, "
             "với câu hỏi về lý do kiểm tra dữ liệu đầu vào trước khi lưu, câu trả lời “Không cần kiểm tra dữ liệu đầu "
             "vào vì cơ sở dữ liệu sẽ tự báo lỗi” dùng nhiều từ của đáp án nhưng nêu một ngộ nhận. Ngược lại, một câu "
             "trả lời đúng có thể dùng cách diễn đạt khác hẳn đáp án.")
    r2 = find("HireLens có chế độ chấm theo ngữ nghĩa")
    set_text(r2, "Vì vậy, HireLens không dùng trực tiếp độ tương đồng làm điểm. Mỗi câu hỏi có bộ tiêu chí gồm trọng "
                 "số, các cách diễn đạt được chấp nhận và các ngộ nhận cần phát hiện. Ở chế độ ngữ nghĩa, BERTScore [5] "
                 "so sánh từng mệnh đề của câu trả lời với tiêu chí; ở chế độ từ vựng, phép so sánh dựa trên mức trùng "
                 "từ. Hồi quy Ridge [19] học ánh xạ từ các đặc trưng tương đồng, độ phủ và độ dài sang nhãn điểm; điểm "
                 "cuối cùng được giới hạn theo độ phủ tiêu chí để câu trả lời thiếu ý không nhận điểm cao.")
    after(r2, body_p("Hệ thống chỉ nhận diện được các ngộ nhận đã được liệt kê trong bộ tiêu chí. Một phát biểu sai "
                     "chưa có trong bộ tiêu chí vẫn có thể nhận điểm tương đồng cao. Nhãn dùng để huấn luyện và đánh "
                     "giá được tổng hợp từ bộ tiêu chí, chưa phải điểm do người đánh giá độc lập cung cấp."))

    # =========================================================== 1.6 technology (old 1.5)
    set_heading(find("1.5\tCông nghệ"), "1.6", "Công nghệ và nền tảng triển khai")
    tp = find("Công nghệ của HireLens được tổ chức theo nhiệm vụ")
    set_text(tp, text(tp).replace("Bảng 1.2", "Bảng 1.3"))
    set_text(find("Bảng 1.2: Công nghệ"), "Bảng 1.3: Công nghệ sử dụng và vai trò trong hệ thống")
    set_text(find("Spring Boot được sử dụng cho phần nghiệp vụ"),
             "Spring Boot được sử dụng cho phần nghiệp vụ và kiểm soát truy cập; React được sử dụng để xây dựng giao "
             "diện [10], [11]. Mỗi dịch vụ nghiệp vụ dùng một cơ sở dữ liệu MySQL riêng, còn dịch vụ đối sánh dùng "
             "PostgreSQL với pgvector để lưu vector cùng dữ liệu CV và JD trong một hệ quản trị [9]. RabbitMQ chuyển "
             "các sự kiện như thay đổi trạng thái đơn sang dịch vụ thông báo theo cơ chế bất đồng bộ, nên thao tác của "
             "người dùng không phải chờ việc gửi thông báo [12]. Các mô-đun AI được viết bằng Python và cung cấp qua "
             "FastAPI dưới dạng dịch vụ HTTP, nhờ đó dịch vụ nghiệp vụ Java gọi mô hình mà không phụ thuộc thư viện "
             "học máy. Kiến trúc hệ thống được trình bày ở Chương 2; môi trường cài đặt và triển khai được trình bày "
             "ở Chương 4.")

    # =========================================================== 1.7 conclusion (old 1.6)
    set_heading(find("1.6\tKết luận"), "1.7", "Kết luận chương")
    set_text(find("Chương\u00a01 xác định bài toán tuyển dụng"),
             "Chương 1 đã phân tích các khó khăn khi đối chiếu CV với yêu cầu tuyển dụng ngành công nghệ thông tin: "
             "hình thức CV đa dạng, nhiều cách gọi cho cùng một kỹ năng và sự khác biệt giữa kỹ năng khai báo với kỹ "
             "năng có bằng chứng. Khảo sát TopCV, ITviec và LinkedIn xác định quy trình ứng tuyển mà HireLens kế thừa; "
             "các chức năng đọc CV, giải thích đối sánh và luyện phỏng vấn không được mô tả trong nguồn đã khảo sát.")
    set_text(find("Các phương pháp được lựa chọn theo nhiệm vụ"),
             "Trên cơ sở các hướng nghiên cứu liên quan, đề tài xác định ba bài toán và chọn phương pháp theo yêu cầu "
             "của từng bài toán: mô hình sinh có cấu trúc kết hợp hậu kiểm cho trích xuất, đối sánh hai tầng có "
             "BERTScore ở bước xếp hạng lại, và chấm điểm theo bộ tiêu chí có hiệu chỉnh bằng hồi quy. Đóng góp của đồ "
             "án nằm ở dữ liệu, quy trình xử lý, khả năng giải thích và tích hợp hệ thống; các kết luận về BERTScore "
             "giới hạn trong phạm vi thực nghiệm đã nêu. Chương 2 cụ thể hóa các nội dung này thành yêu cầu và thiết "
             "kế hệ thống.")
