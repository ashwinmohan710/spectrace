export type Rev = "r4" | "r5";
export type Line = { page: number; box: [number, number, number, number]; text: string };
export type Passage = {
  rev: Rev;
  id: string;
  title: string;
  part: "statement" | "guidance";
  text: string;
  lines: Line[];
  score: number;
};
export type Answer = {
  question: string;
  rev: Rev;
  supported: boolean;
  answer: { sentence: string; left_to_you: boolean; lines: number[] } | null;
  passages: Passage[];
};
export type Change = { id: string; title: string; status: "new" | "reworded" | "same" | "withdrawn"; similarity: number };
type View = { title: string; withdrawn: boolean; statement: string; guidance: string; lines: Line[] } | null;
export type Op = [string, string, string];
export type Control = { id: string; r4: View; r5: View; diff: { statement: Op[]; guidance: Op[] } };

export async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

export const revName = (rev: Rev) => (rev === "r4" ? "Revision 4" : "Revision 5");

export const titleCase = (title: string) =>
  title.toLowerCase().replace(/(^|[\s(|/-])([a-z])/g, (_, a, b) => a + b.toUpperCase()).replace(/ \| /g, ": ").replace(/ (And|Of|For|The|To|On|In|Or) /g, (w) => w.toLowerCase());
