"""Single finetune prompt. Changes require rebuilding the dataset and retraining."""

from __future__ import annotations

import json
from typing import Any

ASSISTANT_PREFIX = "<|im_start|>assistant\n<think>\n\n</think>\n\n"
END_OF_TURN = "<|im_end|>"
TOP_KEYS = ("personal_info", "objective", "education", "experience", "personal_projects",
            "skills", "certificates", "honours", "languages")


def render_target(profile: dict[str, Any]) -> str:
    """Compact JSON target in schema key order."""
    ordered = {k: profile[k] for k in TOP_KEYS if k in profile}
    return json.dumps(ordered, ensure_ascii=False, separators=(",", ":")) + END_OF_TURN

__all__ = ["ASSISTANT_PREFIX", "END_OF_TURN", "TOP_KEYS", "SCHEMA", "SYSTEM_PROMPT",
           "render_prompt", "render_target", "render_example"]

SCHEMA = ('{"personal_info":{"full_name":null,"email":null,"phone":null,"github_url":null},'
          '"objective":null,'
          '"education":[{"school":null,"major":null,"start_year":null,"end_year":null,"gpa":null}],'
          '"experience":[{"company":null,"job_title":null,"start_date":null,"end_date":null,"description":[]}],'
          '"personal_projects":[{"name":null,"role":null,"team_size":null,"start_date":null,"end_date":null,'
          '"github_url":null,"description":[],"tech_stack":[]}],'
          '"skills":[],"certificates":[],"honours":[],"languages":[{"language":null,"note":null}]}')

SYSTEM_PROMPT = f"""Trích xuất CV thành MỘT object JSON đúng schema bên dưới, giữ đúng thứ tự khóa, không viết gì ngoài JSON.
Nguyên tắc chung:
- Chỉ dùng thông tin có trong CV. Chép nguyên văn, kể cả lỗi chính tả/OCR: không dịch, không tóm tắt, không sửa, không thêm.
- Được phép: nối dòng bị ngắt giữa câu, bỏ ký hiệu đầu dòng (-, •, *, ●, «), bỏ chân trang/rác chen giữa nội dung, tách hai bullet bị dính.
- Văn bản có thể từ PDF hai cột nên các dòng bị xen kẽ: ghép đúng nội dung của từng mục, không bỏ sót.
- Trường đơn không có → null. Mục không có → [] (không tạo object toàn null).
Từng trường:
- personal_info: github_url chỉ lấy khi URL có trong văn bản; chữ "GitHub" không kèm URL → null.
- objective: đoạn mục tiêu/giới thiệu/summary.
- education: start_year, end_year là số nguyên năm; đang học có năm dự kiến tốt nghiệp → end_year là năm đó, không có → null. gpa: chuỗi nguyên văn (vd "3.2/4.0").
- experience: công việc/thực tập tại công ty, tổ chức. company: CHỈ tên tổ chức, không kèm địa điểm, ngày hay chức danh. Ngày: chuỗi nguyên văn; Present/Now/Hiện tại → end_date null. description: mỗi bullet một phần tử.
- personal_projects: dự án cá nhân, đồ án, dự án nhóm học tập (kể cả khi CV xếp trong mục Kinh nghiệm nhưng không có công ty). description: mỗi ý một phần tử. tech_stack: dòng Technologies/Công nghệ của dự án; nếu không có thì các công nghệ được nêu trong mô tả dự án. team_size: số nguyên nếu CV ghi rõ. github_url: URL repo có trong văn bản.
- skills: mọi kỹ năng trong mục Kỹ năng, gồm TẤT CẢ các nhóm con; mỗi kỹ năng một phần tử, bỏ tên nhóm. Ngôn ngữ lập trình luôn thuộc skills.
- languages: CHỈ ngoại ngữ/ngôn ngữ tự nhiên, kể cả khi nằm trong mục Kỹ năng; language = tên, note = trình độ hoặc điểm (TOEIC, IELTS; nếu nằm trong mục Chứng chỉ thì đưa vào certificates). Không bao giờ đưa ngôn ngữ lập trình vào languages.
- certificates: mục Chứng chỉ/Certifications. honours: mục Giải thưởng/Thành tích/Awards (gồm học bổng); mục Highlights/tự đánh giá không phải honours.
- Mục Hoạt động/Tình nguyện/Sở thích: không đưa vào trường nào, trừ dự án phần mềm (→ personal_projects). Mục Điểm mạnh/Strengths (kỹ năng mềm) → skills.
Schema:
{SCHEMA}"""


def render_prompt(cv_text: str) -> str:
    """ChatML prompt ending where the model starts writing the JSON."""
    return (f"<|im_start|>system\n{SYSTEM_PROMPT}{END_OF_TURN}\n"
            f"<|im_start|>user\n{cv_text.strip()}{END_OF_TURN}\n"
            f"{ASSISTANT_PREFIX}")


def render_example(cv_text: str, profile: dict[str, Any]) -> str:
    """One full training text: prompt + compact JSON target + end-of-turn."""
    return render_prompt(cv_text) + render_target(profile)
