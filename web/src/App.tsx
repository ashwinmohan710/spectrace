import { useState } from "react";
import Ask from "./Ask";
import Changes from "./Changes";

export default function App() {
  const [view, setView] = useState<"ask" | "changes">("ask");
  const [control, setControl] = useState("AC-7");
  return (
    <>
      <header>
        <h1>SpecTrace</h1>
        <p>NIST SP 800-53, security and privacy controls</p>
        <nav>
          <button className={view === "ask" ? "on" : ""} onClick={() => setView("ask")}>
            Ask the standard
          </button>
          <button className={view === "changes" ? "on" : ""} onClick={() => setView("changes")}>
            Revision 4 to 5
          </button>
        </nav>
      </header>
      <div hidden={view !== "ask"}>
        <Ask
          compare={(id) => {
            setControl(id);
            setView("changes");
          }}
        />
      </div>
      {view === "changes" && <Changes selected={control} select={setControl} />}
    </>
  );
}
