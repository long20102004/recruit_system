# API, class, hàm và code chính của 4 luồng

Phạm vi: finetune mô hình, trích xuất CV, ứng viên nộp CV, phân quyền. Code trích nguyên văn từ nhánh `dev_hocnv` ngày 20/12/2026. Dòng `// ...` hoặc `# ...` đứng riêng là chỗ đã lược bớt; một số đoạn chỉ lấy phần giữa của hàm nên có thể thiếu dấu ngoặc đóng.

Câu hỏi phản biện nằm ở [on-tap-bao-ve-module1-nop-cv-phan-quyen.md](on-tap-bao-ve-module1-nop-cv-phan-quyen.md).

**Mục lục**

1. [Danh sách API](#1-danh-sách-api)
2. [Finetune mô hình](#2-finetune-mô-hình)
3. [Trích xuất thông tin CV](#3-trích-xuất-thông-tin-cv)
4. [Ứng viên nộp CV](#4-ứng-viên-nộp-cv)
5. [Phân quyền](#5-phân-quyền)
6. [Bảng nhớ nhanh](#6-bảng-nhớ-nhanh)

---

## 1. Danh sách API

Trình duyệt gọi vào **API Gateway** (cổng 8080). Gateway chuyển theo đường dẫn:

| Đường dẫn | Dịch vụ | Cổng |
|---|---|---|
| `/api/auth/**`, `/api/company/**`, `/api/admin/users/**`, `/api/admin/rbac/**` | identity-service | 8081 |
| `/api/cvs/**`, `/api/applications/**`, `/api/cv-imports/**`, `/api/cv-templates/**` | recruitment-service | 8082 |

Dịch vụ AI và các API `/internal/**` không đi qua gateway.

Quyền ghi dạng `MÀN_HÌNH:HÀNH_ĐỘNG`. Tiền tố: `CAN_` ứng viên, `COM_` công ty, `SYS_` quản trị hệ thống.

### 1.1. Đăng nhập (`AuthController`)

| API | Hàm | Chức năng | Cần đăng nhập |
|---|---|---|---|
| `POST /api/auth/login` | `login` | Đăng nhập, trả token và thông tin người dùng | Không |
| `POST /api/auth/google` | `google` | Đăng nhập bằng Google | Không |
| `POST /api/auth/register` | `register` | Đăng ký ứng viên | Không |
| `POST /api/auth/register-recruiter` | `registerRecruiter` | Đăng ký nhà tuyển dụng | Không |
| `POST /api/auth/verify-email` | `verifyEmail` | Xác thực email | Không |
| `POST /api/auth/resend-verification` | `resendVerification` | Gửi lại email xác thực | Không |
| `POST /api/auth/forgot-password` | `forgotPassword` | Gửi email đặt lại mật khẩu | Không |
| `POST /api/auth/reset-password` | `resetPassword` | Đặt mật khẩu mới | Không |
| `GET /api/auth/me` | `me` | Thông tin và quyền của mình | Có |
| `POST /api/auth/role` | `chooseRole` | Chọn loại tài khoản | Có |
| `POST /api/auth/logout` | `logout` | Thu hồi token | Có |

### 1.2. CV của ứng viên (`CvController`)

| API | Hàm | Chức năng | Quyền |
|---|---|---|---|
| **`POST /api/cvs/documents`** | `uploadNew` | **Tải CV mới và trích xuất** (tối đa 5 CV) | `CAN_CV:EDIT` |
| `POST /api/cvs/documents/{id}/file` | `reupload` | Thay tệp của CV đã có, trích xuất lại | `CAN_CV:EDIT` |
| **`PUT /api/cvs?cvId=`** | `confirm` | **Lưu nội dung ứng viên đã sửa** | `CAN_CV:EDIT` |
| `GET /api/cvs?cvId=` | `mine` | Lấy nội dung CV (không truyền `cvId` thì lấy CV chính) | `CAN_CV:VIEW` |
| `GET /api/cvs/documents` | `documents` | Danh sách CV | `CAN_CV:VIEW` hoặc `CAN_APPLICATIONS:EDIT` |
| `POST /api/cvs/documents/blank` | `createBlank` | Tạo CV trống từ mẫu | `CAN_CV:EDIT` |
| `PUT /api/cvs/documents/{id}/template` | `setTemplate` | Đổi mẫu CV | `CAN_CV:EDIT` |
| `POST /api/cvs/preview` | `preview` | Xem trước CV chưa lưu | `CAN_CV:VIEW` |
| `POST /api/cvs/documents/{id}/pdf` | `generatePdf` | Sinh PDF theo mẫu | `CAN_CV:EDIT` |
| `PATCH /api/cvs/documents/{id}` | `rename` | Đổi tên | `CAN_CV:EDIT` |
| `POST /api/cvs/documents/{id}/main` | `setMain` | Đặt làm CV chính | `CAN_CV:EDIT` |
| `DELETE /api/cvs/documents/{id}` | `delete` | Xoá; CV đang gắn với đơn chưa kết thúc thì trả 409 | `CAN_CV:DELETE` |
| `GET /api/cvs/documents/{id}/preview` | `previewDocument` | Ảnh trang đầu | `CAN_CV:VIEW` |
| `GET /api/cvs/documents/{id}/file` | `file` | Link tạm để tải tệp gốc | `CAN_CV:VIEW` |

`POST /api/cvs` và `DELETE /api/cvs` là API cũ, chỉ làm trên CV chính.

### 1.3. Dịch vụ AI trích xuất (FastAPI, nội bộ)

| API | Hàm | Chức năng |
|---|---|---|
| **`POST /api/v1/extract-cv?include=kg`** | `extract_cv` | Nhận `{"cv_text": "..."}`, trả `{"data": {...}}` |
| `GET /health` | `health` | Mô hình đã nạp chưa, đang dùng mô hình nào |

### 1.4. Đơn ứng tuyển (`ApplicationsController`)

| API | Hàm | Chức năng | Quyền |
|---|---|---|---|
| **`POST /api/applications/jobs/{jobId}`** | `apply` | **Nộp đơn** | `CAN_APPLICATIONS:EDIT` |
| `GET /api/applications/mine` | `myApplications` | Đơn của tôi | `CAN_APPLICATIONS:VIEW` hoặc `CAN_HOME:VIEW` |
| `GET /api/applications/mine/counts` | `myCounts` | Số đơn theo trạng thái | như trên |
| `POST /api/applications/{id}/withdraw` | `withdraw` | Rút đơn | `CAN_APPLICATIONS:DELETE` |
| `GET /api/applications/{id}` | `detail` | Chi tiết đơn (cả hai phía) | `COM_` hoặc `CAN_APPLICATIONS:VIEW` |
| `GET /api/applications/{id}/history` | `history` | Lịch sử trạng thái | như trên |
| `GET /api/applications/{id}/cv-file` | `downloadCvFile` | Tệp CV lúc nộp | như trên |
| `GET /api/applications/recruiter` | `recruiterApplications` | Đơn gửi tới công ty | một trong `COM_APPLICATIONS`, `COM_HOME`, `COM_JOBS`, `COM_INTERVIEW_RESULTS` `:VIEW` |
| **`PATCH /api/applications/{id}/status`** | `updateStatus` | **Đổi trạng thái đơn** | `COM_APPLICATIONS:EDIT` |
| `PATCH /api/applications/bulk-status` | `bulkUpdateStatus` | Đổi trạng thái nhiều đơn | `COM_APPLICATIONS:EDIT` |
| `PUT /api/applications/{id}/note` | `saveNote` | Chấm sao, ghi chú nội bộ | `COM_APPLICATIONS:EDIT` |

Controller còn nhóm `/recruiter/{id}/...` (`review`, `interview`, `matching`, `status`) cho màn chi tiết phía nhà tuyển dụng.

### 1.5. Vai trò và quyền

| API | Controller | Chức năng | Quyền |
|---|---|---|---|
| `GET /api/admin/rbac/roles` | `RbacRoleController` | Danh sách vai trò | `SYS_ROLES:VIEW` |
| `POST /api/admin/rbac/roles` | nt | Tạo vai trò | `SYS_ROLES:EDIT` |
| **`PUT /api/admin/rbac/roles/{id}`** | nt | **Sửa vai trò và ma trận quyền** | `SYS_ROLES:EDIT` |
| `DELETE /api/admin/rbac/roles/{id}` | nt | Xoá vai trò | `SYS_ROLES:DELETE` |
| `GET /api/admin/rbac/roles/{id}/matrix` | nt | Xem ma trận quyền | `SYS_ROLES:VIEW` |
| `GET, POST, PUT, DELETE /api/admin/rbac/screens` | `RbacScreenController` | Quản lý màn hình | `SYS_SCREENS:*` |
| `GET, POST, PUT, DELETE /api/admin/rbac/menus` | `RbacMenuController` | Quản lý menu | `SYS_MENUS:*` |
| **`PUT /api/admin/users/{id}/roles`** | `AdminUserController` | **Gán vai trò cho người dùng** | `SYS_USERS:EDIT` |
| `GET, POST, PUT, DELETE /api/company/roles` | `CompanyRoleController` | Vai trò riêng của công ty | `COM_ROLES:*` |
| `GET /api/company/members` | `CompanyMemberController` | Thành viên công ty | `COM_MEMBERS:VIEW` |
| **`PUT /api/company/members/{userId}/roles`** | nt | **Gán vai trò cho thành viên** | `COM_MEMBERS:EDIT` |

`PUT` và `DELETE` ở các dòng gộp có thêm `/{id}`.

### 1.6. Nhập CV hàng loạt (`CvImportController`, nhà tuyển dụng)

Dùng lại phần trích xuất ở mục 3 nhưng chạy nền.

| API | Chức năng | Quyền |
|---|---|---|
| `POST /api/cv-imports` | Tạo đợt nhập | `COM_CV_IMPORT:EDIT` |
| `POST /api/cv-imports/{id}/files` | Tải từng tệp vào đợt | `COM_CV_IMPORT:EDIT` |
| `GET /api/cv-imports/{id}` | Tiến độ và kết quả | `COM_CV_IMPORT:VIEW` |
| `POST /api/cv-imports/{id}/items/{itemId}/retry` | Chạy lại tệp lỗi | `COM_CV_IMPORT:EDIT` |
| `POST /api/cv-imports/{id}/match` | Ghép CV trong đợt với tin | `COM_CV_IMPORT:EDIT` |

---

## 2. Finetune mô hình

Luồng này **không có API**, chạy bằng dòng lệnh trên máy có GPU.

```
train/dev/test JSONL → load_data → Qwen3-1.7B 4-bit + LoRA → SFTTrainer
   → select_trained_checkpoint → evaluate_model → export_gguf → dịch vụ AI nạp tệp GGUF
```

| Hàm | Tệp | Chức năng |
|---|---|---|
| `render_prompt`, `render_target` | [prompt.py](../ai-service/extraction/app/services/prompt.py) | Tạo lời nhắc và JSON đích |
| `load_data`, `validate_rows` | [train_v7.py](../ai-service/extraction/training/train_v7.py) | Đọc và kiểm tra dữ liệu |
| **`run`** | nt | Điều phối toàn bộ |
| `build_trainer_config` | nt | Tham số huấn luyện |
| `select_trained_checkpoint` | nt | Chọn bản lưu tốt nhất |
| `evaluate_model` | nt | Sinh dự đoán và lập báo cáo |
| `export_gguf` | nt | Xuất tệp chạy thật |
| `score_sample`, `aggregate` | [metrics.py](../ai-service/extraction/eval/metrics.py) | Tính Precision, Recall, F1 |

`train_v7.py` mang tên cũ nhưng được dùng để huấn luyện v9. Repo không có script dựng tập dữ liệu v9; `split_v8.py` và `build_dataset_v8.py` là của v8.

### 2.1. Lời nhắc dùng chung cho huấn luyện và chạy thật

[prompt.py, dòng 14](../ai-service/extraction/app/services/prompt.py#L14)

```py
def render_target(profile: dict[str, Any]) -> str:
    """Compact JSON target in schema key order."""
    ordered = {k: profile[k] for k in TOP_KEYS if k in profile}
    return json.dumps(ordered, ensure_ascii=False, separators=(",", ":")) + END_OF_TURN
# ...
def render_prompt(cv_text: str) -> str:
    """ChatML prompt ending where the model starts writing the JSON."""
    return (f"<|im_start|>system\n{SYSTEM_PROMPT}{END_OF_TURN}\n"
            f"<|im_start|>user\n{cv_text.strip()}{END_OF_TURN}\n"
            f"{ASSISTANT_PREFIX}")
```

Lời nhắc lúc huấn luyện và lúc chạy phải giống hệt nhau. `validate_rows` so từng mẫu với `render_prompt`, lệch là dừng.

### 2.2. Nạp mô hình 4-bit, gắn LoRA

[train_v7.py, dòng 393](../ai-service/extraction/training/train_v7.py#L393)

```py
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=BASE_MODEL, max_seq_length=args.max_len, dtype=None, load_in_4bit=True)
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=32, lora_dropout=0, bias="none", target_modules=TARGET_MODULES,
    use_gradient_checkpointing="unsloth", random_state=42,
)
```

- `load_in_4bit=True`: nén trọng số gốc còn 4 bit để vừa bộ nhớ (QLoRA).
- `r=16`, `lora_alpha=32`: chỉ học phần chỉnh nhỏ, hệ số 32/16 = 2.

### 2.3. Tham số và mất mát chỉ tính trên JSON

[train_v7.py, dòng 146](../ai-service/extraction/training/train_v7.py#L146)

```py
return dict(
    dataset_text_field="text", packing=False, dataset_num_proc=2,
    per_device_train_batch_size=1, gradient_accumulation_steps=8,
    per_device_eval_batch_size=1, num_train_epochs=args.epochs,
    max_steps=10 if args.smoke else -1, learning_rate=args.lr,
    warmup_ratio=0.05, lr_scheduler_type="cosine", weight_decay=0.01, optim="adamw_8bit",
    fp16=not bf16_supported, bf16=bf16_supported, logging_steps=5,
    eval_strategy="steps", eval_steps=10, save_strategy="steps", save_steps=10,
    save_total_limit=None, load_best_model_at_end=True, metric_for_best_model="eval_loss",
    greater_is_better=False, output_dir=str(args.out / "ckpt"), report_to="none",
    seed=42, data_seed=42,
)
# ...
trainer = train_on_responses_only(
    trainer, instruction_part="<|im_start|>user\n",
    response_part="<|im_start|>assistant\n<think>\n\n</think>\n\n",
)
```

Batch 1 và cộng dồn 8 lượt tương đương lô 8 mẫu. `train_on_responses_only` che phần lời nhắc và CV, mô hình chỉ bị chấm trên JSON trả lời.

### 2.4. Chọn bản lưu theo F1

[train_v7.py, dòng 232](../ai-service/extraction/training/train_v7.py#L232)

```py
for checkpoint in candidates:
    load_checkpoint_adapter(trainer.model, checkpoint)
    step = int(Path(checkpoint).name.removeprefix("checkpoint-"))
    # ...
    evaluate_model(trainer.model, tokenizer, [("dev", dev_rows)], out, args.eval_batch)
    f1 = dev_macro_f1(dev_rows, out / "eval_dev/predictions.jsonl")
# ...
chosen = min(results, key=lambda r: (-r["f1"], r["eval_loss"]))
load_checkpoint_adapter(trainer.model, chosen["checkpoint"])
```

F1 cao nhất được chọn, bằng nhau thì lấy mất mát thấp hơn. Cách này chỉ chạy với `--select-by f1`; mặc định là `loss`.

---

## 3. Trích xuất thông tin CV

```
CvController.uploadNew
 → CvServiceImpl.store
    → CvExtractionModule.extract → PdfTextExtractor / DocxTextExtractor
       → POST /api/v1/extract-cv
          → generate_cv_result → extract_json → postprocess → normalize_profile_with_kb
    → lưu R2 + cv_documents + cv_data + outbox_events
 → ứng viên sửa → PUT /api/cvs → CvServiceImpl.confirm
```

| Class.hàm | Tệp | Chức năng |
|---|---|---|
| `CvController` | [CvController.java](../backend/recruitment-service/src/main/java/recruit/demo/controller/CvController.java) | Nhận yêu cầu, kiểm tra quyền |
| **`CvServiceImpl.store`** | [CvServiceImpl.java](../backend/recruitment-service/src/main/java/recruit/demo/service/impl/CvServiceImpl.java) | Trích xuất rồi lưu |
| `CvServiceImpl.confirm` | nt | Lưu bản ứng viên đã sửa |
| `CvExtractionModule.extract` | [CvExtractionModule.java](../backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java) | Đọc chữ, gọi dịch vụ AI |
| `PdfTextExtractor.xyCut` | [PdfTextExtractor.java](../backend/recruitment-service/src/main/java/recruit/demo/extraction/pdf/PdfTextExtractor.java) | Tách cột, giữ thứ tự đọc |
| `CvProfileMapper.fields` | [CvProfileMapper.java](../backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvProfileMapper.java) | JSON → các trường trong `cv_data` |
| **`extract_cv`** | [routes.py](../ai-service/extraction/app/api/routes.py) | API của dịch vụ AI |
| `generate_cv_result` | [generator.py](../ai-service/extraction/app/services/generator.py) | Chạy mô hình |
| `extract_json` | [json_parse.py](../ai-service/extraction/app/utils/json_parse.py) | Đọc, sửa JSON |
| **`postprocess`** | [pipeline.py](../ai-service/extraction/app/postprocess/pipeline.py) | Hậu kiểm |
| `ground_profile` | [grounding.py](../ai-service/extraction/app/postprocess/grounding.py) | Đối chiếu với văn bản CV |
| `find_span` | [text_match.py](../ai-service/extraction/app/postprocess/text_match.py) | Tìm một giá trị trong CV |
| `normalize_profile_with_kb` | [normalize.py](../ai-service/extraction/app/kb/normalize.py) | Chuẩn hoá tên kỹ năng |

### 3.1. Java: trích xuất trước, lưu sau (`store`)

[CvServiceImpl.java, dòng 234](../backend/recruitment-service/src/main/java/recruit/demo/service/impl/CvServiceImpl.java#L234)

```java
private CvUploadResponse store(CandidateProfile candidate, CvDocument doc, MultipartFile file, String title) {
    if (file == null || file.isEmpty()) {
        throw new ApiException(HttpStatus.BAD_REQUEST, "File is required");
    }
    String original = file.getOriginalFilename() != null ? file.getOriginalFilename() : "";
    var type = recruit.demo.service.cv.CvFileType.fromFileName(original)
            .orElseThrow(() -> new ApiException(HttpStatus.BAD_REQUEST, "Chỉ nhận file PDF hoặc DOCX"));

    try {
        // Run inference before committing any file/profile changes. Failure never creates a fake completed CV.
        byte[] bytes = file.getBytes();
        var extracted = extractionModule.extract(bytes, type);

        String previousKey = null;
        if (doc == null) {
            // Khoá sau khi AI chạy xong để không giữ khoá suốt thời gian trích xuất.
            boolean first = lockCvSlot(candidate) == 0;
            doc = cvDocumentRepository.save(CvDocument.builder()
                    .candidateId(candidate.getId()).title(title).main(first).build());
        } else {
            previousKey = value(doc.getId(), FILE_URL);
            touch(doc);
        }
        // Lỗi upload ném ApiException -> transaction rollback, không có CV "có file" giả.
        String key = ObjectKeys.cv(candidate.getId(), doc.getId(), type.getExtension());
        storageService.putPrivate(key, bytes, type.getContentType());
        // ...
        put(doc, PARSING_STATUS, "COMPLETED");
        put(doc, PROFILE_JSON, extracted.toString());
        for (var entry : profileMapper.fields(extracted).entrySet()) {
            if (settingService.cvFields().contains(entry.getKey())) replaceLines(doc, entry.getKey(), entry.getValue());
        }
        if (doc.isMain()) publishChanged(candidate);
```

- AI chạy xong mới ghi dữ liệu, nên AI lỗi thì không có CV dở dang.
- Khoá slot sau khi AI xong, vừa không giữ khoá lâu, vừa chặn hai lần tải cùng lúc vượt 5 CV.

### 3.2. Java: đọc chữ và gọi AI (`CvExtractionModule`)

[CvExtractionModule.java, dòng 93](../backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java#L93)

```java
    String text;
    try {
        text = new PdfTextExtractor().extract(bytes).fullText();
    } catch (IOException | IllegalArgumentException ex) {
        throw new ApiException(HttpStatus.BAD_REQUEST, "Invalid PDF or too many pages");
    }
    if (text == null || text.strip().length() < PdfTextExtractor.MIN_TEXT_CHARS) {
        throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "PDF has no readable text; OCR is required for scanned CVs");
    }
    return text;
// ...
private JsonNode callExtractionApi(String text) {
    var response = http.post(url + "/api/v1/extract-cv?include=kg", Map.of("cv_text", text));
    var data = response.get("data");
    if (data == null || !data.isObject() || data.isEmpty())
        throw new ApiException(HttpStatus.BAD_GATEWAY, "Extraction service returned no profile");
    return data;
}
```

### 3.3. Java: tách hai cột (`xyCut`)

[PdfTextExtractor.java, dòng 291](../backend/recruitment-service/src/main/java/recruit/demo/extraction/pdf/PdfTextExtractor.java#L291)

```java
for (int i = 1; i < byX.size(); i++) {
    float gap = byX.get(i).x0 - end;
    if (gap >= Math.max(6f, 0.8f * glyphHeight) && gap > widest
            && realColumn(byX.subList(0, i), regionWidth)
            && realColumn(byX.subList(i, byX.size()), regionWidth)) {
        widest = gap;
        split = i;
    }
    end = Math.max(end, byX.get(i).x1);
}
if (split >= 0) {
    xyCut(page, byX.subList(0, split), blocks, orderBase);
    xyCut(page, byX.subList(split, byX.size()), blocks, orderBase);
    return;
}
```

Tìm khoảng trắng dọc rộng nhất giữa hai vùng đủ lớn để là cột. Có thì cắt, đọc trái rồi phải; không có thì cắt theo khoảng trắng ngang.

### 3.4. Python: chạy mô hình (`generate_cv_result`)

[generator.py, dòng 40](../ai-service/extraction/app/services/generator.py#L40)

```py
    resp = state.llm(
        prompt=prompt,
        max_tokens=config.MAX_NEW_TOKENS if max_tokens is None else max_tokens,
        temperature=0.0,
        repeat_penalty=1.0,
        stop=["<|im_end|>", "<|endoftext|>", "</think>"],
        stream=True,
    )
# ...
def generate_cv_result(cv_text: str) -> GenerationResult:
    prompt = build_prompt(cv_text)
    start_wait = time.monotonic()
    if not _lock.acquire(timeout=config.QUEUE_WAIT_SECONDS):
        raise ModelBusyError(time.monotonic() - start_wait)

    try:
        n = count_prompt_tokens(prompt)
        context = state.context_tokens or config.CONTEXT_TOKENS
        max_prompt = context - config.MAX_NEW_TOKENS
        if n > max_prompt:
            raise InputTooLongError(n, max_prompt)

        return _generate_llama(
            prompt, continue_output=config.CONTINUATION_ENABLED,
        )
    finally:
        _lock.release()
```

Khoá cho phép mỗi lúc một CV; chờ quá 30 giây (mặc định) thì báo bận. `temperature=0.0` là giải mã tham lam.

### 3.5. Python: hậu kiểm (`postprocess`)

[pipeline.py, dòng 51](../ai-service/extraction/app/postprocess/pipeline.py#L51)

```py
def postprocess(data: Any, cv_text: str) -> tuple[dict, PostprocessStats]:
    stats = PostprocessStats()
    profile = normalize_profile(data, stats)
    profile["skills"] = clean_skill_list(profile["skills"], stats)
    for project in profile.get("personal_projects", []):
        project["tech_stack"] = clean_skill_list(project.get("tech_stack", []), stats)
    profile = ground_profile(profile, cv_text, stats)
    profile = fix_experience(profile, stats)
    profile = fix_date_order(profile, stats)
    profile = cleanup_profile(profile, stats)
    return profile, stats
```

### 3.6. Python: đối chiếu với CV (`ground_profile`, `find_span`)

[grounding.py, dòng 248](../ai-service/extraction/app/postprocess/grounding.py#L248)

```py
span = find_span(company, cv_text, cv_norm=cv_norm, cv_map=cv_map)
if span is None:
    _inc(stats, "experience_removed_ungrounded")
    ungrounded_experiences.append(exp)
    continue

if span != company:
    _inc(stats, "names_snapped")
exp["company"] = span
```

[text_match.py, dòng 150](../ai-service/extraction/app/postprocess/text_match.py#L150)

```py
m = re.search(r"(?<![0-9a-z])" + re.escape(val_norm) + r"(?![0-9a-z])", cv_norm)
if m:
    return _cut(cv_text, cv_map[m.start()], cv_map[m.end() - 1] + 1)

# 2. Short names only match as whole words: no in-word or fuzzy match.
if len(val_norm) < _MIN_PARTIAL_LEN:
    return None
# ...
alignment = partial_ratio_alignment(
    s1=val_norm,
    s2=cv_norm,
    score_cutoff=threshold,
)
if alignment is None or alignment.score < threshold:
    return None
```

Công ty không tìm thấy trong CV thì mục kinh nghiệm đó bị bỏ. Khớp mờ từ 85 điểm thì sửa theo đúng chữ trong CV.

### 3.7. Mã lỗi

| Tình huống | Dịch vụ AI | Ứng viên nhận |
|---|---|---|
| Sai đuôi tệp, tệp hỏng, quá số trang | – | 400 |
| Không có chữ đọc được (bản quét) | – | 422 |
| CV quá dài so với ngữ cảnh mô hình | 413 | 413 |
| Mô hình bận hoặc chưa nạp | 503 | 503 |
| Mô hình trả kết quả rỗng hoặc JSON hỏng | 502 | 502 |

---

## 4. Ứng viên nộp CV

```
ApplyModal → POST /api/applications/jobs/{jobId} → ApplicationServiceImpl.apply
   kiểm tra tin → kiểm tra đã nộp → chọn CV → lưu đơn + bản chụp → lịch sử → outbox
OutboxRelay (mỗi giây) → RabbitMQ → notification-service → nhà tuyển dụng
```

| Class.hàm | Tệp | Chức năng |
|---|---|---|
| `ApplyModal` | [ApplyModal.tsx](../frontend/src/components/common/ApplyModal.tsx) | Chọn CV, viết thư giới thiệu |
| `ApplicationsController.apply` | [ApplicationsController.java](../backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java) | Nhận yêu cầu, kiểm tra quyền |
| **`ApplicationServiceImpl.apply`** | [ApplicationServiceImpl.java](../backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java) | Xử lý nộp đơn |
| `resolveApplyCv`, `snapshotOf`, `currentFileKey` | nt | Chọn CV, chụp nội dung, giữ khoá tệp |
| `transitionStatus`, `withdraw` | nt | Đổi trạng thái, rút đơn |
| `Job.isOpenForApplications` | [Job.java](../backend/recruitment-service/src/main/java/recruit/demo/entity/Job.java) | Tin còn nhận hồ sơ không |
| `OutboxWriter.add` | [OutboxWriter.java](../backend/common/src/main/java/recruit/demo/messaging/OutboxWriter.java) | Ghi sự kiện vào DB |
| `OutboxRelay.relayBatch` | [OutboxRelay.java](../backend/common/src/main/java/recruit/demo/messaging/OutboxRelay.java) | Đẩy sự kiện lên RabbitMQ |

### 4.1. API

[ApplicationsController.java, dòng 24](../backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java#L24)

```java
@PostMapping("/jobs/{jobId}")
@PreAuthorize("hasAuthority('CAN_APPLICATIONS:EDIT')")
public ApplicationResponse apply(@PathVariable Integer jobId,
                                 @RequestBody(required = false) ApplyRequest request) {
    return applicationService.apply(jobId, request);
}
```

Thân yêu cầu (cả hai trường đều tuỳ chọn): `{"cvDocumentId": 12, "coverLetter": "..."}`

### 4.2. Kiểm tra và lưu đơn (`apply`)

[ApplicationServiceImpl.java, dòng 68](../backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java#L68)

```java
public ApplicationResponse apply(Integer jobId, ApplyRequest request) {
    CandidateProfile candidate = requireCandidate();
    Job job = jobRepository.findById(jobId)
            .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
    if (!job.isOpenForApplications()) {
        throw new ApiException(HttpStatus.BAD_REQUEST, "Tin tuyển dụng không còn nhận hồ sơ");
    }
    if (applicationRepository.findByJobIdAndCandidateId(jobId, candidate.getId()).isPresent()) {
        throw alreadyApplied();
    }

    CvDocument cv = resolveApplyCv(candidate, request != null ? request.cvDocumentId() : null);
    JobApplication application = JobApplication.builder()
            .job(job)
            .candidate(candidate)
            .cvId(cv.getId())
            .submittedCv(objectMapper.writeValueAsString(snapshotOf(cv)))
            .submittedCvFileKey(currentFileKey(cv))
            .status(ApplicationStatus.SUBMITTED)
            .coverLetter(request != null ? request.coverLetter() : null)
            .build();
    try {
        applicationRepository.saveAndFlush(application);
    } catch (DataIntegrityViolationException ex) {
        // Hai lần nộp cùng lúc đều qua được kiểm tra ở trên; UNIQUE (candidate_id, job_id) chặn lần sau.
        if (ex.getCause() instanceof ConstraintViolationException) throw alreadyApplied();
        throw ex;
    }
    // ...
    historyRepository.save(ApplicationStatusHistory.builder()
            .application(application)
            .fromStatus(null)
            .toStatus(ApplicationStatus.SUBMITTED.name())
            .note(null)
            .actorUserId(principal.getId())
            .actorName("Ứng viên")
            .build());
    // ...
    NotificationOutbox.publish(
            outboxWriter,
            NotificationConstants.RK_APPLICATION_SUBMITTED,
            NotificationType.APPLICATION_RECEIVED,
            recruitersOf(job),
            "Đơn ứng tuyển mới",
            response.candidateName() + " · " + job.getTitle(),
            "/recruiter/candidates/" + application.getId(),
            Map.of("applicationId", application.getId(), "jobId", job.getId()));
```

- Cả hàm nằm trong một `@Transactional`: đơn, lịch sử, sự kiện cùng thành công hoặc cùng huỷ.
- Hai yêu cầu cùng lúc đều có thể qua bước kiểm tra trùng. UNIQUE (`candidate_id`, `job_id`) chặn yêu cầu sau, trả 409.

### 4.3. Điều kiện của tin và của CV

[Job.java, dòng 87](../backend/recruitment-service/src/main/java/recruit/demo/entity/Job.java#L87)

```java
public boolean isOpenForApplications() {
    return lockedAt == null && status == JobStatus.PUBLISHED && !isCompanyLocked()
            && (deadline == null || deadline.isAfter(LocalDateTime.now()));
}
```

[ApplicationServiceImpl.java, dòng 719](../backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java#L719)

```java
private CvDocument resolveApplyCv(CandidateProfile candidate, Integer cvDocumentId) {
    CvDocument cv = cvDocumentId == null
            ? cvDocumentRepository.findFirstByCandidateIdAndMainTrue(candidate.getId())
                    .orElseThrow(() -> new ApiException(HttpStatus.BAD_REQUEST, "Hãy tải lên hoặc tạo CV trước khi ứng tuyển"))
            : cvDocumentRepository.findByIdAndCandidateId(cvDocumentId, candidate.getId())
                    .orElseThrow(() -> new ApiException(HttpStatus.BAD_REQUEST, "CV đã chọn không hợp lệ"));
    if (!"COMPLETED".equals(cvValue(candidate.getId(), cv.getId(), CvService.PARSING_STATUS))) {
        throw new ApiException(HttpStatus.BAD_REQUEST, "CV chưa có nội dung, hãy hoàn thiện CV trước khi ứng tuyển");
    }
    return cv;
}
```

Tìm theo cả `id` và `candidateId` nên không nộp được CV của người khác.

### 4.4. Đổi trạng thái đơn (`transitionStatus`)

[ApplicationServiceImpl.java, dòng 337](../backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java#L337)

```java
boolean allowed = switch (cur) {
    case SUBMITTED -> next == ApplicationStatus.REVIEWING || next == ApplicationStatus.INTERVIEW || next == ApplicationStatus.REJECTED;
    case REVIEWING -> next == ApplicationStatus.INTERVIEW || next == ApplicationStatus.HIRED || next == ApplicationStatus.REJECTED;
    case INTERVIEW -> next == ApplicationStatus.HIRED || next == ApplicationStatus.REJECTED;
    case HIRED, REJECTED, WITHDRAWN -> false;
};
```

### 4.5. Gửi thông báo qua outbox

[OutboxWriter.java, dòng 35](../backend/common/src/main/java/recruit/demo/messaging/OutboxWriter.java#L35)

```java
jdbc.update(
        "INSERT INTO outbox_events (event_id, routing_key, payload, created_at, attempts) VALUES (?, ?, ?, ?, 0)",
        event.getEventId(), routingKey, payload, Timestamp.from(event.getOccurredAt()));
```

[OutboxRelay.java, dòng 38](../backend/common/src/main/java/recruit/demo/messaging/OutboxRelay.java#L38)

```java
@Scheduled(fixedDelayString = "${app.outbox.poll-ms:1000}")
public void relayBatch() {
    tx.executeWithoutResult(status -> {
        List<OutboxEvent> pending = jdbc.query(
                "SELECT id, event_id, routing_key, payload, attempts FROM outbox_events " +
                        "WHERE published_at IS NULL ORDER BY id ASC LIMIT " + BATCH_SIZE + " FOR UPDATE SKIP LOCKED",
        // ...
        for (OutboxEvent event : pending) {
            // Lỗi đầu tiên thường là broker chậm/sập: dừng lượt này để không giữ khoá dòng quá lâu.
            if (!publishOne(event)) break;
        }
```

RabbitMQ hỏng thì sự kiện vẫn nằm trong DB và được gửi lại, đơn đã nộp không bị ảnh hưởng.

### 4.6. Mã lỗi khi nộp

| Tình huống | Mã |
|---|---|
| Thiếu quyền `CAN_APPLICATIONS:EDIT` | 403 |
| Tin không tồn tại | 404 |
| Tin đóng, bị khoá, hết hạn | 400 |
| Chưa có CV, CV không hợp lệ hoặc chưa có nội dung | 400 |
| Đã nộp tin này | 409 |

---

## 5. Phân quyền

```
Người dùng ─ user_roles ─ roles ─ role_screen_actions ─ screens × hành động

Yêu cầu → JwtAuthenticationFilter (bạn là ai, có quyền gì)
        → @PreAuthorize (được dùng chức năng này không)        → 403
        → kiểm tra trong service (dữ liệu này có của bạn không) → 404
```

| Class.hàm | Tệp | Chức năng |
|---|---|---|
| `AuthServiceImpl.login` | [AuthServiceImpl.java](../backend/identity-service/src/main/java/recruit/demo/service/impl/AuthServiceImpl.java) | Kiểm tra mật khẩu, cấp token |
| `JwtService` | [JwtService.java](../backend/common/src/main/java/recruit/demo/security/JwtService.java) | Tạo, kiểm tra token |
| `SecurityConfig` | [SecurityConfig.java](../backend/common/src/main/java/recruit/demo/config/SecurityConfig.java) | API công khai, thứ tự bộ lọc |
| **`JwtAuthenticationFilter`** | [JwtAuthenticationFilter.java](../backend/common/src/main/java/recruit/demo/security/JwtAuthenticationFilter.java) | Xác thực mỗi yêu cầu |
| `RemotePrincipalLookup` | [RemotePrincipalLookup.java](../backend/common/src/main/java/recruit/demo/security/RemotePrincipalLookup.java) | Nạp quyền từ Redis hoặc identity-service |
| **`RbacServiceImpl.permissionsOf`** | [RbacServiceImpl.java](../backend/identity-service/src/main/java/recruit/demo/service/impl/RbacServiceImpl.java) | Tính quyền từ DB |
| `UserPrincipal` | [UserPrincipal.java](../backend/common/src/main/java/recruit/demo/security/UserPrincipal.java) | Người dùng hiện tại và quyền |
| `RbacAdminServiceImpl` | [RbacAdminServiceImpl.java](../backend/identity-service/src/main/java/recruit/demo/service/impl/RbacAdminServiceImpl.java) | Lưu ma trận, gán vai trò |
| `CompanyAccess.requireOwned` | [CompanyAccess.java](../backend/identity-service/src/main/java/recruit/demo/service/impl/CompanyAccess.java) | Không cấp được quyền mình không có |
| `TokenBlacklist` | [TokenBlacklist.java](../backend/common/src/main/java/recruit/demo/security/TokenBlacklist.java) | Token đã đăng xuất |
| `RequireAuth` | [App.tsx](../frontend/src/App.tsx) | Chặn trang ở giao diện |

### 5.1. Token không chứa quyền (`generateToken`)

[JwtService.java, dòng 29](../backend/common/src/main/java/recruit/demo/security/JwtService.java#L29)

```java
return Jwts.builder()
        .id(UUID.randomUUID().toString())
        .subject(String.valueOf(userId))
        .claim("email", email)
        .claim("accountType", accountType.name())
        .issuedAt(now)
        .expiration(expiry)
        .signWith(key)
        .compact();
```

Quyền được nạp lại từ phía máy chủ ở mỗi yêu cầu, nên đổi quyền không cần đăng nhập lại.

### 5.2. Xác thực mỗi yêu cầu (`JwtAuthenticationFilter`)

[JwtAuthenticationFilter.java, dòng 35](../backend/common/src/main/java/recruit/demo/security/JwtAuthenticationFilter.java#L35)

```java
String token = header.substring(7);
if (jwtService.isValid(token) && SecurityContextHolder.getContext().getAuthentication() == null) {
    if (tokenBlacklist.isRevoked(jwtService.parseClaims(token).getId())) {
        response.sendError(401); return;
    }
    String email = jwtService.getEmail(token);
    UserPrincipal principal;
    try {
        principal = principalLookup.load(jwtService.getUserId(token), email);
    // ...
    if (!principal.isEnabled() || !principal.isAccountNonLocked()
            || !principal.acceptsTokenIssuedAt(jwtService.parseClaims(token).getIssuedAt())) {
        response.sendError(401); return;
    }
    UsernamePasswordAuthenticationToken authentication =
            new UsernamePasswordAuthenticationToken(principal, null, principal.getAuthorities());
    authentication.setDetails(new WebAuthenticationDetailsSource().buildDetails(request));
    SecurityContextHolder.getContext().setAuthentication(authentication);
```

### 5.3. Nạp quyền: cache trước, identity-service sau

[RemotePrincipalLookup.java, dòng 17](../backend/common/src/main/java/recruit/demo/security/RemotePrincipalLookup.java#L17)

```java
UserSnapshot user = cache.get(id).orElse(null);
if (user == null) {
    try { user = identity.getUser(id); }
    catch (ApiException ex) {
        if (ex.getStatus().value() == 404) throw new UsernameNotFoundException("User not found");
        throw ex;
    }
    cache.put(user);
```

Cache sống 60 giây (mặc định) và bị xoá ngay khi quyền đổi. Riêng identity-service đọc thẳng DB qua `CustomUserDetailsService`.

### 5.4. Tính quyền từ DB (`permissionsOf`)

[RbacServiceImpl.java, dòng 28](../backend/identity-service/src/main/java/recruit/demo/service/impl/RbacServiceImpl.java#L28)

```java
private static final String ACTIVE_ROLES = """
        FROM user_roles ur
        JOIN users u ON u.id = ur.user_id
        JOIN roles r ON r.id = ur.role_id AND r.status = 'ACTIVE' AND r.portal = u.account_type
                    AND (r.company_id IS NULL OR r.company_id = u.company_id)
        """;
// ...
private static final String PERMISSIONS = """
        SELECT DISTINCT CONCAT(s.code, ':', sa.action_code) AS cell
        """ + ACTIVE_ROLES + """
        JOIN screens s ON s.portal = r.portal AND s.active = 1
        JOIN screen_actions sa ON sa.screen_id = s.id
        JOIN role_screen_actions rsa
          ON rsa.role_id = r.id AND rsa.screen_id = s.id AND rsa.action_code = sa.action_code
        WHERE ur.user_id = ?
        ORDER BY cell
        """;
```

Chỉ tính vai trò đang hoạt động, đúng loại tài khoản và đúng công ty. Có nhiều vai trò thì quyền là hợp của chúng.

### 5.5. Hai lớp chặn ở dịch vụ

Lớp 1, theo chức năng:

[ApplicationsController.java, dòng 107](../backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java#L107)

```java
@PatchMapping("/{id}/status")
@PreAuthorize("hasAuthority('COM_APPLICATIONS:EDIT')")
public BaseResponse<ApplicationDetailResponse> updateStatus(@PathVariable Integer id,
                                                            @Valid @RequestBody UpdateApplicationStatusRequest request) {
    return BaseResponse.success(applicationService.updateStatus(id, request.status(), request.note()));
}
```

Lớp 2, theo dữ liệu:

[ApplicationServiceImpl.java, dòng 684](../backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java#L684)

```java
private void ensureRecruiterOwns(JobApplication app) {
    UserPrincipal principal = SecurityUtils.currentUser();
    if (!principal.belongsTo(app.getJob().getCompany().getId())) {
        throw new ApiException(HttpStatus.NOT_FOUND, "Application not found");
    }
}
```

Nhà tuyển dụng công ty A có quyền `COM_APPLICATIONS:EDIT` vẫn không sửa được đơn của công ty B. Service trả 404 để không lộ đơn tồn tại; `withdraw` đơn của người khác cũng trả 404.

### 5.6. Gán vai trò và chống tự nâng quyền

[RbacAdminServiceImpl.java, dòng 384](../backend/identity-service/src/main/java/recruit/demo/service/impl/RbacAdminServiceImpl.java#L384)

```java
public UserRolesDto assignRoles(Integer userId, AssignRolesRequest request) {
    User user = requireUser(userId);
    if (!user.isRoleChosen()) throw conflict("Người dùng chưa chọn loại tài khoản");
    Set<Integer> allowed = new HashSet<>();
    userRoles(userId).getRoles().forEach(r -> allowed.add(r.getId()));
    Set<Integer> wanted = new TreeSet<>(request.getRoleIds());
    if (!allowed.containsAll(wanted)) throw badRequest("Vai trò không dùng được cho tài khoản này");
    if (user.getCompanyId() != null) companies.requireAdminLeft(user.getCompanyId(), userId, wanted);
    jdbc.update("DELETE FROM user_roles WHERE user_id = ?", userId);
    wanted.forEach(roleId -> jdbc.update("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", userId, roleId));
    audit("ASSIGN_ROLES", "Gán quyền", user.getEmail());
    userCache.evictAfterCommit(userId);
    return userRoles(userId);
}
```

[CompanyAccess.java, dòng 68](../backend/identity-service/src/main/java/recruit/demo/service/impl/CompanyAccess.java#L68)

```java
void requireOwned(Collection<String> cells) {
    UserPrincipal actor = SecurityUtils.currentUser();
    if (!actor.getPermissions().containsAll(cells) && !callerIsAdmin()) {
        throw forbidden("Không cấp được quyền mà bạn không có");
    }
}
```

### 5.7. Giao diện

[App.tsx, dòng 73](../frontend/src/App.tsx#L73)

```tsx
if (!user) return <Navigate to={loggedOut ? "/" : loginPath(location.pathname + location.search)} replace />;
if (user.roleChosen === false) return <Navigate to="/choose-role" replace />;
if (perm && !can(perm)) {
  const home = accountPath(user);
  return home === location.pathname ? <main className="wrap page-hl muted">Bạn không có quyền truy cập trang này.</main>
    : <Navigate to={home} replace />;
}
return children;
```

Giao diện chỉ ẩn trang cho tiện dùng. Việc chặn thật nằm ở backend.

---

## 6. Bảng nhớ nhanh

| Luồng | API chính | Hàm chính | Một câu |
|---|---|---|---|
| Finetune | Không có | `train_v7.run` | Qwen3-1.7B 4-bit + LoRA, học trên JSON, chọn theo F1, xuất GGUF |
| Trích xuất CV | `POST /api/cvs/documents` → `POST /api/v1/extract-cv` | `CvServiceImpl.store`, `extract_cv`, `postprocess` | Đọc chữ → sinh JSON → đối chiếu nguồn → lưu |
| Nộp CV | `POST /api/applications/jobs/{jobId}` | `ApplicationServiceImpl.apply` | Một giao dịch: đơn, bản chụp, lịch sử, thông báo |
| Phân quyền | `PUT /api/admin/users/{id}/roles`; mọi API đều đi qua bộ lọc | `JwtAuthenticationFilter`, `permissionsOf` | Chặn theo chức năng trước, theo dữ liệu sau |
