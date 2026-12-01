package recruit.demo.service.impl;

import recruit.demo.repository.UserRepository;
import recruit.demo.entity.User;
import recruit.demo.dto.rbac.AssignRolesRequest;
import recruit.demo.dto.rbac.UserRolesDto;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.dto.rbac.ActionDto;
import recruit.demo.dto.rbac.MatrixDto;
import recruit.demo.dto.rbac.MatrixRowDto;
import recruit.demo.dto.rbac.MenuDto;
import recruit.demo.dto.rbac.MenuRequest;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.dto.rbac.RoleRequest;
import recruit.demo.dto.rbac.ScreenDto;
import recruit.demo.dto.rbac.ScreenRequest;
import recruit.demo.dto.rbac.ScreenRouteDto;
import recruit.demo.entity.AuditLog;
import recruit.demo.enums.AccountType;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.AuditLogRepository;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.RbacAdminService;
import recruit.demo.service.RbacService;
import recruit.demo.service.UserCacheInvalidator;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

@Service
@RequiredArgsConstructor
public class RbacAdminServiceImpl implements RbacAdminService {

    private static final String VIEW = "VIEW";
    private static final String SUPER_ADMIN = "SUPER_ADMIN";
    /** Ẩn các màn này thì không ai mở lại được. */
    private static final Set<String> ALWAYS_ACTIVE = Set.of("SYS_ROLES", "SYS_MENUS", "SYS_SCREENS");
    private static final Map<String, AccountType> PORTAL_OF_PREFIX = Map.of(
            "CAN", AccountType.CANDIDATE, "COM", AccountType.COMPANY, "SYS", AccountType.SYSTEM);

    private static final String SELECT_MENUS = """
            SELECT m.*, s.code AS screen_code,
                   COALESCE(m.link_path, (SELECT r.path FROM screen_routes r WHERE r.screen_id = m.screen_id
                       AND r.action_code = 'VIEW' ORDER BY CHAR_LENGTH(r.path), r.path LIMIT 1)) AS path
            FROM menus m LEFT JOIN screens s ON s.id = m.screen_id
            """;
    private static final String ALL_ROLES = """
            SELECT r.*, (SELECT COUNT(*) FROM user_roles ur WHERE ur.role_id = r.id) AS user_count
            FROM roles r
            """;
    private static final String SELECT_ROLES = ALL_ROLES + "WHERE r.company_id IS NULL";

    private static final RowMapper<MenuDto> MENU = (rs, n) -> MenuDto.builder()
            .id(rs.getInt("id")).code(rs.getString("code")).name(rs.getString("name"))
            .parentId(rs.getObject("parent_id", Integer.class)).portal(AccountType.valueOf(rs.getString("portal")))
            .position(rs.getString("position")).icon(rs.getString("icon")).sortOrder(rs.getInt("sort_order"))
            .visible(rs.getBoolean("visible")).screenId(rs.getObject("screen_id", Integer.class))
            .screenCode(rs.getString("screen_code")).linkPath(rs.getString("link_path")).path(rs.getString("path")).build();
    private static final RowMapper<RoleDto> ROLE = (rs, n) -> RoleDto.builder()
            .id(rs.getInt("id")).code(rs.getString("code")).name(rs.getString("name"))
            .description(rs.getString("description")).scope(rs.getString("scope"))
            .portal(AccountType.valueOf(rs.getString("portal"))).status(rs.getString("status"))
            .userCount(rs.getLong("user_count")).deletable(!SUPER_ADMIN.equals(rs.getString("code"))).build();

    private final JdbcTemplate jdbc;
    private final RbacService rbac;
    private final UserCacheInvalidator userCache;
    private final AuditLogRepository auditLogs;
    private final UserRepository users;
    private final CompanyAccess companies;

    // ── Hành động, màn hình ─────────────────────────────

    @Override
    @Transactional(readOnly = true)
    public List<ActionDto> actions() {
        return jdbc.query("SELECT code, name FROM action_types ORDER BY sort_order",
                (rs, n) -> new ActionDto(rs.getString(1), rs.getString(2)));
    }

    @Override
    @Transactional(readOnly = true)
    public List<ScreenDto> screens() {
        Map<Integer, ScreenDto> out = new LinkedHashMap<>();
        jdbc.query("SELECT * FROM screens ORDER BY FIELD(portal, 'CANDIDATE', 'COMPANY', 'SYSTEM'), sort_order, code", rs -> {
            out.put(rs.getInt("id"), ScreenDto.builder().id(rs.getInt("id")).code(rs.getString("code"))
                    .name(rs.getString("name")).portal(AccountType.valueOf(rs.getString("portal")))
                    .builtIn(rs.getBoolean("built_in")).active(rs.getBoolean("active")).sortOrder(rs.getInt("sort_order"))
                    .actions(new ArrayList<>()).routes(new ArrayList<>()).build());
        });
        jdbc.query("SELECT sa.screen_id, sa.action_code FROM screen_actions sa JOIN action_types t ON t.code = sa.action_code "
                + "ORDER BY t.sort_order", rs -> {
            out.get(rs.getInt(1)).getActions().add(rs.getString(2));
        });
        jdbc.query("SELECT screen_id, path, action_code FROM screen_routes ORDER BY CHAR_LENGTH(path), path", rs -> {
            out.get(rs.getInt(1)).getRoutes().add(new ScreenRouteDto(rs.getString(2), rs.getString(3)));
        });
        return new ArrayList<>(out.values());
    }

    @Override
    @Transactional
    public ScreenDto createScreen(ScreenRequest request) {
        AccountType portal = PORTAL_OF_PREFIX.get(request.getCode().substring(0, 3));
        Set<String> actions = normalize(request.getActions());
        if (!actions.contains(VIEW)) throw badRequest("Màn hình phải có hành động VIEW");
        insert("Mã màn hình đã tồn tại", "INSERT INTO screens (code, name, portal, built_in, active, sort_order) VALUES (?, ?, ?, 0, ?, ?)",
                request.getCode(), request.getName().trim(), portal.name(), request.isActive(), request.getSortOrder());
        Integer id = lastId();
        actions.forEach(a -> jdbc.update("INSERT INTO screen_actions (screen_id, action_code) VALUES (?, ?)", id, a));
        saveRoutes(id, portal, actions, request.getRoutes());
        changed("CREATE_SCREEN", "Tạo màn hình", request.getCode());
        return requireScreen(id);
    }

    @Override
    @Transactional
    public ScreenDto updateScreen(Integer id, ScreenRequest request) {
        ScreenDto screen = requireScreen(id);
        if (!screen.getCode().equals(request.getCode())) throw badRequest("Không đổi được mã màn hình");
        if (!request.isActive() && ALWAYS_ACTIVE.contains(screen.getCode())) throw badRequest("Không ẩn được màn hình phân quyền");
        Set<String> actions = normalize(request.getActions());
        if (!actions.contains(VIEW)) throw badRequest("Màn hình phải có hành động VIEW");
        if (screen.isBuiltIn() && !actions.equals(new TreeSet<>(screen.getActions()))) {
            throw badRequest("Không đổi được hành động của màn hình có sẵn");
        }
        jdbc.update("UPDATE screens SET name = ?, active = ?, sort_order = ? WHERE id = ?",
                request.getName().trim(), request.isActive(), request.getSortOrder(), id);
        jdbc.update("DELETE FROM screen_routes WHERE screen_id = ?", id);
        for (String a : screen.getActions()) {
            if (!actions.contains(a)) jdbc.update("DELETE FROM screen_actions WHERE screen_id = ? AND action_code = ?", id, a);
        }
        for (String a : actions) {
            if (!screen.getActions().contains(a)) jdbc.update("INSERT INTO screen_actions (screen_id, action_code) VALUES (?, ?)", id, a);
        }
        saveRoutes(id, screen.getPortal(), actions, request.getRoutes());
        changed("UPDATE_SCREEN", "Sửa màn hình", screen.getCode());
        return requireScreen(id);
    }

    @Override
    @Transactional
    public void deleteScreen(Integer id) {
        ScreenDto screen = requireScreen(id);
        if (screen.isBuiltIn()) throw conflict("Màn hình có sẵn chỉ được ẩn, không xoá được");
        if (count("SELECT COUNT(*) FROM menus WHERE screen_id = ?", id) > 0) throw conflict("Màn hình đang gắn với menu");
        jdbc.update("DELETE FROM screens WHERE id = ?", id);
        changed("DELETE_SCREEN", "Xoá màn hình", screen.getCode());
    }

    private void saveRoutes(Integer screenId, AccountType portal, Set<String> actions, List<ScreenRouteDto> routes) {
        Set<String> seen = new HashSet<>();
        for (ScreenRouteDto r : routes) {
            if (!actions.contains(r.getAction())) throw badRequest("Route " + r.getPath() + " dùng hành động màn hình không hỗ trợ");
            if (!seen.add(r.getPath())) throw badRequest("Trùng đường dẫn " + r.getPath());
            if (count("SELECT COUNT(*) FROM screen_routes r JOIN screens s ON s.id = r.screen_id "
                    + "WHERE s.portal = ? AND r.path = ? AND r.screen_id <> ?", portal.name(), r.getPath(), screenId) > 0) {
                throw conflict("Đường dẫn " + r.getPath() + " đã thuộc màn hình khác");
            }
            jdbc.update("INSERT INTO screen_routes (screen_id, path, action_code) VALUES (?, ?, ?)",
                    screenId, r.getPath(), r.getAction());
        }
    }

    private ScreenDto requireScreen(Integer id) {
        return screens().stream().filter(s -> s.getId().equals(id)).findFirst()
                .orElseThrow(() -> notFound("Không tìm thấy màn hình"));
    }

    // ── Menu ────────────────────────────────────────────

    @Override
    @Transactional(readOnly = true)
    public List<MenuDto> menus() {
        return jdbc.query(SELECT_MENUS + " ORDER BY FIELD(m.portal, 'CANDIDATE', 'COMPANY', 'SYSTEM'), m.sort_order, m.code", MENU);
    }

    @Override
    @Transactional(readOnly = true)
    public List<MenuDto> menusOf(Integer userId) {
        List<String> portal = jdbc.queryForList("SELECT account_type FROM users WHERE id = ?", String.class, userId);
        if (portal.isEmpty()) return List.of();
        Set<String> owned = new HashSet<>(rbac.permissionsOf(userId));
        List<MenuDto> all = jdbc.query(SELECT_MENUS + " WHERE m.portal = ? AND m.visible = 1 ORDER BY m.sort_order, m.code",
                MENU, portal.get(0));
        Set<Integer> groups = new HashSet<>();
        all.stream().filter(m -> m.getParentId() == null && isGroup(m)).forEach(m -> groups.add(m.getId()));
        List<MenuDto> items = all.stream()
                .filter(m -> !isGroup(m) && m.getPath() != null)
                .filter(m -> m.getScreenCode() == null || owned.contains(m.getScreenCode() + ":" + VIEW))
                .filter(m -> m.getParentId() == null || groups.contains(m.getParentId()))
                .toList();
        Set<Integer> used = new HashSet<>();
        items.forEach(m -> used.add(m.getParentId()));
        return all.stream().filter(m -> items.contains(m) || (isGroup(m) && used.contains(m.getId()))).toList();
    }

    private static boolean isGroup(MenuDto m) {
        return m.getScreenId() == null && m.getLinkPath() == null;
    }

    @Override
    @Transactional
    public MenuDto createMenu(MenuRequest request) {
        validateMenu(null, request, request.getPortal());
        insert("Mã menu đã tồn tại", "INSERT INTO menus (code, name, parent_id, portal, position, icon, sort_order, visible, screen_id, link_path) "
                        + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                request.getCode(), request.getName().trim(), request.getParentId(), request.getPortal().name(),
                request.getPortal() == AccountType.CANDIDATE ? "HEADER" : "SIDEBAR", blankToNull(request.getIcon()),
                request.getSortOrder(), request.isVisible(), request.getScreenId(), blankToNull(request.getLinkPath()));
        Integer id = lastId();
        changed("CREATE_MENU", "Tạo menu", request.getCode());
        return requireMenu(id);
    }

    @Override
    @Transactional
    public MenuDto updateMenu(Integer id, MenuRequest request) {
        MenuDto menu = requireMenu(id);
        if (menu.getPortal() != request.getPortal()) throw badRequest("Không đổi được khu của menu");
        validateMenu(menu, request, menu.getPortal());
        insert("Mã menu đã tồn tại", "UPDATE menus SET code = ?, name = ?, parent_id = ?, icon = ?, sort_order = ?, visible = ?, "
                        + "screen_id = ?, link_path = ? WHERE id = ?",
                request.getCode(), request.getName().trim(), request.getParentId(), blankToNull(request.getIcon()),
                request.getSortOrder(), request.isVisible(), request.getScreenId(), blankToNull(request.getLinkPath()), id);
        changed("UPDATE_MENU", "Sửa menu", request.getCode());
        return requireMenu(id);
    }

    @Override
    @Transactional
    public void deleteMenu(Integer id) {
        MenuDto menu = requireMenu(id);
        if (count("SELECT COUNT(*) FROM menus WHERE parent_id = ?", id) > 0) throw conflict("Menu còn mục con");
        jdbc.update("DELETE FROM menus WHERE id = ?", id);
        changed("DELETE_MENU", "Xoá menu", menu.getCode());
    }

    /** Menu tối đa 2 cấp: cha phải là nhóm cấp 1 cùng khu; menu đang có con phải giữ là nhóm cấp 1. */
    private void validateMenu(MenuDto current, MenuRequest request, AccountType portal) {
        boolean link = blankToNull(request.getLinkPath()) != null;
        if (link && request.getScreenId() != null) throw badRequest("Chỉ chọn màn hình hoặc đường dẫn");
        boolean group = !link && request.getScreenId() == null;
        if (request.getParentId() != null) {
            MenuDto parent = requireMenu(request.getParentId());
            if (current != null && parent.getId().equals(current.getId())) throw badRequest("Menu không thể là cha của chính nó");
            if (parent.getParentId() != null || !isGroup(parent)) throw badRequest("Menu cha phải là nhóm cấp 1");
            if (parent.getPortal() != portal) throw badRequest("Menu cha thuộc khu khác");
            if (group) throw badRequest("Mục con phải chọn màn hình hoặc đường dẫn");
        }
        if (current != null && (!group || request.getParentId() != null)
                && count("SELECT COUNT(*) FROM menus WHERE parent_id = ?", current.getId()) > 0) {
            throw conflict("Menu còn mục con nên phải giữ là nhóm cấp 1");
        }
        if (request.getScreenId() != null && requireScreen(request.getScreenId()).getPortal() != portal) {
            throw badRequest("Màn hình thuộc khu khác");
        }
    }

    private MenuDto requireMenu(Integer id) {
        return jdbc.query(SELECT_MENUS + " WHERE m.id = ?", MENU, id).stream().findFirst()
                .orElseThrow(() -> notFound("Không tìm thấy menu"));
    }

    // ── Vai trò, ma trận ────────────────────────────────

    @Override
    @Transactional(readOnly = true)
    public List<RoleDto> roles() {
        return jdbc.query(SELECT_ROLES + " ORDER BY FIELD(r.scope, 'DEFAULT', 'SYSTEM'), r.code", ROLE);
    }

    @Override
    @Transactional
    public RoleDto createRole(RoleRequest request) {
        insert("Mã vai trò đã tồn tại", "INSERT INTO roles (code, name, description, scope, portal, status) VALUES (?, ?, ?, 'SYSTEM', 'COMPANY', ?)",
                request.getCode(), request.getName().trim(), blankToNull(request.getDescription()), request.getStatus());
        Integer id = lastId();
        saveMatrix(requireRole(id), request.getRows());
        changed("CREATE_ROLE", "Tạo vai trò", request.getCode());
        return requireRole(id);
    }

    @Override
    @Transactional
    public RoleDto updateRole(Integer id, RoleRequest request) {
        RoleDto role = requireRole(id);
        if (!role.getCode().equals(request.getCode())) throw badRequest("Không đổi được mã vai trò");
        if (SUPER_ADMIN.equals(role.getCode())) requireNoLockout(request);
        jdbc.update("UPDATE roles SET name = ?, description = ?, status = ? WHERE id = ?",
                request.getName().trim(), blankToNull(request.getDescription()), request.getStatus(), id);
        saveMatrix(role, request.getRows());
        changed("UPDATE_ROLE", "Sửa vai trò", role.getCode());
        return requireRole(id);
    }

    @Override
    @Transactional
    public void deleteRole(Integer id) {
        RoleDto role = requireRole(id);
        if (!role.isDeletable()) throw conflict("Không xoá được vai trò quản trị nền tảng");
        if (role.getUserCount() > 0) throw conflict("Vai trò đang gán cho " + role.getUserCount() + " tài khoản");
        if (count("SELECT COUNT(*) FROM company_invitation_roles ir JOIN company_invitations i ON i.id = ir.invitation_id "
                + "WHERE ir.role_id = ? AND i.status = 'PENDING'", id) > 0) throw conflict("Vai trò đang có trong lời mời chờ phản hồi");
        jdbc.update("DELETE FROM roles WHERE id = ?", id);
        changed("DELETE_ROLE", "Xoá vai trò", role.getCode());
    }

    @Override
    @Transactional(readOnly = true)
    public MatrixDto matrix(Integer roleId) {
        return matrixOf(requireRole(roleId));
    }

    @Override
    @Transactional(readOnly = true)
    public MatrixDto matrixOf(RoleDto role) {
        List<ScreenDto> screens = screens().stream().filter(s -> s.getPortal() == role.getPortal()).toList();
        Map<Integer, List<String>> granted = new HashMap<>();
        jdbc.query("SELECT screen_id, action_code FROM role_screen_actions WHERE role_id = ?", rs -> {
            granted.computeIfAbsent(rs.getInt(1), k -> new ArrayList<>()).add(rs.getString(2));
        }, role.getId());
        return matrixOf(role, role.getPortal(), screens, granted);
    }

    @Override
    @Transactional(readOnly = true)
    public MatrixDto matrixTemplate() {
        AccountType portal = AccountType.COMPANY;
        return matrixOf(null, portal, screens().stream().filter(s -> s.getPortal() == portal).toList(), Map.of());
    }

    private MatrixDto matrixOf(RoleDto role, AccountType portal, List<ScreenDto> screens, Map<Integer, List<String>> granted) {
        return new MatrixDto(role, menus().stream().filter(m -> m.getPortal() == portal).toList(), screens,
                screens.stream().map(s -> new MatrixRowDto(s.getId(), granted.getOrDefault(s.getId(), List.of()))).toList());
    }

    @Override
    @Transactional
    public void saveMatrix(RoleDto role, List<MatrixRowDto> rows) {
        Map<Integer, ScreenDto> screens = new HashMap<>();
        screens().stream().filter(s -> s.getPortal() == role.getPortal()).forEach(s -> screens.put(s.getId(), s));
        Map<Integer, Set<String>> wanted = new LinkedHashMap<>();
        for (MatrixRowDto row : rows) {
            ScreenDto screen = screens.get(row.getScreenId());
            if (screen == null) throw badRequest("Màn hình không thuộc khu của vai trò");
            Set<String> actions = normalize(row.getActions());
            if (actions.isEmpty()) continue;
            actions.add(VIEW);
            if (!screen.getActions().containsAll(actions)) throw badRequest("Màn hình " + screen.getName() + " không có hành động này");
            if (wanted.put(screen.getId(), actions) != null) throw badRequest("Màn hình " + screen.getName() + " bị lặp");
        }
        jdbc.update("DELETE FROM role_screen_actions WHERE role_id = ?", role.getId());
        wanted.forEach((screenId, actions) -> actions.forEach(a ->
                jdbc.update("INSERT INTO role_screen_actions (role_id, screen_id, action_code) VALUES (?, ?, ?)", role.getId(), screenId, a)));
    }

    @Override
    @Transactional(readOnly = true)
    public UserRolesDto userRoles(Integer userId) {
        User user = requireUser(userId);
        return new UserRolesDto(
                jdbc.query(ALL_ROLES + "WHERE r.portal = ? AND (r.company_id IS NULL OR r.company_id = ?) "
                        + "ORDER BY FIELD(r.scope, 'DEFAULT', 'SYSTEM', 'COMPANY'), r.code", ROLE,
                        user.getAccountType().name(), user.getCompanyId()),
                jdbc.queryForList("SELECT role_id FROM user_roles WHERE user_id = ?", Integer.class, userId));
    }

    @Override
    @Transactional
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

    private User requireUser(Integer id) {
        return users.findById(id).orElseThrow(() -> notFound("Không tìm thấy người dùng"));
    }

    /** SUPER_ADMIN phải luôn vào và sửa được màn Vai trò, nếu không sẽ không ai cấp lại quyền được. */
    private void requireNoLockout(RoleRequest request) {
        if (!"ACTIVE".equals(request.getStatus())) throw badRequest("Không ẩn được vai trò quản trị nền tảng");
        Integer rolesScreen = jdbc.queryForObject("SELECT id FROM screens WHERE code = 'SYS_ROLES'", Integer.class);
        boolean kept = request.getRows().stream()
                .anyMatch(r -> r.getScreenId().equals(rolesScreen) && r.getActions().contains("EDIT"));
        if (!kept) throw badRequest("Vai trò quản trị nền tảng phải giữ quyền thêm/sửa ở màn Vai trò hệ thống & ma trận");
    }

    private RoleDto requireRole(Integer id) {
        return jdbc.query(SELECT_ROLES + " AND r.id = ?", ROLE, id).stream().findFirst()
                .orElseThrow(() -> notFound("Không tìm thấy vai trò"));
    }

    // ── Chung ───────────────────────────────────────────

    private Set<String> normalize(List<String> actions) {
        Set<String> known = new HashSet<>();
        actions().forEach(a -> known.add(a.getCode()));
        Set<String> out = new TreeSet<>(actions);
        if (!known.containsAll(out)) throw badRequest("Hành động không hợp lệ");
        return out;
    }

    private void insert(String duplicateMessage, String sql, Object... args) {
        try {
            jdbc.update(sql, args);
        } catch (DuplicateKeyException ex) {
            throw conflict(duplicateMessage);
        }
    }

    private Integer lastId() {
        return jdbc.queryForObject("SELECT LAST_INSERT_ID()", Integer.class);
    }

    private long count(String sql, Object... args) {
        Long n = jdbc.queryForObject(sql, Long.class, args);
        return n == null ? 0 : n;
    }

    private void changed(String type, String label, String target) {
        audit(type, label, target);
        userCache.evictAllAfterCommit();
    }

    private void audit(String type, String label, String target) {
        UserPrincipal actor = SecurityUtils.currentUser();
        auditLogs.save(AuditLog.builder().eventType(type).eventLabel(label).target(target)
                .actorUserId(actor.getId()).actorEmail(actor.getEmail()).build());
    }

    private static String blankToNull(String s) {
        return s == null || s.isBlank() ? null : s.trim();
    }

    private static ApiException badRequest(String message) {
        return new ApiException(HttpStatus.BAD_REQUEST, message);
    }

    private static ApiException conflict(String message) {
        return new ApiException(HttpStatus.CONFLICT, message);
    }

    private static ApiException notFound(String message) {
        return new ApiException(HttpStatus.NOT_FOUND, message);
    }
}
