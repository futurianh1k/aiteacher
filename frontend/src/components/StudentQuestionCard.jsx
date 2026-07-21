import { useState } from "react";
import CodeText from "./CodeText";
import * as api from "../api/api";

const TYPE_LABEL = { multiple_choice: "객관식", short_answer: "단답형", practice: "실습형" };
const DIFF_LABEL = { easy: "하", medium: "중", hard: "상" };

export default function StudentQuestionCard({ question }) {
  const [selectedOption, setSelectedOption] = useState(null);
  const [textAnswer, setTextAnswer] = useState("");
  const [result, setResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [coaching, setCoaching] = useState(null);
  const [coachingLoading, setCoachingLoading] = useState(false);
  const [error, setError] = useState("");

  const submit = async (answerText) => {
    setSubmitting(true);
    setError("");
    try {
      const res = await api.submitAnswer({ question_id: question.id, answer: answerText });
      setResult(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "제출에 실패했습니다.");
    } finally {
      setSubmitting(false);
    }
  };

  const loadCoaching = async () => {
    if (!result) return;
    setCoachingLoading(true);
    try {
      const res = await api.getCoaching(result.id);
      setCoaching(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "코칭 정보를 불러오지 못했습니다.");
    } finally {
      setCoachingLoading(false);
    }
  };

  return (
    <div className="question-card">
      <div className="row" style={{ marginBottom: 6 }}>
        <span className="badge">{TYPE_LABEL[question.type]}</span>
        <span className="badge muted">난이도 {DIFF_LABEL[question.difficulty]}</span>
        <span className="muted">{question.concept}</span>
      </div>
      <CodeText text={question.body} />

      {question.type === "multiple_choice" && !result && (
        <ul className="option-list">
          {(question.options || []).map((o, i) => (
            <li key={i} className={selectedOption === o ? "selected" : ""} onClick={() => setSelectedOption(o)}>
              {i + 1}. {o}
            </li>
          ))}
        </ul>
      )}

      {question.type !== "multiple_choice" && !result && (
        <div className="field" style={{ marginTop: 10 }}>
          <textarea
            rows={question.type === "practice" ? 5 : 2}
            value={textAnswer}
            onChange={(e) => setTextAnswer(e.target.value)}
            placeholder={question.type === "practice" ? "코드 또는 풀이 과정을 작성하세요" : "답을 입력하세요"}
          />
        </div>
      )}

      {!result && (
        <button
          className="btn small"
          style={{ marginTop: 10 }}
          disabled={submitting || (question.type === "multiple_choice" ? !selectedOption : !textAnswer.trim())}
          onClick={() => submit(question.type === "multiple_choice" ? selectedOption : textAnswer)}
        >
          {submitting ? "채점 중..." : "제출"}
        </button>
      )}

      {result && (
        <div style={{ marginTop: 10 }}>
          {result.is_correct === true && <span className="badge success">정답입니다</span>}
          {result.is_correct === false && <span className="badge danger">오답입니다</span>}
          {result.is_correct === null && <span className="badge warning">강사 검토 대기 (보조 평가)</span>}
          <p className="muted" style={{ marginTop: 6 }}>
            제출 답안: {result.answer}
          </p>
          {result.grading_evidence && <p className="muted">{result.grading_evidence}</p>}

          {result.is_correct === false && !coaching && (
            <button className="btn secondary small" onClick={loadCoaching} disabled={coachingLoading}>
              {coachingLoading ? "코칭 생성 중..." : "오답 코칭 보기"}
            </button>
          )}

          {coaching && (
            <div className="card" style={{ marginTop: 10, background: "#fafbfe" }}>
              <p>
                <b>왜 틀렸나요:</b> {coaching.why_wrong}
              </p>
              <p>
                <b>개념 설명:</b> {coaching.concept_explanation}
              </p>
              <p>
                <b>복습 방법:</b>
              </p>
              <ul>
                {coaching.review_steps.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
              {!coaching.grounded && <p className="error-text">근거가 부족하여 강사 확인이 필요합니다.</p>}
              {coaching.citations?.map((c, i) => (
                <div className="citation-box" key={i}>
                  {c.file_name} — {c.excerpt.slice(0, 150)}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
      {error && <div className="error-text">{error}</div>}
    </div>
  );
}
