"""Các mẫu chữ (regex) dùng khi tách tiêu chí JD ở bước 7.

Hầu hết mẫu chạy trên chữ đã bỏ dấu (`fold`), nên viết không dấu: "uu tien" khớp cả "ưu tiên" lẫn "uu tien".
Mỗi mẫu có một dòng giải thích và ví dụ câu khớp.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from cvmatch.shared.text_tools.education_and_languages import CERT_WORD
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics
from cvmatch.shared.text_tools.pattern_lists import PatternList, read_pattern_file

# ---------------------------------------------------------------- bắt buộc hay ưu tiên

# Dấu hiệu "ưu tiên / lợi thế": "ưu tiên có AWS", "là một lợi thế", "nice to have", "a plus"
PREFERRED_WORDS = (r"uu tien|la (?:mot |1 )?loi the|nice[ -]to[ -]have|preferred|preferably|"
                   r"a plus|(?:a |an )(?:distinct |strong )?advantage|bonus")
PREFERRED = re.compile(rf"\b(?:{PREFERRED_WORDS})\b")
PREFERRED_CLAUSE = re.compile(r"[,;.]\s*(?=(?:ưu tiên|uu tien|preferably)\b|preferred\s*:)", re.I)
# Tiền tố "Ưu tiên:" ở đầu dòng (bỏ đi trước khi đọc nội dung)
PREFERRED_PREFIX = re.compile(rf"^(?:{PREFERRED_WORDS}|ưu tiên|là (?:một )?lợi thế)\s*:\s*", re.I)
# Dòng tiêu đề nhóm ưu tiên: "Preferred qualifications", "Ưu tiên"
PREFERRED_HEADER = re.compile(rf"(?:{PREFERRED_WORDS})(?: (?:qualifications|skills|experience))?|strong advantages")
# Dòng tiêu đề nhóm bắt buộc: "Requirements", "Yêu cầu công việc", "Trách nhiệm chính"
REQUIRED_HEADER = re.compile(
    r"(?:(?:key |main |job |core )?responsibilities|duties|(?:minimum |mandatory |job )?requirements|"
    r"(?:required )?qualifications|must[ -]have(?: skills)?|required(?: skills)?|"
    r"(?:mo ta|yeu cau) cong viec|trach nhiem(?: chinh)?|nhiem vu(?: chinh)?|yeu cau|bat buoc)"
)
# Dòng tiêu đề của phần KHÔNG phải yêu cầu (giới thiệu công ty, phúc lợi, cách ứng tuyển): bỏ cả phần phía sau
SKIP_HEADER = re.compile(
    r"about (?:the company|us)|company (?:overview|profile|introduction)|benefits|perks|what we offer|how to apply|"
    r"application instructions|quyen loi(?: ung vien)?|phuc loi|gioi thieu(?: (?:ve )?cong ty)?|"
    r"cach ung tuyen|ho so ung tuyen|thong tin (?:khac|ung tuyen)"
)

# ---------------------------------------------------------------- tách câu trách nhiệm

# Chỗ có thể tách một câu dài thành nhiều trách nhiệm: dấu phẩy / chấm phẩy, "và", "and"
CLAUSE_SEPARATOR = re.compile(r"[,;]\s*(?:(?:và|and)\s+)?|\s+(?:và|and)\s+", re.I)
FOLLOW_UP = re.compile(r"^follow up\b", re.I)
# "tham gia thiết kế", "be involved in designing" ở cuối đoạn: động từ còn thiếu đối tượng, đối tượng nằm ở phần sau
SHARED_VERB = re.compile(r"\b(?:tham gia(?: vao)?|(?:involved|participate|assist) in)\s+(\S+(?:\s+\S+)?)$")

# ---------------------------------------------------------------- nhóm kỹ năng

# Dấu ngăn các kỹ năng trong một dòng: , ; / | và, hoặc, or
SKILL_SEPARATOR = re.compile(r"[,;/|]|\b(?:và|and|hoặc(?: là)?|hay|or)\b", re.I)
# Phần dẫn trước tên kỹ năng: "Thành thạo ...", "Có kinh nghiệm với ...", "Good knowledge of ..."
SKILL_INTRO = re.compile(
    r"^(?:(?:ưu tiên (?:ứng viên )?|bắt buộc |có |good |basic |working |strong |practical |hands-on )*"
    r"(?:có thể đọc truy vấn|hiểu biết|nắm vững|kiến thức|kinh nghiệm|thành thạo|sử dụng|biết|quen|"
    r"knowledge|experience|proficien(?:cy|t)|familiar(?:ity)?|comfortable)"
    r"(?:\s+(?:với|về|dùng|được|cơ bản|sử dụng|thành thạo|công cụ(?: kiểm tra)?|browser|"
    r"in|with|of|using|either|using))*\s+)", re.I
)
# Phần đuôi sau tên kỹ năng: "(là một lợi thế)", "is preferred", "a plus"
SKILL_SUFFIX = re.compile(
    r"\s+\(?(?:là (?:một )?lợi thế|(?:is )?(?:preferred|a plus|(?:a )?bonus|nice to have)|"
    r"(?:is )?an (?:distinct |strong )?advantage|server administration)\)?\.?$", re.I
)
# Chuỗi trông như tên công nghệ viết bằng chữ Latin (1-4 từ, có thể có . + # & / -): "Node.js", "CI/CD", "Unity 3D"
RAW_SKILL = re.compile(r"(?=[.A-Za-z0-9+#&/ -]*[A-Za-z])\.?[A-Za-z0-9][A-Za-z0-9.+#&-]*"
                       r"(?:[/ ]+[A-Za-z0-9][A-Za-z0-9.+#&-]*){0,3}")
# Chữ Latin nhưng không phải tên công nghệ: điểm học tập ("GPA cao", "CPA 3.2") là yêu cầu học vấn, không thành kỹ năng
NOT_A_SKILL = re.compile(r"^(?:gpa|cpa)\b", re.I)

# ---------------------------------------------------------------- dòng mô tả hoạt động

# Dòng nói về việc đã làm: "Có kinh nghiệm xây dựng...", "đã từng...", "experience building..."
ACTIVITY = re.compile(
    r"^(?:(?:bat buoc|required|uu tien|ung vien|nguoi|co|phai|da|tung|hands-on|thuc te|thuc hanh)\s+)*"
    r"(?:kinh nghiem|experience|tung)\b|\b(?:da tung|nguoi tung|experience (?:in )?\w+ing)\b"
)
# Phần dẫn đầu dòng hoạt động, bỏ đi để lấy động từ chính
ACTIVITY_LEAD = re.compile(
    r"^(?:(?:uu tien|bat buoc|ung vien|nguoi|co|phai|da|tung|lam|kinh nghiem|thuc te|thuc hanh|truc tiep|"
    r"hands-on|experience|with|in|of)\s+)+"
)
# Động từ tiếng Anh dạng -ing ở đầu: "building", "designing", "testing"
GERUND = re.compile(r"^(?:build|develop|design|operat|test|analy[sz]|implement|maintain|monitor|"
                    r"deliver|manag|deploy|integrat|automat|writ|process|debugg|optim[io]z|troubleshoot)ing\s+")

# ---------------------------------------------------------------- học vấn, chứng chỉ, lĩnh vực

EDUCATION = re.compile(r"\b(?:tot nghiep|bang cap|degrees?|graduat(?:ed|es|ion))\b")
RELATED_MAJOR = re.compile(r"\b(?:nganh (?:\w+ )?lien quan|related (?:\w+ )?(?:field|degree|major|discipline|area)s?)\b")
# "hoặc kinh nghiệm tương đương": bằng cấp có thể thay bằng số năm kinh nghiệm
EQUIVALENT = re.compile(r"\b(?:kinh nghiem (?:\w+ ){0,3}tuong duong|equivalent (?:\w+ ){0,2}experience|"
                        r"experience equivalent)\b")
# "tương đương" không nói rõ cái gì: sau tên ngành là ngành gần ("CNTT hoặc tương đương"), không nêu ngành thì hiểu như trên
SIMILAR = re.compile(r"\b(?:tuong duong|equivalent)\b")
CERTIFICATE = re.compile(rf"\b(?:{CERT_WORD})\b")
# "kinh nghiệm trong lĩnh vực ...", "experience in ..."
DOMAIN_DIRECT = re.compile(r"\b(?:kinh nghiem|experience)\s+(?:(?:trong|ve|in|with|the|lam viec)\s+)*")
# Sự quan tâm gắn trực tiếp với miền, kể cả khi vế trước nói về kinh nghiệm khác.
DOMAIN_INTEREST = re.compile(r"\b(?:quan tam(?: den)?|yeu thich|interested in)\b[^,;.]*?\b(?:linh vuc|domain|industry)\b[^,;.]*")

# ---------------------------------------------------------------- số năm kinh nghiệm

# "kinh nghiệm ở vị trí Backend", "experience in a Backend role" -> nhóm (1) hoặc (2) là tên vai trò
ROLE_TENURE = re.compile(
    r"(?:kinh nghi[ệe]m\s+)?(?:[ởo]\s+)?(?:vai tr[òo]|v[ịi] tr[íi])\s+(.+)"
    r"|(?:of\s+)?experience\s+in\s+(?:(?:an?|the)\s+)?(.+?)\s+(?:role|position)", re.I
)
# Phần dẫn sau số năm, bỏ đi để lấy tên kỹ năng / lĩnh vực: "3 năm | kinh nghiệm làm việc với | Java"
TENURE_INTRO = re.compile(
    r"^(?:(?:of|professional|commercial|working|work|relevant|hands-on|experience|with|in|using|"
    r"kinh nghiem|lam viec|thuc te|voi|ve|su dung|dung|quan tri|trong)\b[ :,-]*)+"
)
# "Java trong ngân hàng": phần sau "trong / tại / in / at" là bối cảnh, không thuộc tên kỹ năng
CONTEXT_SUFFIX = re.compile(r"\s+(?:trong|tai|in|at)\s+")
# Dấu hiệu "số năm đúng nghề" (chứ không phải tổng số năm đi làm).
# "làm việc" KHÔNG phải dấu hiệu: "2 năm kinh nghiệm làm việc trở lên" là tổng số năm.
ROLE_CUE = re.compile(r"\b(?:lien quan|vi tri|vai tro|tuong duong|relevant|similar (?:role|position)|"
                      r"as (?:a|an)|software (?:development|engineering))\b")
# Dòng nói KHÔNG cần kinh nghiệm: không phải yêu cầu tối thiểu
NO_TENURE = re.compile(
    r"\b(?:khong (?:yeu cau|can|bat buoc|doi hoi)(?: co)? kinh nghiem|chua can (?:co )?kinh nghiem|"
    r"no (?:prior |previous |work )?experience(?: is)? (?:required|needed|necessary)|experience (?:is )?not required)\b")
# Chỉ nêu mức trên ("dưới 1 năm", "up to 2 years"): không phải mức tối thiểu
UPPER_BOUND = re.compile(r"\b(?:duoi|khong qua|toi da|under|less than|fewer than|up to|at most)\s+$")
TAIL_SUFFIX = re.compile(r"\s*\b(?:tro len|tro di|hoac hon|or more|or above|and above)\s*$")
OR_WORD = re.compile(r"\b(?:or|hoac|hay)\b|/")
# "làm việc với Database", "working with Shader": dùng công cụ / khái niệm -> vẫn là số năm theo kỹ năng
USES_TOOL = re.compile(r"^(?:(?:of|kinh nghiem|experience|lam viec|working|work)\s+)*(?:voi|with|using|su dung)\b")

# Tiền tố mã tiêu chí theo loại: T = chức danh, R01 = trách nhiệm thứ nhất, S02 = nhóm kỹ năng thứ hai...
CRITERION_ID_PREFIX = {"title_level": "T", "experience_total": "XT", "responsibility": "R", "skill_group": "S",
                       "experience_relevant": "XR", "skill_duration": "XS", "context_duration": "XC", "domain": "D",
                       "education": "E", "certification": "C", "language": "L"}


def fold(text: str) -> str:
    """Chữ thường, chuẩn hoá, bỏ dấu: dạng để so với các mẫu ở trên."""
    return strip_diacritics(normalize(text))


@lru_cache(maxsize=16)
def noise_patterns(path: Path | None) -> PatternList:
    """Danh sách câu quảng cáo / câu thừa của JD (config/patterns/jd_noise.txt)."""
    return PatternList(read_pattern_file(path) if path else [])
