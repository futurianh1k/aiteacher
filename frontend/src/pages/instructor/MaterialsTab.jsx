import { useEffect, useRef, useState } from "react";
import * as api from "../../api/api";

const STATUS_BADGE = {
  uploaded: "muted",
  processing: "warning",
  active: "success",
  failed: "danger",
};

export default function MaterialsTab({ projectId }) {
  const [materials, setMaterials] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [jobProgress, setJobProgress] = useState(null);
  const fileInput = useRef(null);
  const pollRef = useRef(null);

  const load = () => api.listMaterials(projectId).then((res) => setMaterials(res.data));

  useEffect(() => {
    load();
    return () => clearInterval(pollRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const pollJob = (jobId) => {
    clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      const res = await api.getJob(jobId);
      setJobProgress(res.data);
      if (res.data.state === "succeeded" || res.data.state === "failed") {
        clearInterval(pollRef.current);
        setUploading(false);
        load();
      }
    }, 1200);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    const file = fileInput.current.files[0];
    if (!file) return;
    setError("");
    setUploading(true);
    setJobProgress(null);
    try {
      const res = await api.uploadMaterial(projectId, file);
      pollJob(res.data.id);
      fileInput.current.value = "";
    } catch (err) {
      setError(err.response?.data?.detail || "업로드에 실패했습니다.");
      setUploading(false);
    }
  };

  return (
    <div>
      <div className="card">
        <h3>교재 업로드 (PDF / DOCX)</h3>
        <p className="muted">
          업로드된 자료는 텍스트 추출 → 구조 분석 → Chunking → Embedding 파이프라인을 거쳐 문제 생성의 근거(RAG)로 사용됩니다.
        </p>
        <form onSubmit={handleUpload} className="row">
          <input type="file" accept=".pdf,.docx" ref={fileInput} disabled={uploading} />
          <button className="btn" type="submit" disabled={uploading}>
            {uploading ? "처리 중..." : "업로드"}
          </button>
        </form>
        {jobProgress && (
          <div style={{ marginTop: 12 }}>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
              <span className="muted">{jobProgress.current_step}</span>
              <span className="muted">{jobProgress.progress}%</span>
            </div>
            <div className="progress-bar">
              <div style={{ width: `${jobProgress.progress}%` }} />
            </div>
            {jobProgress.state === "failed" && <div className="error-text">처리 실패: {jobProgress.error}</div>}
          </div>
        )}
        {error && <div className="error-text">{error}</div>}
      </div>

      <div className="card">
        <h3>등록된 자료</h3>
        {materials === null && <div className="skeleton" />}
        {materials && materials.length === 0 && <div className="empty-state">등록된 교재가 없습니다.</div>}
        {materials && materials.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>파일명</th>
                <th>상태</th>
                <th>등록일</th>
                <th>오류</th>
              </tr>
            </thead>
            <tbody>
              {materials.map((m) => (
                <tr key={m.id}>
                  <td>{m.file_name}</td>
                  <td>
                    <span className={`badge ${STATUS_BADGE[m.status] || "muted"}`}>{m.status}</span>
                  </td>
                  <td>{new Date(m.created_at).toLocaleString("ko-KR")}</td>
                  <td className="muted">{m.error || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {materials && materials.some((m) => m.status === "failed") && (
          <p className="muted" style={{ marginTop: 10 }}>
            처리 실패한 자료는 관리자 화면에서 재시도할 수 있습니다 (UC-07).
          </p>
        )}
      </div>
    </div>
  );
}
