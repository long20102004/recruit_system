import type { CompanyInfoInput } from "../../api/client";
import { BUSINESS_MODELS, COMPANY_SIZES, INDUSTRIES } from "../../utils/companyOptions";
import { Field, TextInput, TextSelect, TextTextarea } from "./Field";

/** Phần "Thông tin công ty" của đăng ký nhà tuyển dụng và bước chọn loại tài khoản (specs/013). */
export function CompanyInfoFields({ value, onChange }: { value: CompanyInfoInput; onChange: (next: CompanyInfoInput) => void }) {
  const set = (patch: Partial<CompanyInfoInput>) => onChange({ ...value, ...patch });
  return (
    <>
      <div className="form-grid">
        <Field label="Tên công ty *" htmlFor="ci-name" className="span2">
          <TextInput id="ci-name" required maxLength={255} placeholder="Công ty TNHH Mẫu" autoComplete="organization"
            value={value.companyName} onChange={(e) => set({ companyName: e.target.value })} />
        </Field>
        <fieldset className="span2" style={{ border: 0, padding: 0, margin: 0, display: "grid", gap: 10 }}>
          <legend className="lbl" style={{ marginBottom: 8 }}>Mô hình hoạt động *</legend>
          {BUSINESS_MODELS.map((m) => (
            <label key={m.value} className="card" style={{ padding: 14, display: "flex", gap: 12, cursor: "pointer",
              borderColor: value.businessModel === m.value ? "var(--brand)" : undefined }}>
              <input type="radio" name="businessModel" checked={value.businessModel === m.value} onChange={() => set({ businessModel: m.value })}
                style={{ width: 18, height: 18, flex: "none", accentColor: "var(--brand)" }} />
              <span>
                <span style={{ fontWeight: 650, display: "block" }}>{m.title}</span>
                <span className="small muted">{m.hint}</span>
              </span>
            </label>
          ))}
        </fieldset>
        <Field label="Quy mô" htmlFor="ci-size">
          <TextSelect id="ci-size" value={value.companySize} onChange={(e) => set({ companySize: e.target.value })}>
            <option value="">Chọn (tuỳ chọn)</option>
            {COMPANY_SIZES.map((s) => <option key={s} value={s}>{s}</option>)}
          </TextSelect>
        </Field>
        <Field label="Ngành nghề" htmlFor="ci-industry">
          <TextSelect id="ci-industry" value={value.industry} onChange={(e) => set({ industry: e.target.value })}>
            <option value="">Chọn (tuỳ chọn)</option>
            {INDUSTRIES.map((s) => <option key={s} value={s}>{s}</option>)}
          </TextSelect>
        </Field>
        <Field label="Website" htmlFor="ci-website" className="span2">
          <TextInput id="ci-website" type="url" maxLength={255} placeholder="https://example.com (tuỳ chọn)"
            value={value.website} onChange={(e) => set({ website: e.target.value })} />
        </Field>
        <Field label="Giới thiệu công ty" htmlFor="ci-description" className="span2">
          <TextTextarea id="ci-description" rows={4} maxLength={5000} placeholder="Tổng quan hoặc mô tả hoạt động kinh doanh (tuỳ chọn)"
            value={value.description} onChange={(e) => set({ description: e.target.value })} />
        </Field>
      </div>
      <label className="check small">
        <input type="checkbox" required checked={value.termsAccepted} onChange={(e) => set({ termsAccepted: e.target.checked })} />
        Tôi đồng ý với điều khoản sử dụng và chính sách bảo mật của HireLens.
      </label>
    </>
  );
}
