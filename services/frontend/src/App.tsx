import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
  useLocation,
} from "react-router-dom";
import { Login } from "./pages/Login";
import { ConectaCallback } from "./pages/ConectaCallback";
import { SetPasswordPage } from "./pages/SetPasswordPage";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { NotificationDrawer } from "./components/NotificationDrawer";
import { NotificationToastContainer } from "./components/NotificationToast";
import { labelingEnabled } from "./config/features";
import { useAuth } from "./contexts/AuthContext";
import { Component, lazy, Suspense, type ReactNode } from "react";
import { fieldViewport, passwordPath, useFieldViewport } from "./config/fieldView";

const Dashboard = lazy(() => import("./pages/Dashboard").then((m) => ({ default: m.Dashboard })));
const Detections = lazy(() => import("./pages/Detections").then((m) => ({ default: m.Detections })));
const UsersPage = lazy(() => import("./pages/UsersPage").then((m) => ({ default: m.UsersPage })));
const HistoryPage = lazy(() => import("./pages/HistoryPage").then((m) => ({ default: m.HistoryPage })));
const CamerasSettingsPage = lazy(() => import("./pages/CamerasSettingsPage").then((m) => ({ default: m.CamerasSettingsPage })));
const CameraSnapshotsPage = lazy(() => import("./pages/CameraSnapshotsPage").then((m) => ({ default: m.CameraSnapshotsPage })));
const IndicadoresPage = lazy(() => import("./pages/IndicadoresPage").then((m) => ({ default: m.IndicadoresPage })));
const LabelingPage = lazy(() => import("./pages/LabelingPage").then((m) => ({ default: m.LabelingPage })));
const FieldDetections = lazy(() => import("./pages/field/FieldDetections"));
const FieldCameras = lazy(() => import("./pages/field/FieldCameras"));

class PageBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main className="p-4">
        <p role="alert">Não foi possível abrir a página.</p>
        <button type="button" className="mt-3 min-h-11 rounded-lg border px-3" onClick={() => window.location.reload()}>
          Tentar novamente
        </button>
      </main>
    );
  }
}

// Páginas só de administrador: quem não é volta para o painel.
function AdminOnly({ children }: { children: ReactNode }) {
  const { isAdmin, loading } = useAuth();
  if (loading) return null;
  return isAdmin ? <>{children}</> : <Navigate to="/dashboard" replace />;
}

// Senha provisória: leva para /trocar-senha antes de qualquer outra tela
// (o backend também bloqueia as rotas até a troca).
const PASSWORD_FREE_PATHS = ["/", "/login", "/login/callback", "/definir-senha", "/trocar-senha"];

function ForcePasswordChange() {
  const { user } = useAuth();
  const { pathname, search } = useLocation();
  if (user?.must_change_password && !PASSWORD_FREE_PATHS.includes(pathname)) {
    return <Navigate to={fieldViewport() ? passwordPath(pathname + search) : "/trocar-senha"} replace />;
  }
  return null;
}

function App() {
  const fieldView = useFieldViewport();
  return (
    <div className="fixed inset-0 h-dvh overflow-hidden bg-[#f8f9fa] md:w-[125%] md:h-[125vh] md:origin-top-left md:scale-[0.8]">
      <Router>
        <ForcePasswordChange />
        <PageBoundary>
          <Suspense fallback={<p role="status" className="p-4">Carregando painel…</p>}>
            <Routes>
              <Route path="/" element={<Login />} />
              <Route path="/login" element={<Login />} />
              <Route path="/login/callback" element={<ConectaCallback />} />
              <Route path="/definir-senha" element={<SetPasswordPage />} />
              <Route path="/trocar-senha" element={<ChangePasswordPage />} />
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/indicadores" element={<IndicadoresPage />} />
              <Route path="/detections" element={fieldView ? <FieldDetections /> : <Detections />} />
              {labelingEnabled && (
                <Route path="/rotulagem" element={<LabelingPage />} />
              )}
              <Route path="/users" element={<AdminOnly><UsersPage /></AdminOnly>} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/cameras" element={fieldView ? <FieldCameras /> : <CameraSnapshotsPage />} />
              <Route path="/settings/cameras" element={<AdminOnly><CamerasSettingsPage /></AdminOnly>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </PageBoundary>
        <NotificationDrawer />
        <NotificationToastContainer />
      </Router>
    </div>
  );
}

export default App;
