package recruit.demo.exception;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.PageResponse;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

class BusinessExceptionHandlerTest {

    private final GlobalExceptionHandler handler = new GlobalExceptionHandler();

    @Test
    void errorCodeUsesItsHttpStatusAndBody() {
        var res = handler.handleBusiness(new BusinessException(ErrorCode.CV_NO_TEXT, Map.of("file", "a.pdf")));
        assertThat(res.getStatusCode()).isEqualTo(HttpStatus.UNPROCESSABLE_ENTITY);
        BaseResponse<Object> body = res.getBody();
        assertThat(body).isNotNull();
        assertThat(body.getCode()).isEqualTo(3003L);
        assertThat(body.getMessage()).isEqualTo(ErrorCode.CV_NO_TEXT.getMessage());
        assertThat(body.getData()).isEqualTo(Map.of("file", "a.pdf"));
    }

    @Test
    void unreadableJsonIs400WithoutParserDetails() {
        var ex = new org.springframework.http.converter.HttpMessageNotReadableException(
                "Cannot deserialize value of type `recruit.demo.enums.Gender`",
                new org.springframework.mock.http.MockHttpInputMessage(new byte[0]));
        var res = handler.handleUnreadable(ex);
        assertThat(res.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(res.getBody()).isNotNull();
        assertThat(res.getBody().toString()).doesNotContain("Gender");
    }

    @Test
    void freeHttpCodeIsKeptAndUnknownCodeIs500() {
        assertThat(GlobalExceptionHandler.resolveHttpStatus(409L)).isEqualTo(HttpStatus.CONFLICT);
        assertThat(GlobalExceptionHandler.resolveHttpStatus(418L)).isEqualTo(HttpStatus.I_AM_A_TEAPOT);
        assertThat(GlobalExceptionHandler.resolveHttpStatus(9999L)).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
        assertThat(GlobalExceptionHandler.resolveHttpStatus(null)).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
        assertThat(new BusinessException("boom").getCode()).isEqualTo(500L);
    }

    @Test
    void successAndPageResponses() {
        BaseResponse<String> ok = BaseResponse.success("x");
        assertThat(ok.getCode()).isEqualTo(200L);
        assertThat(ok.getMessage()).isEqualTo("Success");

        var page = new PageImpl<>(List.of(1, 2, 3), PageRequest.of(1, 3), 7);
        PageResponse<String> mapped = PageResponse.toPageResponse(page, i -> "#" + i);
        assertThat(mapped.getContent()).containsExactly("#1", "#2", "#3");
        assertThat(mapped.getPageNumber()).isEqualTo(1);
        assertThat(mapped.getTotalElements()).isEqualTo(7);
        assertThat(mapped.getTotalPages()).isEqualTo(3);
        assertThat(mapped.isLast()).isFalse();
    }

    @Test
    void wrongRequestsKeepTheirClientErrorStatus() {
        assertThat(handler.handleGeneric(new org.springframework.web.bind.MissingServletRequestParameterException("q", "String"))
                .getStatusCode().value()).isEqualTo(400);
        var method = handler.handleGeneric(new org.springframework.web.HttpRequestMethodNotSupportedException("DELETE", List.of("GET")));
        assertThat(method.getStatusCode().value()).isEqualTo(405);
        assertThat(method.getHeaders().getFirst("Allow")).isEqualTo("GET");
        assertThat(handler.handleTooLarge(new org.springframework.web.multipart.MaxUploadSizeExceededException(1))
                .getStatusCode().value()).isEqualTo(413);
        assertThat(handler.handleGeneric(new IllegalStateException("boom")).getStatusCode().value()).isEqualTo(500);
    }

    @Test
    void databaseErrorsCausedByUserDataAreClientErrors() {
        assertThat(status(new java.sql.DataTruncation(1, false, false, 300, 255))).isEqualTo(400);
        assertThat(status(new java.sql.SQLIntegrityConstraintViolationException("Duplicate entry", "23000", 1062))).isEqualTo(409);
        assertThat(status(new java.sql.SQLIntegrityConstraintViolationException("Column cannot be null", "23000", 1048))).isEqualTo(500);
    }

    private int status(java.sql.SQLException cause) {
        return handler.handleDataIntegrity(new org.springframework.dao.DataIntegrityViolationException("x", cause))
                .getStatusCode().value();
    }
}
