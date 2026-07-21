import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";
import Login from "./pages/Login";
import Register from "./pages/Register";
import InstructorHome from "./pages/instructor/InstructorHome";
import ProjectDetail from "./pages/instructor/ProjectDetail";
import StudentHome from "./pages/student/StudentHome";
import StudentProject from "./pages/student/StudentProject";
import AdminHome from "./pages/admin/AdminHome";

function RoleRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <div className="empty-state">불러오는 중...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={`/${user.role}`} replace />;
}

function App() {
  return (
    <div className="layout">
      <Navbar />
      <div className="main">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/" element={<RoleRedirect />} />

          <Route
            path="/instructor"
            element={
              <ProtectedRoute roles={["instructor", "admin"]}>
                <InstructorHome />
              </ProtectedRoute>
            }
          />
          <Route
            path="/instructor/projects/:id"
            element={
              <ProtectedRoute roles={["instructor", "admin"]}>
                <ProjectDetail />
              </ProtectedRoute>
            }
          />

          <Route
            path="/student"
            element={
              <ProtectedRoute roles={["student"]}>
                <StudentHome />
              </ProtectedRoute>
            }
          />
          <Route
            path="/student/projects/:id"
            element={
              <ProtectedRoute roles={["student"]}>
                <StudentProject />
              </ProtectedRoute>
            }
          />

          <Route
            path="/admin"
            element={
              <ProtectedRoute roles={["admin"]}>
                <AdminHome />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<RoleRedirect />} />
        </Routes>
      </div>
    </div>
  );
}

export default App;
