import { FormEvent, useEffect, useRef, useState } from "react";
import { Answer, get, Passage, Rev, revName, titleCase } from "./api";

const EXAMPLES = [
  "What happens after too many failed logon attempts?",
  "When should a session lock?",
  "What should an audit record contain?",
  "Who reviews audit records?",
  "What is the best pizza topping?",
];

export default function Ask({ compare }: { compare: (id: string) => void }) {
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [rev, setRev] = useState<Rev>("r5");
  const [result, setResult] = useState<Answer | null>(null);
  const [chosen, setChosen] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const latest = useRef(0);

  async function ask(text: string, revision: Rev) {
    if (text.trim().length < 3) return;
    const request = ++latest.current;
    setBusy(true);
    setError("");
    try {
      const found = await get<Answer>(`/api/ask?q=${encodeURIComponent(text.trim())}&rev=${revision}`);
      if (request !== latest.current) return;
      setResult(found);
      setChosen(0);
    } catch {
      if (request === latest.current) setError("The search did not run. Check that the server is up and try again.");
    } finally {
      if (request === latest.current) setBusy(false);
    }
  }

  useEffect(() => {
    ask(EXAMPLES[0], "r5");
  }, []);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    ask(question, rev);
  };
  const passage = result?.passages[chosen];
  const focus = result?.supported && chosen === 0 ? result.answer!.lines : [];

  return (
    <main className="ask">
      <section className="side">
        <form onSubmit={submit}>
          <textarea
            value={question}
            maxLength={300}
            rows={2}
            aria-label="Question"
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && submit(e)}
          />
          <div className="row">
            {(["r5", "r4"] as Rev[]).map((r) => (
              <button
                type="button"
                key={r}
                className={`toggle ${rev === r ? "on" : ""}`}
                onClick={() => {
                  setRev(r);
                  ask(question, r);
                }}
              >
                {revName(r)}
              </button>
            ))}
            <button className="primary" disabled={busy || question.trim().length < 3}>
              {busy ? "Reading..." : "Find it"}
            </button>
          </div>
        </form>
        <div className="examples">
          {EXAMPLES.map((e) => (
            <button
              key={e}
              onClick={() => {
                setQuestion(e);
                ask(e, rev);
              }}
            >
              {e}
            </button>
          ))}
        </div>
        {error && <p className="error">{error}</p>}
        {result && !result.supported && (
          <div className="answer none">
            <strong>Not enough evidence</strong>
            <p>Nothing in {revName(result.rev)} answers this well enough to quote. The closest passages are listed below.</p>
          </div>
        )}
        {result?.supported && result.answer && (
          <div className="answer">
            <blockquote>{result.answer.sentence}</blockquote>
            <cite>
              {result.passages[0].id}, {titleCase(result.passages[0].title)}
            </cite>
            {result.answer.left_to_you && (
              <p className="note">The standard leaves the bracketed value for each organization to set.</p>
            )}
          </div>
        )}
        {result && (
          <ol className="hits">
            {result.passages.map((p, i) => (
              <li key={p.id}>
                <button className={i === chosen ? "on" : ""} onClick={() => setChosen(i)}>
                  <b>{p.id}</b>
                  <span>{titleCase(p.title)}</span>
                  <em>{p.part === "guidance" ? "guidance" : "requirement"}</em>
                </button>
              </li>
            ))}
          </ol>
        )}
      </section>
      {passage ? <Page passage={passage} focus={focus} compare={compare} /> : <section className="reader empty">Opening the document...</section>}
    </main>
  );
}

function Page({ passage, focus, compare }: { passage: Passage; focus: number[]; compare: (id: string) => void }) {
  const pages = [...new Set(passage.lines.map((l) => l.page))];
  const start = passage.lines[focus[0] ?? 0].page;
  const [page, setPage] = useState(start);
  const mark = useRef<HTMLDivElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const [loaded, setLoaded] = useState("");
  const source = `/api/page/${passage.rev}/${page}.png`;

  useEffect(() => setPage(start), [passage, start]);
  useEffect(() => {
    if (loaded === source && mark.current && scroller.current) {
      scroller.current.scrollTo({ top: mark.current.offsetTop - 120, behavior: "smooth" });
    }
  }, [loaded, source, passage, focus]);

  const first = passage.lines.findIndex((l, i) => l.page === page && (focus.length === 0 || focus.includes(i)));
  return (
    <section className="reader">
      <div className="bar">
        <span>
          {revName(passage.rev)}, PDF page {page}
        </span>
        {pages.length > 1 && (
          <span>
            {pages.map((n) => (
              <button key={n} className={`toggle ${n === page ? "on" : ""}`} onClick={() => setPage(n)}>
                {n}
              </button>
            ))}
          </span>
        )}
        <button className="link" onClick={() => compare(passage.id)}>
          Compare {passage.id} across revisions
        </button>
      </div>
      <div className="scroll" ref={scroller}>
        <div className="sheet">
          <img src={source} alt={`Page ${page}`} onLoad={() => setLoaded(source)} />
          {passage.lines.map((line, i) => {
            if (line.page !== page) return null;
            const [l, t, r, b] = line.box;
            return (
              <div
                key={i}
                ref={i === first ? mark : undefined}
                className={focus.includes(i) ? "mark strong" : "mark"}
                style={{ left: `${l * 100}%`, top: `${t * 100}%`, width: `${(r - l) * 100}%`, height: `${(b - t) * 100}%` }}
              />
            );
          })}
        </div>
      </div>
    </section>
  );
}
