import { useState } from "react";
import CodeText from "./CodeText";
import * as api from "../api/api";

const TYPE_LABEL = { multiple_choice: "객관식", short_answer: "단답형", practice: "실습형" };
const DIFF_LABEL = { easy: "하", medium: "중", hard: "상" };

function ValidationBadge({ status }) {
  const map = { passed: ["success", "검증 통과"], failed: ["danger", "검증 실패"], draft: ["muted", "미검증"] };
  const [cls, label] = map[status] || ["muted", status];
  return <span className={`badge ${cls}`}>{label}</span>;
}

function ApprovalBadge({ status }) {
  return status === "approved" ? <span className="badge success">승인됨</span> : <span className="badge warning">검토 대기</span>;
}

export default function InstructorQuestionCard({ question, onChanged, selectable, selected, onToggleSelect }) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState(null);
  const [msg, setMsg] = useState("");

  const startEdit = () => {
    setDraft({
      body: question.body,
      answer: question.answer,
      explanation: question.explanation,
      difficulty: question.difficulty,
      options: (question.options || []).join("\n"),
      accepted_answers: (question.accepted_answers || []).join(", "),
    });
    setEditing(true);
  };

  const save = async () => {
    setBusy(true);
    setMsg("");
    try {
      const payload = {
        body: draft.body,
        answer: draft.answer,
        explanation: draft.explanation,
        difficulty: draft.difficulty,
      };
      if (question.type === "multiple_choice") {
        payload.options = draft.options.split("\n").map((s) => s.trim()).filter(Boolean);
      }
      if (question.type === "short_answer") {
        payload.accepted_answers = draft.accepted_answers.split(",").map((s) => s.trim()).filter(Boolean);
      }
      await api.patchQuestion(question.id, payload);
      setEditing(false);
      onChanged();
    } catch (err) {
      setMsg(err.response?.data?.detail || "저장 실패");
    } finally {
      setBusy(false);
    }
  };

  const verify = async () => {
    setBusy(true);
    setMsg("");
    try {
      await api.verifyQuestion(question.id);
      onChanged();
    } catch (err) {
      setMsg(err.response?.data?.detail || "검증 실패");
    } finally {
      setBusy(false);
    }
  };

  const approve = async () => {
    setBusy(true);
    setMsg("");
    try {
      await api.patchQuestion(question.id, { approval: "approved" });
      onChanged();
    } catch (err) {
      setMsg(err.response?.data?.detail || "승인 실패");
    } finally {
      setBusy(false);
    }
  };

  const latestVerification = question.verifications?.[question.verifications.length - 1];

  return (
    <div className="question-card">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <div className="row">
          {selectable && (
            <input type="checkbox" checked={!!selected} onChange={() => onToggleSelect(question.id)} disabled={question.approval_status !== "approved"} />
          )}
          <span className="badge">{TYPE_LABEL[question.type]}</span>
          <span className="badge muted">난이도 {DIFF_LABEL[question.difficulty]}</span>
          <ValidationBadge status={question.validation_status} />
          <ApprovalBadge status={question.approval_status} />
          <span className="muted">{question.concept}</span>
        </div>
        <div className="row">
          <button className="btn secondary small" onClick={verify} disabled={busy}>
            재검증
          </button>
          <button className="btn secondary small" onClick={startEdit} disabled={busy}>
            수정
          </button>
          <button className="btn small" onClick={approve} disabled={busy || question.validation_status !== "passed" || question.approval_status === "approved"}>
            승인
          </button>
        </div>
      </div>

      {!editing ? (
        <>
          <CodeText text={question.body} />
          {question.type === "multiple_choice" && (
            <ul className="option-list">
              {(question.options || []).map((o, i) => (
                <li key={i} className={o === question.answer ? "correct" : ""}>
                  {i + 1}. {o}
                </li>
              ))}
            </ul>
          )}
          {question.type === "short_answer" && (
            <p className="muted">허용 답안: {(question.accepted_answers || []).join(", ")}</p>
          )}
          {question.type === "practice" && question.scenario && (
            <div>
              <p><b>목표:</b> {question.scenario.goal}</p>
              <p><b>요구사항:</b></p>
              <ul>
                {(question.scenario.requirements || []).map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
              <p><b>평가 기준:</b> {(question.scenario.rubric || []).map((r) => `${r.criterion}(${r.points}점)`).join(", ")}</p>
            </div>
          )}
          {question.explanation && <p className="muted">해설: {question.explanation}</p>}
          {question.citations?.length > 0 && (
            <div className="citation-box">
              근거: {question.citations[0].file_name} — {question.citations[0].excerpt.slice(0, 150)}...
            </div>
          )}
          {latestVerification && !latestVerification.passed && (
            <div className="error-text">검증 이슈: {(latestVerification.issues || []).join(" / ")}</div>
          )}
        </>
      ) : (
        <div>
          <div className="field">
            <label>본문</label>
            <textarea rows={4} value={draft.body} onChange={(e) => setDraft({ ...draft, body: e.target.value })} />
          </div>
          {question.type === "multiple_choice" && (
            <div className="field">
              <label>선택지 (줄바꿈으로 구분)</label>
              <textarea rows={4} value={draft.options} onChange={(e) => setDraft({ ...draft, options: e.target.value })} />
            </div>
          )}
          <div className="field">
            <label>정답</label>
            <input value={draft.answer} onChange={(e) => setDraft({ ...draft, answer: e.target.value })} />
          </div>
          {question.type === "short_answer" && (
            <div className="field">
              <label>허용 답안 (쉼표로 구분)</label>
              <input value={draft.accepted_answers} onChange={(e) => setDraft({ ...draft, accepted_answers: e.target.value })} />
            </div>
          )}
          <div className="field">
            <label>해설</label>
            <textarea rows={2} value={draft.explanation} onChange={(e) => setDraft({ ...draft, explanation: e.target.value })} />
          </div>
          <div className="field">
            <label>난이도</label>
            <select value={draft.difficulty} onChange={(e) => setDraft({ ...draft, difficulty: e.target.value })}>
              <option value="easy">하</option>
              <option value="medium">중</option>
              <option value="hard">상</option>
            </select>
          </div>
          <div className="row">
            <button className="btn" onClick={save} disabled={busy}>
              저장 (재검증 필요)
            </button>
            <button className="btn secondary" onClick={() => setEditing(false)} disabled={busy}>
              취소
            </button>
          </div>
        </div>
      )}
      {msg && <div className="error-text">{msg}</div>}
    </div>
  );
}
