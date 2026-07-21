import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../../api/api";
import StudentQuestionCard from "../../components/StudentQuestionCard";

const LEVEL_LABEL = { reinforce: "보강 필요", maintain: "유지", advance: "심화 진행" };
const LEVEL_BADGE = { reinforce: "danger", maintain: "warning", advance: "success" };

export default function StudentProject() {
  const { id } = useParams();
  const [project, setProject] = useState(null);
  const [tab, setTab] = useState("solve");
  const [questions, setQuestions] = useState(null);
  const [history, setHistory] = useState(null);
  const [recommendation, setRecommendation] = useState(null);
  const [recLoading, setRecLoading] = useState(false);
  const [recConcept, setRecConcept] = useState("");
  const [recError, setRecError] = useState("");

  useEffect(() => {
    api.getProject(id).then((res) => setProject(res.data));
    api.enrollStudent(id).catch(() => {});
  }, [id]);

  useEffect(() => {
    if (tab === "solve" && !questions) {
      api.listQuestions(id).then((res) => setQuestions(res.data));
    }
    if (tab === "history") {
      api.myHistory(id).then((res) => setHistory(res.data));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, id]);

  const requestRecommendation = async () => {
    setRecLoading(true);
    setRecError("");
    try {
      const res = await api.getRecommendation({ project_id: id, concept: recConcept || null });
      setRecommendation(res.data);
    } catch (err) {
      setRecError(err.response?.data?.detail || "추천을 불러오지 못했습니다. 먼저 문제를 풀어 학습 이력을 쌓아보세요.");
    } finally {
      setRecLoading(false);
    }
  };

  return (
    <div>
      <Link to="/student" className="muted">
        ← 과정 목록
      </Link>
      <h2 style={{ marginTop: 8 }}>{project ? `${project.course_name} · ${project.lesson_name}` : "불러오는 중..."}</h2>

      <div className="tabs">
        <button className={tab === "solve" ? "active" : ""} onClick={() => setTab("solve")}>
          문제 풀이
        </button>
        <button className={tab === "history" ? "active" : ""} onClick={() => setTab("history")}>
          학습 이력
        </button>
        <button className={tab === "recommend" ? "active" : ""} onClick={() => setTab("recommend")}>
          맞춤 추천
        </button>
      </div>

      {tab === "solve" && (
        <div>
          {questions === null && <div className="skeleton" />}
          {questions && questions.length === 0 && <div className="empty-state">아직 풀 수 있는 문제가 없습니다.</div>}
          {questions?.map((q) => (
            <StudentQuestionCard key={q.id} question={q} />
          ))}
        </div>
      )}

      {tab === "history" && (
        <div className="card">
          <h3>개념별 학습 이력</h3>
          {history === null && <div className="skeleton" />}
          {history && history.length === 0 && <div className="empty-state">아직 학습 이력이 없습니다. 문제를 풀어보세요.</div>}
          {history && history.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>개념</th>
                  <th>시도</th>
                  <th>정답률</th>
                  <th>권장 수준</th>
                  <th>다음 행동</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.concept}>
                    <td>{h.concept}</td>
                    <td>{h.attempts}</td>
                    <td>{Math.round(h.correct_rate * 100)}%</td>
                    <td>
                      <span className={`badge ${LEVEL_BADGE[h.recommend_level]}`}>{LEVEL_LABEL[h.recommend_level]}</span>
                    </td>
                    <td className="muted">{h.next_action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "recommend" && (
        <div>
          <div className="card">
            <h3>적응형 문제 추천</h3>
            <p className="muted">학습 이력(정답률/오답 패턴)을 기반으로 다음에 풀면 좋은 문제와 난이도를 추천합니다.</p>
            <div className="row">
              <input placeholder="특정 개념 (선택)" value={recConcept} onChange={(e) => setRecConcept(e.target.value)} style={{ flex: 1, padding: "9px 12px", borderRadius: 8, border: "1px solid var(--border)" }} />
              <button className="btn" onClick={requestRecommendation} disabled={recLoading}>
                {recLoading ? "추천 계산 중..." : "추천 받기"}
              </button>
            </div>
            {recError && <div className="error-text">{recError}</div>}
          </div>

          {recommendation && (
            <div className="card">
              <h3>추천 결과: {recommendation.concept}</h3>
              <p className="muted">{recommendation.reason}</p>
              <p>
                권장 난이도: <span className="badge">{recommendation.difficulty}</span>
              </p>
              {recommendation.questions.map((q) => (
                <StudentQuestionCard key={q.id} question={q} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
