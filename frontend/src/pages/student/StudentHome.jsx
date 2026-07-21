import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../../api/api";

export default function StudentHome() {
  const [projects, setProjects] = useState(null);

  useEffect(() => {
    api.listProjects().then((res) => setProjects(res.data));
  }, []);

  return (
    <div>
      <h2>학습 가능한 과정</h2>
      {projects === null && <div className="skeleton" style={{ height: 80 }} />}
      {projects && projects.length === 0 && <div className="empty-state">아직 등록된 과정이 없습니다.</div>}
      {projects &&
        projects.map((p) => (
          <Link key={p.id} to={`/student/projects/${p.id}`} style={{ display: "block" }}>
            <div className="card" style={{ cursor: "pointer" }}>
              <h3 style={{ margin: 0 }}>
                {p.course_name} · {p.lesson_name}
              </h3>
              <div className="muted">NCS: {p.ncs_code || "-"}</div>
            </div>
          </Link>
        ))}
    </div>
  );
}
