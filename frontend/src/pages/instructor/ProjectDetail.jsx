import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../../api/api";
import MaterialsTab from "./MaterialsTab";
import QuestionsTab from "./QuestionsTab";
import ExportTab from "./ExportTab";

export default function ProjectDetail() {
  const { id } = useParams();
  const [project, setProject] = useState(null);
  const [tab, setTab] = useState("materials");

  useEffect(() => {
    api.getProject(id).then((res) => setProject(res.data));
  }, [id]);

  return (
    <div>
      <Link to="/instructor" className="muted">
        ← 프로젝트 목록
      </Link>
      <h2 style={{ marginTop: 8 }}>{project ? `${project.course_name} · ${project.lesson_name}` : "불러오는 중..."}</h2>
      {project && <p className="muted">NCS: {project.ncs_code || "-"}</p>}

      <div className="tabs">
        <button className={tab === "materials" ? "active" : ""} onClick={() => setTab("materials")}>
          교재 처리
        </button>
        <button className={tab === "questions" ? "active" : ""} onClick={() => setTab("questions")}>
          문제 생성 / 검증
        </button>
        <button className={tab === "export" ? "active" : ""} onClick={() => setTab("export")}>
          DOCX 다운로드
        </button>
      </div>

      {tab === "materials" && <MaterialsTab projectId={id} />}
      {tab === "questions" && <QuestionsTab projectId={id} />}
      {tab === "export" && <ExportTab projectId={id} />}
    </div>
  );
}
