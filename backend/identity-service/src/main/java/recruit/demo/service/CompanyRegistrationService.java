package recruit.demo.service;

import recruit.demo.dto.ServiceDtos.CompanyRegistration;
import recruit.demo.dto.auth.CompanyInfoRequest;

/** Thông tin công ty khai lúc đăng ký, chờ recruitment-service tạo công ty (specs/013). */
public interface CompanyRegistrationService {
    /** 409 nếu tên công ty đã có: người đó cần được công ty mời thay vì đăng ký mới. */
    void requireNameAvailable(String companyName);

    void save(Integer userId, CompanyInfoRequest info);

    /** Mọi trường null nếu người này không khai. */
    CompanyRegistration find(Integer userId);
}
