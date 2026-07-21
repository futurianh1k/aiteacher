import { useEffect, useState } from "react";
import * as api from "../../api/api";
import InstructorQuestionCard from "../../components/InstructorQuestionCard";

export default function QuestionsTab({ projectId }) {
  const [questions, setQuestions] = useState(null);
  const [form, setForm] = useState({ multiple_choice: 3, short_answer: 2, practice: 1, difficulty: "medium", topic_query: "" });
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [scenarioForm, setScenarioForm] = useState({ scope: "", goal: "", difficulty: "medium" });
  const [scenarioBusy, setScenarioBusy] = useState(false);
  const [scenarioMsg, setScenarioMsg] = useState("");
  const [evalForm, setEvalForm] = useState({ purpose: "", multiple_choice: 5, short_answer: 3, practice: 1, total_points: 100 });
  const [evalBusy, setEvalBusy] = useState(false);
  const [evalMsg, setEvalMsg] = useState("");

  const load = () => api.listQuestions(projectId).then((res) => setQuestions(res.data));

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setError("");
    setGenerating(true);
    try {
      await api.generateQuestions({
        project_id: projectId,
        question_types: {
          multiple_choice: Number(form.multiple_choice) || 0,
          short_answer: Number(form.short_answer) || 0,
          practice: Number(form.practice) || 0,
        },
        difficulty: form.difficulty,
        topic_query: form.topic_query || null,
      });
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "생성 중 오류가 발생했습니다. 교재가 처리되었는지 확인하세요.");
    } finally {
      setGenerating(false);
    }
  };

  const handleScenario = async (e) => {
    e.preventDefault();
    setScenarioMsg("");
    if (!scenarioForm.scope || !scenarioForm.goal) {
      setScenarioMsg("범위와 목표를 입력하세요.");
      return;
    }
    setScenarioBusy(true);
    try {
      await api.generatePracticeScenario({ project_id: projectId, ...scenarioForm });
      setScenarioMsg("실습 시나리오가 생성되었습니다.");
      load();
    } catch (err) {
      setScenarioMsg(err.response?.data?.detail || "생성 실패 (실행 가능성 검증에 실패했을 수 있습니다).");
    } finally {
      setScenarioBusy(false);
    }
  };

  const handleEvalSet = async (e) => {
    e.preventDefault();
    setEvalMsg("");
    if (!evalForm.purpose) {
      setEvalMsg("평가 목적을 입력하세요.");
      return;
    }
    setEvalBusy(true);
    try {
      const res = await api.generateEvaluationSet({
        project_id: projectId,
        purpose: evalForm.purpose,
        ratios: {
          multiple_choice: Number(evalForm.multiple_choice) || 0,
          short_answer: Number(evalForm.short_answer) || 0,
          practice: Number(evalForm.practice) || 0,
        },
        total_points: Number(evalForm.total_points) || 100,
      });
      setEvalMsg(`평가 세트가 생성되었습니다 (문항 ${res.data.question_ids.length}개, 총점 ${res.data.total_points}점).`);
      load();
    } catch (err) {
      setEvalMsg(err.response?.data?.detail || "생성 실패");
    } finally {
      setEvalBusy(false);
    }
  };

  const filtered = questions?.filter((q) => filter === "all" || q.type === filter) || [];

  return (
    <div>
      <div className="card">
        <h3>문제 생성 (RAG 기반 + Verification Agent)</h3>
        <form onSubmit={handleGenerate}>
          <div className="grid-2">
            <div className="field">
              <label>객관식 수</label>
              <input type="number" min={0} value={form.multiple_choice} onChange={(e) => setForm({ ...form, multiple_choice: e.target.value })} />
            </div>
            <div className="field">
              <label>단답형 수</label>
              <input type="number" min={0} value={form.short_answer} onChange={(e) => setForm({ ...form, short_answer: e.target.value })} />
            </div>
            <div className="field">
              <label>실습형 수</label>
              <input type="number" min={0} value={form.practice} onChange={(e) => setForm({ ...form, practice: e.target.value })} />
            </div>
            <div className="field">
              <label>난이도</label>
              <select value={form.difficulty} onChange={(e) => setForm({ ...form, difficulty: e.target.value })}>
                <option value="easy">하</option>
                <option value="medium">중</option>
                <option value="hard">상</option>
              </select>
            </div>
          </div>
          <div className="field">
            <label>주제 검색어 (선택 - 비워두면 교재 전체에서 생성)</label>
            <input value={form.topic_query} onChange={(e) => setForm({ ...form, topic_query: e.target.value })} placeholder="예: 반복문, 함수 정의" />
          </div>
          {error && <div className="error-text">{error}</div>}
          <button className="btn" type="submit" disabled={generating}>
            {generating ? "생성 중 (RAG → 생성 → 검증)..." : "문제 생성"}
          </button>
        </form>
      </div>

      <button className="btn secondary small" style={{ marginBottom: 12 }} onClick={() => setShowAdvanced((v) => !v)}>
        {showAdvanced ? "고급 생성 도구 닫기" : "고급 생성 도구 (실습 시나리오 / 평가 세트)"}
      </button>

      {showAdvanced && (
        <div className="grid-2">
          <div className="card">
            <h3>실습 시나리오 생성 (F-05)</h3>
            <form onSubmit={handleScenario}>
              <div className="field">
                <label>범위</label>
                <input value={scenarioForm.scope} onChange={(e) => setScenarioForm({ ...scenarioForm, scope: e.target.value })} placeholder="예: 리스트 컴프리헨션" />
              </div>
              <div className="field">
                <label>목표</label>
                <input value={scenarioForm.goal} onChange={(e) => setScenarioForm({ ...scenarioForm, goal: e.target.value })} placeholder="예: 조건에 맞는 값 필터링 프로그램 작성" />
              </div>
              {scenarioMsg && <p className="muted">{scenarioMsg}</p>}
              <button className="btn secondary" type="submit" disabled={scenarioBusy}>
                {scenarioBusy ? "생성 중..." : "실습 시나리오 생성"}
              </button>
            </form>
          </div>
          <div className="card">
            <h3>평가 세트 생성 (F-06)</h3>
            <form onSubmit={handleEvalSet}>
              <div className="field">
                <label>평가 목적</label>
                <input value={evalForm.purpose} onChange={(e) => setEvalForm({ ...evalForm, purpose: e.target.value })} placeholder="예: 3차시 형성평가" />
              </div>
              <div className="row">
                <div className="field" style={{ flex: 1 }}>
                  <label>객관식</label>
                  <input type="number" min={0} value={evalForm.multiple_choice} onChange={(e) => setEvalForm({ ...evalForm, multiple_choice: e.target.value })} />
                </div>
                <div className="field" style={{ flex: 1 }}>
                  <label>단답형</label>
                  <input type="number" min={0} value={evalForm.short_answer} onChange={(e) => setEvalForm({ ...evalForm, short_answer: e.target.value })} />
                </div>
                <div className="field" style={{ flex: 1 }}>
                  <label>총점</label>
                  <input type="number" min={0} value={evalForm.total_points} onChange={(e) => setEvalForm({ ...evalForm, total_points: e.target.value })} />
                </div>
              </div>
              {evalMsg && <p className="muted">{evalMsg}</p>}
              <button className="btn secondary" type="submit" disabled={evalBusy}>
                {evalBusy ? "생성 중..." : "평가 세트 생성"}
              </button>
            </form>
          </div>
        </div>
      )}

      <div className="row" style={{ marginBottom: 12 }}>
        {["all", "multiple_choice", "short_answer", "practice"].map((t) => (
          <button key={t} className={`btn small ${filter === t ? "" : "secondary"}`} onClick={() => setFilter(t)}>
            {{ all: "전체", multiple_choice: "객관식", short_answer: "단답형", practice: "실습형" }[t]}
          </button>
        ))}
        <span className="muted">
          총 {questions?.length ?? 0}개 · 승인 {questions?.filter((q) => q.approval_status === "approved").length ?? 0}개
        </span>
      </div>

      {questions === null && <div className="skeleton" />}
      {questions && filtered.length === 0 && <div className="empty-state">아직 생성된 문제가 없습니다.</div>}
      {filtered.map((q) => (
        <InstructorQuestionCard key={q.id} question={q} onChanged={load} />
      ))}
    </div>
  );
}
