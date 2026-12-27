// The Node side of on_node.py: one JSON request a line on standard input, one JSON answer a line on standard output.
import fs from "node:fs";
import readline from "node:readline";
import { pathToFileURL } from "node:url";
import path from "node:path";

const RT = "aidlc-workflow-status/scripts/aidlc_rt.mjs";
let $;
const unpack = (x) => {
  if (x === null || typeof x !== "object") return x;
  const [[kind, v]] = Object.entries(x);
  return kind === "missing" ? undefined : kind === "float" ? $.float(v) : kind === "dict" ? $.dict(v.map(([k, e]) => [unpack(k), unpack(e)])) : $[kind](v.map(unpack));
};
const pack = (x) => {
  if (x === undefined || x === null || typeof x === "boolean" || typeof x === "string") return x ?? null;
  if ($.isinstance(x, $.int)) return x;
  if ($.isinstance(x, $.float)) return { float: Number(x) };
  if ($.isinstance(x, $.dict)) return { dict: $.items(x).map(([k, v]) => [pack(k), pack(v)]) };
  for (const kind of ["tuple", "set", "list"]) if ($.isinstance(x, $[kind])) return { [kind]: Array.from(x, pack) };
  return $.repr(x);
};

for await (const line of readline.createInterface({ input: process.stdin })) {
  const q = JSON.parse(line);
  let answer, printed = "";
  try {
    process.chdir(q.cwd);
    const skills = path.join(q.file.split("/skills/")[0], "skills");
    $ ??= (await import(pathToFileURL(fs.realpathSync(path.join(skills, RT))))).default;
    $.std.sys.stdout.write = (x) => { printed += x; };
    const m = await import(pathToFileURL(fs.realpathSync(q.file)));
    if (q.op === "names") answer = { value: { dict: Object.keys(m).map((k) => [k, typeof m[k] === "function" ? "function" : "value"]) } };
    else if (q.op === "value") answer = { value: pack(m[q.name]) };
    else {
      const args = q.args.map(unpack);
      answer = { value: pack(m[q.name](...args)) };
      answer.args = args.map(pack);
    }
  } catch (e) {
    answer = { error: e.name, text: $ ? $.str(e) : String(e.stack) };
  }
  fs.writeSync(1, JSON.stringify({ ...answer, printed }) + "\n");
}
