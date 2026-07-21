import { useEffect, useState } from "react";
import * as api from "../../api/api";

const STATE_BADGE = { pending: "muted", running: "warning", succeeded: "success", failed: "danger" };

export default function AdminHome() {
  const [runs, setRuns] = useState(null);
  const [stateFilter, setStateFilter] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [msg, setMsg] = useState("");

  const load = () => api.listAgentRuns(stateFilter ? { state: stateFilter } : {}).then((res) => setRuns(res.data));

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stateFilter]);

  const retry = async (run) => {
    setBusyId(run.id);
    setMsg("");
    try {
      await api.retryJob(run.id, "관리자 화면에서 재시도");
      setMsg(`재시도 작업이 생성되었습니다 (원본: ${run.id.slice(0, 8)}).`);
      load();
    } catch (err) {
      setMsg(err.response?.data?.detail || "재시도에 실패했습니다.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <h2>운영 관리 (AgentRun)</h2>
      <p className="muted">모든 Agent 실행 이력을 추적하고, 실패한 문서 처리 작업을 재시도할 수 있습니다 (UC-07).</p>

      <div className="row" style={{ marginBottom: 12 }}>
        {["", "running", "succeeded", "failed"].map((s) => (
          <button key={s || "all"} className={`btn small ${stateFilter === s ? "" : "secondary"}`} onClick={() => setStateFilter(s)}>
            {{ "": "전체", running: "진행중", succeeded: "성공", failed: "실패" }[s]}
          </button>
        ))}
      </div>
      {msg && <p className="muted">{msg}</p>}

      <div className="card">
        {runs === null && <div className="skeleton" />}
        {runs && runs.length === 0 && <div className="empty-state">실행 이력이 없습니다.</div>}
        {runs && runs.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>유형</th>
                <th>상태</th>
                <th>모델</th>
                <th>진행률</th>
                <th>오류</th>
                <th>생성일</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td>{r.run_type}</td>
                  <td>
                    <span className={`badge ${STATE_BADGE[r.state]}`}>{r.state}</span>
                  </td>
                  <td>{r.model}</td>
                  <td>{r.progress}%</td>
                  <td className="muted" style={{ maxWidth: 220 }}>
                    {r.error || "-"}
                  </td>
                  <td>{new Date(r.created_at).toLocaleString("ko-KR")}</td>
                  <td>
                    {r.state === "failed" && r.retryable && r.run_type === "document_processing" && (
                      <button className="btn small secondary" disabled={busyId === r.id} onClick={() => retry(r)}>
                        재시도
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
