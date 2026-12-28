import { useEffect, useMemo, useState } from "react";
import { Change, Control, get, Op, titleCase } from "./api";

const STATUS = { new: "New in 5", reworded: "Reworded", withdrawn: "Withdrawn in 5", same: "Unchanged" } as const;
type Status = keyof typeof STATUS;

export default function Changes({ selected, select }: { selected: string; select: (id: string) => void }) {
  const [rows, setRows] = useState<Change[]>([]);
  const [family, setFamily] = useState(selected.slice(0, 2));
  const [status, setStatus] = useState<Status | "all">("all");
  const [control, setControl] = useState<Control | null>(null);

  useEffect(() => {
    get<Change[]>("/api/changes").then(setRows);
  }, []);
  useEffect(() => {
    let current = true;
    get<Control>(`/api/control/${encodeURIComponent(selected)}`).then((c) => current && setControl(c));
    return () => {
      current = false;
    };
  }, [selected]);

  const families = useMemo(() => [...new Set(rows.map((r) => r.id.slice(0, 2)))], [rows]);
  const inFamily = rows.filter((r) => r.id.startsWith(family));
  const shown = inFamily.filter((r) => status === "all" || r.status === status);

  return (
    <main className="changes">
      <section className="side">
        <div className="families">
          {families.map((f) => (
            <button key={f} className={f === family ? "on" : ""} onClick={() => setFamily(f)}>
              {f}
            </button>
          ))}
        </div>
        <div className="filters">
          <button className={status === "all" ? "on" : ""} onClick={() => setStatus("all")}>
            All {inFamily.length}
          </button>
          {(Object.keys(STATUS) as Status[]).map((s) => (
            <button key={s} className={`${s} ${status === s ? "on" : ""}`} onClick={() => setStatus(s)}>
              {STATUS[s]} {inFamily.filter((r) => r.status === s).length}
            </button>
          ))}
        </div>
        <ul className="ledger">
          {shown.map((r) => (
            <li key={r.id}>
              <button className={r.id === selected ? "on" : ""} onClick={() => select(r.id)}>
                <i className={r.status} />
                <b>{r.id}</b>
                <span>{titleCase(r.title)}</span>
              </button>
            </li>
          ))}
          {shown.length === 0 && <li className="quiet">Nothing in {family} with that status.</li>}
        </ul>
      </section>
      {control && (
        <section className="compare">
          <h2>
            {control.id} <span>{titleCase((control.r5 ?? control.r4)!.title)}</span>
          </h2>
          <div className="columns">
            <Column control={control} rev="r4" />
            <Column control={control} rev="r5" />
          </div>
        </section>
      )}
    </main>
  );
}

function Column({ control, rev }: { control: Control; rev: "r4" | "r5" }) {
  const view = control[rev];
  const other = control[rev === "r4" ? "r5" : "r4"];
  const side = rev === "r4" ? 1 : 2;
  const text = (ops: Op[]) =>
    ops.map((op, i) => {
      if (!op[side]) return null;
      const marked = op[0] !== "equal" && other && !other.withdrawn;
      return (
        <span key={i} className={marked ? (rev === "r4" ? "gone" : "added") : ""}>
          {op[side]}{" "}
        </span>
      );
    });
  return (
    <article>
      <h3>{rev === "r4" ? "Revision 4, 2013" : "Revision 5, 2020"}</h3>
      {!view && <p className="quiet">Not in this revision.</p>}
      {view?.withdrawn && <p className="withdrawnNote">{view.statement || "Withdrawn."}</p>}
      {view && !view.withdrawn && (
        <>
          <p>{text(control.diff.statement)}</p>
          {control.diff.guidance.some((op) => op[side]) && (
            <>
              <h4>{rev === "r4" ? "Supplemental guidance" : "Discussion"}</h4>
              <p className="guidance">{text(control.diff.guidance)}</p>
            </>
          )}
        </>
      )}
    </article>
  );
}
