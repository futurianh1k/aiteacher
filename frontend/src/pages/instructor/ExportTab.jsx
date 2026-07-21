import { useEffect, useState } from "react";
import * as api from "../../api/api";

const TYPE_LABEL = { multiple_choice: "객관식", short_answer: "단답형", practice: "실습형" };

export default function ExportTab({ projectId }) {
  const [questions, setQuestions] = useState(null);
  const [selected, setSelected] = useState(new Set());
  const [variant, setVariant] = useState("instructor");
  const [includeCitation, setIncludeCitation] = useState(true);
  const [shuffle, setShuffle] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  useEffect(() => {
    api.listQuestions(projectId).then((res) => setQuestions(res.data));
  }, [projectId]);

  const approved = questions?.filter((q) => q.approval_status === "approved") || [];

  const toggle = (id) => {
    const next = new Set(selected);
    next.has(id) ? next.delete(id) : next.add(id);
    setSelected(next);
  };

  const selectAll = () => setSelected(new Set(approved.map((q) => q.id)));
  const clearAll = () => setSelected(new Set());

  const handleExport = async () => {
    setError("");
    setResult(null);
    if (selected.size === 0) {
      setError("내보낼 문제를 1개 이상 선택하세요.");
      return;
    }
    setExporting(true);
    try {
      const res = await api.exportDocx({
        project_id: projectId,
        question_ids: Array.from(selected),
        variant,
        include_citation: includeCitation,
        shuffle,
      });
      setResult(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "내보내기에 실패했습니다.");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div>
      <div className="card">
        <h3>DOCX 문제집 내보내기</h3>
        <p className="muted">승인(approved)된 문제만 내보낼 수 있습니다. 강사용은 정답·해설·근거를 포함하고, 학생용은 문제만 포함합니다.</p>
        <div className="grid-2">
          <div className="field">
            <label>버전</label>
            <select value={variant} onChange={(e) => setVariant(e.target.value)}>
              <option value="instructor">강사용 (정답지 포함)</option>
              <option value="student">학생용 (문제만)</option>
            </select>
          </div>
          <div className="field">
            <label>옵션</label>
            <div className="row">
              <label className="row" style={{ gap: 4 }}>
                <input type="checkbox" checked={includeCitation} onChange={(e) => setIncludeCitation(e.target.checked)} /> 근거 표시
              </label>
              <label className="row" style={{ gap: 4 }}>
                <input type="checkbox" checked={shuffle} onChange={(e) => setShuffle(e.target.checked)} /> 순서 무작위화
              </label>
            </div>
          </div>
        </div>
        <div className="row" style={{ marginBottom: 10 }}>
          <button className="btn secondary small" onClick={selectAll}>전체 선택</button>
          <button className="btn secondary small" onClick={clearAll}>선택 해제</button>
          <span className="muted">{selected.size}개 선택됨 / 승인 {approved.length}개</span>
        </div>
        {error && <div className="error-text">{error}</div>}
        <button className="btn" onClick={handleExport} disabled={exporting}>
          {exporting ? "생성 중..." : "DOCX 생성"}
        </button>
        {result && (
          <div style={{ marginTop: 12 }}>
            <a className="btn secondary" href={result.download_url} target="_blank" rel="noreferrer">
              {result.file_name} 다운로드
            </a>
          </div>
        )}
      </div>

      <div className="card">
        <h3>승인된 문제 선택</h3>
        {questions === null && <div className="skeleton" />}
        {questions && approved.length === 0 && <div className="empty-state">승인된 문제가 없습니다. 먼저 문제를 생성하고 검토/승인하세요.</div>}
        {approved.map((q) => (
          <label key={q.id} className="row" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
            <input type="checkbox" checked={selected.has(q.id)} onChange={() => toggle(q.id)} />
            <span className="badge">{TYPE_LABEL[q.type]}</span>
            <span>{q.concept}</span>
            <span className="muted">{q.body.slice(0, 50).replace(/\n/g, " ")}...</span>
          </label>
        ))}
      </div>
    </div>
  );
}
