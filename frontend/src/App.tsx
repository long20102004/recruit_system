import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import { Loading } from "./components/common";
import { BrowserRouter } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { RegisterRecruiterPage } from "./pages/RegisterRecruiterPage";
import { ChooseRolePage } from "./pages/ChooseRolePage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { AccountSettingsPage } from "./pages/AccountSettingsPage";
import { CandidateApplicationsPage } from "./pages/candidate/CandidateApplicationsPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { accountPath, loginPath } from "./utils/account";
import { PublicHomePage } from "./pages/PublicHomePage";
import { LandingPage } from "./pages/LandingPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { CandidateHomePage } from "./pages/candidate/CandidateHomePage";
import { CandidateCvPage } from "./pages/candidate/CandidateCvPage";
import { CandidateCvEditorPage } from "./pages/candidate/CandidateCvEditorPage";
import { CandidateMatchingPage } from "./pages/candidate/CandidateMatchingPage";
import { CandidateJobDetailPage } from "./pages/candidate/CandidateJobDetailPage";
import { CandidateInterviewPage } from "./pages/candidate/CandidateInterviewPage";
import { RecruiterHomePage } from "./pages/recruiter/RecruiterHomePage";
import { RecruiterJobsPage } from "./pages/recruiter/RecruiterJobsPage";
import { RecruiterJobEditorPage } from "./pages/recruiter/RecruiterJobEditorPage";
import { RecruiterCandidatesPage } from "./pages/recruiter/RecruiterCandidatesPage";
import { RecruiterMatchingPage } from "./pages/recruiter/RecruiterMatchingPage";
import { RecruiterCvImportPage } from "./pages/recruiter/RecruiterCvImportPage";
import { RecruiterCvImportDetailPage } from "./pages/recruiter/RecruiterCvImportDetailPage";
import { RecruiterInterviewsPage } from "./pages/recruiter/RecruiterInterviewsPage";
import type { PermissionRequirement } from "./utils/permissions";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
// Màn dùng dữ liệu mẫu (src/api/mock), chờ nối API.
import { CandidateCvListPage } from "./pages/candidate/CandidateCvListPage";
import { CandidateSavedJobsPage } from "./pages/candidate/CandidateSavedJobsPage";
import { CandidateJobAlertsPage } from "./pages/candidate/CandidateJobAlertsPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { CompanyListPage } from "./pages/CompanyListPage";
import { CompanyDetailPage } from "./pages/CompanyDetailPage";
import { CompanyRegisterPage } from "./pages/recruiter/CompanyRegisterPage";
import { RecruiterCompanyPage } from "./pages/recruiter/RecruiterCompanyPage";
import { InvitationPage } from "./pages/InvitationPage";
import { InvitationsPage } from "./pages/InvitationsPage";
import { RecruiterRoleEditorPage } from "./pages/recruiter/RecruiterRoleEditorPage";
import { RecruiterRolesPage } from "./pages/recruiter/RecruiterRolesPage";
import { RecruiterTeamPage } from "./pages/recruiter/RecruiterTeamPage";
import { RecruiterCvSearchPage } from "./pages/recruiter/RecruiterCvSearchPage";
import { RecruiterInterviewResultsPage } from "./pages/recruiter/RecruiterInterviewResultsPage";
import { RecruiterApplicationDetailPage } from "./pages/recruiter/RecruiterApplicationDetailPage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminCompaniesPage } from "./pages/admin/AdminCompaniesPage";
import { AdminJobsPage } from "./pages/admin/AdminJobsPage";
import { AdminCvTemplatesPage } from "./pages/admin/AdminCvTemplatesPage";
import { AdminActionsPage } from "./pages/admin/AdminActionsPage";
import { AdminMenusPage } from "./pages/admin/AdminMenusPage";
import { AdminRoleEditorPage } from "./pages/admin/AdminRoleEditorPage";
import { AdminRolesPage } from "./pages/admin/AdminRolesPage";
import { AdminScreensPage } from "./pages/admin/AdminScreensPage";
import { AdminQuestionBankPage } from "./pages/admin/AdminQuestionBankPage";

/** Chặn route theo quyền (specs/012); perm dạng mảng = có một trong số đó là đủ. */
function RequireAuth({
  perm,
  children,
}: {
  perm?: PermissionRequirement;
  children: React.ReactNode;
}) {
  const { user, loading, can, loggedOut } = useAuth();
  const location = useLocation();
  if (loading) return <main className="wrap page-hl"><Loading variant="page" label="Đang tải…" /></main>;
  // Vừa bấm đăng xuất: về trang chủ, không mở trang đăng nhập kèm ?redirect.
  if (!user) return <Navigate to={loggedOut ? "/" : loginPath(location.pathname + location.search)} replace />;
  if (user.roleChosen === false) return <Navigate to="/choose-role" replace />;
  if (perm && !can(perm)) {
    const home = accountPath(user);
    return home === location.pathname ? <main className="wrap page-hl muted">Bạn không có quyền truy cập trang này.</main>
      : <Navigate to={home} replace />;
  }
  return children;
}

/** Ứng viên dùng trang Tổng quan (đã gộp danh sách việc làm); khách và recruiter giữ trang /jobs. */
function JobsGate() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <main className="page"><Loading variant="page" label="Đang tải…" /></main>;
  if (user?.accountType === "CANDIDATE") return <Navigate to={`/candidate${location.search}`} replace />;
  return <PublicHomePage />;
}

/** Chi tiết việc làm công khai: khách xem được mô tả đầy đủ; ứng viên đã đăng nhập dùng bản /candidate/jobs/:id. */
function JobDetailGate() {
  const { user, loading } = useAuth();
  const { jobId } = useParams();
  if (loading) return <main className="page"><Loading variant="page" label="Đang tải…" /></main>;
  if (user?.accountType === "CANDIDATE") return <Navigate to={`/candidate/jobs/${jobId}`} replace />;
  return <CandidateJobDetailPage />;
}

function HomeGate() {
  const { user, loading } = useAuth();
  if (loading) return <main className="page"><Loading variant="page" label="Đang tải…" /></main>;
  if (user) return <Navigate to={accountPath(user)} replace />;
  return <LandingPage />;
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<HomeGate />} />
      <Route path="/jobs" element={<JobsGate />} />
      <Route path="/jobs/:jobId" element={<JobDetailGate />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/register/recruiter" element={<RegisterRecruiterPage />} />
      <Route path="/choose-role" element={<ChooseRolePage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/invitation" element={<InvitationPage />} />
      <Route path="/invitations" element={<InvitationsPage />} />

      <Route
        path="/candidate"
        element={
          <RequireAuth perm="CAN_HOME:VIEW">
            <CandidateHomePage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/cv"
        element={
          <RequireAuth perm="CAN_CV:EDIT">
            <CandidateCvPage />
          </RequireAuth>
        }
      />
      {/* C04 · Tạo / sửa CV (C03 /candidate/cv chỉ dùng để tải file + AI trích xuất) */}
      <Route
        path="/candidate/cv/edit"
        element={
          <RequireAuth perm="CAN_CV:EDIT">
            <CandidateCvEditorPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/matching"
        element={
          <RequireAuth perm="CAN_MATCHING:VIEW">
            <CandidateMatchingPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/jobs/:jobId"
        element={
          <RequireAuth perm="CAN_MATCHING:VIEW">
            <CandidateJobDetailPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/applications"
        element={
          <RequireAuth perm="CAN_APPLICATIONS:VIEW">
            <CandidateApplicationsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/profile"
        element={
          <RequireAuth>
            <AccountSettingsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/interview"
        element={
          <RequireAuth perm="CAN_INTERVIEW:VIEW">
            <CandidateInterviewPage />
          </RequireAuth>
        }
      />

      <Route
        path="/recruiter"
        element={
          <RequireAuth perm="COM_HOME:VIEW">
            <RecruiterHomePage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/jobs/new"
        element={
          <RequireAuth perm="COM_JOBS:EDIT">
            <RecruiterJobEditorPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/jobs/:id/edit"
        element={
          <RequireAuth perm="COM_JOBS:EDIT">
            <RecruiterJobEditorPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/jobs"
        element={
          <RequireAuth perm="COM_JOBS:VIEW">
            <RecruiterJobsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/candidates"
        element={
          <RequireAuth perm="COM_APPLICATIONS:VIEW">
            <RecruiterCandidatesPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/matching"
        element={
          <RequireAuth perm="COM_MATCHING:VIEW">
            <RecruiterMatchingPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/cv-imports"
        element={
          <RequireAuth perm="COM_CV_IMPORT:VIEW">
            <RecruiterCvImportPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/cv-imports/:id"
        element={
          <RequireAuth perm="COM_CV_IMPORT:VIEW">
            <RecruiterCvImportDetailPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/interviews"
        element={
          <RequireAuth perm="COM_QUESTIONS:VIEW">
            <RecruiterInterviewsPage />
          </RequireAuth>
        }
      />

      <Route
        path="/admin/users"
        element={
          <RequireAuth perm="SYS_USERS:VIEW">
            <AdminUsersPage />
          </RequireAuth>
        }
      />
      {/* Màn dùng dữ liệu mẫu */}
      <Route path="/companies" element={<CompanyListPage />} />
      <Route path="/companies/:id" element={<CompanyDetailPage />} />
      <Route
        path="/notifications"
        element={
          <RequireAuth>
            <NotificationsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/cvs"
        element={
          <RequireAuth perm="CAN_CV:VIEW">
            <CandidateCvListPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/saved"
        element={
          <RequireAuth perm="CAN_SAVED_JOBS:VIEW">
            <CandidateSavedJobsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/candidate/alerts"
        element={
          <RequireAuth perm="CAN_HOME:VIEW">
            <CandidateJobAlertsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/company/register"
        element={
          <RequireAuth perm="COM_COMPANY:EDIT">
            <CompanyRegisterPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/company"
        element={
          <RequireAuth perm="COM_COMPANY:VIEW">
            <RecruiterCompanyPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/team"
        element={
          <RequireAuth perm="COM_MEMBERS:VIEW">
            <RecruiterTeamPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/roles"
        element={
          <RequireAuth perm="COM_ROLES:VIEW">
            <RecruiterRolesPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/roles/new"
        element={
          <RequireAuth perm="COM_ROLES:EDIT">
            <RecruiterRoleEditorPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/roles/:id"
        element={
          <RequireAuth perm="COM_ROLES:VIEW">
            <RecruiterRoleEditorPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/cv-search"
        element={
          <RequireAuth perm="COM_CV_SEARCH:VIEW">
            <RecruiterCvSearchPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/interview-results"
        element={
          <RequireAuth perm="COM_INTERVIEW_RESULTS:VIEW">
            <RecruiterInterviewResultsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/recruiter/candidates/:id"
        element={
          <RequireAuth perm="COM_APPLICATIONS:VIEW">
            <RecruiterApplicationDetailPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin"
        element={
          <RequireAuth perm="SYS_HOME:VIEW">
            <AdminDashboardPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/companies"
        element={
          <RequireAuth perm="SYS_COMPANIES:VIEW">
            <AdminCompaniesPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/jobs"
        element={
          <RequireAuth perm="SYS_JOBS:VIEW">
            <AdminJobsPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/cv-templates"
        element={
          <RequireAuth perm="SYS_CV_TEMPLATES:VIEW">
            <AdminCvTemplatesPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/questions"
        element={
          <RequireAuth perm="SYS_QUESTIONS:VIEW">
            <AdminQuestionBankPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/roles"
        element={
          <RequireAuth perm="SYS_ROLES:VIEW">
            <AdminRolesPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/roles/new"
        element={
          <RequireAuth perm="SYS_ROLES:EDIT">
            <AdminRoleEditorPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/roles/:id"
        element={
          <RequireAuth perm="SYS_ROLES:VIEW">
            <AdminRoleEditorPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/rbac/menus"
        element={
          <RequireAuth perm="SYS_MENUS:VIEW">
            <AdminMenusPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/rbac/screens"
        element={
          <RequireAuth perm="SYS_SCREENS:VIEW">
            <AdminScreensPage />
          </RequireAuth>
        }
      />
      <Route
        path="/admin/rbac/actions"
        element={
          <RequireAuth perm="SYS_ACTIONS:VIEW">
            <AdminActionsPage />
          </RequireAuth>
        }
      />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
