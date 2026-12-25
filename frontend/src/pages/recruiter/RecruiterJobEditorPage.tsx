import { useEffect, useState, type KeyboardEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { locationLabels } from "../../utils/workLocations";
import { useJobFilters } from "../../utils/useJobFilters";
import {
  Button,
  Field,
  Hint,
  RecruiterLayout,
  TextInput,
  TextSelect,
  TextTextarea,
  Loading,
} from "../../components/common";
import { jobsApi } from "../../api/client";
import { useToast } from "../../context/ToastContext";

const LEVELS = [
  "Intern",
  "Fresher",
  "Junior",
  "Middle",
  "Senior",
  "Lead",
  "Manager",
] as const;

const WORK_TYPES = [
  { value: "Hybrid", label: "Hybrid" },
  { value: "Tại văn phòng", label: "Onsite (Tại văn phòng)" },
  { value: "Remote", label: "Remote" },
] as const;

/** Giới hạn số câu của một phiên phỏng vấn (khớp backend). */
const MAX_INTERVIEW_QUESTIONS = 12;

/** Form nhập lương theo triệu, API và DB dùng đồng. */
const VND_PER_MILLION = 1_000_000;

export function RecruiterJobEditorPage() {
  const { id } = useParams<{ id?: string }>();
  const numericId = id ? Number(id) : null;
  const isEdit = Boolean(numericId && Number.isFinite(numericId));
  const { toast } = useToast();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(isEdit);
  const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [level, setLevel] = useState<string>("Junior");
  const [minYears, setMinYears] = useState(0);
  const [workType, setWorkType] = useState<string>("Hybrid");
  const [city, setCity] = useState<string>("TP. Hồ Chí Minh");
  const cities = locationLabels(useJobFilters(), [city]);
  const [location, setLocation] = useState("");

  const [salaryInput, setSalaryInput] = useState("");
  const [salaryMin, setSalaryMin] = useState("");
  const [salaryMax, setSalaryMax] = useState("");
  const [negotiable, setNegotiable] = useState(false);

  const [headcount, setHeadcount] = useState("1");
  const [deadline, setDeadline] = useState("");
  const [defaultInterviewQuestions, setDefaultInterviewQuestions] = useState(5);
  const [hot, setHot] = useState(false);
  const [benefits, setBenefits] = useState("");

  const [description, setDescription] = useState("");
  const [requirements, setRequirements] = useState("");
  const [responsibilities, setResponsibilities] = useState("");

  const [requiredSkills, setRequiredSkills] = useState<string[]>([]);
  const [requiredSkillDraft, setRequiredSkillDraft] = useState("");
  const [preferredSkills, setPreferredSkills] = useState<string[]>([]);
  const [preferredSkillDraft, setPreferredSkillDraft] = useState("");

  useEffect(() => {
    if (!isEdit || !numericId) return;
    setLoading(true);
    jobsApi
      .mineById(numericId)
      .then((dto) => {
        setTitle(dto.title ?? "");
        setLevel(dto.level || "Junior");
        setMinYears(dto.minYears ?? 0);
        setWorkType(dto.workType || "Hybrid");
        // Giữ nguyên địa điểm của tin cũ khi danh mục chưa tải xong.
        setCity(dto.city ?? "");
        setLocation(dto.location ?? "");
        setNegotiable(dto.salaryText === "Thoả thuận");
        setSalaryInput(dto.salaryText && dto.salaryText !== "Thoả thuận" ? dto.salaryText : "");
        setSalaryMin(dto.salaryMin != null ? String(dto.salaryMin / VND_PER_MILLION) : "");
        setSalaryMax(dto.salaryMax != null ? String(dto.salaryMax / VND_PER_MILLION) : "");
        setHeadcount(dto.headcount != null ? String(dto.headcount) : "1");
        setDeadline(dto.deadline ? dto.deadline.slice(0, 10) : "");
        setDefaultInterviewQuestions(Math.min(dto.defaultInterviewQuestions ?? 5, MAX_INTERVIEW_QUESTIONS));
        setHot(Boolean(dto.hot));
        setBenefits(dto.benefits ?? "");
        setDescription(dto.description ?? "");
        setRequirements(dto.requirements ?? "");
        setResponsibilities(dto.responsibilities ?? "");
        setRequiredSkills(dto.requiredSkills ?? []);
        setPreferredSkills(dto.preferredSkills ?? []);
      })
      .catch((e) => toast(e instanceof Error ? e.message : "Không tải được thông tin tin tuyển dụng"))
      .finally(() => setLoading(false));
  }, [isEdit, numericId, toast]);

  const salaryText = negotiable ? "Thoả thuận" : salaryInput;

  const hasRequiredFields = Boolean(
    title.trim() &&
      level &&
      workType &&
      city &&
      description.trim() &&
      requirements.trim() &&
      requiredSkills.length > 0
  );
  const hasThreeSkills = requiredSkills.length >= 3;
  const hasDetailedDescription = description.trim().length > 300;

  function addTag(
    raw: string,
    list: string[],
    setList: (next: string[]) => void,
    setDraft: (next: string) => void
  ) {
    const clean = raw.trim();
    if (!clean) return;
    if (!list.some((s) => s.toLowerCase() === clean.toLowerCase())) {
      setList([...list, clean]);
    }
    setDraft("");
  }

  function handleTagKeyDown(
    e: KeyboardEvent<HTMLInputElement>,
    draft: string,
    list: string[],
    setList: (next: string[]) => void,
    setDraft: (next: string) => void
  ) {
    if (e.key === "Enter") {
      e.preventDefault();
      addTag(draft, list, setList, setDraft);
    }
  }

  async function submit(status: "DRAFT" | "PUBLISHED") {
    const cleanTitle = title.trim();
    if (!cleanTitle) {
      toast("Vui lòng nhập tiêu đề tin tuyển dụng.");
      return;
    }
    if (status === "PUBLISHED" && !hasRequiredFields) {
      toast(
        "Vui lòng điền đủ tiêu đề, mô tả, yêu cầu và ít nhất 1 kỹ năng bắt buộc."
      );
      return;
    }

    const parsedMin = salaryMin.trim() ? Number(salaryMin) : null;
    const parsedMax = salaryMax.trim() ? Number(salaryMax) : null;
    const parsedHeadcount = headcount.trim() ? Number(headcount) : null;
    if (!negotiable && parsedMin != null && parsedMax != null && parsedMin > parsedMax) {
      toast("Lương tối thiểu không được lớn hơn lương tối đa.");
      return;
    }
    if (parsedHeadcount != null && parsedHeadcount < 1) {
      toast("Số lượng cần tuyển phải từ 1 trở lên.");
      return;
    }
    if (status === "PUBLISHED" && deadline && new Date(`${deadline}T23:59:59`).getTime() <= Date.now()) {
      toast("Hạn nộp hồ sơ phải ở tương lai.");
      return;
    }

    setBusy(true);
    const payload = {
      title: cleanTitle,
      description: description.trim() || cleanTitle,
      location: location.trim(),
      city,
      workType,
      level,
      minYears,
      salaryText: salaryText.trim(),
      salaryMin: !negotiable && parsedMin != null && Number.isFinite(parsedMin) ? Math.round(parsedMin * VND_PER_MILLION) : null,
      salaryMax: !negotiable && parsedMax != null && Number.isFinite(parsedMax) ? Math.round(parsedMax * VND_PER_MILLION) : null,
      currency: "VND",
      headcount: parsedHeadcount != null && Number.isFinite(parsedHeadcount) ? parsedHeadcount : null,
      deadline: deadline ? `${deadline}T23:59:59` : null,
      defaultInterviewQuestions,
      hot,
      benefits: benefits.trim(),
      status,
      requiredSkills,
      preferredSkills,
      requirements: requirements.trim(),
      responsibilities: responsibilities.trim(),
    };
    try {
      if (isEdit && numericId) {
        await jobsApi.update(numericId, payload);
        toast(status === "DRAFT" ? "Đã cập nhật tin nháp" : "Đã cập nhật tin tuyển dụng");
      } else {
        await jobsApi.create(payload);
        toast(status === "DRAFT" ? "Đã lưu tin nháp" : "Đã đăng tin tuyển dụng");
      }
      navigate("/recruiter/jobs");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Lưu tin thất bại");
    } finally {
      setBusy(false);
    }
  }

  return (
    <RecruiterLayout active="jobs">
      <div className="page-head">
        <div>
          <nav
            className="small muted row"
            style={{ gap: 6 }}
            aria-label="Breadcrumb"
          >
            <Link to="/recruiter/jobs">Tin tuyển dụng</Link>
            <span aria-hidden="true">/</span>
            <span style={{ color: "var(--ink)" }}>{isEdit ? "Chỉnh sửa tin" : "Đăng tin mới"}</span>
          </nav>
          <div className="row" style={{ marginTop: 6 }}>
            <h1 style={{ fontSize: 30 }}>
              {title.trim() || (isEdit ? "Chỉnh sửa tin tuyển dụng" : "Đăng tin mới")}
            </h1>
          </div>
        </div>
        <div className="row">
          <Button
            variant="ghost"
            disabled={busy || loading}
            onClick={() => void submit("DRAFT")}
          >
            {busy ? "Đang lưu…" : "Lưu nháp"}
          </Button>
          <Button
            variant="primary"
            disabled={busy || loading}
            onClick={() => void submit("PUBLISHED")}
          >
            {busy ? "Đang đăng…" : isEdit ? "Lưu & Đăng tin" : "Đăng tin"}
          </Button>
        </div>
      </div>

      {loading ? (
        <Loading label="Đang tải thông tin tin tuyển dụng…" />
      ) : null}

      <div
        style={{
          display: "flex",
          gap: 24,
          flexWrap: "wrap",
          alignItems: "flex-start",
        }}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void submit("PUBLISHED");
          }}
          style={{
            flex: "999 1 560px",
            minWidth: 0,
            display: "flex",
            flexDirection: "column",
            gap: 18,
          }}
        >
          <section className="card stack" style={{ gap: 16, padding: 26 }}>
            <h3 style={{ fontSize: 18 }}>Thông tin chung</h3>
            <div className="form-grid">
              <Field
                label="Tiêu đề tin *"
                htmlFor="job-title"
                className="span2"
              >
                <TextInput
                  id="job-title"
                  maxLength={255}
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Ví dụ: Senior Java Backend Engineer (Spring Boot)"
                />
              </Field>

              <Field label="Cấp bậc *" htmlFor="job-level">
                <TextSelect
                  id="job-level"
                  value={level}
                  onChange={(e) => setLevel(e.target.value)}
                >
                  {LEVELS.map((lv) => (
                    <option key={lv} value={lv}>
                      {lv}
                    </option>
                  ))}
                </TextSelect>
              </Field>

              <Field label="Kinh nghiệm tối thiểu" htmlFor="job-min-years">
                <TextSelect id="job-min-years" value={String(minYears)} onChange={(e) => setMinYears(Number(e.target.value))}>
                  <option value="0">Không yêu cầu</option>
                  {[1, 2, 3, 4, 5].map((y) => <option key={y} value={y}>{y} năm</option>)}
                </TextSelect>
              </Field>

              <Field label="Hình thức làm việc *" htmlFor="job-work-type">
                <TextSelect
                  id="job-work-type"
                  value={workType}
                  onChange={(e) => setWorkType(e.target.value)}
                >
                  {WORK_TYPES.map((w) => (
                    <option key={w.value} value={w.value}>
                      {w.label}
                    </option>
                  ))}
                </TextSelect>
              </Field>

              <Field label="Tỉnh, thành phố *" htmlFor="job-city">
                <TextSelect
                  id="job-city"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                >
                  {city === "" ? <option value="" disabled>Chọn thành phố</option> : null}
                  {cities.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </TextSelect>
              </Field>

              <Field label="Địa chỉ làm việc" htmlFor="job-location">
                <TextInput
                  id="job-location"
                  maxLength={255}
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="Số nhà, đường, quận"
                />
              </Field>

              <Field label="Số lượng cần tuyển" htmlFor="job-headcount">
                <TextInput
                  id="job-headcount"
                  type="number"
                  min={1}
                  max={500}
                  value={headcount}
                  onChange={(e) => setHeadcount(e.target.value)}
                />
              </Field>

              <Field label="Hạn nộp hồ sơ" htmlFor="job-deadline">
                <TextInput
                  id="job-deadline"
                  type="date"
                  value={deadline}
                  onChange={(e) => setDeadline(e.target.value)}
                />
              </Field>

              <Field label="Số câu phỏng vấn AI mặc định" htmlFor="job-questions-count">
                <TextInput
                  id="job-questions-count"
                  type="number"
                  min={1}
                  max={MAX_INTERVIEW_QUESTIONS}
                  value={defaultInterviewQuestions}
                  onChange={(e) => setDefaultInterviewQuestions(
                    Math.min(MAX_INTERVIEW_QUESTIONS, Math.max(1, Number(e.target.value) || 5)))}
                />
              </Field>
            </div>
            <label className="check">
              <input
                type="checkbox"
                checked={hot}
                onChange={(e) => setHot(e.target.checked)}
              />
              Đánh dấu tin nổi bật (HOT)
            </label>
          </section>

          <section className="card stack" style={{ gap: 16, padding: 26 }}>
            <h3 style={{ fontSize: 18 }}>Mức lương</h3>
            <div className="form-grid">
              <Field
                label="Hiển thị mức lương"
                htmlFor="job-salary"
                className="span2"
              >
                <TextInput
                  id="job-salary"
                  value={salaryText}
                  disabled={negotiable}
                  onChange={(e) => setSalaryInput(e.target.value)}
                  placeholder="Ví dụ: 25 – 40 triệu VND"
                />
              </Field>
              <Field label="Lương tối thiểu (triệu VND)" htmlFor="job-salary-min">
                <TextInput
                  id="job-salary-min"
                  type="number"
                  min={0}
                  step="0.5"
                  disabled={negotiable}
                  value={salaryMin}
                  onChange={(e) => setSalaryMin(e.target.value)}
                  placeholder="Ví dụ: 25"
                />
              </Field>
              <Field label="Lương tối đa (triệu VND)" htmlFor="job-salary-max">
                <TextInput
                  id="job-salary-max"
                  type="number"
                  min={0}
                  step="0.5"
                  disabled={negotiable}
                  value={salaryMax}
                  onChange={(e) => setSalaryMax(e.target.value)}
                  placeholder="Ví dụ: 40"
                />
              </Field>
              <label className="check span2">
                <input
                  type="checkbox"
                  checked={negotiable}
                  onChange={(e) => setNegotiable(e.target.checked)}
                />
                Thoả thuận
              </label>
            </div>
          </section>

          <section className="card stack" style={{ gap: 16, padding: 26 }}>
            <h3 style={{ fontSize: 18 }}>Nội dung</h3>

            <Field label="Mô tả công việc *" htmlFor="job-description">
              <TextTextarea
                id="job-description"
                maxLength={20000}
                required
                style={{ minHeight: 140 }}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Giới thiệu vị trí, bối cảnh đội ngũ và sản phẩm đang phát triển"
              />
              <Hint>Dùng để giới thiệu và tìm ứng viên phù hợp. Hệ thống chỉ đối chiếu với CV từng dòng ở Yêu cầu và Trách nhiệm, nên hãy ghi việc cụ thể ở hai ô đó.</Hint>
            </Field>

            <Field label="Yêu cầu *" htmlFor="job-requirements">
              <TextTextarea
                id="job-requirements"
                maxLength={20000}
                required
                style={{ minHeight: 120 }}
                value={requirements}
                onChange={(e) => setRequirements(e.target.value)}
                placeholder={"Ít nhất 2 năm kinh nghiệm Java\nHiểu biết về Docker, SQL"}
              />
              <Hint>Mỗi dòng một ý giúp ghép hồ sơ chính xác hơn.</Hint>
            </Field>

            <Field label="Trách nhiệm" htmlFor="job-responsibilities">
              <TextTextarea
                id="job-responsibilities"
                maxLength={20000}
                style={{ minHeight: 110 }}
                value={responsibilities}
                onChange={(e) => setResponsibilities(e.target.value)}
                placeholder={"Thiết kế và phát triển REST API\nReview code cùng đội ngũ"}
              />
              <Hint>Mỗi dòng một trách nhiệm. Mỗi dòng được đối chiếu với CV và hiện trong phần giải thích cho ứng viên.</Hint>
            </Field>

            <Field label="Phúc lợi & đãi ngộ" htmlFor="job-benefits">
              <TextTextarea
                id="job-benefits"
                maxLength={20000}
                style={{ minHeight: 90 }}
                value={benefits}
                onChange={(e) => setBenefits(e.target.value)}
                placeholder={"Thưởng tháng 13, bảo hiểm sức khoẻ\nLàm việc hybrid 2 ngày/tuần"}
              />
            </Field>

            <Field label="Kỹ năng bắt buộc *" htmlFor="job-req-skill">
              <div className="row" style={{ gap: 6 }}>
                {requiredSkills.map((skill) => (
                  <span key={skill} className="tag tag-on">
                    {skill}
                    <button
                      type="button"
                      aria-label={`Xoá kỹ năng bắt buộc ${skill}`}
                      onClick={() =>
                        setRequiredSkills(
                          requiredSkills.filter((s) => s !== skill)
                        )
                      }
                      style={{
                        background: "none",
                        border: 0,
                        padding: "0 0 0 6px",
                        cursor: "pointer",
                        color: "inherit",
                        fontWeight: 700,
                        lineHeight: 1,
                      }}
                    >
                      ×
                    </button>
                  </span>
                ))}
                <input
                  id="job-req-skill"
                  maxLength={120}
                  className="input"
                  value={requiredSkillDraft}
                  onChange={(e) => setRequiredSkillDraft(e.target.value)}
                  onKeyDown={(e) =>
                    handleTagKeyDown(
                      e,
                      requiredSkillDraft,
                      requiredSkills,
                      setRequiredSkills,
                      setRequiredSkillDraft
                    )
                  }
                  placeholder="Thêm kỹ năng rồi nhấn Enter…"
                  style={{ width: 220, height: 32 }}
                />
              </div>
              <Hint>
                Nhấn Enter để thêm kỹ năng. Dùng cho matching và chọn câu hỏi
                phỏng vấn.
              </Hint>
            </Field>

            <Field label="Kỹ năng ưu tiên" htmlFor="job-pref-skill">
              <div className="row" style={{ gap: 6 }}>
                {preferredSkills.map((skill) => (
                  <span key={skill} className="tag">
                    {skill}
                    <button
                      type="button"
                      aria-label={`Xoá kỹ năng ưu tiên ${skill}`}
                      onClick={() =>
                        setPreferredSkills(
                          preferredSkills.filter((s) => s !== skill)
                        )
                      }
                      style={{
                        background: "none",
                        border: 0,
                        padding: "0 0 0 6px",
                        cursor: "pointer",
                        color: "inherit",
                        fontWeight: 700,
                        lineHeight: 1,
                      }}
                    >
                      ×
                    </button>
                  </span>
                ))}
                <input
                  id="job-pref-skill"
                  maxLength={120}
                  className="input"
                  value={preferredSkillDraft}
                  onChange={(e) => setPreferredSkillDraft(e.target.value)}
                  onKeyDown={(e) =>
                    handleTagKeyDown(
                      e,
                      preferredSkillDraft,
                      preferredSkills,
                      setPreferredSkills,
                      setPreferredSkillDraft
                    )
                  }
                  placeholder="Thêm kỹ năng ưu tiên rồi nhấn Enter…"
                  style={{ width: 240, height: 32 }}
                />
              </div>
            </Field>
          </section>
        </form>

        <aside
          style={{
            flex: "1 1 300px",
            maxWidth: 360,
            display: "flex",
            flexDirection: "column",
            gap: 16,
          }}
        >
          <section className="card stack" style={{ gap: 8 }}>
            <h4>Kiểm tra trước khi đăng</h4>
            <p
              className="small"
              style={{
                color: hasRequiredFields ? "var(--ok)" : "var(--warn)",
              }}
            >
              {hasRequiredFields ? "✓" : "!"} Đủ trường bắt buộc
            </p>
            <p
              className="small"
              style={{
                color: hasThreeSkills ? "var(--ok)" : "var(--warn)",
              }}
            >
              {hasThreeSkills ? "✓" : "!"} Có ít nhất 3 kỹ năng bắt buộc (
              {requiredSkills.length}/3)
            </p>
            <p
              className="small"
              style={{
                color: hasDetailedDescription ? "var(--ok)" : "var(--warn)",
              }}
            >
              {hasDetailedDescription
                ? "✓ Mô tả chi tiết (> 300 ký tự)"
                : `! Mô tả ngắn, nên trên 300 ký tự (${description.trim().length}/300)`}
            </p>
          </section>
        </aside>
      </div>
    </RecruiterLayout>
  );
}
