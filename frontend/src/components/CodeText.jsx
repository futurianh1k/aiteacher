const FENCE_RE = /```(?:python)?\n([\s\S]*?)```/g;

export default function CodeText({ text }) {
  if (!text) return null;
  const parts = [];
  let lastIndex = 0;
  let match;
  FENCE_RE.lastIndex = 0;
  while ((match = FENCE_RE.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push({ type: "text", content: text.slice(lastIndex, match.index) });
    }
    parts.push({ type: "code", content: match[1] });
    lastIndex = FENCE_RE.lastIndex;
  }
  if (lastIndex < text.length) {
    parts.push({ type: "text", content: text.slice(lastIndex) });
  }

  return (
    <>
      {parts.map((p, i) =>
        p.type === "code" ? (
          <pre key={i}>{p.content}</pre>
        ) : (
          <p key={i} style={{ whiteSpace: "pre-wrap", margin: "6px 0" }}>
            {p.content}
          </p>
        )
      )}
    </>
  );
}
