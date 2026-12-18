import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  authApi,
  getToken,
  setToken,
  type AuthResponse,
  type CompanyInfoInput,
  type RegisterBody,
  type RegisterResponse,
  type AccountType,
  type UserDto,
} from "../api/client";
import { hasPermission, type PermissionRequirement } from "../utils/permissions";
import { useToast } from "./ToastContext";
import type { HeaderMode, UserRole } from "../types";

interface AuthState {
  user: UserDto | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<UserDto>;
  /** Đăng nhập bằng Google: credential là ID token Google trả về cho nút Google. */
  loginWithGoogle: (credential: string) => Promise<UserDto>;
  /** Thay phiên hiện tại bằng token/user mới (vd sau khi đổi mật khẩu). */
  applySession: (res: AuthResponse) => void;
  /** Tạo tài khoản; chưa đăng nhập cho tới khi xác thực email. */
  register: (input: RegisterBody) => Promise<RegisterResponse>;
  /** Dùng token trong link xác thực email; thành công thì đăng nhập luôn. */
  verifyEmail: (token: string) => Promise<UserDto>;
  chooseRole: (role: "CANDIDATE" | "COMPANY", company?: CompanyInfoInput) => Promise<UserDto>;
  refreshUser: () => Promise<void>;
  logout: () => void;
  /** Máy chủ báo tài khoản vừa bị khoá (SSE account-locked): xoá phiên cục bộ, không gọi API đăng xuất. */
  accountLocked: () => void;
  accountLockedNotice: boolean;
  /** true ngay sau khi người dùng chủ động đăng xuất (route bảo vệ đưa về trang chủ thay vì trang đăng nhập). */
  loggedOut: boolean;
  /** Kiểm tra quyền theo ma trận RBAC; mảng = có một trong số đó là đủ. */
  can: (need: PermissionRequirement) => boolean;
  headerMode: HeaderMode;
  uiRole: UserRole | null;
}

const AuthContext = createContext<AuthState | null>(null);

export const ACCOUNT_LOCKED_MESSAGE = "Tài khoản của bạn đã bị khoá. Vui lòng liên hệ quản trị viên.";

function roleToHeader(type: AccountType | undefined): HeaderMode {
  if (type === "COMPANY" || type === "SYSTEM") return "recruiter";
  if (type === "CANDIDATE") return "candidate";
  return "public";
}

function roleToUi(type: AccountType | undefined): UserRole | null {
  if (type === "COMPANY" || type === "SYSTEM") return "recruiter";
  if (type === "CANDIDATE") return "candidate";
  return null;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [loggedOut, setLoggedOut] = useState(false);
  const [accountLockedNotice, setAccountLockedNotice] = useState(false);
  const { toast } = useToast();

  // Nhiều nơi cùng nghe SSE; báo theo cờ để chỉ hiện một toast.
  useEffect(() => {
    if (accountLockedNotice) toast(ACCOUNT_LOCKED_MESSAGE);
  }, [accountLockedNotice, toast]);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setLoading(false);
      return;
    }
    authApi
      .me()
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await authApi.login(email, password);
    setAccountLockedNotice(false);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const loginWithGoogle = useCallback(async (credential: string) => {
    const res = await authApi.google(credential);
    setAccountLockedNotice(false);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const applySession = useCallback((res: AuthResponse) => {
    setAccountLockedNotice(false);
    setToken(res.token);
    setUser(res.user);
  }, []);

  const register = useCallback(
    (input: RegisterBody) => authApi.register(input),
    []
  );

  const verifyEmail = useCallback(async (token: string) => {
    const res = await authApi.verifyEmail(token);
    setAccountLockedNotice(false);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const chooseRole = useCallback(async (accountType: "CANDIDATE" | "COMPANY", company?: CompanyInfoInput) => {
    const res = await authApi.chooseRole(accountType, company);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const refreshUser = useCallback(async () => {
    if (!getToken()) return;
    const me = await authApi.me();
    setUser(me);
  }, []);

  const logout = useCallback(() => {
    if (getToken()) void authApi.logout().catch(() => {});
    setLoggedOut(true);
    setToken(null);
    setUser(null);
  }, []);

  const accountLocked = useCallback(() => {
    setLoggedOut(false);
    setAccountLockedNotice(true);
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      login,
      loginWithGoogle,
      applySession,
      register,
      verifyEmail,
      chooseRole,
      refreshUser,
      logout,
      accountLocked,
      accountLockedNotice,
      loggedOut: loggedOut && !user,
      can: (need: PermissionRequirement) => hasPermission(user, need),
      headerMode: roleToHeader(user?.accountType),
      uiRole: roleToUi(user?.accountType),
    }),
    [user, loading, login, loginWithGoogle, applySession, register, verifyEmail, chooseRole, refreshUser, logout, loggedOut, accountLocked, accountLockedNotice]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
