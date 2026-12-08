package recruit.demo.storage;

import java.util.Locale;
import java.util.UUID;

/** Quy ước object key trên R2 (specs/008-r2-storage). */
public final class ObjectKeys {

    public static final String CV_PREFIX = "cvs/";
    public static final String CV_IMPORT_PREFIX = "cv-imports/";
    public static final String COMPANY_PREFIX = "companies/";
    public static final String CV_TEMPLATE_PREFIX = "cv-templates/";

    private ObjectKeys() {
    }

    public static String cvImportPdf(Integer companyId, Integer batchId) {
        return CV_IMPORT_PREFIX + companyId + "/" + batchId + "/" + UUID.randomUUID() + ".pdf";
    }

    /** cvs/{candidateId}/{cvId}/{uuid}.pdf */
    public static String cv(Integer candidateId, Integer cvId) {
        return cv(candidateId, cvId, ".pdf");
    }

    /** cvs/{candidateId}/{cvId}/{uuid}{extension} (vd .pdf, .docx) */
    public static String cv(Integer candidateId, Integer cvId, String extension) {
        String ext = (extension == null || extension.isBlank()) ? ".pdf" : extension;
        return CV_PREFIX + candidateId + "/" + cvId + "/" + UUID.randomUUID() + ext;
    }

    /** cvs/{candidateId}/{cvId}/generated-{uuid}.pdf */
    public static String cvGeneratedPdf(Integer candidateId, Integer cvId) {
        return CV_PREFIX + candidateId + "/" + cvId + "/generated-" + UUID.randomUUID() + ".pdf";
    }

    /** cvs/{candidateId}/{cvId}/preview-{uuid}.png */
    public static String cvPreviewPng(Integer candidateId, Integer cvId) {
        return CV_PREFIX + candidateId + "/" + cvId + "/preview-" + UUID.randomUUID() + ".png";
    }

    /** cvs/{candidateId}/preview/{uuid}.pdf */
    public static String cvPreviewTempPdf(Integer candidateId) {
        return CV_PREFIX + candidateId + "/preview/" + UUID.randomUUID() + ".pdf";
    }

    /** cv-templates/{templateId}/{uuid}.docx */
    public static String cvTemplateDocx(Integer templateId) {
        return CV_TEMPLATE_PREFIX + templateId + "/" + UUID.randomUUID() + ".docx";
    }

    /** cv-templates/{templateId}/preview-{uuid}.pdf */
    public static String cvTemplatePreviewPdf(Integer templateId) {
        return CV_TEMPLATE_PREFIX + templateId + "/preview-" + UUID.randomUUID() + ".pdf";
    }

    /** cv-templates/{templateId}/thumb-{uuid}.png */
    public static String cvTemplateThumbnail(Integer templateId) {
        return CV_TEMPLATE_PREFIX + templateId + "/thumb-" + UUID.randomUUID() + ".png";
    }

    /** companies/{companyId}/{kind}/{uuid}.{ext}; kind = license | logo | cover. */
    public static String companyFile(Integer companyId, String kind, String originalName) {
        return COMPANY_PREFIX + companyId + "/" + kind + "/" + UUID.randomUUID() + extension(originalName);
    }

    /** Giá trị DB là object key do hệ thống mới sinh (không phải đường dẫn local cũ). */
    public static boolean isObjectKey(String value) {
        return value != null && (value.startsWith(CV_PREFIX)
                || value.startsWith(CV_IMPORT_PREFIX)
                || value.startsWith(COMPANY_PREFIX)
                || value.startsWith(CV_TEMPLATE_PREFIX));
    }

    /** Giá trị DB cũ: đường dẫn file trên đĩa cần migrate. */
    public static boolean isLegacyPath(String value) {
        return value != null && !value.isBlank() && !isObjectKey(value);
    }

    /** ".pdf", ".png"... (chữ thường, chỉ a-z0-9, tối đa 8 ký tự); không có thì rỗng. */
    static String extension(String name) {
        if (name == null) return "";
        int dot = name.lastIndexOf('.');
        if (dot < 0 || dot == name.length() - 1) return "";
        String ext = name.substring(dot + 1).toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]", "");
        if (ext.isEmpty() || ext.length() > 8) return "";
        return "." + ext;
    }
}
