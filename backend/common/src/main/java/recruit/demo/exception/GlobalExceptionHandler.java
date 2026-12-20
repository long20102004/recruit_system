package recruit.demo.exception;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import recruit.demo.dto.ErrorResponse;
import recruit.demo.dto.BaseResponse;

import java.sql.DataTruncation;
import java.sql.SQLException;
import java.util.stream.Collectors;

@RestControllerAdvice
public class GlobalExceptionHandler {
    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);
    private static final int MYSQL_DUPLICATE_ENTRY = 1062;

    @ExceptionHandler(ApiException.class)
    public ResponseEntity<ErrorResponse> handleApi(ApiException ex) {
        return ResponseEntity.status(ex.getStatus()).body(new ErrorResponse(ex.getMessage()));
    }

    @ExceptionHandler(BusinessException.class)
    public ResponseEntity<BaseResponse<Object>> handleBusiness(BusinessException ex) {
        return ResponseEntity.status(resolveHttpStatus(ex.getCode()))
                .body(BaseResponse.builder()
                        .code(ex.getCode())
                        .message(ex.getMessage())
                        .data(ex.getData())
                        .build());
    }

    /** Mã có trong {@link ErrorCode} dùng status gắn sẵn; mã tự do là HTTP status hợp lệ thì giữ nguyên, còn lại 500. */
    static HttpStatus resolveHttpStatus(Long code) {
        ErrorCode known = ErrorCode.fromCode(code);
        if (known != null) return known.getHttpStatus();
        if (code != null && code >= 400 && code < 600) {
            HttpStatus status = HttpStatus.resolve(code.intValue());
            if (status != null) return status;
        }
        return HttpStatus.INTERNAL_SERVER_ERROR;
    }

    @ExceptionHandler(BadCredentialsException.class)
    public ResponseEntity<ErrorResponse> handleBadCredentials(BadCredentialsException ex) {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(new ErrorResponse("Email hoặc mật khẩu không đúng."));
    }

    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<ErrorResponse> handleAccessDenied(AccessDeniedException ex) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(new ErrorResponse("Bạn không có quyền thực hiện thao tác này."));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ErrorResponse> handleValidation(MethodArgumentNotValidException ex) {
        String message = ex.getBindingResult().getFieldErrors().stream()
                .map(FieldError::getDefaultMessage)
                .collect(Collectors.joining("; "));
        if (message.isBlank()) {
            message = "Dữ liệu gửi lên không hợp lệ.";
        }
        return ResponseEntity.badRequest().body(new ErrorResponse(message));
    }

    /** JSON sai cú pháp hoặc sai kiểu (vd enum không hợp lệ): 400, không lộ chi tiết parser. */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ErrorResponse> handleUnreadable(HttpMessageNotReadableException ex) {
        return ResponseEntity.badRequest().body(new ErrorResponse("Dữ liệu gửi lên không hợp lệ"));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ErrorResponse> handleTypeMismatch(MethodArgumentTypeMismatchException ex) {
        return ResponseEntity.badRequest().body(new ErrorResponse("Tham số \"" + ex.getName() + "\" không hợp lệ"));
    }

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public ResponseEntity<ErrorResponse> handleTooLarge(MaxUploadSizeExceededException ex) {
        return ResponseEntity.status(HttpStatusCode.valueOf(413))
                .body(new ErrorResponse("File vượt quá dung lượng cho phép (tối đa 10 MB)"));
    }

    /** Lỗi do dữ liệu người dùng gửi (quá dài, trùng khoá). Vi phạm ràng buộc khác là lỗi của hệ thống: giữ 500. */
    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<?> handleDataIntegrity(DataIntegrityViolationException ex) {
        for (Throwable cause = ex; cause != null; cause = cause.getCause()) {
            if (cause instanceof DataTruncation) {
                log.warn("Dữ liệu vượt giới hạn cột: {}", cause.getMessage());
                return ResponseEntity.badRequest().body(new ErrorResponse("Dữ liệu quá dài hoặc vượt giới hạn cho phép"));
            }
            if (cause instanceof SQLException sql && sql.getErrorCode() == MYSQL_DUPLICATE_ENTRY) {
                log.warn("Trùng khoá duy nhất: {}", sql.getMessage());
                return ResponseEntity.status(HttpStatus.CONFLICT)
                        .body(new ErrorResponse("Dữ liệu đã tồn tại. Hãy tải lại trang và thử lại."));
            }
        }
        return handleGeneric(ex);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ErrorResponse> handleGeneric(Exception ex) {
        // Lỗi do request sai (thiếu tham số, sai method, sai đường dẫn...): Spring đã gắn sẵn mã 4xx.
        if (ex instanceof org.springframework.web.ErrorResponse web && web.getStatusCode().is4xxClientError()) {
            return ResponseEntity.status(web.getStatusCode()).headers(web.getHeaders())
                    .body(new ErrorResponse(clientErrorMessage(web.getStatusCode().value())));
        }
        log.error("Unhandled API error", ex);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(new ErrorResponse("Hệ thống gặp lỗi. Vui lòng thử lại sau."));
    }

    private static String clientErrorMessage(int status) {
        return switch (status) {
            case 404 -> "Không tìm thấy đường dẫn";
            case 405 -> "Phương thức không được hỗ trợ";
            case 415 -> "Định dạng dữ liệu không được hỗ trợ";
            default -> "Yêu cầu không hợp lệ";
        };
    }
}
