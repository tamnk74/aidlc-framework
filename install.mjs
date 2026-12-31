#!/usr/bin/env node
// Made from install.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import fs from "node:fs";
import nodeOs from "node:os";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { gunzipSync } from "node:zlib";
import vm from "node:vm";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const $ = (() => {
// What the scripts need of Python, for Node.js 22.13 or newer. Written by hand; tools/to_node.py copies it beside the scripts.
// Dicts keep their order and take tuples as keys, regular expressions follow Python's rules (Unicode \w and \b, `$` before a last
// newline), and 2.0 stays apart from 2. No packages.

const WIN = process.platform === "win32";
const isStr = (x) => typeof x === "string";

// ---- errors -------------------------------------------------------------------------------------------------
class BaseException extends Error {
  constructor(...args) {
    super(args.length ? str(args[0]) : "");
    this.args = tuple(args);
  }
  get name() { return this.constructor.name; }
  __str__() { return this.args.length === 0 ? "" : this.args.length === 1 ? str(this.args[0]) : repr(this.args); }
}
class SystemExit extends BaseException {
  constructor(code = null) { super(code); this.code = code; }
}
class KeyboardInterrupt extends BaseException {}
class Exception extends BaseException {}
class ValueError extends Exception {}
class TypeError_ extends Exception { get name() { return "TypeError"; } }
class AttributeError extends Exception {}
class LookupError extends Exception {}
class KeyError extends LookupError { __str__() { return this.args.length === 1 ? repr(this.args[0]) : super.__str__(); } }
class IndexError extends LookupError {}
class AssertionError extends Exception {}
class ImportError extends Exception {}
class ModuleNotFoundError extends ImportError {}
class RuntimeError extends Exception {}
class NotImplementedError extends RuntimeError {}
class StopIteration extends Exception {}
class SyntaxError_ extends Exception { get name() { return "SyntaxError"; } }
class EOFError extends Exception {}
class ArithmeticError extends Exception {}
class ZeroDivisionError extends ArithmeticError {}
class OverflowError extends ArithmeticError {}
class UnicodeError extends ValueError {}
class UnicodeDecodeError extends UnicodeError {}
class OSError extends Exception {
  __str__() { return this.args.length === 3 ? `[Errno ${this.args[0]}] ${this.args[1]}: ${repr(this.args[2])}` : super.__str__(); }
  get strerror() { return this.args[1] ?? null; }
}
class FileNotFoundError extends OSError {}
class FileExistsError extends OSError {}
class PermissionError extends OSError {}
class IsADirectoryError extends OSError {}
class NotADirectoryError extends OSError {}
class ConnectionError extends OSError {}
class TimeoutError extends OSError {}
class SubprocessError extends Exception {}
class TimeoutExpired extends SubprocessError {
  constructor(cmd, timeout) { super(cmd, timeout); }
  __str__() { return `Command '${str(this.args[0])}' timed out after ${str(this.args[1])} seconds`; }
}
class CalledProcessError extends SubprocessError {}
class JSONDecodeError extends ValueError {}
class TOMLDecodeError extends ValueError {}
class ReError extends Exception { get name() { return "error"; } }
class CsvError extends Exception {}
class TarError extends Exception {}
class HTTPException extends Exception {}
class URLError extends OSError { __str__() { return `<urlopen error ${str(this.args[0])}>`; } }
class SqliteError extends Exception {}

const OS_ERRORS = { ENOENT: [FileNotFoundError, 2, "No such file or directory"], EEXIST: [FileExistsError, 17, "File exists"],
  EACCES: [PermissionError, 13, "Permission denied"], EPERM: [PermissionError, 1, "Operation not permitted"],
  EISDIR: [IsADirectoryError, 21, "Is a directory"], ENOTDIR: [NotADirectoryError, 20, "Not a directory"],
  ENOTEMPTY: [OSError, 66, "Directory not empty"], ELOOP: [OSError, 62, "Too many levels of symbolic links"] };

function osError(e, path) {
  if (e instanceof BaseException || !e || !e.code) return e;
  const [cls, no, text] = OS_ERRORS[e.code] ?? [OSError, e.errno ?? 0, e.code];
  return new cls(no, text, path ?? e.path ?? "");
}
function io(path, f) {
  try { return f(); } catch (e) { throw osError(e, path); }
}

/** Does `except (types)` catch this? Node's own errors count as the Python ones they stand for. */
function is_error(e, ...types) {
  if (!types.length) return true;
  if (types.some((t) => typeof t === "function" && e instanceof t)) return true;
  if (e instanceof BaseException) return false;
  if (types.includes(Exception) || types.includes(BaseException)) return true;
  if (e instanceof TypeError) return types.includes(AttributeError) || types.includes(TypeError_);
  return !!(e && e.code && types.includes(OSError));
}
/** What `raise x` throws: an error, or a class to make one of. */
const error = (x) => (typeof x === "function" ? new x() : x);

// ---- numbers and text -----------------------------------------------------------------------------------------
/** A float with a whole value. Python prints it as 2.0, and JavaScript cannot tell it from 2. */
class Float {
  constructor(v) { this.v = v; }
  valueOf() { return this.v; }
}
const fl = (v) => (Number.isInteger(v) ? new Float(v) : v);
const isNum = (x) => typeof x === "number" || x instanceof Float || typeof x === "boolean";
const isFloat = (x) => x instanceof Float || (typeof x === "number" && !Number.isInteger(x));
function num(x) {
  if (typeof x === "number") return x;
  if (x instanceof Float) return x.v;
  if (typeof x === "boolean") return x ? 1 : 0;
  throw new TypeError_(`a number is needed, not '${typeName(x)}'`);
}

function floatRepr(v) {
  if (Number.isNaN(v)) return "nan";
  if (!Number.isFinite(v)) return v > 0 ? "inf" : "-inf";
  if (Object.is(v, -0)) return "-0.0";
  const a = Math.abs(v);
  if (a !== 0 && (a < 1e-4 || a >= 1e16)) {
    const [m, e] = v.toExponential().split("e");
    const n = Math.abs(Number(e));
    return `${m}e${Number(e) < 0 ? "-" : "+"}${n < 10 ? "0" : ""}${n}`;
  }
  const s = String(v);
  return /[.e]/.test(s) ? s : s + ".0";
}

function typeName(x) {
  if (x === null || x === undefined) return "NoneType";
  if (typeof x === "boolean") return "bool";
  if (typeof x === "string") return "str";
  if (isFloat(x)) return "float";
  if (typeof x === "number") return "int";
  if (x instanceof Tuple) return "tuple";
  if (Array.isArray(x)) return "list";
  if (x instanceof Dict) return x.constructor === Dict ? "dict" : x.constructor.name;
  if (x instanceof PySet) return "set";
  if (Buffer.isBuffer(x)) return "bytes";
  if (typeof x === "function") return "function";
  return x.name && x instanceof Error ? x.name : x.constructor?.name ?? "object";
}

function str(x) {
  if (typeof x === "string") return x;
  if (x === undefined && arguments.length === 0) return "";
  if (x === null || x === undefined) return "None";
  if (typeof x === "number") return Number.isInteger(x) ? (Math.abs(x) >= 1e21 ? BigInt(x).toString() : String(x)) : floatRepr(x);
  if (typeof x.__str__ === "function") return x.__str__();
  return x instanceof Error ? errorText(x) : repr(x);
}
const errorText = (e) => (e.code && OS_ERRORS[e.code] ? str(osError(e)) : e.message);

const ESCAPES = { "\n": "\\n", "\t": "\\t", "\r": "\\r", "\\": "\\\\" };
function repr(x) {
  if (x === null || x === undefined) return "None";
  if (x === true) return "True";
  if (x === false) return "False";
  if (typeof x === "number") return str(x);
  if (x instanceof Float) return floatRepr(x.v);
  if (typeof x === "string") {
    const q = x.includes("'") && !x.includes('"') ? '"' : "'";
    let out = "";
    for (const c of x) {
      if (c === q) out += "\\" + c;
      else if (ESCAPES[c]) out += ESCAPES[c];
      else if (/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}\p{Cs}\p{Co}\p{Cn}]|(?! )\p{Zs}/u.test(c)) {
        const n = c.codePointAt(0);
        out += n < 256 ? "\\x" + n.toString(16).padStart(2, "0") : n < 65536 ? "\\u" + n.toString(16).padStart(4, "0") : "\\U" + n.toString(16).padStart(8, "0");
      } else out += c;
    }
    return q + out + q;
  }
  if (x instanceof Tuple) return `(${Array.from(x, repr).join(", ")}${x.length === 1 ? "," : ""})`;
  if (Array.isArray(x)) return `[${x.map(repr).join(", ")}]`;
  if (x instanceof Counter) return `Counter({${items(x).map(([k, v]) => `${repr(k)}: ${repr(v)}`).join(", ")}})`;
  if (x instanceof Dict) return `{${items(x).map(([k, v]) => `${repr(k)}: ${repr(v)}`).join(", ")}}`;
  if (x instanceof PySet) return x.size ? `{${x.list().map(repr).join(", ")}}` : "set()";
  if (Buffer.isBuffer(x)) return "b" + repr(x.toString("latin1"));
  if (typeof x.__repr__ === "function") return x.__repr__();
  if (x instanceof Error) return `${x.name}(${x.args ? Array.from(x.args, repr).join(", ") : repr(x.message)})`;
  return `<${typeName(x)} object>`;
}

function int(x = 0, base = 10) {
  if (typeof x === "number") {
    if (!Number.isFinite(x)) throw new (Number.isNaN(x) ? ValueError : OverflowError)("cannot convert float to integer");
    return Math.trunc(x) + 0;
  }
  if (x instanceof Float || typeof x === "boolean") return num(x);
  if (Buffer.isBuffer(x)) x = x.toString();
  if (typeof x !== "string") throw new TypeError_(`int() argument must be a string, a bytes-like object or a real number, not '${typeName(x)}'`);
  const s = strip(x).replace(/(?<=[0-9a-zA-Z])_(?=[0-9a-zA-Z])/g, "").replace(/\p{Nd}/gu, digit);
  const ok = base === 16 ? /^[+-]?(0x)?[0-9a-f]+$/i : base === 8 ? /^[+-]?(0o)?[0-7]+$/ : base === 2 ? /^[+-]?(0b)?[01]+$/ : /^[+-]?\d+$/;
  if (!ok.test(s)) throw new ValueError(`invalid literal for int() with base ${base}: ${repr(x)}`);
  return base === 10 ? Number(s) : parseInt(s.replace(/0[xob]/i, ""), base);
}
/** ASCII for a decimal digit of any script. */
function digit(c) {
  if (c >= "0" && c <= "9") return c;
  let n = c.codePointAt(0), i = 0;
  while (i < 9 && /\p{Nd}/u.test(String.fromCodePoint(n - 1))) { n--; i++; }
  return String(i);
}
function float(x = 0) {
  if (isNum(x)) return fl(num(x));
  if (typeof x !== "string") throw new TypeError_(`float() argument must be a string or a real number, not '${typeName(x)}'`);
  const s = strip(x).replace(/(?<=\d)_(?=\d)/g, "");
  if (/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) return fl(Number(s));
  if (/^[+-]?inf(inity)?$/i.test(s)) return s[0] === "-" ? -Infinity : Infinity;
  if (/^[+-]?nan$/i.test(s)) return NaN;
  throw new ValueError(`could not convert string to float: ${repr(x)}`);
}
const bool = (x) => T(x);

/** The digits of |v| rounded to n places, ties to even on the exact value, as Python does. */
function fixed(v, n) {
  const a = Math.abs(v), out = a.toFixed(n);
  const exact = a.toFixed(Math.min(100, n + 40)), cut = exact.length - (Math.min(100, n + 40) - n);
  if (!/^\.?50*$/.test(exact.slice(cut))) return out;
  const down = exact.slice(0, cut).replace(/\.$/, "");
  return Number(down[down.length - 1]) % 2 === 0 ? down : out;
}
function round(x, n = null) {
  const v = num(x);
  if (n === null) {
    if (!Number.isFinite(v)) throw new ValueError("cannot convert float NaN to integer");
    return Number(fixed(v, 0)) * (v < 0 ? -1 : 1) + 0;
  }
  if (!isFloat(x)) return n >= 0 ? v : Math.round(v / 10 ** -n) * 10 ** -n;
  return fl(Number(fixed(v, n)) * (v < 0 ? -1 : 1));
}

const group3 = (s) => s.replace(/^\d+/, (d) => d.replace(/\B(?=(\d{3})+$)/g, ","));
function general(a, p) {
  if (a === 0) return "0";
  p = p === 0 ? 1 : p;
  const [m, e] = a.toExponential(p - 1).split("e"), x = Number(e);
  const trim = (s) => (s.includes(".") ? s.replace(/\.?0+$/, "") : s);
  if (x < -4 || x >= p) return `${trim(m)}e${x < 0 ? "-" : "+"}${String(Math.abs(x)).padStart(2, "0")}`;
  return trim(fixed(a, Math.max(0, p - 1 - x)));
}
/** format(x, spec) for the specs in use: [[fill]align][sign][0][width][,][.precision][type]. */
function fmt(x, spec) {
  if (!spec) return str(x);
  const m = /^(?:(.)?([<>=^]))?([+\- ])?#?(0)?(\d+)?(,|_)?(?:\.(\d+))?([a-zA-Z%])?$/u.exec(spec);
  if (!m) throw new ValueError(`Invalid format specifier '${spec}' for object of type '${typeName(x)}'`);
  let [, fill, align, sign, zero, width, comma, prec, type] = m;
  let body, neg = "";
  if (isNum(x) && type !== "s" && !(typeof x === "boolean" && !type)) {
    const v = num(x), a = Math.abs(v);
    neg = v < 0 || Object.is(v, -0) && isFloat(x) ? "-" : sign === "+" || sign === " " ? sign : "";
    const p = prec === undefined ? 6 : Number(prec);
    if (!Number.isFinite(v)) body = Number.isNaN(v) ? "nan" : "inf";
    else if (type === "f" || type === "F") body = fixed(v, p);
    else if (type === "%") body = fixed(v * 100, p) + "%";
    else if (type === "e") { const [d, e] = a.toExponential(p).split("e"); body = `${d}e${Number(e) < 0 ? "-" : "+"}${String(Math.abs(Number(e))).padStart(2, "0")}`; }
    else if (type === "g") body = general(a, p);
    else if (type === "x") body = a.toString(16);
    else if (type === "X") body = a.toString(16).toUpperCase();
    else if (type === "d" || type === undefined && !isFloat(x)) {
      if (isFloat(x)) throw new ValueError("Unknown format code 'd' for object of type 'float'");
      body = String(a);
    } else body = prec === undefined ? floatRepr(a) : general(a, p);
    if (comma) body = group3(body).replaceAll(",", comma);
    align ??= zero ? "=" : ">";
  } else {
    if (type === "d" || type === "f") throw new ValueError(`Unknown format code '${type}' for object of type '${typeName(x)}'`);
    body = str(x);
    if (prec !== undefined) body = body.slice(0, Number(prec));
    align ??= "<";
  }
  fill ??= zero ? "0" : " ";
  const gap = Math.max(0, Number(width ?? 0) - Array.from(neg + body).length);
  if (align === "=") return neg + fill.repeat(gap) + body;
  if (align === ">") return fill.repeat(gap) + neg + body;
  if (align === "^") return fill.repeat(Math.floor(gap / 2)) + neg + body + fill.repeat(Math.ceil(gap / 2));
  return neg + body + fill.repeat(gap);
}

// ---- containers ----------------------------------------------------------------------------------------------
class Tuple extends Array {
  static get [Symbol.species]() { return Array; }
}
function tuple(x = []) {
  const t = new Tuple();
  for (const v of iter(x)) t.push(v);
  return t;
}
const NONE = Symbol("None");
/** The Map key of a value: equal values, equal keys. */
function key(x) {
  if (typeof x === "string") return x;
  if (x === null || x === undefined) return NONE;
  if (typeof x === "number") return x;
  if (x instanceof Float) return x.v;
  if (typeof x === "boolean") return x ? 1 : 0;
  if (x instanceof Tuple) return "\0t" + Array.from(x, (v) => { const k = key(v); return typeof k === "symbol" ? "n" : (typeof k)[0] + String(k).length + ":" + String(k); }).join(",");
  if (Array.isArray(x) || x instanceof Dict) throw new TypeError_(`unhashable type: '${typeName(x)}'`);
  if (typeof x.__key__ === "function") return x.__key__();
  return x;
}
class Dict {
  constructor() { this.m = new Map(); }
  get size() { return this.m.size; }
  has(k) { return this.m.has(key(k)); }
  read(k) { const e = this.m.get(key(k)); return e === undefined ? undefined : e[1]; }
  write(k, v) {
    const h = key(k), e = this.m.get(h);
    if (e) e[1] = v; else this.m.set(h, tuple([k, v]));
    return this;
  }
  drop(k) { return this.m.delete(key(k)); }
  missing(k) { throw new KeyError(k); }
  [Symbol.iterator]() { return Array.from(this.m.values(), (e) => e[0])[Symbol.iterator](); }
}
class DefaultDict extends Dict {
  constructor(make) { super(); this.make = make; }
  missing(k) { const v = this.make(); this.write(k, v); return v; }
}
class Counter extends Dict {
  missing() { return 0; }
  count(x) {
    if (x instanceof Dict) for (const [k, v] of items(x)) this.write(k, plus(this.read(k) ?? 0, v));
    else for (const k of iter(x)) this.write(k, (this.read(k) ?? 0) + 1);
    return this;
  }
}
class PySet {
  constructor(x = []) { this.m = new Map(); for (const v of iter(x)) this.put(v); }
  get size() { return this.m.size; }
  has(v) { return this.m.has(key(v)); }
  put(v) { const k = key(v); if (!this.m.has(k)) this.m.set(k, v); }
  list() { return Array.from(this.m.values()); }
  [Symbol.iterator]() { return this.list()[Symbol.iterator](); }
  __key__() { return "\0s" + this.list().map((v) => String(key(v))).sort().join("\0"); }
}
const isPlain = (x) => x !== null && typeof x === "object" && Object.getPrototypeOf(x) === Object.prototype;
/** Takes the keyword arguments, a plain object, off the end of an argument list. */
const kwargs = (args) => (args.length && isPlain(args[args.length - 1]) ? args.pop() : {});
const kwobj = (d) => Object.fromEntries(items(d));

function dict(...args) {
  const d = new Dict(), kw = args.length > 1 ? kwargs(args) : {};
  if (args.length && args[0] !== undefined) fill(d, args[0]);
  for (const k of Object.keys(kw)) d.write(k, kw[k]);
  return d;
}
function fill(d, x) {
  if (x instanceof Dict) for (const e of x.m.values()) d.write(e[0], e[1]);
  else if (isPlain(x)) for (const k of Object.keys(x)) d.write(k, x[k]);
  else for (const p of iter(x)) { const [k, v] = unpack(p, 2); d.write(k, v); }
}
const set = (x = []) => new PySet(x);
const fromkeys = (ks, v = null) => { const d = new Dict(); for (const k of iter(ks)) d.write(k, v); return d; };

/** f(*a, name=v): the values that have a name go to their places after the others. */
const place = (args, at_) => { for (const i of Object.keys(at_)) args[i] = at_[i]; return Array.from(args); };

/** Something `for ... of` can go over. */
function iter(x) {
  if (Array.isArray(x) || typeof x === "string") return x;
  if (x && typeof x[Symbol.iterator] === "function") return x;
  throw new TypeError_(`'${typeName(x)}' object is not iterable`);
}
const arr = (x) => (Array.isArray(x) ? x : Array.from(iter(x)));
const list = (x = []) => Array.from(iter(x));
function unpack(x, n, star = false) {
  const a = arr(x);
  if (star ? a.length < n : a.length !== n)
    throw new ValueError(a.length > n ? `too many values to unpack (expected ${n})` : `not enough values to unpack (expected ${n}, got ${a.length})`);
  return a;
}
function len(x) {
  if (typeof x === "string" || Array.isArray(x) || Buffer.isBuffer(x)) return x.length;
  if (x instanceof Dict || x instanceof PySet) return x.size;
  if (x && typeof x.__len__ === "function") return x.__len__();
  throw new TypeError_(`object of type '${typeName(x)}' has no len()`);
}
/** Python's truth: empty containers, 0, "" and None are false. */
function T(x) {
  if (x === null || x === undefined || x === false || x === "" || x === 0) return false;
  if (typeof x !== "object") return true;
  if (Array.isArray(x) || Buffer.isBuffer(x)) return x.length > 0;
  if (x instanceof Dict || x instanceof PySet) return x.size > 0;
  if (x instanceof Float) return x.v !== 0;
  return typeof x.__bool__ === "function" ? x.__bool__() : true;
}
const or = (a, b) => (T(a) ? a : b());
const and = (a, b) => (T(a) ? b() : a);

function at(x, i) {
  if (x instanceof Dict) { const e = x.m.get(key(i)); return e === undefined ? x.missing(i) : e[1]; }
  if (Array.isArray(x) || typeof x === "string" || Buffer.isBuffer(x)) {
    if (!isNum(i) || isFloat(i)) throw new TypeError_(`${typeName(x)} indices must be integers or slices, not ${typeName(i)}`);
    const n = num(i), k = n < 0 ? x.length + n : n;
    if (k < 0 || k >= x.length) throw new IndexError(`${typeName(x) === "str" ? "string" : typeName(x)} index out of range`);
    return x[k];
  }
  if (x instanceof Match) return x.group(i);
  if (x && typeof x.__getitem__ === "function") return x.__getitem__(i);
  throw new TypeError_(`'${typeName(x)}' object is not subscriptable`);
}
function put(x, i, v) {
  if (x instanceof Dict) { x.write(i, v); return; }
  if (Array.isArray(x) && !(x instanceof Tuple)) {
    const k = i < 0 ? x.length + num(i) : num(i);
    if (k < 0 || k >= x.length) throw new IndexError("list assignment index out of range");
    x[k] = v;
    return;
  }
  throw new TypeError_(`'${typeName(x)}' object does not support item assignment`);
}
function del(x, i) {
  if (x instanceof Dict) { if (!x.drop(i)) throw new KeyError(i); return; }
  pop(x, i);
}
const refill = (x, v) => { const a = Array.from(iter(v)); x.length = 0; for (const e of a) x.push(e); };
function slice(x, a = null, b = null, step = null) {
  if (x === null || x === undefined || x instanceof Dict) throw new TypeError_(`'${typeName(x)}' object is not subscriptable`);
  const n = x.length, s = step === null ? 1 : num(step);
  let out;
  if (s === 1) {
    out = Buffer.isBuffer(x) ? x.subarray(a === null ? 0 : num(a), b === null ? n : num(b)) : x.slice(a === null ? 0 : num(a), b === null ? n : num(b));
  } else {
    const clamp = (v, lo, hi) => Math.min(Math.max(v < 0 ? v + n : v, lo), hi);
    const from = a === null ? (s > 0 ? 0 : n - 1) : clamp(num(a), s > 0 ? 0 : -1, s > 0 ? n : n - 1);
    const to = b === null ? (s > 0 ? n : -1) : clamp(num(b), s > 0 ? 0 : -1, s > 0 ? n : n - 1);
    out = [];
    for (let i = from; s > 0 ? i < to : i > to; i += s) out.push(x[i]);
    if (typeof x === "string") out = out.join("");
  }
  return x instanceof Tuple ? tuple(out) : out;
}

function eq(a, b) {
  if (a === b) return true;
  if (a === null || a === undefined || b === null || b === undefined) return (a ?? null) === (b ?? null);
  if (typeof a === "string" || typeof b === "string") return false;
  if (isNum(a) && isNum(b)) return num(a) === num(b);
  if (Array.isArray(a) && Array.isArray(b)) return a instanceof Tuple === b instanceof Tuple && a.length === b.length && a.every((v, i) => eq(v, b[i]));
  if (a instanceof Dict && b instanceof Dict) return a.size === b.size && items(a).every(([k, v]) => b.has(k) && eq(v, b.read(k)));
  if (a instanceof PySet && b instanceof PySet) return a.size === b.size && a.list().every((v) => b.has(v));
  if (Buffer.isBuffer(a) && Buffer.isBuffer(b)) return a.equals(b);
  return typeof a.__cmp__ === "function" && a.constructor === b.constructor ? a.__cmp__(b) === 0 : false;
}
function cmp(a, b, sign = "<") {
  if (typeof a === "string" && typeof b === "string") return a < b ? -1 : a > b ? 1 : 0;
  if (isNum(a) && isNum(b)) { const x = num(a), y = num(b); return x < y ? -1 : x > y ? 1 : x === y ? 0 : NaN; }
  if (Array.isArray(a) && Array.isArray(b) && a instanceof Tuple === b instanceof Tuple) {
    for (let i = 0; i < a.length && i < b.length; i++) if (!eq(a[i], b[i])) return cmp(a[i], b[i], sign);
    return a.length - b.length;
  }
  if (a && b && typeof a.__cmp__ === "function" && typeof b.__cmp__ === "function") return a.__cmp__(b, sign);
  throw new TypeError_(`'${sign}' not supported between instances of '${typeName(a)}' and '${typeName(b)}'`);
}
const subset = (a, b) => a.list().every((v) => b.has(v));
const bothSets = (a, b) => a instanceof PySet && b instanceof PySet;
const lt = (a, b) => (bothSets(a, b) ? a.size < b.size && subset(a, b) : cmp(a, b, "<") < 0);
const le = (a, b) => (bothSets(a, b) ? subset(a, b) : cmp(a, b, "<=") <= 0);
const gt = (a, b) => (bothSets(a, b) ? lt(b, a) : cmp(a, b, ">") > 0);
const ge = (a, b) => (bothSets(a, b) ? le(b, a) : cmp(a, b, ">=") >= 0);
function in_(x, c) {
  if (typeof c === "string") {
    if (typeof x !== "string") throw new TypeError_(`'in <string>' requires string as left operand, not ${typeName(x)}`);
    return c.includes(x);
  }
  if (c instanceof Dict || c instanceof PySet) return c.has(x);
  if (Buffer.isBuffer(c)) return c.includes(x);
  if (c && typeof c.__contains__ === "function") return c.__contains__(x);
  if (Array.isArray(c) && typeof x === "string") return c.includes(x);
  return arr(c).some((v) => eq(v, x));
}

const whole = (r, a, b) => (Number.isInteger(r) && (isFloat(a) || isFloat(b)) ? new Float(r) : r);
function wrong(sign, a, b) { return new TypeError_(`unsupported operand type(s) for ${sign}: '${typeName(a)}' and '${typeName(b)}'`); }
function plus(a, b) {
  if (typeof a === "number" && typeof b === "number" || isNum(a) && isNum(b)) return whole(num(a) + num(b), a, b);
  if (typeof a === "string" && typeof b === "string") return a + b;
  if (Array.isArray(a) && Array.isArray(b) && a instanceof Tuple === b instanceof Tuple) {
    const out = Array.prototype.concat.call([], Array.from(a), Array.from(b));
    return a instanceof Tuple ? tuple(out) : out;
  }
  if (Buffer.isBuffer(a) && Buffer.isBuffer(b)) return Buffer.concat([a, b]);
  if (a && typeof a.__add__ === "function") return a.__add__(b);
  if (typeof a === "string") throw new TypeError_(`can only concatenate str (not "${typeName(b)}") to str`);
  throw wrong("+", a, b);
}
function minus(a, b) {
  if (isNum(a) && isNum(b)) return whole(num(a) - num(b), a, b);
  if (bothSets(a, b)) return set(a.list().filter((v) => !b.has(v)));
  if (a && typeof a.__sub__ === "function") return a.__sub__(b);
  throw wrong("-", a, b);
}
function times(a, b) {
  if (isNum(a) && isNum(b)) return whole(num(a) * num(b), a, b);
  if (typeof b === "string" || Array.isArray(b)) [a, b] = [b, a];
  if (typeof a === "string") return a.repeat(Math.max(0, num(b)));
  if (Array.isArray(a)) { const out = []; for (let i = 0; i < num(b); i++) out.push(...a); return a instanceof Tuple ? tuple(out) : out; }
  if (a && typeof a.__mul__ === "function") return a.__mul__(b);
  throw wrong("*", a, b);
}
function over(a, b) {
  if (a && typeof a.__div__ === "function") return a.__div__(b);
  if (num(b) === 0) throw new ZeroDivisionError("division by zero");
  return fl(num(a) / num(b));
}
function floordiv(a, b) {
  if (num(b) === 0) throw new ZeroDivisionError("integer division or modulo by zero");
  return whole(Math.floor(num(a) / num(b)), a, b);
}
function mod(a, b) {
  if (typeof a === "string") { const v = b instanceof Tuple ? Array.from(b) : [b]; return a.replace(/%([sdr%])/g, (_, c) => (c === "%" ? "%" : c === "r" ? repr(v.shift()) : str(v.shift()))); }
  if (num(b) === 0) throw new ZeroDivisionError("integer modulo by zero");
  return whole(((num(a) % num(b)) + num(b)) % num(b), a, b);
}
const pow = (a, b) => (isFloat(a) || isFloat(b) || num(b) < 0 ? fl(num(a) ** num(b)) : num(a) ** num(b));
const neg = (a) => (a instanceof Float ? new Float(-a.v) : typeof a.__neg__ === "function" ? a.__neg__() : -num(a));
function bitor(a, b) {
  if (bothSets(a, b)) return set([...a.list(), ...b.list()]);
  if (a instanceof Dict && b instanceof Dict) { const d = copy(a); fill(d, b); return d; }
  if (isNum(a) && isNum(b)) return num(a) | num(b);
  throw wrong("|", a, b);
}
function bitand(a, b) {
  if (bothSets(a, b)) return set(a.list().filter((v) => b.has(v)));
  if (isNum(a) && isNum(b)) return num(a) & num(b);
  throw wrong("&", a, b);
}
const bitxor = (a, b) => (bothSets(a, b) ? bitor(minus(a, b), minus(b, a)) : num(a) ^ num(b));
// The `a += b` forms: a list, a set and a dict change in place.
const iadd = (a, b) => (Array.isArray(a) && !(a instanceof Tuple) ? (extend(a, b), a) : plus(a, b));
const ior = (a, b) => (a instanceof PySet || a instanceof Dict ? (update(a, b), a) : bitor(a, b));
const iand = (a, b) => { if (!bothSets(a, b)) return bitand(a, b); for (const v of a.list()) if (!b.has(v)) a.m.delete(key(v)); return a; };
const isub = (a, b) => { if (!bothSets(a, b)) return minus(a, b); for (const v of b.list()) a.m.delete(key(v)); return a; };

// ---- builtin functions ---------------------------------------------------------------------------------------
function sorted(x, { key: by = null, reverse: back = false } = {}) {
  const rows = Array.from(iter(x), (v) => [by === null ? v : by(v), v]);
  rows.sort(T(back) ? (a, b) => cmp(b[0], a[0]) : (a, b) => cmp(a[0], b[0]));
  return rows.map((r) => r[1]);
}
function best(name, sign, args) {
  const kw = kwargs(args), xs = args.length === 1 ? arr(args[0]) : args;
  if (!xs.length) {
    if (kw.default !== undefined) return kw.default;
    throw new ValueError(`${name}() iterable argument is empty`);
  }
  const by = kw.key ?? ((v) => v);
  let out = xs[0], top = by(out);
  for (let i = 1; i < xs.length; i++) { const k = by(xs[i]); if (cmp(k, top) * sign > 0) { out = xs[i]; top = k; } }
  return out;
}
const max = (...a) => best("max", 1, a);
const min = (...a) => best("min", -1, a);
const sum = (x, start = 0) => { let t = start; for (const v of iter(x)) t = plus(t, v); return t; };
const abs = (x) => (x instanceof Float ? new Float(Math.abs(x.v)) : Math.abs(num(x)));
const any = (x) => { for (const v of iter(x)) if (T(v)) return true; return false; };
const all = (x) => { for (const v of iter(x)) if (!T(v)) return false; return true; };
function range(a, b, step = 1) {
  if (b === undefined) [a, b] = [0, a];
  const out = [];
  for (let i = num(a); step > 0 ? i < num(b) : i > num(b); i += step) out.push(i);
  return out;
}
const enumerate = (x, start = 0) => Array.from(iter(x), (v, i) => tuple([i + (isPlain(start) ? start.start : start), v]));
function zip(...xs) {
  const a = xs.map(arr), n = a.length ? Math.min(...a.map((v) => v.length)) : 0;
  return Array.from({ length: n }, (_, i) => tuple(a.map((v) => v[i])));
}
const map = (f, ...xs) => (xs.length === 1 ? Array.from(iter(xs[0]), (v) => f(v)) : zip(...xs).map((t) => f(...t)));
const filter = (f, x) => arr(x).filter((v) => T(f === null ? v : f(v)));
const reversed = (x) => arr(x).slice().reverse();
/** next(... for ... if ...): stops at the first that fits. */
function first(x, test, value, ...none) {
  for (const v of iter(x)) if (test(v)) return value(v);
  if (none.length) return none[0];
  throw new StopIteration();
}
function next(x, ...none) {
  if (x && typeof x.next === "function") { const r = x.next(); if (!r.done) return r.value; }
  else { const a = arr(x); if (a.length) return a[0]; }
  if (none.length) return none[0];
  throw new StopIteration();
}
const chr = (n) => String.fromCodePoint(n);
const ord = (c) => c.codePointAt(0);
const hash = (x) => key(x);
let idAt = 0;
const idMap = new WeakMap();
const id = (x) => { if (x === null || typeof x !== "object") return key(x); if (!idMap.has(x)) idMap.set(x, ++idAt); return idMap.get(x); };
const getattr = (o, n, ...none) => { const v = o?.[n]; if (v !== undefined) return v; if (none.length) return none[0]; throw new AttributeError(`'${typeName(o)}' object has no attribute '${n}'`); };
const setattr = (o, n, v) => { o[n] = v; };
const hasattr = (o, n) => o?.[n] !== undefined;
const callable = (x) => typeof x === "function";
const bytes = (x = []) => (typeof x === "string" ? Buffer.from(x, "latin1") : Buffer.from(arr(x)));
const type = (x) => ({ __name__: typeName(x) });
function assert_(ok) { if (!ok) throw new AssertionError(); }

const TESTS = new Map();
function isinstance(x, t) {
  if (Array.isArray(t)) return t.some((one) => isinstance(x, one));
  const test = TESTS.get(t);
  if (test) return test(x);
  return typeof t === "function" && x instanceof (t.cls ?? t);
}
TESTS.set(str, (x) => typeof x === "string").set(bool, (x) => typeof x === "boolean")
  .set(int, (x) => typeof x === "boolean" || typeof x === "number" && Number.isInteger(x)).set(float, isFloat)
  .set(tuple, (x) => x instanceof Tuple).set(list, (x) => Array.isArray(x) && !(x instanceof Tuple))
  .set(dict, (x) => x instanceof Dict).set(set, (x) => x instanceof PySet).set(bytes, (x) => Buffer.isBuffer(x));

/** functools.lru_cache: one answer per set of arguments. */
function cached(f) {
  const seen = new Map();
  return (...a) => { const k = key(tuple(a)); if (!seen.has(k)) seen.set(k, f(...a)); return seen.get(k); };
}
function deepcopy(x) {
  if (x instanceof Tuple) return tuple(Array.from(x, deepcopy));
  if (Array.isArray(x)) return x.map(deepcopy);
  if (x instanceof Dict) { const d = copy(x); for (const e of d.m.values()) e[1] = deepcopy(e[1]); return d; }
  return x instanceof PySet ? set(x) : x;
}

// ---- methods of Python's types: $.name(object, ...) -----------------------------------------------------------
const WS = "\\t-\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const LEFT = new RegExp(`^[${WS}]+`), RIGHT = new RegExp(`[${WS}]+$`), SPACES = new RegExp(`[${WS}]+`);
/** Leave the call to the object's own method when it is none of Python's types. */
function own(o, name, args) {
  if (o !== null && o !== undefined && typeof o[name] === "function") return o[name](...args);
  throw new AttributeError(`'${typeName(o)}' object has no attribute '${name}'`);
}
/** `o.name` without a call, where the name is also a method: the value an object of ours keeps there, or the method. */
function method(o, name) {
  if (o !== null && typeof o === "object" && Object.hasOwn(o, name) && !Array.isArray(o)) return o[name];
  return (...a) => $[name](o, ...a);
}

const bound = (o, name) => (typeof o[name] === "function" ? o[name].bind(o) : o[name]);

function trim(s, chars, left, right) {
  if (!isStr(s)) {
    if (Buffer.isBuffer(s)) return Buffer.from(trim(s.toString("latin1"), chars === null ? null : chars.toString("latin1"), left, right), "latin1");
    throw new AttributeError(`'${typeName(s)}' object has no attribute 'strip'`);
  }
  if (chars === null || chars === undefined) { if (left) s = s.replace(LEFT, ""); return right ? rcut(s, (c) => SPACES.test(c)) : s; }
  let a = 0;
  if (left) while (a < s.length && chars.includes(s[a])) a++;
  s = s.slice(a);
  return right ? rcut(s, (c) => chars.includes(c)) : s;
}
function rcut(s, test) { let b = s.length; while (b > 0 && test(s[b - 1])) b--; return s.slice(0, b); }
const strip = (s, c = null) => trim(s, c, true, true);
const lstrip = (s, c = null) => trim(s, c, true, false);
const rstrip = (s, c = null) => trim(s, c, false, true);
function needStr(s, name) { if (!isStr(s)) throw new AttributeError(`'${typeName(s)}' object has no attribute '${name}'`); return s; }
const lower = (s) => needStr(s, "lower").toLowerCase();
const upper = (s) => needStr(s, "upper").toUpperCase();
const capitalize = (s) => { const [c = "", ...r] = needStr(s, "capitalize"); return c.toUpperCase() + r.join("").toLowerCase(); };
const title = (s, ...a) => (isStr(s) ? s.toLowerCase().replace(/(?<!\p{L})\p{L}/gu, (c) => c.toUpperCase()) : own(s, "title", a));
const isdigit = (s) => /^[\p{Nd}\u00b2\u00b3\u00b9\u2070-\u2089]+$/u.test(needStr(s, "isdigit"));
const isalpha = (s) => /^\p{L}+$/u.test(s);
const isalnum = (s) => /^[\p{L}\p{N}]+$/u.test(s);
const isspace = (s) => new RegExp(`^[${WS}]+$`).test(s);
const isascii = (s) => /^[\x00-\x7f]*$/.test(s);
const isupper = (s) => /\p{Lu}/u.test(s) && !/\p{Ll}/u.test(s);
const islower = (s) => /\p{Ll}/u.test(s) && !/\p{Lu}/u.test(s);
const zfill = (s, n) => (/^[+-]/.test(s) ? s[0] + s.slice(1).padStart(n - 1, "0") : s.padStart(n, "0"));
const removeprefix = (s, p) => (p && s.startsWith(p) ? s.slice(p.length) : s);
const removesuffix = (s, p) => (p && s.endsWith(p) ? s.slice(0, -p.length) : s);
function startswith(s, p, from = 0) {
  if (Buffer.isBuffer(s)) return s.subarray(0, p.length).equals(p);
  needStr(s, "startswith");
  return Array.isArray(p) ? p.some((x) => s.startsWith(x, from)) : s.startsWith(needStr(p, "startswith"), from);
}
const endswith = (s, p) => (needStr(s, "endswith"), Array.isArray(p) ? p.some((x) => s.endsWith(x)) : s.endsWith(needStr(p, "endswith")));
function join(sep, xs) {
  if (Buffer.isBuffer(sep)) return Buffer.concat(arr(xs).flatMap((b, i) => (i ? [sep, b] : [b])));
  const a = arr(xs);
  for (let i = 0; i < a.length; i++) if (typeof a[i] !== "string") throw new TypeError_(`sequence item ${i}: expected str instance, ${typeName(a[i])} found`);
  return Array.prototype.join.call(a, sep);
}
function split(s, ...a) {
  if (s instanceof Pattern) return s.split(...a);
  if (Buffer.isBuffer(s)) return split(s.toString("latin1"), ...a.map((x) => (Buffer.isBuffer(x) ? x.toString("latin1") : x))).map((x) => Buffer.from(x, "latin1"));
  if (!isStr(s)) return own(s, "split", a);
  const kw = kwargs(a), sep = a[0] ?? kw.sep ?? null, n = a[1] ?? kw.maxsplit ?? -1;
  if (sep === null) {
    s = strip(s);
    if (!s) return [];
    if (n < 0) return s.split(SPACES);
    const out = [];
    while (out.length < n) { const m = SPACES.exec(s); if (!m) break; out.push(s.slice(0, m.index)); s = s.slice(m.index + m[0].length); }
    return [...out, s];
  }
  if (sep === "") throw new ValueError("empty separator");
  const all = s.split(sep);
  return n < 0 || all.length <= n + 1 ? all : [...all.slice(0, n), all.slice(n).join(sep)];
}
function rsplit(s, sep = null, n = -1) {
  if (isPlain(sep)) [sep, n] = [sep.sep ?? null, sep.maxsplit ?? -1];
  if (isPlain(n)) n = n.maxsplit ?? -1;
  if (n < 0) return split(s, sep);
  if (sep === null) { const a = split(s); if (a.length <= n + 1) return a; const out = []; let r = rstrip(s); for (let i = 0; i < n; i++) { const m = /^([\s\S]*?)\s+(\S+)$/.exec(r); if (!m) break; const cut = r.length - m[2].length; out.unshift(m[2]); r = rstrip(r.slice(0, cut)); } return [lstrip(r), ...out]; }
  const all = s.split(sep), k = Math.max(1, all.length - n);
  return [all.slice(0, k).join(sep), ...all.slice(k)];
}
function splitlines(s, keep = false) {
  if (Buffer.isBuffer(s)) return s.toString("latin1").split(/\r\n|\n|\r/).filter((x, i, a) => x || i < a.length - 1).map((x) => Buffer.from(x, "latin1"));
  needStr(s, "splitlines");
  const out = [], re_ = /\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/g;
  let from = 0, m;
  while ((m = re_.exec(s))) { out.push(s.slice(from, m.index + (T(keep) ? m[0].length : 0))); from = m.index + m[0].length; }
  if (from < s.length) out.push(s.slice(from));
  return out;
}
const partition = (s, sep) => { const i = s.indexOf(sep); return tuple(i < 0 ? [s, "", ""] : [s.slice(0, i), sep, s.slice(i + sep.length)]); };
const rpartition = (s, sep) => { const i = s.lastIndexOf(sep); return tuple(i < 0 ? ["", "", s] : [s.slice(0, i), sep, s.slice(i + sep.length)]); };
function replace(s, ...a) {
  if (!isStr(s)) return own(s, "replace", a);
  const [from, to, n = -1] = a;
  if (typeof to !== "string") throw new TypeError_(`replace() argument 2 must be str, not ${typeName(to)}`);
  if (n < 0) return s.replaceAll(from, () => to);
  const parts = split(s, from, n);
  return parts.join(to);
}
function find(s, x, from = 0, to = null) {
  if (!isStr(s) && !Buffer.isBuffer(s)) return own(s, "find", [x, from]);
  const i = s.indexOf(x, from < 0 ? Math.max(0, s.length + from) : from);
  return i < 0 || to !== null && i + x.length > (to < 0 ? s.length + to : to) ? -1 : i;
}
const rfind = (s, x, from = 0, to = null) => { const i = (to === null ? s : slice(s, 0, to)).lastIndexOf(x); return i < from ? -1 : i; };
function index(s, x, from = 0) {
  if (isStr(s)) { const i = s.indexOf(x, from); if (i < 0) throw new ValueError("substring not found"); return i; }
  if (!Array.isArray(s)) return own(s, "index", [x, from]);
  for (let i = from; i < s.length; i++) if (eq(s[i], x)) return i;
  throw new ValueError(`${repr(x)} is not in list`);
}
function count(s, x, from = 0, to = null) {
  if (isStr(s)) {
    const t = s.slice(from, to === null ? undefined : to);
    if (x === "") return t.length + 1;
    let n = 0, i = t.indexOf(x);
    while (i >= 0) { n++; i = t.indexOf(x, i + x.length); }
    return n;
  }
  if (!Array.isArray(s)) return own(s, "count", [x]);
  return s.filter((v) => eq(v, x)).length;
}
function format(s, ...a) {
  if (!isStr(s)) return own(s, "format", a);
  const kw = kwargs(a);
  let n = 0;
  return s.replace(/\{\{|\}\}|\{([^{}:!]*)(?:!([rs]))?(?::([^{}]*))?\}/g, (m, name, conv, spec) => {
    if (m === "{{") return "{";
    if (m === "}}") return "}";
    const [, head, rest] = /^(\w*)(.*)$/.exec(name);
    let v = head === "" ? a[n++] : /^\d+$/.test(head) ? a[Number(head)] : kw[head];
    if (v === undefined) throw /^\d*$/.test(head) ? new IndexError("Replacement index out of range") : new KeyError(head);
    for (const [, attr, item] of rest.matchAll(/\.(\w+)|\[(\w+)\]/g)) v = attr ? v[attr] : at(v, /^\d+$/.test(item) ? Number(item) : item);
    return conv === "r" ? repr(v) : fmt(v, spec);
  });
}
const encode = (s, enc = "utf-8") => Buffer.from(s, /latin|iso-8859/i.test(enc) ? "latin1" : "utf8");
function decode(b, enc = "utf-8", how = "strict") {
  if (isPlain(enc)) [enc, how] = [enc.encoding ?? "utf-8", enc.errors ?? "strict"];
  if (isPlain(how)) how = how.errors ?? "strict";
  if (/latin|iso-8859/i.test(enc)) return b.toString("latin1");
  if (how === "strict") {
    try { return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(b); } catch { throw new UnicodeDecodeError("'utf-8' codec can't decode a byte: invalid start byte"); }
  }
  const s = new TextDecoder("utf-8", { ignoreBOM: true }).decode(b);
  return how === "ignore" ? s.replaceAll("\ufffd", "") : s;
}

const append = (x, v) => { if (Array.isArray(x)) x.push(v); else return own(x, "append", [v]); };
const extend = (x, v) => { if (Array.isArray(x)) for (const e of Array.from(iter(v))) x.push(e); else return own(x, "extend", [v]); };
const insert = (x, i, v) => { if (Array.isArray(x)) x.splice(i < 0 ? Math.max(0, x.length + i) : i, 0, v); else return own(x, "insert", [i, v]); };
const reverse = (x) => { x.reverse(); };
const sort = (x, kw = {}) => { const s = sorted(x, kw); for (let i = 0; i < s.length; i++) x[i] = s[i]; };
const clear = (x) => { if (Array.isArray(x)) x.length = 0; else x.m.clear(); };
function copy(x) {
  if (Array.isArray(x)) return x.slice();
  if (x instanceof PySet) return set(x);
  if (!(x instanceof Dict)) return own(x, "copy", []);
  const d = x instanceof Counter ? new Counter() : x instanceof DefaultDict ? new DefaultDict(x.make) : new Dict();
  fill(d, x);
  return d;
}
function remove(x, v) {
  if (x instanceof PySet) { if (!x.m.delete(key(v))) throw new KeyError(v); return; }
  if (!Array.isArray(x)) return own(x, "remove", [v]);
  const i = x.findIndex((e) => eq(e, v));
  if (i < 0) throw new ValueError("list.remove(x): x not in list");
  x.splice(i, 1);
}
const discard = (x, v) => { x.m.delete(key(v)); };
const add = (x, ...a) => { if (x instanceof PySet) x.put(a[0]); else return own(x, "add", a); };
function pop(x, ...a) {
  if (Array.isArray(x)) {
    if (!x.length) throw new IndexError("pop from empty list");
    const i = a.length ? num(a[0]) : -1, k = i < 0 ? x.length + i : i;
    if (k < 0 || k >= x.length) throw new IndexError("pop index out of range");
    return x.splice(k, 1)[0];
  }
  if (x instanceof Dict) {
    if (x.has(a[0])) { const v = x.read(a[0]); x.drop(a[0]); return v; }
    if (a.length > 1) return a[1];
    throw new KeyError(a[0]);
  }
  if (x instanceof PySet) { const v = x.list()[0]; if (!x.size) throw new KeyError("pop from an empty set"); x.m.delete(key(v)); return v; }
  return own(x, "pop", a);
}
function get(x, k, none = null) {
  if (x instanceof Dict) { const e = x.m.get(key(k)); return e === undefined ? none : e[1]; }
  return own(x, "get", [k, none]);
}
function setdefault(x, k, v = null) { if (!x.has(k)) x.write(k, v); return x.read(k); }
function update(x, ...a) {
  if (x instanceof Counter) { for (const v of a) x.count(v); return; }
  if (x instanceof Dict) { for (const v of a) fill(x, v); return; }
  if (x instanceof PySet) { for (const v of a) for (const e of Array.from(iter(v))) x.put(e); return; }
  return own(x, "update", a);
}
const keys = (x) => (x instanceof Dict ? Array.from(x) : own(x, "keys", []));
const values = (x) => (x instanceof Dict ? Array.from(x.m.values(), (e) => e[1]) : own(x, "values", []));
const items = (x) => (x instanceof Dict ? Array.from(x.m.values(), (e) => tuple([e[0], e[1]])) : own(x, "items", []));
const most_common = (x, n = null) => { const a = sorted(items(x), { key: (e) => e[1], reverse: true }); return n === null ? a : a.slice(0, n); };
const elements = (x) => items(x).flatMap(([k, n]) => Array(n).fill(k));
const union = (x, ...a) => set([...x, ...a.flatMap(list)]);
const intersection = (x, ...a) => a.reduce((s, y) => bitand(s, set(y)), set(x));
const difference = (x, ...a) => a.reduce((s, y) => minus(s, set(y)), set(x));
const symmetric_difference = (x, y) => bitxor(set(x), set(y));
const issubset = (x, y) => subset(x, set(y));
const popitem = (x) => { const e = items(x).pop(); if (!e) throw new KeyError("popitem(): dictionary is empty"); x.drop(e[0]); return e; };

/** compile(text, path, "exec"): is a script of ours free of syntax errors? It is read, never run. */
function check_syntax(text, p) {
  const body = text.replace(/^#!.*/, "").replace(/^import [^\n]* from "[^"\n]*";$/gm, "").replace(/^export (?=(?:async |function|const|let|class))/gm, "").replaceAll("import.meta.url", '""');
  try { new vm.Script(`(async () => {"use strict";${body}\n})`, { filename: p }); return; } catch { /* perhaps only a form of import that is not ours: ask Node */ }
  const r = spawnSync(process.execPath, ["--check", p], { encoding: "utf8" });
  if (r.status === 0) return;
  const e = new SyntaxError_(/^SyntaxError: (.*)$/m.exec(r.stderr)?.[1] ?? "it does not parse");
  e.msg = e.args[0];
  e.lineno = Number(/:(\d+)$/m.exec(r.stderr)?.[1] ?? 0);
  throw e;
}

// ---- re -------------------------------------------------------------------------------------------------------
const FLAG = { i: 2, m: 8, s: 16 };
const WORD = "\\p{L}\\p{N}_";
const SYNTAX = /[\^$\\.*+?()[\]{}|/]/;
const lit = (c) => (SYNTAX.test(c) ? "\\" + c : c);
const classLit = (c) => (/[\\\][^\-&~]/.test(c) && !/[&~]/.test(c) ? "\\" + c : c);

/** A Python pattern as a JavaScript one. `ascii`: the text has only ASCII, so the fast built-in classes will do. */
function translate(p, flags, ascii) {
  let i = 0, out = "";
  const word = ascii ? "\\w" : WORD, space = ascii ? "\\s\\x1c-\\x1f" : WS, dig = ascii ? "\\d" : "\\p{Nd}";
  const bad = (why) => new ReError(`${why} at position ${i}`);
  const code = () => {                             // the character an escape such as \x1e stands for, or null
    const m = /^\\(?:x([0-9a-fA-F]{2})|u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8})|(0[0-7]{0,2}|[1-3][0-7]{2}))/.exec(p.slice(i, i + 10));
    if (m) { i += m[0].length; return String.fromCodePoint(m[4] !== undefined ? parseInt(m[4], 8) : parseInt(m[1] ?? m[2] ?? m[3], 16)); }
    const c = { n: "\n", r: "\r", t: "\t", f: "\f", v: "\v", a: "\x07" }[p[i + 1]];
    if (c) i += 2;
    return c ?? null;
  };
  const show = (c, inClass) => (/[\n\r\t\f\v\x00-\x1f\u2028\u2029]/.test(c) ? "\\x" + c.charCodeAt(0).toString(16).padStart(2, "0").slice(-2) : inClass ? classLit(c) : lit(c));
  const klass = () => {
    let body = "", notWord = false, neg_ = false, start = true;
    i++;
    if (p[i] === "^") { neg_ = true; i++; }
    for (;; start = false) {
      if (i >= p.length) throw bad("unterminated character set");
      if (p[i] === "]" && !start) { i++; break; }
      const one = () => {                          // [text, is it one character?]
        if (p[i] !== "\\") { const c = String.fromCodePoint(p.codePointAt(i)); i += c.length; return [c, true]; }
        const c = code();
        if (c !== null) return [c, true];
        const k = p[i + 1];
        i += 2;
        if (k === "w") return [word, false];
        if (k === "d") return [dig, false];
        if (k === "s") return [space, false];
        if (k === "D") return [ascii ? "\\D" : "\\P{Nd}", false];
        if (k === "S") return ["\\S", false];
        if (k === "W") { notWord = true; return ["", false]; }
        return [k === "b" ? "\b" : k, true];
      };
      const [a, single] = one();
      if (single && p[i] === "-" && p[i + 1] !== "]" && i + 1 < p.length) {
        i++;
        const [b] = one();
        body += show(a, true) + "-" + show(b, true);
      } else body += single ? show(a, true) : a;
    }
    if (!notWord) return `[${neg_ ? "^" : ""}${body}]`;
    if (neg_) return body ? `(?:(?![${body}])[${word}])` : `[${word}]`;
    return body ? `(?:[^${word}]|[${body}])` : `[^${word}]`;
  };
  while (i < p.length) {
    const c = p[i];
    if (c === "\\") {
      if (i + 1 >= p.length) throw bad("bad escape (end of pattern)");
      const lone = /^\\[1-9]\d?/.exec(p.slice(i, i + 3));
      if (lone && !/^\\[1-3][0-7]{2}/.test(p.slice(i, i + 4))) { i += lone[0].length; out += `(?:${lone[0]})`; continue; }
      const one = code();
      if (one !== null) { out += show(one, false); continue; }
      const k = p[i + 1];
      i += 2;
      if (k === "d") out += ascii ? "\\d" : "\\p{Nd}";
      else if (k === "D") out += ascii ? "\\D" : "\\P{Nd}";
      else if (k === "w") out += `[${word}]`;
      else if (k === "W") out += `[^${word}]`;
      else if (k === "s") out += `[${space}]`;
      else if (k === "S") out += `[^${space}]`;
      else if (k === "b") out += ascii ? "\\b" : `(?:(?<=[${WORD}])(?![${WORD}])|(?<![${WORD}])(?=[${WORD}]))`;
      else if (k === "B") out += ascii ? "\\B" : `(?:(?<=[${WORD}])(?=[${WORD}])|(?<![${WORD}])(?![${WORD}]))`;
      else if (k === "A") out += "(?<![\\s\\S])";
      else if (k === "Z") out += "(?![\\s\\S])";
      else if (/[a-zA-Z]/.test(k)) throw bad(`bad escape \\${k}`);
      else out += lit(k);
    } else if (c === "[") out += klass();
    else if (c === "(") {
      if (p.startsWith("(?P<", i)) { out += "(?<"; i += 4; }
      else if (p.startsWith("(?P=", i)) { const e = p.indexOf(")", i); out += `\\k<${p.slice(i + 4, e)}>`; i = e + 1; }
      else if (p.startsWith("(?#", i)) i = p.indexOf(")", i) + 1;
      else { const m = /^\((?:\?(?::|=|!|<=|<!))?/.exec(p.slice(i, i + 4)); if (p[i + 1] === "?" && m[0].length === 1) throw bad("unknown extension"); out += m[0]; i += m[0].length; }
    } else if (c === "^") { out += flags & FLAG.m ? "(?<![^\\n])" : "(?<![\\s\\S])"; i++; }
    else if (c === "$") { out += flags & FLAG.m ? "(?![^\\n])" : "(?=\\n?(?![\\s\\S]))"; i++; }
    else if (c === ".") { out += flags & FLAG.s ? "[\\s\\S]" : "[^\\n]"; i++; }
    else if (c === "{") {
      const m = /^\{(\d*)(,?)(\d*)\}/.exec(p.slice(i, i + 24));
      if (m && (m[1] || m[3])) { out += `{${m[1] || 0}${m[2]}${m[3]}}`; i += m[0].length; } else { out += "\\{"; i++; }
    } else if (c === "}" || c === "]") { out += "\\" + c; i++; }
    else if (/[)|*+?]/.test(c)) { out += c; i++; }
    else { const one = String.fromCodePoint(p.codePointAt(i)); out += show(one, false); i += one.length; }
  }
  return out;
}

let plainText = "", plainAnswer = true;
/** Has the text only ASCII? The last answer is kept: one text is often searched many times. */
function onlyAscii(s) {
  if (s !== plainText) { plainText = s; plainAnswer = !/[^\x00-\x7f]/.test(s); }
  return plainAnswer;
}
class Match {
  constructor(m, s, p) { this.m = m; this.string = s; this.re = p; }
  one(g) {
    const v = typeof g === "number" ? (g < this.m.length ? this.m[g] : null) : this.m.groups && g in this.m.groups ? this.m.groups[g] : null;
    if (v === null) throw new IndexError("no such group");
    return v === undefined ? null : v;
  }
  group(...g) { return g.length === 0 ? this.m[0] : g.length === 1 ? this.one(g[0]) : tuple(g.map((x) => this.one(x))); }
  groups(none = null) { return tuple(this.m.slice(1).map((v) => (v === undefined ? none : v))); }
  groupdict() { return dict(Object.entries(this.m.groups ?? {}).map(([k, v]) => [k, v ?? null])); }
  where(g) {
    if (g === 0) return [this.m.index, this.m.index + this.m[0].length];
    const r = this.re.js(this.string, "dy");
    r.lastIndex = this.m.index;
    const d = r.exec(this.string)?.indices, w = d && (typeof g === "number" ? d[g] : d.groups[g]);
    return w ?? [-1, -1];
  }
  start(g = 0) { return this.where(g)[0]; }
  end(g = 0) { return this.where(g)[1]; }
  span(g = 0) { return tuple(this.where(g)); }
}
class Pattern {
  constructor(p, flags) {
    const m = /^\(\?([aimsux]+)\)/.exec(p);
    this.pattern = p;
    this.flags = m ? [...m[1]].reduce((f, c) => f | (FLAG[c] ?? 0), flags) : flags;
    this.src = m ? p.slice(m[0].length) : p;
    this.made = new Map();
    this.js("", "g");                              // a mistake in the pattern shows here, as in Python
  }
  js(s, how, whole_ = false) {
    const ascii = onlyAscii(s), k = how + (ascii ? "a" : "u") + (whole_ ? "f" : "");
    let r = this.made.get(k);
    if (!r) {
      const t = translate(this.src, this.flags, ascii);
      try { r = new RegExp(whole_ ? `(?:${t})(?![\\s\\S])` : t, "u" + how + (this.flags & FLAG.i ? "i" : "")); } catch (e) { throw new ReError(e.message); }
      this.made.set(k, r);
    }
    r.lastIndex = 0;
    return r;
  }
  exec(s, how, from = 0, whole_ = false) {
    if (Buffer.isBuffer(s)) s = s.toString("latin1");
    if (typeof s !== "string") throw new TypeError_(`expected string or bytes-like object, got '${typeName(s)}'`);
    const r = this.js(s, how, whole_);
    r.lastIndex = from;
    const m = r.exec(s);
    return m ? new Match(m, s, this) : null;
  }
  search(s, from = 0) { return this.exec(s, "g", from); }
  match(s, from = 0) { return this.exec(s, "y", from); }
  fullmatch(s) { return this.exec(s, "y", 0, true); }
  finditer(s) {
    if (typeof s !== "string") throw new TypeError_(`expected string or bytes-like object, got '${typeName(s)}'`);
    const r = this.js(s, "g"), out = [];
    let m;
    while ((m = r.exec(s))) {
      out.push(new Match(m, s, this));
      if (m[0] === "") r.lastIndex += s.codePointAt(r.lastIndex) > 0xffff ? 2 : 1;
    }
    return out;
  }
  findall(s) { return this.finditer(s).map(({ m }) => (m.length === 1 ? m[0] : m.length === 2 ? m[1] ?? "" : tuple(m.slice(1).map((v) => v ?? "")))); }
  sub(to, s, n = 0) {
    if (isPlain(n)) n = n.count ?? 0;
    let out = "", at_ = 0, k = 0;
    const text = typeof to === "function" ? to : template(to);
    for (const m of this.finditer(s)) {
      if (n && k >= n) break;
      out += s.slice(at_, m.m.index) + text(m);
      at_ = m.m.index + m.m[0].length;
      k++;
    }
    return out + s.slice(at_);
  }
  split(s, n = 0) {
    if (isPlain(n)) n = n.maxsplit ?? 0;
    const out = [];
    let at_ = 0, k = 0;
    for (const m of this.finditer(s)) {
      if (n && k >= n) break;
      out.push(s.slice(at_, m.m.index), ...m.m.slice(1).map((v) => v ?? null));
      at_ = m.m.index + m.m[0].length;
      k++;
    }
    out.push(s.slice(at_));
    return out;
  }
}
/** The replacement text of re.sub: \1, \g<name> and the usual escapes. */
function template(t) {
  if (!t.includes("\\")) return () => t;
  return (m) => t.replace(/\\(?:g<(\w+)>|(\d{1,2})|([\s\S]))/g, (all_, name, n, c) => {
    if (name !== undefined || n !== undefined) return m.group(/^\d+$/.test(name ?? n) ? Number(name ?? n) : name) ?? "";
    return { n: "\n", r: "\r", t: "\t", f: "\f", v: "\v", a: "\x07", "\\": "\\" }[c] ?? all_;
  });
}
const patterns = new Map();
function compile(p, flags = 0) {
  if (p instanceof Pattern) return p;
  const k = flags + ":" + p;
  let r = patterns.get(k);
  if (!r) patterns.set(k, (r = new Pattern(p, flags)));
  return r;
}
const withFlags = (a, i) => { const kw = kwargs(a); return kw.flags ?? a[i] ?? 0; };
const re = {
  I: 2, IGNORECASE: 2, M: 8, MULTILINE: 8, S: 16, DOTALL: 16, error: ReError, compile,
  search: (p, s, ...f) => compile(p, withFlags(f, 0)).search(s),
  match: (p, s, ...f) => compile(p, withFlags(f, 0)).match(s),
  fullmatch: (p, s, ...f) => compile(p, withFlags(f, 0)).fullmatch(s),
  findall: (p, s, ...f) => compile(p, withFlags(f, 0)).findall(s),
  finditer: (p, s, ...f) => compile(p, withFlags(f, 0)).finditer(s),
  sub: (p, to, s, ...a) => { const kw = kwargs(a); return compile(p, kw.flags ?? a[1] ?? 0).sub(to, s, kw.count ?? a[0] ?? 0); },
  split: (p, s, ...a) => { const kw = kwargs(a); return compile(p, kw.flags ?? a[1] ?? 0).split(s, kw.maxsplit ?? a[0] ?? 0); },
  escape: (s) => s.replace(/[()[\]{}?*+\-|^$\\.&~# \t\n\r\v\f]/g, "\\$&"),
};
const search = (p, ...a) => (p instanceof Pattern ? p.search(...a) : own(p, "search", a));
const match = (p, ...a) => (p instanceof Pattern ? p.match(...a) : own(p, "match", a));
const fullmatch = (p, ...a) => (p instanceof Pattern ? p.fullmatch(...a) : own(p, "fullmatch", a));
const findall = (p, ...a) => p.findall(...a);
const finditer = (p, ...a) => p.finditer(...a);
const sub = (p, ...a) => (p instanceof Pattern ? p.sub(...a) : own(p, "sub", a));

// ---- files, printing, the process ------------------------------------------------------------------------------
function writeAll(fd, data) {
  const b = Buffer.isBuffer(data) ? data : Buffer.from(data);
  for (let i = 0; i < b.length;) {
    try { i += fs.writeSync(fd, b, i); } catch (e) {
      if (e.code === "EAGAIN") { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 2); continue; }
      if (e.code === "EPIPE") process.exit(0);
      throw osError(e);
    }
  }
}
class PyFile {
  constructor(path, mode, encoding, errors, newline) {
    this.name = path;
    this.binary = mode.includes("b");
    this.closed = false;
    if (mode.includes("r") && !mode.includes("+")) {
      const data = io(path, () => fs.readFileSync(path));
      this.data = this.binary ? data : decode(data, encoding ?? "utf-8", errors ?? "strict");
      if (!this.binary && newline === null) this.data = this.data.replace(/\r\n?/g, "\n");
      this.at = 0;
    } else this.fd = io(path, () => fs.openSync(path, mode.replace(/[bt]/g, "")));
  }
  read(n = -1) {
    if (this.data === undefined) throw new OSError("not readable");
    const out = n < 0 ? this.data.slice(this.at) : this.data.slice(this.at, this.at + n);
    this.at += out.length;
    return out;
  }
  readlines() { return Array.from(this); }
  readline() { const i = this.data.indexOf("\n", this.at), to = i < 0 ? this.data.length : i + 1, out = this.data.slice(this.at, to); this.at = to; return out; }
  *[Symbol.iterator]() { for (let l = this.readline(); l.length; l = this.readline()) yield l; }
  write(x) {
    if (!this.binary && typeof x !== "string") throw new TypeError_(`write() argument must be str, not ${typeName(x)}`);
    writeAll(this.fd, x);
    return x.length;
  }
  writelines(xs) { for (const x of iter(xs)) this.write(x); }
  flush() {}
  close() { if (!this.closed && this.fd !== undefined) fs.closeSync(this.fd); this.closed = true; }
}
function open(path, ...a) {
  const kw = kwargs(a);
  return new PyFile(path, a[0] ?? kw.mode ?? "r", kw.encoding ?? null, kw.errors ?? null, kw.newline ?? null);
}
const enter = (x) => (typeof x.__enter__ === "function" ? x.__enter__() : x);
const exit = (x) => { if (typeof x.__exit__ === "function") x.__exit__(); else x.close(); };

const stream = (fd) => ({ held: "", write(x) { this.held += x; if (fd === 2 || this.held.length > 65536) this.flush(); }, flush() { const h = this.held; this.held = ""; if (h) writeAll(fd, h); }, isatty: () => fs.fstatSync(fd).isCharacterDevice(), reconfigure() {} });
const stdout = stream(1), stderr = stream(2);
function print(...a) {
  const kw = kwargs(a), to = kw.file ?? stdout;
  to.write(a.map((x) => str(x)).join(kw.sep ?? " ") + (kw.end ?? "\n"));
  if (kw.flush) to.flush();
}
const sys = {
  argv: [process.argv[1] ?? "-", ...process.argv.slice(2)], executable: process.execPath, platform: process.platform, stdout, stderr,
  stdin: { read: () => { try { return fs.readFileSync(0, "utf8").replace(/\r\n?/g, "\n"); } catch { return ""; } }, isatty: () => Boolean(process.stdin.isTTY) },
  version: process.versions.node, version_info: tuple(process.versions.node.split(".").map(Number)),
  exit: (code = null) => { throw new SystemExit(code); },
};
/** Run a script's main part, and end the process the way Python would. */
function run(f) {
  let code = 0;
  try { f(); } catch (e) {
    if (e instanceof SystemExit) {
      code = e.code === null || e.code === undefined || e.code === false ? 0 : isNum(e.code) ? num(e.code) : 1;
      if (e.code !== null && !isNum(e.code)) { stdout.flush(); stderr.write(str(e.code) + "\n"); }
    } else {
      stdout.flush();
      stderr.write(`${e.stack && !(e instanceof BaseException) ? e.stack + "\n" : (e.stack ?? "").split("\n").slice(1).join("\n") + "\n"}${typeName(e)}: ${str(e)}\n`);
      code = 1;
    }
  }
  stdout.flush();
  process.exit(code);
}
const real = (p) => { try { return fs.realpathSync(p); } catch { return p; } };
/** A script's own path, as it was started when it is the main one: Node follows a link, Python does not. */
function file(url) {
  if (!url.startsWith("file:") || /\[(?:eval|stdin)/.test(url)) return null;
  const p = fileURLToPath(url), main = process.argv[1];
  return main && main !== "-" && real(main) === real(p) ? main : p;
}
const is_main = (url) => process.argv[1] === "-" || Boolean(process.argv[1]) && file(url) !== null && real(process.argv[1]) === real(file(url));

// ---- os, glob, shutil, tempfile ---------------------------------------------------------------------------------
const stat = (p) => { try { return fs.statSync(p); } catch { return null; } };
const path = {
  sep: WIN ? "\\" : "/",
  join(first_, ...rest) {
    let out = first_;
    for (const p of rest) {
      if (typeof p !== "string") throw new TypeError_(`join() argument must be str, bytes, or os.PathLike object, not '${typeName(p)}'`);
      out = path.isabs(p) ? p : out === "" || /[/]$/.test(out) || WIN && out.endsWith("\\") ? out + p : out + path.sep + p;
    }
    if (typeof out !== "string") throw new TypeError_(`expected str, bytes or os.PathLike object, not ${typeName(out)}`);
    return out;
  },
  isabs: (p) => p.startsWith("/") || WIN && /^([a-zA-Z]:)?[\\/]/.test(p),
  cut: (p) => { const i = Math.max(p.lastIndexOf("/"), WIN ? p.lastIndexOf("\\") : -1); return i + 1; },
  dirname(p) { const h = p.slice(0, path.cut(p)); return /^[/\\]+$/.test(h) || WIN && /^[a-zA-Z]:[\\/]$/.test(h) ? h : h.replace(WIN ? /[/\\]+$/ : /\/+$/, ""); },
  basename: (p) => p.slice(path.cut(p)),
  split: (p) => tuple([path.dirname(p), path.basename(p)]),
  splitext(p) { const b = path.basename(p), i = b.lastIndexOf("."); return tuple(i <= 0 || /^\.+$/.test(b.slice(0, i)) ? [p, ""] : [p.slice(0, p.length - b.length + i), b.slice(i)]); },
  normpath(p) {
    if (p === "") return ".";
    const root = WIN ? (/^([a-zA-Z]:)?[\\/]*/.exec(p)[0] || "") : p.startsWith("//") && !p.startsWith("///") ? "//" : p.startsWith("/") ? "/" : "", out = [];
    for (const c of p.slice(root.length).split(WIN ? /[\\/]/ : "/")) {
      if (c === "" || c === ".") continue;
      if (c === ".." && out.length && out[out.length - 1] !== "..") out.pop();
      else if (c !== ".." || !root) out.push(c);
    }
    return (WIN ? root.replace(/[\\/]+$/, "\\") : root) + out.join(path.sep) || ".";
  },
  abspath: (p) => path.normpath(path.join(process.cwd(), p)),
  relpath(p, start = ".") {
    if (p === "") throw new ValueError("no path specified");
    const a = path.abspath(start).split(path.sep).filter(Boolean), b = path.abspath(p).split(path.sep).filter(Boolean);
    let i = 0;
    while (i < a.length && i < b.length && a[i] === b[i]) i++;
    return [...a.slice(i).map(() => ".."), ...b.slice(i)].join(path.sep) || ".";
  },
  realpath(p) {
    p = path.abspath(p);
    let tail = "";
    for (;;) {
      try { const r = fs.realpathSync(p); return tail ? path.normpath(path.join(r, tail)) : r; } catch { /* go up to a folder that exists */ }
      const up = path.dirname(p);
      if (up === p) return tail ? path.join(p, tail) : p;
      tail = tail ? path.join(path.basename(p), tail) : path.basename(p);
      p = up;
    }
  },
  expanduser: (p) => (p === "~" || p.startsWith("~/") ? (process.env.HOME || nodeOs.homedir()) + p.slice(1) : p),
  exists: (p) => p !== null && stat(p) !== null,
  lexists: (p) => { try { fs.lstatSync(p); return true; } catch { return false; } },
  isfile: (p) => stat(p)?.isFile() ?? false,
  isdir: (p) => stat(p)?.isDirectory() ?? false,
  islink: (p) => { try { return fs.lstatSync(p).isSymbolicLink(); } catch { return false; } },
  getmtime: (p) => fl(io(p, () => fs.statSync(p)).mtimeMs / 1000),
  getsize: (p) => io(p, () => fs.statSync(p)).size,
};
class Environ extends Dict {
  constructor() { super(); for (const k of Object.keys(process.env)) super.write(k, process.env[k]); }
  write(k, v) { process.env[k] = v; return super.write(k, v); }
  drop(k) { delete process.env[k]; return super.drop(k); }
}
const os = {
  path, sep: path.sep, linesep: WIN ? "\r\n" : "\n", environ: new Environ(), pathsep: WIN ? ";" : ":",
  getcwd: () => process.cwd(), chdir: (p) => io(p, () => process.chdir(p)), getpid: () => process.pid,
  listdir: (p = ".") => io(p, () => fs.readdirSync(p)),
  makedirs(p, kw = {}) {
    if (path.exists(p)) { if (!kw.exist_ok || !path.isdir(p)) throw new FileExistsError(17, "File exists", p); return; }
    io(p, () => fs.mkdirSync(p, { recursive: true }));
  },
  mkdir: (p) => io(p, () => fs.mkdirSync(p)), remove: (p) => io(p, () => fs.unlinkSync(p)), unlink: (p) => io(p, () => fs.unlinkSync(p)),
  rmdir: (p) => io(p, () => fs.rmdirSync(p)), chmod: (p, m) => io(p, () => fs.chmodSync(p, m)), rename: (a, b) => io(a, () => fs.renameSync(a, b)),
  replace: (a, b) => io(a, () => fs.renameSync(a, b)), symlink: (to, p) => io(p, () => fs.symlinkSync(to, p)),
  getenv: (k, none = null) => process.env[k] ?? none, cpu_count: () => nodeOs.cpus().length,
  *walk(top) {
    let names;
    try { names = fs.readdirSync(top, { withFileTypes: true }); } catch { return; }
    const dirs = [], files = [];
    for (const n of names) (n.isDirectory() || n.isSymbolicLink() && path.isdir(path.join(top, n.name)) ? dirs : files).push(n.name);
    yield tuple([top, dirs, files]);
    for (const d of dirs) if (!path.islink(path.join(top, d))) yield* os.walk(path.join(top, d));
  },
};

const globPattern = cached((p) => {
  let out = "";
  for (let i = 0; i < p.length; i++) {
    const c = p[i];
    if (c === "*") out += "[\\s\\S]*";
    else if (c === "?") out += "[\\s\\S]";
    else if (c === "[") {
      let j = i + 1;
      if (p[j] === "!") j++;
      if (p[j] === "]") j++;
      while (j < p.length && p[j] !== "]") j++;
      if (j >= p.length) out += "\\[";
      else { let body = p.slice(i + 1, j).replace(/\\/g, "\\\\").replace(/\[/g, "\\["); if (body[0] === "!") body = "^" + body.slice(1); out += `[${body}]`; i = j; }
    } else out += lit(c);
  }
  return new RegExp(`^(?:${out})$`, "u");
});
const fnmatch = { fnmatch: (n, p) => globPattern(p).test(n), fnmatchcase: (n, p) => globPattern(p).test(n), filter: (ns, p) => arr(ns).filter((n) => globPattern(p).test(n)) };
const magic = (s) => /[*?[]/.test(s);
const glob = {
  glob(pattern, kw = {}) {
    const abs_ = pattern.startsWith("/"), parts = pattern.split("/").filter((p, i, a) => p || i === a.length - 1 && i > 0);
    const under = (d, name) => (d === "" ? name : d.endsWith("/") ? d + name : `${d}/${name}`);
    const names = (d) => { try { return fs.readdirSync(d || ".").sort(); } catch { return []; } };
    let at_ = [abs_ ? "/" : ""];
    parts.forEach((p, i) => {
      const last = i === parts.length - 1, now = [];
      for (const d of at_) {
        if (p === "**" && kw.recursive) {
          const deep = (x) => { now.push(x); for (const n of names(x)) if (!n.startsWith(".")) { const full = under(x, n); if (path.isdir(full)) deep(full); else if (last) now.push(full); } };
          deep(d);
        } else if (magic(p)) { for (const n of names(d)) if ((p[0] === "." || !n.startsWith(".")) && globPattern(p).test(n) && (last || path.isdir(under(d, n)))) now.push(under(d, n)); }
        else if (p === "") { if (path.isdir(d)) now.push(d + "/"); }
        else if (last ? path.lexists(under(d, p)) : true) now.push(under(d, p));
      }
      at_ = now;
    });
    return at_.filter((p) => p !== "");
  },
  escape: (s) => s.replace(/[*?[]/g, "[$&]"),
};
glob.iglob = glob.glob;

const shutil = {
  rmtree(p, kw = {}) { try { if (!path.lexists(p)) throw new FileNotFoundError(2, "No such file or directory", p); fs.rmSync(p, { recursive: true, force: true, maxRetries: 3 }); } catch (e) { if (kw !== true && !kw.ignore_errors) throw osError(e, p); } },
  copyfile: (a, b) => { io(a, () => fs.copyFileSync(a, b)); return b; },
  copy(a, b) { if (path.isdir(b)) b = path.join(b, path.basename(a)); io(a, () => { fs.copyFileSync(a, b); fs.chmodSync(b, fs.statSync(a).mode); }); return b; },
  copy2(a, b) { b = shutil.copy(a, b); const s = fs.statSync(a); fs.utimesSync(b, s.atime, s.mtime); return b; },
  ignore_patterns: (...ps) => (_d, names) => set(arr(names).filter((n) => ps.some((p) => globPattern(p).test(n)))),
  copytree(a, b, kw = {}) {
    const names = os.listdir(a), skip = kw.ignore ? kw.ignore(a, names) : set();
    os.makedirs(b, { exist_ok: kw.dirs_exist_ok ?? false });
    for (const n of names) {
      if (skip.has(n)) continue;
      const from = path.join(a, n), to = path.join(b, n);
      if (path.islink(from) && kw.symlinks) fs.symlinkSync(fs.readlinkSync(from), to);
      else if (path.isdir(from)) shutil.copytree(from, to, kw); else shutil.copy2(from, to);
    }
    return b;
  },
  which(name) {
    for (const d of (process.env.PATH ?? "").split(os.pathsep)) for (const e of WIN ? ["", ".exe", ".cmd", ".bat"] : [""]) {
      const p = path.join(d || ".", name + e);
      try { if (path.isfile(p)) { fs.accessSync(p, fs.constants.X_OK); return p; } } catch { /* not this one */ }
    }
    return null;
  },
  move: (a, b) => { io(a, () => fs.renameSync(a, b)); return b; },
};
const tempfile = {
  gettempdir: () => fs.realpathSync(nodeOs.tmpdir()) && nodeOs.tmpdir().replace(/(?<=.)\/$/, ""),
  mkdtemp: (kw = {}) => fs.mkdtempSync(path.join(kw.dir ?? tempfile.gettempdir(), kw.prefix ?? "tmp")),
  TemporaryDirectory: (kw = {}) => { const name = tempfile.mkdtemp(kw); return { name, __enter__: () => name, __exit__: () => shutil.rmtree(name, { ignore_errors: true }), cleanup: () => shutil.rmtree(name, { ignore_errors: true }) }; },
  NamedTemporaryFile(mode = "w+b", kw = {}) {
    const p = path.join(tempfile.gettempdir(), `tmp${process.pid}${Date.now().toString(36)}${kw.suffix ?? ""}`);
    fs.closeSync(fs.openSync(p, "wx", 0o600));
    const f = new PyFile(p, mode, null, null, null);
    if (kw.delete !== false) f.__exit__ = () => { f.close(); fs.rmSync(p, { force: true }); };
    return f;
  },
};

// ---- subprocess --------------------------------------------------------------------------------------------------
const PIPE = -1, STDOUT = -2, DEVNULL = -3;
const subprocess = {
  PIPE, STDOUT, DEVNULL, SubprocessError, TimeoutExpired, CalledProcessError,
  run(args, kw = {}) {
    stdout.flush();
    const text = kw.text || kw.encoding || kw.errors || kw.universal_newlines, cap = kw.capture_output;
    const way = (v, own_) => (v === undefined || v === null ? own_ : v === PIPE ? "pipe" : v === DEVNULL ? "ignore" : v === STDOUT ? "pipe" : v.fd ?? own_);
    const out = way(kw.stdout, cap ? "pipe" : "inherit");
    const err = kw.stderr === STDOUT ? out : way(kw.stderr, cap ? "pipe" : "inherit");
    const input = kw.input === undefined || kw.input === null ? undefined : kw.input;
    const opts = { cwd: kw.cwd ?? undefined, env: kw.env ? Object.fromEntries(items(kw.env)) : undefined, maxBuffer: 2 ** 31 - 1, input,
      stdio: [input !== undefined ? "pipe" : way(kw.stdin, "inherit"), out, err], timeout: kw.timeout ? num(kw.timeout) * 1000 : undefined, killSignal: "SIGKILL" };
    const cmd = kw.shell ? (WIN ? args : ["/bin/sh", "-c", args]) : arr(args);
    const r = kw.shell && WIN ? spawnSync(args, { ...opts, shell: true }) : spawnSync(cmd[0], cmd.slice(1), opts);
    if (r.error) {
      if (r.error.code === "ETIMEDOUT") throw new TimeoutExpired(args, kw.timeout);
      throw osError(r.error, r.error.code === "ENOENT" && kw.cwd && !path.isdir(kw.cwd) ? kw.cwd : cmd[0]);
    }
    const show = (b) => (b === null || b === undefined ? null : text ? decode(b, "utf-8", kw.errors ?? "replace").replace(/\r\n?/g, "\n") : b);
    const done = { args, returncode: r.status ?? -(nodeOs.constants.signals[r.signal] ?? 1), stdout: show(r.stdout), stderr: show(r.stderr) };
    if (kw.check && done.returncode !== 0) throw new CalledProcessError(done.returncode, args);
    return done;
  },
  call: (args, kw = {}) => subprocess.run(args, kw).returncode,
  check_output: (args, kw = {}) => subprocess.run(args, { ...kw, stdout: PIPE, check: true }).stdout,
};
const pool = () => ({ submit: (f, ...a) => { const v = f(...a); return { result: () => v }; }, map: (f, ...xs) => map(f, ...xs), __enter__() { return this; }, __exit__() {} });
const concurrent = { futures: { ThreadPoolExecutor: pool, ProcessPoolExecutor: pool, as_completed: (x) => arr(x) } };

// ---- json ----------------------------------------------------------------------------------------------------------
function jsonText(s, ascii) {
  const t = JSON.stringify(s).replace(/\x7f/g, "\x7f");
  return ascii ? t.replace(/[\u0080-\uffff]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0")) : t.replace(/\\u(d[89a-f][0-9a-f]{2})/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
}
function dumps(x, kw = {}) {
  const ascii = kw.ensure_ascii ?? true, step = kw.indent === undefined || kw.indent === null ? null : isStr(kw.indent) ? kw.indent : " ".repeat(kw.indent);
  const [comma, colon] = kw.separators ?? [step === null ? ", " : ",", ": "];
  const go = (v, pad) => {
    if (v === null || v === undefined) return "null";
    if (typeof v === "string") return jsonText(v, ascii);
    if (typeof v === "boolean") return String(v);
    if (isNum(v)) return Number.isFinite(num(v)) ? repr(v) : Number.isNaN(num(v)) ? "NaN" : num(v) > 0 ? "Infinity" : "-Infinity";
    const inner = step === null ? "" : pad + step, wrap = (a, open_, close) => (!a.length ? open_ + close : step === null ? open_ + a.join(comma) + close : `${open_}\n${inner}${a.join(`${comma}\n${inner}`)}\n${pad}${close}`);
    if (Array.isArray(v)) return wrap(v.map((e) => go(e, inner)), "[", "]");
    if (v instanceof Dict) {
      const rows = kw.sort_keys ? sorted(items(v), { key: (e) => e[0] }) : items(v);
      return wrap(rows.map(([k, e]) => `${jsonText(isStr(k) ? k : k === null ? "null" : typeof k === "boolean" ? String(k) : str(k), ascii)}${colon}${go(e, inner)}`), "{", "}");
    }
    if (kw.default) return go(kw.default(v), pad);
    throw new TypeError_(`Object of type ${typeName(v)} is not JSON serializable`);
  };
  return go(x, "");
}
function fromJs(x) {
  if (Array.isArray(x)) { for (let i = 0; i < x.length; i++) x[i] = fromJs(x[i]); return x; }
  if (x === null || typeof x !== "object") return x;
  const d = new Dict();
  for (const k of Object.keys(x)) d.write(k, fromJs(x[k]));
  return d;
}
function loads(s) {
  if (Buffer.isBuffer(s)) s = decode(s);
  if (typeof s !== "string") throw new TypeError_(`the JSON object must be str, bytes or bytearray, not ${typeName(s)}`);
  // The quick way loses 1.0 (it reads as 1) and the order of keys that look like numbers.
  if (!/[\d]\.0+(?!\d)|\d[eE]|"\d+"\s*:|NaN|Infinity|"__proto__"/.test(s)) { try { return fromJs(JSON.parse(s)); } catch { /* read it again, to say where it is wrong */ } }
  let i = 0;
  const fail = (why, at_ = i) => { const head = s.slice(0, at_), n = head.split("\n").length; return new JSONDecodeError(`${why}: line ${n} column ${at_ - head.lastIndexOf("\n")} (char ${at_})`); };
  const ws = () => { while (i < s.length && " \t\n\r".includes(s[i])) i++; };
  const text = () => {
    const from = i++;
    while (i < s.length && s[i] !== '"') { if (s[i] === "\\") i++; else if (s[i] < " ") throw fail("Invalid control character at"); i++; }
    if (i >= s.length) throw fail("Unterminated string starting at", from);
    i++;
    try { return JSON.parse(s.slice(from, i)); } catch { throw fail("Invalid \\escape", from); }
  };
  const value = () => {
    ws();
    const c = s[i];
    if (c === '"') return text();
    if (c === "{") {
      const d = new Dict();
      i++; ws();
      if (s[i] === "}") { i++; return d; }
      for (;;) {
        ws();
        if (s[i] !== '"') throw fail("Expecting property name enclosed in double quotes");
        const k = text();
        ws();
        if (s[i] !== ":") throw fail("Expecting ':' delimiter");
        i++;
        d.write(k, value());
        ws();
        if (s[i] === "}") { i++; return d; }
        if (s[i] !== ",") throw fail("Expecting ',' delimiter");
        i++;
      }
    }
    if (c === "[") {
      const a = [];
      i++; ws();
      if (s[i] === "]") { i++; return a; }
      for (;;) {
        a.push(value());
        ws();
        if (s[i] === "]") { i++; return a; }
        if (s[i] !== ",") throw fail("Expecting ',' delimiter");
        i++;
      }
    }
    const m = /^(?:(-?(?:0|[1-9]\d*))(\.\d+)?([eE][+-]?\d+)?|true|false|null|NaN|-?Infinity)/.exec(s.slice(i, i + 400));
    if (!m) throw fail("Expecting value");
    i += m[0].length;
    if (m[1] !== undefined) return m[2] || m[3] ? fl(Number(m[0])) : Number(m[0]);
    return { true: true, false: false, null: null, NaN, Infinity, "-Infinity": -Infinity }[m[0]];
  };
  const out = value();
  ws();
  if (i < s.length) throw fail("Extra data");
  return out;
}
const json = { dumps, loads, dump: (x, f, kw = {}) => { f.write(dumps(x, kw)); }, load: (f) => loads(f.read()), JSONDecodeError };

// ---- toml ----------------------------------------------------------------------------------------------------------
function toml(s) {
  if (Buffer.isBuffer(s)) s = decode(s);
  s = s.replace(/\r\n/g, "\n");
  const root = new Dict(), made = new Set(), closed = new Set();
  let i = 0, here = root;
  const fail = (why) => { const h = s.slice(0, i); return new TOMLDecodeError(i >= s.length ? `${why} (at end of document)` : `${why} (at line ${h.split("\n").length}, column ${i - h.lastIndexOf("\n")})`); };
  const ws = () => { while (s[i] === " " || s[i] === "\t") i++; };
  const rest = () => { ws(); if (s[i] === "#") while (i < s.length && s[i] !== "\n") i++; if (i < s.length && s[i] !== "\n") throw fail("Expected newline or end of document after a statement"); i++; };
  const blank = () => { for (;;) { ws(); if (s[i] === "#") while (i < s.length && s[i] !== "\n") i++; if (s[i] === "\n") i++; else return; } };
  const escape_ = () => {
    const c = s[i++];
    const one = { b: "\b", t: "\t", n: "\n", f: "\f", r: "\r", e: "\x1b", '"': '"', "\\": "\\" }[c];
    if (one !== undefined) return one;
    const n = { x: 2, u: 4, U: 8 }[c], h = n && s.slice(i, i + n);
    if (!n || !new RegExp(`^[0-9a-fA-F]{${n}}$`).test(h)) throw fail("Unescaped '\\' in a string");
    i += n;
    return String.fromCodePoint(parseInt(h, 16));
  };
  const text = () => {
    const q = s[i];
    if (s.startsWith(q.repeat(3), i)) {
      i += 3;
      if (s[i] === "\n") i++;
      let out = "";
      for (;;) {
        if (i >= s.length) throw fail("Unterminated string");
        if (s.startsWith(q.repeat(3), i)) { i += 3; while (s[i] === q && s[i - 3] === q && out.length >= 0 && s[i] === q) { out += q; i++; } return out; }
        if (q === '"' && s[i] === "\\") {
          const m = /^\\[ \t]*\n[ \t\n]*/.exec(s.slice(i));
          if (m) i += m[0].length; else { i++; out += escape_(); }
        } else out += s[i++];
      }
    }
    let out = "";
    i++;
    while (s[i] !== q) {
      if (i >= s.length || s[i] === "\n") throw fail(i >= s.length ? "Unterminated string" : "Illegal character '\\n'");
      if (q === '"' && s[i] === "\\") { i++; out += escape_(); } else out += s[i++];
    }
    i++;
    return out;
  };
  const keyParts = () => {
    const out = [];
    for (;;) {
      ws();
      if (s[i] === '"' || s[i] === "'") out.push(text());
      else { const m = /^[A-Za-z0-9_-]+/.exec(s.slice(i, i + 200)); if (!m) throw fail("Invalid statement"); out.push(m[0]); i += m[0].length; }
      ws();
      if (s[i] !== ".") return out;
      i++;
    }
  };
  const into = (d, ks, arrays) => {
    for (const k of ks) {
      if (!d.has(k)) d.write(k, new Dict());
      let v = d.read(k);
      if (arrays && Array.isArray(v) && v.length) v = v[v.length - 1];
      if (!(v instanceof Dict) || closed.has(v)) throw fail("Cannot overwrite a value");
      d = v;
    }
    return d;
  };
  const pair = (d) => {
    const ks = keyParts();
    if (s[i] !== "=") throw fail("Expected '=' after a key in a key/value pair");
    i++; ws();
    const v = value(), last = ks.pop(), t = into(d, ks, false);
    if (t.has(last)) throw fail("Cannot overwrite a value");
    t.write(last, v);
  };
  const value = () => {
    const c = s[i];
    if (c === '"' || c === "'") return text();
    if (c === "[") {
      const a = [];
      i++;
      for (;;) { blank(); if (s[i] === "]") { i++; return a; } a.push(value()); blank(); if (s[i] === ",") i++; else if (s[i] !== "]") throw fail("Unclosed array"); }
    }
    if (c === "{") {
      const d = new Dict();
      i++; ws();
      if (s[i] === "}") i++;
      else for (;;) { pair(d); ws(); if (s[i] === "}") { i++; break; } if (s[i] !== ",") throw fail("Unclosed inline table"); i++; ws(); }
      closed.add(d);
      return d;
    }
    const m = /^[^\s,\]}#]+(?: \d\d:\d\d[^\s,\]}#]*)?/.exec(s.slice(i, i + 200)), w = m ? m[0] : "";
    const done = (v) => { i += w.length; return v; };
    if (w === "true" || w === "false") return done(w === "true");
    if (/^[+-]?(0|[1-9](_?\d)*)$/.test(w)) return done(Number(w.replaceAll("_", "")));
    if (/^0(x[0-9a-fA-F]|o[0-7]|b[01])(_?[0-9a-fA-F])*$/.test(w)) return done(Number(w.replaceAll("_", "")));
    if (/^[+-]?(0|[1-9](_?\d)*)(\.\d(_?\d)*)?([eE][+-]?\d(_?\d)*)?$/.test(w)) return done(fl(Number(w.replaceAll("_", ""))));
    if (/^[+-]?(inf|nan)$/.test(w)) return done(w.endsWith("nan") ? NaN : w[0] === "-" ? -Infinity : Infinity);
    if (/^\d{4}-\d\d-\d\d$/.test(w)) return done(PyDate.fromisoformat(w));
    if (/^\d{4}-\d\d-\d\d[Tt ]/.test(w)) return done(PyDateTime.fromisoformat(w));
    if (/^\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(w)) return done(w);
    throw fail("Invalid value");
  };
  while (i < s.length) {
    blank();
    if (i >= s.length) break;
    if (s.startsWith("[[", i)) {
      i += 2;
      const ks = keyParts();
      if (!s.startsWith("]]", i)) throw fail("Expected ']]' at the end of an array declaration");
      i += 2;
      const last = ks.pop(), t = into(root, ks, true);
      if (!t.has(last)) t.write(last, []);
      const a = t.read(last);
      if (!Array.isArray(a)) throw fail("Cannot overwrite a value");
      a.push((here = new Dict()));
    } else if (s[i] === "[") {
      i++;
      const ks = keyParts();
      if (s[i] !== "]") throw fail("Expected ']' at the end of a table declaration");
      i++;
      here = into(root, ks, true);
      if (made.has(here)) throw fail(`Cannot declare ('${ks.join("', '")}',) twice`);
      made.add(here);
    } else pair(here);
    rest();
  }
  return root;
}
const tomllib = { loads: toml, load: (f) => toml(f.read()), TOMLDecodeError };

// ---- dates -----------------------------------------------------------------------------------------------------------
const DAY = 86400000, pad2 = (n) => String(n).padStart(2, "0");
class TimeDelta {
  constructor(us) { this.us = us; }                 // microseconds
  get days() { return Math.floor(this.us / (DAY * 1000)); }
  get seconds() { return Math.floor((this.us - this.days * DAY * 1000) / 1e6); }
  total_seconds() { return fl(this.us / 1e6); }
  __cmp__(o) { return this.us - o.us; }
  __add__(o) { return o instanceof TimeDelta ? new TimeDelta(this.us + o.us) : o.__add__(this); }
  __sub__(o) { return new TimeDelta(this.us - o.us); }
  __mul__(n) { return new TimeDelta(Math.round(this.us * num(n))); }
  __div__(n) { return n instanceof TimeDelta ? fl(this.us / n.us) : new TimeDelta(Math.round(this.us / num(n))); }
  __neg__() { return new TimeDelta(-this.us); }
  __bool__() { return this.us !== 0; }
  __key__() { return "\0d" + this.us; }
  __str__() { const s = this.seconds, d = this.days; return `${d ? `${d} day${Math.abs(d) === 1 ? "" : "s"}, ` : ""}${Math.floor(s / 3600)}:${pad2(Math.floor(s / 60) % 60)}:${pad2(s % 60)}`; }
}
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
class PyDate {
  constructor(y, m, d) {
    const t = new Date(Date.UTC(2000, 0, 1));
    t.setUTCFullYear(y, m - 1, d);
    if (!(m >= 1 && m <= 12)) throw new ValueError("month must be in 1..12");
    if (t.getUTCMonth() !== m - 1 || t.getUTCDate() !== d) throw new ValueError("day is out of range for month");
    [this.year, this.month, this.day] = [y, m, d];
  }
  static today() { const n = new Date(); return new PyDate(n.getFullYear(), n.getMonth() + 1, n.getDate()); }
  static fromtimestamp(t) { const n = new Date(num(t) * 1000); return new PyDate(n.getFullYear(), n.getMonth() + 1, n.getDate()); }
  static fromisoformat(s) {
    if (typeof s !== "string") throw new TypeError_("fromisoformat: argument must be str");
    const m = /^(\d{4})-?(\d\d)-?(\d\d)$/.exec(s);
    if (!m || s.length === 9) throw new ValueError(`Invalid isoformat string: ${repr(s)}`);
    return new PyDate(+m[1], +m[2], +m[3]);
  }
  static fromMs(ms) { const n = new Date(ms); return new PyDate(n.getUTCFullYear(), n.getUTCMonth() + 1, n.getUTCDate()); }
  ms() { const t = new Date(0); t.setUTCFullYear(this.year, this.month - 1, this.day); return t.getTime(); }
  toordinal() { return Math.round(this.ms() / DAY) + 719163; }
  isoformat() { return `${String(this.year).padStart(4, "0")}-${pad2(this.month)}-${pad2(this.day)}`; }
  weekday() { return (new Date(this.ms()).getUTCDay() + 6) % 7; }
  isoweekday() { return this.weekday() + 1; }
  isocalendar() { const th = new PyDate(this.year, this.month, this.day).ms() + (3 - this.weekday()) * DAY, y = new Date(th).getUTCFullYear(); return tuple([y, 1 + Math.floor((th - Date.UTC(y, 0, 1)) / DAY / 7), this.weekday() + 1]); }
  replace(kw) { return new PyDate(kw.year ?? this.year, kw.month ?? this.month, kw.day ?? this.day); }
  strftime(f) {
    const h = this.hour ?? 0, mi = this.minute ?? 0, s = this.second ?? 0;
    const to = { Y: () => String(this.year), m: () => pad2(this.month), d: () => pad2(this.day), H: () => pad2(h), M: () => pad2(mi), S: () => pad2(s), y: () => pad2(this.year % 100),
      b: () => MONTHS[this.month - 1].slice(0, 3), B: () => MONTHS[this.month - 1], a: () => WEEKDAYS[this.weekday()].slice(0, 3), A: () => WEEKDAYS[this.weekday()],
      j: () => String(Math.floor((this.ms() - Date.UTC(this.year, 0, 1)) / DAY) + 1).padStart(3, "0"), V: () => pad2(this.isocalendar()[1]), G: () => String(this.isocalendar()[0]),
      Z: () => (this.tzinfo ? "UTC" : ""), z: () => (this.tzinfo ? offsetText(this.off).replace(":", "") : ""), "%": () => "%" };
    return f.replace(/%([A-Za-z%])/g, (all_, c) => (to[c] ? to[c]() : all_));
  }
  __str__() { return this.isoformat(); }
  __repr__() { return `datetime.date(${this.year}, ${this.month}, ${this.day})`; }
  __key__() { return "\0D" + this.isoformat(); }
  __cmp__(o, sign = "<") {
    if (o.constructor !== this.constructor) throw new TypeError_(`'${sign}' not supported between instances of '${typeName(this)}' and '${typeName(o)}'`);
    return this.ms() - o.ms();
  }
  __add__(d) { return PyDate.fromMs(this.ms() + d.days * DAY); }
  __sub__(o) { return o instanceof TimeDelta ? PyDate.fromMs(this.ms() - o.days * DAY) : new TimeDelta((this.ms() - o.ms()) * 1000); }
}
const offsetText = (min_) => `${min_ < 0 ? "-" : "+"}${pad2(Math.floor(Math.abs(min_) / 60))}:${pad2(Math.abs(min_) % 60)}`;
class PyDateTime extends PyDate {
  constructor(y, mo, d, h = 0, mi = 0, s = 0, us = 0, off = null) {
    super(y, mo, d);
    if (h > 23 || mi > 59 || s > 59) throw new ValueError("hour must be in 0..23");
    [this.hour, this.minute, this.second, this.microsecond, this.off] = [h, mi, s, us, off];
  }
  get tzinfo() { return this.off === null ? null : { off: this.off }; }
  static wall(ms, us, off) { const n = new Date(ms); return new PyDateTime(n.getUTCFullYear(), n.getUTCMonth() + 1, n.getUTCDate(), n.getUTCHours(), n.getUTCMinutes(), n.getUTCSeconds(), us, off); }
  static at(ms, us, tz) { return tz ? PyDateTime.wall(ms + tz.off * 60000, us, tz.off) : PyDateTime.wall(ms - new Date(ms).getTimezoneOffset() * 60000, us, null); }
  static now(tz = null) { const n = Date.now(); return PyDateTime.at(n, (n % 1000) * 1000, tz?.tz ?? tz); }
  static fromtimestamp(t, tz = null) { const us = Math.round(num(t) * 1e6), ms = Math.floor(us / 1000); return PyDateTime.at(ms, ((us % 1e6) + 1e6) % 1e6, tz?.tz ?? tz); }
  static fromisoformat(s) {
    if (typeof s !== "string") throw new TypeError_("fromisoformat: argument must be str");
    const m = /^(\d{4})-?(\d\d)-?(\d\d)(?:[^\d](\d\d)(?::?(\d\d)(?::?(\d\d)(?:[.,](\d{1,9}))?)?)?(Z|[+-]\d\d(?::?\d\d)?(?::\d\d)?)?)?$/i.exec(s);
    if (!m) throw new ValueError(`Invalid isoformat string: ${repr(s)}`);
    const o = m[8], off = !o ? null : /z/i.test(o) ? 0 : (o[0] === "-" ? -1 : 1) * (Number(o.slice(1, 3)) * 60 + Number(o.replace(/\D/g, "").slice(2, 4) || 0));
    return new PyDateTime(+m[1], +m[2], +m[3], +(m[4] ?? 0), +(m[5] ?? 0), +(m[6] ?? 0), m[7] ? Number(m[7].padEnd(6, "0").slice(0, 6)) : 0, off);
  }
  /** Microseconds of the clock on the wall, or of the moment when it has a time zone. */
  us() { return (super.ms() + ((this.hour * 60 + this.minute) * 60 + this.second) * 1000 - (this.off ?? 0) * 60000) * 1000 + this.microsecond; }
  ms() { return super.ms(); }
  date() { return new PyDate(this.year, this.month, this.day); }
  timestamp() { return fl(this.off === null ? new Date(this.year, this.month - 1, this.day, this.hour, this.minute, this.second).getTime() / 1000 + this.microsecond / 1e6 : this.us() / 1e6); }
  astimezone(tz = null) { return PyDateTime.at(Math.floor(num(this.timestamp())) * 1000, this.microsecond, tz); }
  utcoffset() { return this.off === null ? null : new TimeDelta(this.off * 6e7); }
  replace(kw) { return new PyDateTime(kw.year ?? this.year, kw.month ?? this.month, kw.day ?? this.day, kw.hour ?? this.hour, kw.minute ?? this.minute, kw.second ?? this.second, kw.microsecond ?? this.microsecond, kw.tzinfo === undefined ? this.off : kw.tzinfo?.off ?? null); }
  isoformat(sep = "T", kw = {}) {
    if (isPlain(sep)) [kw, sep] = [sep, sep.sep ?? "T"];
    const t = kw.timespec ?? "auto", hm = `${pad2(this.hour)}:${pad2(this.minute)}`, us = String(this.microsecond).padStart(6, "0");
    const time_ = t === "hours" ? pad2(this.hour) : t === "minutes" ? hm : t === "seconds" || t === "auto" && !this.microsecond ? `${hm}:${pad2(this.second)}` : `${hm}:${pad2(this.second)}.${t === "milliseconds" ? us.slice(0, 3) : us}`;
    return `${super.isoformat()}${sep}${time_}${this.off === null ? "" : offsetText(this.off)}`;
  }
  __str__() { return this.isoformat(" "); }
  __key__() { return "\0M" + this.us(); }
  __repr__() { return `datetime.datetime(${this.year}, ${this.month}, ${this.day}, ${this.hour}, ${this.minute})`; }
  same(o, what) { if ((this.off === null) !== (o.off === null)) throw new TypeError_(`can't ${what} offset-naive and offset-aware datetimes`); }
  __cmp__(o) { if (!(o instanceof PyDateTime)) throw new TypeError_("can't compare datetime.datetime to datetime.date"); this.same(o, "compare"); return this.us() - o.us(); }
  __add__(d) { const us = this.us() + (this.off ?? 0) * 6e7 + d.us; return PyDateTime.wall(Math.floor(us / 1000), ((us % 1e6) + 1e6) % 1e6, this.off); }
  __sub__(o) { if (o instanceof TimeDelta) return this.__add__(new TimeDelta(-o.us)); this.same(o, "subtract"); return new TimeDelta(this.us() - o.us()); }
}
const maker = (cls, names) => Object.assign((...a) => new cls(...a), { cls }, Object.fromEntries(names.map((n) => [n, (...a) => cls[n](...a)])));
const datetime = {
  date: maker(PyDate, ["today", "fromtimestamp", "fromisoformat"]),
  datetime: maker(PyDateTime, ["now", "fromtimestamp", "fromisoformat"]),
  timedelta: Object.assign((...a) => {
    const kw = kwargs(a), v = (n, i) => num(kw[n] ?? a[i] ?? 0);
    return new TimeDelta(Math.round((v("days", 0) * 86400 + v("seconds", 1) + v("minutes", 4) * 60 + v("hours", 5) * 3600 + v("weeks", 6) * 604800) * 1e6 + v("milliseconds", 3) * 1000 + v("microseconds", 2)));
  }, { cls: TimeDelta }),
  timezone: { utc: { off: 0 } },
};
datetime.datetime.today = () => PyDateTime.now();
const time = { time: () => fl(Date.now() / 1000), monotonic: () => fl(performance.now() / 1000), perf_counter: () => fl(performance.now() / 1000), sleep: (s) => { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, num(s) * 1000); } };

// ---- csv ------------------------------------------------------------------------------------------------------------
function csvRows(f) {
  const s = typeof f.read === "function" ? f.read() : arr(f).join(""), rows = [];
  let row = [], cell = "", quoted = false, i = 0, any_ = false;
  const end = () => { if (any_) { row.push(cell); rows.push(row); } else rows.push([]); row = []; cell = ""; any_ = false; };
  while (i < s.length) {
    const c = s[i];
    if (quoted) { if (c !== '"') cell += c; else if (s[i + 1] === '"') { cell += '"'; i++; } else quoted = false; }
    else if (c === '"' && cell === "") { quoted = any_ = true; }
    else if (c === ",") { row.push(cell); cell = ""; any_ = true; }
    else if (c === "\r" || c === "\n") { if (c === "\r" && s[i + 1] === "\n") i++; end(); }
    else { cell += c; any_ = true; }
    i++;
  }
  if (any_) end();
  return rows;
}
class DictReader {
  constructor(f, kw = {}) { this.rows = csvRows(f); this.names = kw.fieldnames ?? null; if (this.names === null) { while (this.rows.length && !this.rows[0].length) this.rows.shift(); this.names = this.rows.shift() ?? null; } }
  get fieldnames() { return this.names; }
  *[Symbol.iterator]() {
    for (const r of this.rows) {
      if (!r.length) continue;
      const d = dict(zip(this.names, r));
      if (r.length > this.names.length) d.write(null, r.slice(this.names.length));
      for (const n of this.names.slice(r.length)) d.write(n, null);
      yield d;
    }
  }
}
const csvLine = (row, eol) => { const a = arr(row); return a.map((v) => { const s = v === null || v === undefined ? "" : str(v); return /[",\r\n]/.test(s) || s === "" && a.length === 1 ? `"${s.replaceAll('"', '""')}"` : s; }).join(",") + eol; };
const csv = {
  Error: CsvError, reader: (f) => csvRows(f), DictReader: (f, kw) => new DictReader(f, kw),
  writer: (f, kw = {}) => { const eol = kw.lineterminator ?? "\r\n"; return { writerow: (r) => f.write(csvLine(r, eol)), writerows: (rs) => { for (const r of iter(rs)) f.write(csvLine(r, eol)); } }; },
  DictWriter(f, kw) {
    const w = csv.writer(f, kw), names = arr(kw.fieldnames);
    const row = (d) => { const extra = keys(d).filter((k) => !in_(k, names)); if (extra.length && kw.extrasaction !== "ignore") throw new ValueError(`dict contains fields not in fieldnames: ${extra.map(repr).join(", ")}`); return names.map((n) => get(d, n, kw.restval ?? "")); };
    return { writeheader: () => w.writerow(names), writerow: (d) => w.writerow(row(d)), writerows: (ds) => { for (const d of iter(ds)) w.writerow(row(d)); } };
  },
};

// ---- argparse --------------------------------------------------------------------------------------------------------
class Namespace {}
const SUPPRESS = "==SUPPRESS==";
const wrap = (text, width) => split(text).reduce((ls, w) => { const l = ls[ls.length - 1]; if (l && l.length + 1 + w.length > width) ls.push(w); else ls[ls.length - 1] = l ? `${l} ${w}` : w; return ls; }, [""]);
class ArgumentParser {
  constructor(kw = {}) {
    this.kw = kw;
    this.prog = kw.prog ?? path.basename(sys.argv[0]);
    this.actions = [{ flags: ["-h", "--help"], dest: "help", action: "help", nargs: 0, help: "show this help message and exit", default: undefined }];
    this.groups = [];
  }
  add_argument(...names) {
    const kw = kwargs(names), flags = names.filter((n) => n.startsWith("-"));
    const action = kw.action ?? "store", on = action === "store_true" || action === "store_false" || action === "count" || action === "store_const";
    const long_ = flags.find((f) => f.startsWith("--")) ?? flags[0];
    const dest = kw.dest ?? (flags.length ? long_.replace(/^-+/, "").replaceAll("-", "_") : names[0]);
    const a = { ...kw, flags, dest, action, nargs: on ? 0 : kw.nargs ?? null, type: kw.type ?? null, choices: kw.choices ? arr(kw.choices) : null, const: kw.const ?? null, required: flags.length ? kw.required ?? false : !["?", "*"].includes(kw.nargs) || kw.nargs === "*" && false };
    a.default = kw.default === undefined ? (action === "store_true" ? false : action === "store_false" ? true : null) : kw.default;
    this.actions.push(a);
    return a;
  }
  add_mutually_exclusive_group(kw = {}) {
    const g = { required: kw.required ?? false, actions: [] };
    this.groups.push(g);
    return { add_argument: (...a) => { const x = this.add_argument(...a); g.actions.push(x); return x; } };
  }
  add_argument_group() { return this; }
  add_subparsers(kw = {}) {
    const a = { flags: [], dest: kw.dest ?? null, action: "parsers", nargs: "A...", parsers: new Map(), required: kw.required ?? false, default: null, choices: null, type: null, metavar: kw.metavar };
    this.actions.push(a);
    return { add_parser: (name, k = {}) => { const p = new ArgumentParser({ ...k, prog: `${this.prog} ${name}` }); a.parsers.set(name, p); return p; } };
  }
  set_defaults(kw) { this.defaults = { ...this.defaults, ...kw }; }
  called(a) {
    if (a.flags.length) return a.flags.join("/");
    return a.metavar ? str(a.metavar) : a.dest ?? `{${[...(a.parsers?.keys() ?? [])].join(",")}}`;
  }
  values(a) {
    const m = a.metavar ?? (a.choices ? `{${a.choices.map(str).join(",")}}` : a.parsers ? (a.dest ?? `{${[...a.parsers.keys()].join(",")}}`) : a.flags.length ? a.dest.toUpperCase() : a.dest), v = Array.isArray(m) ? m : [m, m];
    if (a.parsers && a.metavar === undefined) return `{${[...a.parsers.keys()].join(",")}} ...`;
    return a.nargs === 0 ? "" : a.nargs === null ? v[0] : a.nargs === "?" ? `[${v[0]}]` : a.nargs === "*" ? `[${v[0]} ...]` : a.nargs === "+" ? `${v[0]} [${v[0]} ...]` : a.nargs === "A..." ? `${v[0]} ...` : Array.from({ length: a.nargs }, (_, i) => v[i] ?? v[0]).join(" ");
  }
  shown() { return this.actions.filter((a) => a.help !== SUPPRESS); }
  format_usage() {
    const one = (a) => `${a.flags[0]}${a.nargs === 0 ? "" : " " + this.values(a)}`, parts = [];
    for (const a of this.shown()) {
      const g = this.groups.find((x) => x.actions.includes(a)), of = g?.actions.filter((x) => x.help !== SUPPRESS);
      if (!a.flags.length || of && of[0] !== a) continue;
      const t = of ? of.map(one).join(" | ") : one(a);
      parts.push(of && g.required ? (of.length > 1 ? `(${t})` : t) : a.required ? t : `[${t}]`);
    }
    for (const a of this.shown()) if (!a.flags.length) parts.push(this.values(a));
    const head = `usage: ${this.prog} `, lines = [], width = 78;
    if ((head + parts.join(" ")).length <= width) return head + parts.join(" ") + "\n";
    let line = "";
    for (const p of parts) { if (line && head.length + line.length + 1 + p.length > width) { lines.push(line); line = p; } else line = line ? line + " " + p : p; }
    lines.push(line);
    return head + lines.join("\n" + " ".repeat(head.length)) + "\n";
  }
  format_help() {
    const row = (a) => { const l = a.flags.length ? a.flags.map((f) => (a.nargs === 0 ? f : `${f} ${this.values(a)}`)).join(", ") : this.values({ ...a, nargs: null }).replace(/ \.\.\.$/, ""); const h = a.help ? str(a.help).replaceAll("%%", "%").replace(/%\(default\)s/g, str(a.default)) : ""; return `  ${l}${h ? (l.length > 20 ? "\n" + " ".repeat(24) : " ".repeat(22 - l.length)) + wrap(h, 54).join("\n" + " ".repeat(24)) : ""}`; };
    const pos = this.shown().filter((a) => !a.flags.length), opt = this.shown().filter((a) => a.flags.length);
    return this.format_usage() + (this.kw.description ? `\n${strip(this.kw.description)}\n` : "") + (pos.length ? `\npositional arguments:\n${pos.map(row).join("\n")}\n` : "") + `\noptions:\n${opt.map(row).join("\n")}\n` + (this.kw.epilog ? `\n${this.kw.epilog}\n` : "");
  }
  print_help() { stdout.write(this.format_help()); }
  print_usage() { stdout.write(this.format_usage()); }
  error(why) { stdout.flush(); stderr.write(`${this.format_usage()}${this.prog}: error: ${why}\n`); throw new SystemExit(2); }
  exit(code = 0, text = "") { if (text) stderr.write(text); throw new SystemExit(code); }
  convert(a, s) {
    let v = s;
    if (a.type) {
      try { v = a.type(s); } catch (e) {
        if (e instanceof ArgumentTypeError) this.error(`argument ${this.called(a)}: ${str(e)}`);
        if (!is_error(e, ValueError, TypeError_)) throw e;
        const n = a.type === int ? "int" : a.type === float ? "float" : a.type.name;
        this.error(`argument ${this.called(a)}: invalid ${n} value: ${repr(s)}`);
      }
    }
    if (a.choices && !in_(v, a.choices)) this.error(`argument ${this.called(a)}: invalid choice: ${repr(v)} (choose from ${a.choices.map(repr).join(", ")})`);
    return v;
  }
  take(a, ns, words, seen, flag) {
    seen.add(a);
    if (a.action === "help") { this.print_help(); throw new SystemExit(0); }
    for (const g of this.groups) if (g.actions.includes(a)) { const other = g.actions.find((x) => x !== a && seen.has(x)); if (other) this.error(`argument ${this.called(a)}: not allowed with argument ${this.called(other)}`); }
    if (a.action === "parsers") {
      const p = a.parsers.get(words[0]);
      if (!p) this.error(`argument ${this.called(a)}: invalid choice: ${repr(words[0])} (choose from ${[...a.parsers.keys()].map(repr).join(", ")})`);
      if (a.dest) ns[a.dest] = words[0];
      const [sub_, extra] = p.known(words.slice(1));
      Object.assign(ns, sub_);
      return extra;
    }
    let v;
    if (a.action === "store_true") v = true;
    else if (a.action === "store_false") v = false;
    else if (a.action === "store_const") v = a.const;
    else if (a.action === "count") v = (ns[a.dest] ?? 0) + 1;
    else if (a.nargs === null) v = this.convert(a, words[0]);
    else if (a.nargs === "?") v = words.length ? this.convert(a, words[0]) : flag ? a.const : this.preset(a);
    else if (a.nargs === "*" && !words.length && !flag) v = a.default ?? [];
    else v = words.map((w) => this.convert(a, w));
    if (a.action === "append") { const old = ns[a.dest]; v = [...(old ?? []), v]; } else if (a.action === "extend") v = [...(ns[a.dest] ?? []), ...v];
    ns[a.dest] = v;
    return [];
  }
  preset(a) { return typeof a.default === "string" && a.type ? this.convert(a, a.default) : a.default; }
  /** [action, value after `=`, flag] for a word that is an option, null for one that is not. */
  option(w) {
    if (!w.startsWith("-") || w === "-") return null;
    const all_ = this.actions.filter((a) => a.flags.length), exact = (f) => all_.find((a) => a.flags.includes(f));
    if (exact(w)) return [exact(w), null];
    const cut = w.indexOf("=");
    if (cut > 0 && exact(w.slice(0, cut))) return [exact(w.slice(0, cut)), w.slice(cut + 1)];
    if (w.startsWith("--")) {
      const head = cut > 0 ? w.slice(0, cut) : w, hits = all_.flatMap((a) => a.flags.filter((f) => f.startsWith(head)).map((f) => [a, f]));
      if (hits.length > 1) this.error(`ambiguous option: ${w} could match ${hits.map((h) => h[1]).join(", ")}`);
      if (hits.length) return [hits[0][0], cut > 0 ? w.slice(cut + 1) : null];
    } else if (w.length > 2 && exact(w.slice(0, 2))) return [exact(w.slice(0, 2)), w.slice(2)];
    if (/^-\d+$|^-\d*\.\d+$/.test(w)) return null;
    return w.includes(" ") ? null : [null, null];
  }
  known(argv) {
    const ns = new Namespace(), seen = new Set(), extra = [];
    for (const a of this.actions) if (a.dest && a.default !== undefined) ns[a.dest] = a.default;
    Object.assign(ns, this.defaults);
    let past = false;
    const words = [], kinds = [];
    for (const w of argv) {
      if (past) { words.push(w); kinds.push("A"); } else if (w === "--") past = true; else { const o = this.option(w); words.push(w); kinds.push(o ?? "A"); }
    }
    const pos = this.actions.filter((a) => !a.flags.length);
    const wants = { "?": "A?", "*": "A*", "+": "A+", "A...": "A[AO]*" }, shape = (a) => (a.nargs === null ? "A" : wants[a.nargs] ?? `A{${a.nargs}}`);
    const kind = kinds.map((k) => (k === "A" ? "A" : "O")).join("");
    let i = 0;
    const positionals = () => {
      for (let n = pos.length; n > 0; n--) {
        const m = new RegExp("^" + pos.slice(0, n).map((a) => `(${shape(a)})`).join("")).exec(kind.slice(i));
        if (!m) continue;
        for (let k = 0; k < n; k++) { const a = pos.shift(), size = m[k + 1].length; const more = this.take(a, ns, words.slice(i, i + size), seen, false); extra.push(...more); if (size === 0) seen.delete(a); i += size; }
        return;
      }
    };
    while (i < words.length) {
      if (kinds[i] === "A") {
        const from = i;
        positionals();
        if (i === from) { while (i < words.length && kinds[i] === "A") extra.push(words[i++]); }
        continue;
      }
      const [a, value_] = kinds[i];
      const flag = words[i++];
      if (a === null) { extra.push(flag); continue; }
      if (value_ !== null) { if (a.nargs === 0) this.error(`argument ${this.called(a)}: ignored explicit argument ${repr(value_)}`); this.take(a, ns, [value_], seen, true); continue; }
      let n = 0;
      while (i + n < words.length && kinds[i + n] === "A") n++;
      const need = a.nargs === null ? 1 : a.nargs, take_ = need === "?" ? Math.min(n, 1) : need === "*" || need === "+" ? n : need;
      if (need === "+" && !n) this.error(`argument ${this.called(a)}: expected at least one argument`);
      if (typeof need === "number" && n < need) this.error(`argument ${this.called(a)}: expected ${need === 1 ? "one argument" : `${need} arguments`}`);
      this.take(a, ns, words.slice(i, i + take_), seen, true);
      i += take_;
    }
    positionals();
    const gone = this.actions.filter((a) => a.required && !seen.has(a));
    for (const a of this.actions) if (!seen.has(a) && a.dest && ns[a.dest] === a.default && typeof a.default === "string") ns[a.dest] = this.preset(a);
    if (gone.length) this.error(`the following arguments are required: ${gone.map((a) => this.called(a)).join(", ")}`);
    for (const g of this.groups) if (g.required && !g.actions.some((a) => seen.has(a))) this.error(`one of the arguments ${g.actions.map((a) => this.called(a)).join(" ")} is required`);
    return [ns, extra];
  }
  parse_known_args(argv = null) { const [ns, extra] = this.known(arr(argv ?? sys.argv.slice(1))); return tuple([ns, extra]); }
  parse_args(argv = null) {
    const [ns, extra] = this.known(arr(argv ?? sys.argv.slice(1)));
    if (extra.length) this.error(`unrecognized arguments: ${extra.join(" ")}`);
    return ns;
  }
}
class ArgumentTypeError extends Exception {}
const argparse = { ArgumentParser: (kw) => new ArgumentParser(kw), RawDescriptionHelpFormatter: "raw", RawTextHelpFormatter: "raw", ArgumentDefaultsHelpFormatter: "raw", ArgumentTypeError, Namespace: (kw = {}) => Object.assign(new Namespace(), kw), SUPPRESS };

/** Node 22 calls SQLite and require() of a module experimental, on standard error. The scripts' output stays theirs. */
function quietly(f) {
  const warn = process.emitWarning;
  process.emitWarning = () => {};
  try { return f(); } finally { process.emitWarning = warn; }
}

// ---- collections, itertools and other small modules --------------------------------------------------------------------
const collections = {
  Counter: (x = []) => new Counter().count(x),
  defaultdict: (make) => new DefaultDict(make),
  OrderedDict: dict,
  namedtuple(name, fields) {
    const names = isStr(fields) ? split(fields.replaceAll(",", " ")) : arr(fields);
    return (...a) => { const kw = kwargs(a), t = tuple(names.map((n, i) => (i < a.length ? a[i] : kw[n]))); names.forEach((n, i) => { t[n] = t[i]; }); return t; };
  },
};
collections.Counter.cls = Counter;
const functools = { lru_cache: () => cached, cache: cached, reduce: (f, x, ...a) => (a.length ? arr(x).reduce((p, v) => f(p, v), a[0]) : arr(x).reduce((p, v) => f(p, v))) };
const itertools = {
  combinations(x, n) { const a = arr(x), out = []; const go = (from, got) => { if (got.length === n) { out.push(tuple(got)); return; } for (let i = from; i < a.length; i++) go(i + 1, [...got, a[i]]); }; go(0, []); return out; },
  chain: Object.assign((...xs) => xs.flatMap(list), { from_iterable: (xs) => arr(xs).flatMap(list) }),
};
const statistics = {
  median(x) { const a = sorted(x), n = a.length; if (!n) throw new Exception("no median for empty data"); return n % 2 ? a[(n - 1) / 2] : over(plus(a[n / 2 - 1], a[n / 2]), 2); },
  mean: (x) => { const a = arr(x), v = over(sum(a), a.length); return a.every((e) => !isFloat(e)) && v instanceof Float ? v.v : v; },
};
const colorsys = {
  rgb_to_hls(r, g, b) {
    [r, g, b] = [num(r), num(g), num(b)];
    const hi = Math.max(r, g, b), lo = Math.min(r, g, b), l = (hi + lo) / 2;
    if (hi === lo) return tuple([fl(0), fl(l), fl(0)]);
    const d = hi - lo, s = l <= 0.5 ? d / (hi + lo) : d / (2 - hi - lo), rc = (hi - r) / d, gc = (hi - g) / d, bc = (hi - b) / d;
    const h = r === hi ? bc - gc : g === hi ? 2 + rc - bc : 4 + gc - rc;
    return tuple([fl(((h / 6) % 1 + 1) % 1), fl(l), fl(s)]);
  },
};
const filecmp = { cmp: (a, b) => { const x = fs.statSync(a), y = fs.statSync(b); return x.size === y.size && fs.readFileSync(a).equals(fs.readFileSync(b)); } };
const hasher = (name) => (data) => { const h = createHash(name); if (data !== undefined) h.update(data); return { update: (x) => { h.update(x); }, hexdigest: () => h.copy().digest("hex"), digest: () => h.copy().digest() }; };
const hashlib = { sha256: hasher("sha256"), sha1: hasher("sha1"), md5: hasher("md5") };
const std_copy = { deepcopy, copy };
const std_io = { BytesIO: (data) => ({ data, read: () => data }), StringIO: (s = "") => { let at_ = 0; return { write: (x) => { s += x; }, getvalue: () => s, read: () => { const out = s.slice(at_); at_ = s.length; return out; } }; } };
const importlib = {
  /** A script of ours that is chosen while running, such as a knowledge profile: looked for beside the one that asks. */
  import_module(name, url) {
    const p = path.join(path.dirname(file(url)), name + ".mjs");
    if (!path.isfile(p)) throw new ModuleNotFoundError(`No module named '${name}'`);
    return quietly(() => createRequire(p)(p));
  },
};

// ---- html ----------------------------------------------------------------------------------------------------------------
const ENTITIES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: "\xa0", copy: "©", reg: "®", trade: "™", hellip: "…", mdash: "—", ndash: "–", lsquo: "‘", rsquo: "’", ldquo: "“", rdquo: "”", laquo: "«", raquo: "»",
  bull: "•", middot: "·", times: "×", divide: "÷", deg: "°", euro: "€", pound: "£", yen: "¥", cent: "¢", larr: "←", rarr: "→", uarr: "↑", darr: "↓", harr: "↔", check: "✓", cross: "✗", star: "☆", starf: "★", hearts: "♥", para: "¶", sect: "§", plusmn: "±", frac12: "½", frac14: "¼",
  ensp: "\u2002", emsp: "\u2003", thinsp: "\u2009", zwnj: "\u200c", zwj: "\u200d", shy: "\xad", infin: "∞", ne: "≠", le: "≤", ge: "≥", minus: "−", rsaquo: "›", lsaquo: "‹", eacute: "é", egrave: "è", agrave: "à", ccedil: "ç", uuml: "ü", ouml: "ö", auml: "ä", szlig: "ß", ntilde: "ñ" };
const unescape = (s) => s.replace(/&(?:#(\d+);?|#[xX]([0-9a-fA-F]+);?|(\w+);)/g, (m, d, h, n) => (n ? ENTITIES[n] ?? m : (d ?? h) ? String.fromCodePoint(Math.min(0x10ffff, d ? Number(d) : parseInt(h, 16)) || 0xfffd) : m));
class HTMLParser {
  constructor() { this.rawdata = ""; this.lineno = 1; this.offset = 0; this.cdata = null; }
  getpos() { return tuple([this.lineno, this.offset]); }
  handle_starttag() {} handle_endtag() {} handle_data() {} handle_comment() {} handle_decl() {} handle_pi() {}
  handle_startendtag(t, a) { this.handle_starttag(t, a); this.handle_endtag(t); }
  move(text) { const n = text.split("\n").length - 1; if (n) { this.lineno += n; this.offset = text.length - text.lastIndexOf("\n") - 1; } else this.offset += text.length; }
  feed(s) { this.rawdata += s; this.go(false); }
  close() { this.go(true); }
  go(end) {
    const eat = (n, f) => { const t = this.rawdata.slice(0, n); f(t); this.move(t); this.rawdata = this.rawdata.slice(n); };
    while (this.rawdata) {
      const s = this.rawdata;
      if (this.cdata) {
        const m = new RegExp(`</${this.cdata}(?=[\\s/>])`, "i").exec(s);
        if (!m) { if (!end) return; eat(s.length, (t) => this.handle_data(t)); return; }
        if (m.index) { eat(m.index, (t) => this.handle_data(t)); continue; }
        this.cdata = null;
        continue;
      }
      if (s[0] !== "<") { const i = s.indexOf("<"), n = i < 0 ? s.length : i; if (i < 0 && !end && /&[#\w]*$/.test(s)) return; eat(n, (t) => this.handle_data(unescape(t))); continue; }
      let m;
      if ((m = /^<!--([\s\S]*?)--!?>/.exec(s))) eat(m[0].length, () => this.handle_comment(m[1]));
      else if ((m = /^<!([a-zA-Z][^>]*)>/.exec(s))) eat(m[0].length, () => this.handle_decl(m[1]));
      else if ((m = /^<[!?]([^>]*)>/.exec(s))) eat(m[0].length, () => this.handle_comment(m[1]));
      else if ((m = /^<\/([a-zA-Z][^\s/>]*)[^>]*>/.exec(s))) eat(m[0].length, () => this.handle_endtag(m[1].toLowerCase()));
      else if ((m = /^<([a-zA-Z][^\s/>]*)((?:[\s/]*(?:[^\s/>=][^\s/>=]*(?:\s*=\s*(?:'[^']*'|"[^"]*"|(?!['"])[^>\s]*))?))*)[\s/]*>/.exec(s))) {
        eat(m[0].length, (t) => {
          const tag = m[1].toLowerCase(), attrs = [];
          for (const a of m[2].matchAll(/([^\s/>=][^\s/>=]*)(\s*=\s*('[^']*'|"[^"]*"|(?!['"])[^>\s]*))?/g)) attrs.push(tuple([a[1].toLowerCase(), a[2] === undefined ? null : unescape(/^['"]/.test(a[3]) ? a[3].slice(1, -1) : a[3])]));
          if (/\/>$/.test(t)) this.handle_startendtag(tag, attrs);
          else { this.handle_starttag(tag, attrs); if (tag === "script" || tag === "style") this.cdata = tag; }
        });
      } else if (!end && /^<[a-zA-Z/!?]/.test(s)) return;
      else eat(1, (t) => this.handle_data(t));
    }
  }
}
const html = { escape: (s, q = true) => { s = s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;"); return q === true || q.quote === true ? s.replaceAll('"', "&quot;").replaceAll("'", "&#x27;") : s; }, unescape, parser: { HTMLParser } };

// ---- shlex ----------------------------------------------------------------------------------------------------------------
/** Python's shlex.shlex with posix=True and punctuation_chars: how a shell would cut a command line. */
class Lexer {
  constructor(s, kw = {}) { this.s = s; this.i = 0; this.punct = isStr(kw.punctuation_chars) ? kw.punctuation_chars : ""; this.whitespace = " \t\r\n"; this.commenters = "#"; this.whitespace_split = false; this.quotes = "'\""; this.back = []; }
  *[Symbol.iterator]() { for (let t = this.token(); t !== null; t = this.token()) yield t; }
  char() { return this.back.length ? this.back.pop() : this.s[this.i++] ?? ""; }
  token() {
    let state = " ", tok = "", quoted = false, after = "";
    const word = (c) => /[\w]/.test(c) || "~-./*?=".includes(c) || c > "\x7f";
    for (;;) {
      const c = this.char();
      if (state === null) break;
      if (state === " ") {
        if (c === "") { state = null; break; }
        if (this.whitespace.includes(c)) { if (tok || quoted) break; continue; }
        if (this.commenters.includes(c)) { while (this.i < this.s.length && this.s[this.i++] !== "\n"); continue; }
        if (c === "\\") { after = "a"; state = c; } else if (this.punct.includes(c)) { tok = c; state = "c"; } else if (this.quotes.includes(c)) state = c; else if (word(c) || this.whitespace_split) { tok = c; state = "a"; } else { tok = c; if (tok) break; }
      } else if (this.quotes.includes(state)) {
        quoted = true;
        if (c === "") throw new ValueError("No closing quotation");
        if (c === state) state = "a"; else if (c === "\\" && state === '"') { after = state; state = c; } else tok += c;
      } else if (state === "\\") {
        if (c === "") throw new ValueError("No escaped character");
        if (this.quotes.includes(after) && c !== state && c !== after) tok += state;
        tok += c;
        state = after;
      } else {
        if (c === "") { state = null; break; }
        if (this.whitespace.includes(c)) { state = " "; if (tok || quoted) break; continue; }
        if (this.commenters.includes(c)) { while (this.i < this.s.length && this.s[this.i++] !== "\n"); state = " "; if (tok || quoted) break; continue; }
        if (state === "c") { if (this.punct.includes(c)) tok += c; else { if (!this.whitespace.includes(c)) this.back.push(c); break; } }
        else if (this.quotes.includes(c)) state = c;
        else if (c === "\\") { after = "a"; state = c; }
        else if (word(c) || this.quotes.includes(c) || this.whitespace_split && !this.punct.includes(c)) tok += c;
        else { this.back.push(c); state = " "; if (tok || quoted) break; continue; }
      }
    }
    return tok || quoted ? tok : null;
  }
}
const shlex = {
  shlex: (s, kw) => new Lexer(s, kw),
  split(s) { const l = new Lexer(s); l.whitespace_split = true; l.commenters = ""; return list(l); },
  quote: (s) => (s === "" ? "''" : /[^\w@%+=:,./-]/.test(s) ? `'${s.replaceAll("'", `'"'"'`)}'` : s),
  join: (xs) => arr(xs).map(shlex.quote).join(" "),
};

// ---- tar, urls, http ---------------------------------------------------------------------------------------------------------
class Tar {
  constructor(data) {
    try { if (data[0] === 0x1f && data[1] === 0x8b) data = gunzipSync(data); } catch (e) { throw new TarError(e.message); }
    this.members = [];
    if (data.length < 512) throw new TarError("file could not be opened successfully");
    const text = (b) => { const i = b.indexOf(0); return b.subarray(0, i < 0 ? b.length : i).toString("utf8"); };
    let at_ = 0, long_ = {};
    while (at_ + 512 <= data.length) {
      const h = data.subarray(at_, at_ + 512);
      if (h.every((b) => b === 0)) break;
      const size = parseInt(text(h.subarray(124, 136)).trim() || "0", 8), kind = String.fromCharCode(h[156] || 48);
      if (!Number.isFinite(size) || !/^[\0-7a-zA-Z]$/.test(kind)) throw new TarError("invalid header");
      const body = data.subarray(at_ + 512, at_ + 512 + size);
      if (body.length < size) throw new TarError("unexpected end of data");
      at_ += 512 + Math.ceil(size / 512) * 512;
      if (kind === "L") { long_.path = text(body); continue; }
      if (kind === "x") { for (let i = 0; i < body.length;) { const n = parseInt(body.subarray(i, i + 20).toString(), 10); if (!n) break; const [k, ...v] = body.subarray(i, i + n - 1).toString("utf8").replace(/^\d+ /, "").split("="); long_[k] = v.join("="); i += n; } continue; }
      if (kind === "g") continue;
      const pre = text(h.subarray(257, 263)).startsWith("ustar") ? text(h.subarray(345, 500)) : "";
      const name = (long_.path ?? (pre ? `${pre}/` : "") + text(h.subarray(0, 100))).replace(/\/$/, "");
      this.members.push({ name, kind, mode: parseInt(text(h.subarray(100, 108)).trim() || "644", 8), body, link: long_.linkpath ?? text(h.subarray(157, 257)), isfile: () => kind === "0", isdir: () => kind === "5" });
      long_ = {};
    }
  }
  getmembers() { return this.members; }
  extractfile(m) { return { read: () => m.body }; }
  extractall(dir) {
    for (const m of this.members) {
      const to = path.normpath(path.join(dir, m.name));
      if (to !== path.normpath(dir) && !to.startsWith(path.normpath(dir) + path.sep)) throw new TarError(`${repr(m.name)} would be extracted outside the destination`);
      if (m.isdir()) { fs.mkdirSync(to, { recursive: true }); continue; }
      fs.mkdirSync(path.dirname(to), { recursive: true });
      if (m.isfile()) { fs.writeFileSync(to, m.body); fs.chmodSync(to, (m.mode & 0o755) | 0o600); }
      else if (m.kind === "2") {
        const end = path.normpath(path.join(path.dirname(to), m.link));
        if (path.isabs(m.link) || !end.startsWith(path.normpath(dir) + path.sep)) throw new TarError(`${repr(m.name)} would link to a file outside the destination`);
        fs.symlinkSync(m.link, to);
      }
    }
  }
  close() {}
}
const tarfile = { open: (kw) => new Tar(kw.fileobj.data), TarError };

const unquote = (s) => { try { return decodeURIComponent(s); } catch { return s.replace(/%([0-9a-fA-F]{2})/g, (_, h) => String.fromCharCode(parseInt(h, 16))); } };
const quote = (s, kw = {}) => { const safe = (isStr(kw) ? kw : kw.safe ?? "/") + "_.-~"; return Array.from(Buffer.from(s, "utf8"), (b) => { const c = String.fromCharCode(b); return /[A-Za-z0-9]/.test(c) || b < 128 && safe.includes(c) ? c : "%" + b.toString(16).toUpperCase().padStart(2, "0"); }).join(""); };
function urlparse(u) {
  const m = /^(?:([a-zA-Z][\w+.-]*):)?(?:\/\/([^/?#]*))?([^?#]*)(?:\?([^#]*))?(?:#([\s\S]*))?$/.exec(u), net = m[2] ?? "";
  const cut = net.lastIndexOf("@"), who = cut < 0 ? null : net.slice(0, cut), host = net.slice(cut + 1), h = /^(\[[^\]]*\]|[^:]*)(?::(.*))?$/.exec(host);
  return { scheme: (m[1] ?? "").toLowerCase(), netloc: net, path: m[3], query: m[4] ?? "", fragment: m[5] ?? "", username: who === null ? null : who.split(":")[0], password: who?.includes(":") ? who.slice(who.indexOf(":") + 1) : null,
    hostname: h && h[1] ? h[1].replace(/^\[|\]$/g, "").toLowerCase() : null,
    get port() { if (!h?.[2]) return null; if (!/^\d+$/.test(h[2])) throw new ValueError(`Port could not be cast to integer value as ${repr(h[2])}`); if (Number(h[2]) > 65535) throw new ValueError("Port out of range 0-65535"); return Number(h[2]); } };
}
const parse_qs = (q) => { const d = new Dict(); for (const p of q.split("&")) { const i = p.indexOf("="); if (i > 0 && i < p.length - 1) append(setdefault(d, unquote(p.slice(0, i).replaceAll("+", " ")), []), unquote(p.slice(i + 1).replaceAll("+", " "))); } return d; };
/** One request, waited for: a second Node process makes it, and gets it on standard input so no secret is in a command line. */
function fetchSync(o) {
  const js = `let s="";process.stdin.on("data",d=>s+=d).on("end",async()=>{const o=JSON.parse(s);try{
    if(o.follow){let u=o.url,r,n=0;const signal=AbortSignal.timeout(o.timeout);
      for(;;){r=await fetch(u,{headers:n?o.headers:{...o.headers,...o.once},redirect:"manual",signal});const to=r.headers.get("location");
        if(r.status<300||r.status>399||!to)break;if(++n>10)throw new Error("too many redirects");u=new URL(to,u).href}
      const b=Buffer.from(await r.arrayBuffer());
      process.stdout.write(JSON.stringify({status:r.status,headers:Object.fromEntries(r.headers),body:b.toString("base64")}));return}
    const m=await import(o.url.startsWith("https:")?"node:https":"node:http");
    const q=m.request(o.url,{method:o.method,headers:o.headers,timeout:o.timeout},r=>{const c=[];r.on("data",d=>c.push(d)).on("end",()=>process.stdout.write(JSON.stringify({status:r.statusCode,headers:r.headers,body:Buffer.concat(c).toString("base64")})))});
    q.on("timeout",()=>q.destroy(new Error("timed out"))).on("error",e=>process.stdout.write(JSON.stringify({error:e.message||e.code||"failed"}))).end();
  }catch(e){process.stdout.write(JSON.stringify({error:(e.cause&&(e.cause.message||e.cause.code))||e.message}))}})`;
  const r = spawnSync(process.execPath, ["-e", js], { input: JSON.stringify(o), maxBuffer: 2 ** 31 - 1 });
  try { return JSON.parse(r.stdout.toString()); } catch { return { error: "no answer" }; }
}
const urllib = {
  parse: { urlparse, unquote, quote, parse_qs, urlencode: (d) => items(d).map(([k, v]) => `${quote(str(k), "")}=${quote(str(v), "")}`).join("&") },
  error: { URLError },
  request: {
    Request: (url, kw = {}) => ({ url, headers: kw.headers ? Object.fromEntries(items(kw.headers)) : {}, once: {}, add_header(k, v) { this.headers[k] = v; }, add_unredirected_header(k, v) { this.once[k] = v; } }),
    urlopen(req, kw = {}) {
      const o = isStr(req) ? { url: req, headers: {}, once: {} } : req, r = fetchSync({ url: o.url, headers: o.headers, once: o.once, timeout: num(kw.timeout ?? 60) * 1000, follow: true });
      if (r.error) throw new URLError(r.error);
      if (r.status >= 400) { const e = new URLError(`HTTP Error ${r.status}`); e.__str__ = () => `HTTP Error ${r.status}: ${{ 401: "Unauthorized", 403: "Forbidden", 404: "Not Found" }[r.status] ?? "error"}`; throw e; }
      return { status: r.status, read: () => Buffer.from(r.body, "base64"), close() {} };
    },
  },
};
const connection = (scheme) => (host, port, kw = {}) => {
  let r = null;
  return {
    request(m, p, k = {}) { r = fetchSync({ url: `${scheme}://${host.includes(":") ? `[${host}]` : host}:${port}${p}`, method: m, headers: k.headers ? Object.fromEntries(items(k.headers)) : {}, timeout: num(kw.timeout ?? 60) * 1000 }); if (r.error) throw new ConnectionError(r.error); },
    getresponse: () => ({ status: r.status, getheader: (n, none = null) => r.headers[n.toLowerCase()] ?? none, read: (n = -1) => { const b = Buffer.from(r.body, "base64"); return n < 0 ? b : b.subarray(0, n); } }),
    close() {},
  };
};
const http = { client: { HTTPConnection: connection("http"), HTTPSConnection: connection("https"), HTTPException } };

// ---- sqlite and yaml -----------------------------------------------------------------------------------------------------------
const sqlite3 = {
  Error: SqliteError,
  connect(p) {
    let DatabaseSync;
    try { ({ DatabaseSync } = quietly(() => createRequire(process.execPath)("node:sqlite"))); } catch { throw new SqliteError("reading a SQLite file needs Node.js 22.13 or newer"); }
    const readOnly = /^file:.*[?&]mode=ro/.test(p), name = unquote(p.replace(/^file:/, "").replace(/\?.*$/, ""));
    let db;
    try { db = new DatabaseSync(name, { readOnly }); } catch (e) { throw new SqliteError(e.message); }
    return { execute(sql) { let rows; try { rows = db.prepare(sql).all().map((r) => tuple(Object.values(r))); } catch (e) { throw new SqliteError(e.message); } return { fetchall: () => rows, fetchone: () => rows[0] ?? null, [Symbol.iterator]: () => rows[Symbol.iterator]() }; }, close: () => db.close() };
  },
};
/** The YAML an OpenAPI file is written in: nested maps and lists, flow style, quoted and block text, anchors. Anything else is an error. */
function yamlLoad(src) {
  const lines = src.replace(/\r\n?/g, "\n").split("\n"), anchors = new Map();
  let n = 0;
  const fail = (why) => new ValueError(`YAML, line ${n + 1}: ${why}`);
  const bare = (s) => { let q = ""; for (let i = 0; i < s.length; i++) { const c = s[i]; if (q) { if (c === "\\" && q === '"' || c === "'" && q === c && s[i + 1] === c) i++; else if (c === q) q = ""; } else if ((c === '"' || c === "'") && (i === 0 || /[\s[{,:]/.test(s[i - 1]))) q = c; else if (c === "#" && (i === 0 || /\s/.test(s[i - 1]))) return s.slice(0, i).trimEnd(); } return s.trimEnd(); };
  let begun = false;
  const skip = () => {
    for (; n < lines.length; n++) {
      if (/^---(\s|$)/.test(lines[n])) {
        if (begun) throw fail("a second document starts here; one is expected");
        if (/^---\s+[^\s#]/.test(lines[n])) { lines[n] = "   " + lines[n].slice(3); return; }
      } else if (bare(lines[n]).trim() !== "" && !/^(\.\.\.\s*$|%)/.test(lines[n])) return;
    }
  };
  const depth = (l) => l.length - l.trimStart().length;
  const scalar = (t) => {
    if (t === "" || t === "~" || /^null$/i.test(t)) return null;
    if (/^(true|yes|on)$/i.test(t)) return true;
    if (/^(false|no|off)$/i.test(t)) return false;
    if (/^[+-]?\d+$/.test(t)) return /^0\d/.test(t) ? parseInt(t, 8) : Number(t);
    if (/^[+-]?(\d+\.\d*|\.\d+|\d+\.\d*[eE][+-]\d+)$/.test(t)) return fl(Number(t));
    if (/^[+-]?\.(inf|Inf|INF)$/.test(t)) return t[0] === "-" ? -Infinity : Infinity;
    if (/^0x[0-9a-fA-F]+$/.test(t)) return parseInt(t.slice(2), 16);
    if (/^\d{4}-\d\d-\d\d$/.test(t)) return PyDate.fromisoformat(t);
    if (/^\d{4}-\d\d-\d\d(?:[Tt]|\s+)\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?$/.test(t)) return PyDateTime.fromisoformat(t.replace(/\s+/, "T"));
    return t;
  };
  const flow = (t) => {
    let i = 0;
    const ws = () => { while (/\s/.test(t[i] ?? "")) i++; };
    const word = (stop) => { let s = ""; while (i < t.length && !stop.includes(t[i]) && !(t[i] === ":" && /[\s,\]}]|$/.test(t[i + 1] ?? " ") && stop.includes(":"))) s += t[i++]; return s.trim(); };
    const quoted = () => {
      const q = t[i++];
      let s = "";
      for (;; i++) {
        if (i >= t.length) throw fail("a quote is not closed");
        if (t[i] === q) { if (q === "'" && t[i + 1] === "'") { s += "'"; i++; continue; } i++; return s; }
        if (t[i] === "\\" && q === '"') { const c = t[++i], h = { x: 2, u: 4 }[c]; if (h) { s += String.fromCharCode(parseInt(t.slice(i + 1, i + 1 + h), 16)); i += h; } else s += { n: "\n", t: "\t", r: "\r", 0: "\0" }[c] ?? c; } else s += t[i];
      }
    };
    const value = (stop) => {
      ws();
      if (t[i] === "[") { const a = []; i++; for (;;) { ws(); if (t[i] === "]") { i++; return a; } if (i >= t.length) throw fail("a list is not closed"); let v = value(",]:"); ws(); if (t[i] === ":") { i++; const d = new Dict(); d.write(v, value(",]")); v = d; ws(); } a.push(v); if (t[i] === ",") i++; else if (t[i] !== "]") throw fail("a list is not closed"); } }
      if (t[i] === "{") { const d = new Dict(); i++; for (;;) { ws(); if (t[i] === "}") { i++; return d; } if (i >= t.length) throw fail("a map is not closed"); if (/[[{]/.test(t[i])) throw fail("a map or a list cannot be a key"); const k = /['"]/.test(t[i]) ? quoted() : scalar(word(",}:")); ws(); if (t[i] === ":") { i++; d.write(k, value(",}")); } else d.write(k, null); ws(); if (t[i] === ",") i++; } }
      if (/['"]/.test(t[i] ?? "")) return quoted();
      return scalar(word(stop));
    };
    const v = value("");
    ws();
    if (i < t.length) throw fail(`unexpected text after a value: ${t.slice(i)}`);
    return v;
  };
  const block = (mark, indent) => {               // the text under `|` or `>`, with PyYAML's rules for folding and last lines
    const from = n, step = /\d/.exec(mark), by = () => { let k = from; while (k < lines.length && !lines[k].trim()) k++; return k < lines.length ? depth(lines[k]) : 0; };
    const at_ = step ? Math.max(indent, 0) + Number(step[0]) : by();
    if (at_ <= indent) return "";
    let out = "", end = "", empty = "";
    const inside = () => n < lines.length && depth(lines[n]) >= at_ && lines[n].length > at_, gap = () => { let s = ""; while (n < lines.length - 1 && lines[n].length <= at_ && !lines[n].trim()) { s += "\n"; n++; } return s; };
    empty = gap();
    while (inside()) {
      const l = lines[n].slice(at_), plain = !/^[ \t]/.test(l);
      out += empty + l;
      end = n++ < lines.length - 1 ? "\n" : "";
      empty = gap();
      if (!inside()) break;
      if (mark[0] === ">" && plain && !/^[ \t]/.test(lines[n].slice(at_))) out += empty ? "" : " "; else out += end;
    }
    return mark.includes("-") ? out : out + end + (mark.includes("+") ? empty : "");
  };
  const isKey = (l) => /^(?:"(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^\s"'[\]{},#&*!|>%@`-][^#]*?|-[^\s#][^#]*?)\s*:(?:\s|$)/.exec(l);
  const after = (t, indent) => {                    // the value written after `key:` or `- `
    let name = null;
    const a = /^&(\S+)\s*/.exec(t);
    if (a) { name = a[1]; t = t.slice(a[0].length); }
    let v;
    if (t[0] === "!") throw fail(`the tag ${t.split(" ")[0]} is not read here`);
    if (/^[|>](?:[+-]?\d?|\d[+-])$/.test(t)) { n++; v = block(t, indent); }
    else if (t === "") { n++; skip(); v = n < lines.length && (depth(lines[n]) > indent || depth(lines[n]) === indent && /^\s*-(\s|$)/.test(lines[n]) && after.map) ? node(depth(lines[n])) : null; }
    else if (/^\*/.test(t)) { if (!anchors.has(t.slice(1))) throw fail(`unknown alias ${t}`); n++; v = anchors.get(t.slice(1)); }
    else {
      const open_ = () => { const s = t; let d = 0, q = ""; for (let i = 0; i < t.length; i++) { const c = t[i]; if (q) { if (c === "\\" && q === '"' || c === "'" && q === c && s[i + 1] === c) i++; else if (c === q) q = ""; } else if (/['"]/.test(c) && (i === 0 || /[\s[{,:]/.test(t[i - 1]))) q = c; else if (/[[{]/.test(c)) d++; else if (/[\]}]/.test(c)) d--; } return [d > 0, q]; };
      if (/^[[{"']/.test(t)) {
        for (let [more, q] = open_(); (more || q) && n + 1 < lines.length; [more, q] = open_()) {
          const from = n++;
          while (n < lines.length - 1 && !lines[n].trim()) n++;
          if (!q) t += " " + bare(lines[n]).trim();
          else if (q === '"' && /(^|[^\\])(\\\\)*\\$/.test(t)) t = t.slice(0, -1) + lines[n].trim();
          else t += (n - from > 1 ? "\n".repeat(n - from - 1) : " ") + lines[n].trim();
          if (q && !open_()[1]) t = bare(t);          // a comment may follow the closing quote
        }
        n++;
        v = flow(t);
      }
      else {
        n++;
        for (;;) {                                 // the text goes on in deeper lines; an empty line between them is a line break
          let k = n;
          while (k < lines.length && !lines[k].trim()) k++;
          if (k >= lines.length || !bare(lines[k]).trim() || depth(lines[k]) <= indent) break;
          if (isKey(bare(lines[k]).trim())) { n = k; throw fail("a key cannot stand inside a text"); }
          t += (k > n ? "\n".repeat(k - n) : " ") + bare(lines[k]).trim();
          n = k + 1;
        }
        v = scalar(t);
      }
    }
    if (name) anchors.set(name, v);
    return v;
  };
  const node = (indent) => {
    skip();
    if (n >= lines.length) return null;
    const l = bare(lines[n]);
    if (/^\s*-(\s|$)/.test(l)) {
      const out = [];
      for (; ; skip()) {
        if (n < lines.length) { /* look at this line below */ } else return out;
        const s = bare(lines[n]);
        if (depth(s) !== indent || !/^\s*-(\s|$)/.test(s)) return out;
        const rest = s.slice(indent + 1), gap = rest.length - rest.trimStart().length;
        if (/^-(\s|$)/.test(rest.trim()) || rest.trim() && isKey(rest.trim())) { lines[n] = " ".repeat(indent + 1 + gap) + lines[n].slice(indent + 1 + gap); out.push(node(indent + 1 + gap)); } else { after.map = false; out.push(after(rest.trim(), indent)); }
      }
    }
    if (!isKey(l.trim())) return after(l.trim(), indent - 1);
    const d = new Dict(), merged = [], done = () => { if (!merged.length) return d; const all_ = new Dict(); for (const m of [...merged, d]) fill(all_, m); return all_; };
    for (; ; skip()) {
      if (n >= lines.length) return done();
      const s = bare(lines[n]);
      if (depth(s) < indent) return done();
      const m = isKey(s.trim());
      if (depth(s) > indent || !m) { if (/^\s*-(\s|$)/.test(s)) return done(); throw fail("this line does not fit the lines above it"); }
      const k = m[0].trimEnd().replace(/\s*:$/, ""), kv = /^['"]/.test(k) ? flow(k) : scalar(k);
      after.map = true;
      const v = after(s.trim().slice(m[0].length).trim(), indent);
      if (kv === "<<") { if (!arr(v instanceof Dict ? [v] : v ?? []).every((x) => x instanceof Dict)) throw fail("`<<` needs a map"); merged.push(...(v instanceof Dict ? [v] : reversed(v))); } else d.write(kv, v);
    }
  };
  skip();
  begun = true;
  const out = node(n < lines.length ? depth(lines[n]) : 0);
  skip();
  if (n < lines.length) throw fail("this line does not fit the lines above it");
  return out;
}
const yaml = { safe_load: yamlLoad, YAMLError: ValueError };

const $ = {
  // the language
  T, or, and, eq, lt, le, gt, ge, in_, at, put, del, refill, slice, plus, minus, times, over, floordiv, mod, pow, neg, bitor, bitand, bitxor, iadd, ior, iand, isub, iter, arr,
  unpack, first, kwargs, kwobj, place, method, bound, error, is_error, enter, exit, assert_, cached, fmt, run, file, is_main, fromkeys,
  // builtin functions and types
  str, repr, int, float, bool, list, tuple, set, frozenset: set, dict, bytes, len, sorted, min, max, sum, abs, any, all, range, enumerate, zip, map, filter, reversed, next, chr, ord, hash, id, getattr,
  setattr, hasattr, callable, type, isinstance, round, open, print, compile: check_syntax,
  // methods
  add, append, capitalize, clear, copy, count, decode, discard, elements, encode, endswith, extend, find, findall, finditer, format, fullmatch, get, index, insert, intersection, isalnum, isalpha,
  isascii, isdigit, islower, issubset, isspace, isupper, items, join, keys, lower, lstrip, match, most_common, partition, pop, popitem, remove, removeprefix, removesuffix, replace, reverse, rfind,
  rpartition, rsplit, rstrip, search, setdefault, sort, split, splitlines, startswith, strip, sub, symmetric_difference, difference, title, union, update, upper, values, zfill,
  // errors
  BaseException, SystemExit, KeyboardInterrupt, Exception, ValueError, TypeError: TypeError_, AttributeError, LookupError, KeyError, IndexError, AssertionError, ImportError, ModuleNotFoundError, RuntimeError,
  NotImplementedError, StopIteration, SyntaxError: SyntaxError_, EOFError, ArithmeticError, ZeroDivisionError, OverflowError, UnicodeError, UnicodeDecodeError, OSError, FileNotFoundError, FileExistsError,
  PermissionError, IsADirectoryError, NotADirectoryError, ConnectionError, TimeoutError,
  // modules
  std: { argparse, collections, colorsys, concurrent, copy: std_copy, csv, datetime, filecmp, fnmatch, functools, glob, hashlib, html, http, importlib, io: std_io, itertools, json, os, re, shlex, shutil, sqlite3, statistics,
    subprocess, sys, tarfile, tempfile, time, tomllib, urllib, yaml },
};
return $;
})();

const { argparse, datetime, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, urllib } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Install the AI-DLC framework into a project, keep it up to date, and take it out again.

  node install.mjs install  <project> [--profile NAME] [--name N] [--ci] [--no-scaffold] [--no-guard] [--commit-hook] [--force] [--runtime R] [--local]
  node install.mjs upgrade  <project> [--dry-run] [--profile P] [--restore] [--commit-hook] [--runtime R] [--local]
  node install.mjs status   <project>
  node install.mjs uninstall <project> [--keep-modified]
  node install.mjs list

There are two versions of the framework's scripts with the same behaviour: Python and Node.js. install.mjs installs the Python ones and
install.mjs the Node.js ones; --runtime python|node picks the other. \`upgrade\` keeps what a project has, and switches it with --runtime.

\`install\` and \`upgrade\` install the latest release, which is the highest vX.Y.Z tag on GitHub, from a clone too, and \`status\`
compares the installed version with it. They change nothing when it cannot be found, or when the project has a newer version.

It runs from a clone, or on its own: without the package beside it, it downloads the package from GitHub to a temporary
folder, runs that version's installer with the same arguments, and deletes the folder. Then these apply:
  --ref REF         the branch, tag or commit to use (default: the latest release). In a clone it downloads that version
                    instead of using yours.
  --local           \`install\` or \`upgrade\` from the clone beside this script, as it is, released or not.
                    \`status --ref REF\` compares with that version instead of the latest release, which needs no download otherwise.
  AIDLC_REPO        owner/name of a fork (default: tamnk74/aidlc-framework)
  AIDLC_ARCHIVE     a .tar.gz of the package to use instead of GitHub (no network needed); \`status\` compares with it, and
                    \`install\` and \`upgrade\` install it
  AIDLC_RELEASES    a file holding the tags as GitHub's API lists them, instead of asking GitHub
A private repository needs the \`gh\` command line signed in, or GH_TOKEN / GITHUB_TOKEN with read access to its contents.

What is installed:
  framework files   .claude/skills/{aidlc,design-hub}-*, .claude/agents/aidlc-*, .claude/commands/aidlc-*,
                    .claude/hooks/aidlc_{guard,commit_msg}, docs/aidlc/{COMMANDS,README}.md. Recorded, with a checksum each, in aidlc/.framework-manifest.json.
  project files     written once, from this project's own facts, and never touched again: aidlc/config.toml,
                    aidlc/specs/, docs/aidlc/{risk-tiers,policy,...}.md, the knowledge hub, the
                    learned-rules library, and a managed block in .claude/CLAUDE.md.
  one hook entry    in .claude/settings.json, which loads the guard (your other settings are kept).
  one git hook      only with --commit-hook: .git/hooks/commit-msg, which says so when a commit has product code in no lane.

\`upgrade\` replaces a framework file only when you have not edited it. An edited file is kept; the new upstream
version is written next to it as <file>.new for you to merge, once per change. A file you deleted stays
deleted (--restore brings it back). Nothing is deleted without a record that it was ours.
Needs Node.js 22.13+ and git on the PATH. Standard library only.
`;

const RUNTIME = "node";  // what this installer runs on, and installs by default: "node" in install.mjs
const START = $.dict({ python: "python3", node: "node" });  // how a project starts its scripts
const NEEDS = $.dict({ python: $.tuple([3, 11]), node: $.tuple([22, 13]) });
const HERE = __file__;  // not set when the script is piped into its interpreter
const PKG = ($.T(HERE) && os.path.isfile(HERE) ? os.path.dirname(os.path.abspath(HERE)) : "");
const REPO = $.or($.get(os.environ, "AIDLC_REPO"), () => "tamnk74/aidlc-framework");
const PARTS = $.tuple(["framework/", "node/", "templates/", "profiles/", "VERSION", "install."]);  // what the installer needs of the repository
const MANIFEST = "aidlc/.framework-manifest.json";
const BLOCK_RE = re.compile("<!-- aidlc-framework:begin.*?<!-- aidlc-framework:end -->", re.S);
const PROFILE_CONFIG = "config.append.toml";  // in a profile folder: appended to the config the installer scaffolds, not installed
const ALSO_OURS = $.set(["install", "contract_check", "kb_<profile>", "kb_<name>"]);  // script names the texts use, besides the files we ship
// Words of the framework's texts that differ in the Node.js version, besides the commands and script names.
const NODE_WORDS = $.tuple([
  $.tuple(["Python 3.11+", "Node.js 22.13+"]), $.tuple(["plain Python", "plain Node.js"]), $.tuple(["standard-library Python", "Node.js without packages"]),
  $.tuple(["actions/setup-python@v5", "actions/setup-node@v4"]), $.tuple(["python-version: '3.12'", "node-version: '24'"]),
]);
/** 'generic' (the core alone) plus every folder under profiles/ that holds files. */
function profiles() {
  const root = (PKG ? os.path.join(PKG, "profiles") : "");  // `status` on its own has no package
  const found = (os.path.isdir(root) ? $.sorted($.arr(os.listdir(root)).filter((d) => $.arr(os.walk(os.path.join(root, d))).some(([, _, fs]) => $.T(fs)))) : []);
  return $.plus(["generic"], found);
}

// ---- running without a clone: fetch the package, then hand over to its own installer -------------------------------
function is_package(folder) {
  return ($.bool(folder) && os.path.isfile(os.path.join(folder, "VERSION")) && os.path.isdir(os.path.join(folder, "framework", ".claude")));
}

function get(url, token = "", timeout = 60) {
  let r;
  const req = urllib.request.Request(url, { headers: $.dict({ "User-Agent": "aidlc-framework-installer" }) });
  if ($.T(token)) {
    req.add_unredirected_header("Authorization", `Bearer ${$.str(token)}`);  // GitHub redirects the download: the token stays behind
  }
  const $$1 = urllib.request.urlopen(req, { timeout: timeout });
  r = $.enter($$1);
  try {
    return r.read();
  } finally {
    $.exit($$1);
  }
}

/** (what GitHub answered, []), asked without signing in, then with a token, then through gh. (None, what was tried) when none worked. */
function from_github(url, api_path, timeout = 60) {
  let e, p;
  const [tried, token] = [[], $.or($.get(os.environ, "GH_TOKEN"), () => $.get(os.environ, "GITHUB_TOKEN"))];
  const ways = [$.tuple(["without signing in", url, ""])];
  if ($.T(token)) {
    $.append(ways, $.tuple(["with GH_TOKEN / GITHUB_TOKEN", `https://api.github.com/${$.str(api_path)}`, token]));
  }
  for (const [name, where, tok] of $.iter(ways)) {
    try {
      return $.tuple([get(where, tok, timeout), []]);
    } catch ($$e) {
      if ($.is_error($$e, urllib.error.URLError, $.OSError)) {
        e = $$e;
        $.append(tried, `${$.str(name)}: ${$.str(e)}`);
      } else {
        throw $$e;
      }
    }
  }
  if ($.T(shutil.which("gh"))) {
    p = subprocess.run(["gh", "api", api_path], { capture_output: true, stdin: subprocess.DEVNULL });
    if ($.eq(p.returncode, 0)) {
      return $.tuple([p.stdout, []]);
    }
    $.append(tried, $.plus("with gh: ", $.at($.or($.splitlines($.strip($.decode(p.stderr, { errors: "replace" }))), () => ["failed"]), 0)));
  } else {
    $.append(tried, "with gh: not installed");
  }
  return $.tuple([null, tried]);
}

/** The package as .tar.gz bytes: a local archive, else GitHub. */
function download(ref) {
  let f;
  const local = $.get(os.environ, "AIDLC_ARCHIVE");
  if ($.T(local)) {
    const $$2 = $.open(local, "rb");
    f = $.enter($$2);
    try {
      return f.read();
    } finally {
      $.exit($$2);
    }
  }
  const [data, tried] = $.unpack(from_github(`https://codeload.github.com/${$.str(REPO)}/tar.gz/${$.str(ref)}`, `repos/${$.str(REPO)}/tarball/${$.str(ref)}`), 2);
  if (data == null) {
    sys.exit(((`could not download ${$.str(REPO)} at '${$.str(ref)}':\n  ` + $.join("\n  ", tried)) + "\nFor a private repository run `gh auth login`, or set GH_TOKEN to a token that can read it. Check that the branch or tag exists."));
  }
  return data;
}

/** A version in the order of releases: 0.2.0 < 0.3.0-dev < 0.3.0 < 0.10.0. None when it is not one. */
function version_key(number) {
  const m = re.match(String.raw`(\d+)\.(\d+)\.(\d+)(-.+)?$`, number);
  return ($.T(m) ? $.tuple([$.int(m.group(1)), $.int(m.group(2)), $.int(m.group(3)), ($.T(m.group(4)) ? 0 : 1)]) : null);
}

/** ("v0.2.0", []), the highest vX.Y.Z tag of the repository, or ("", why it is not known). */
function latest_release() {
  let f, data, path, tried, names;
  const local = $.get(os.environ, "AIDLC_RELEASES");
  if ($.T(local)) {
    const $$3 = $.open(local, "rb");
    f = $.enter($$3);
    try {
      data = f.read();
    } finally {
      $.exit($$3);
    }
  } else {
    path = `repos/${$.str(REPO)}/git/matching-refs/tags/v`;
    [data, tried] = $.unpack(from_github(`https://api.github.com/${path}`, path, 10), 2);
    if (data == null) {
      return $.tuple(["", tried]);
    }
  }
  try {
    names = $.arr(json.loads($.decode(data))).map((row) => $.at($.split($.at(row, "ref"), "/"), -1));
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError, $.KeyError, $.TypeError)) {
      return $.tuple(["", ["the answer is not a list of tags"]]);
    } else {
      throw $$e;
    }
  }
  let latest = "";
  for (const name of $.iter(names)) {
    if ($.T(re.match(String.raw`v\d+\.\d+\.\d+$`, name)) && (!$.T(latest) || $.gt(version_key($.slice(name, 1)), version_key($.slice(latest, 1))))) {
      latest = name;
    }
  }
  return $.tuple([latest, ($.T(latest) ? [] : [`${$.str(REPO)} has no vX.Y.Z tag`])]);
}

/** Write the files the installer needs. Only plain files, and only inside the folder. */
function unpack(data, folder) {
  let tar, rel, dst, f, e;
  try {
    const $$4 = tarfile.open({ fileobj: io.BytesIO(data), mode: "r:gz" });
    tar = $.enter($$4);
    try {
      for (const m of $.iter(tar.getmembers())) {
        rel = ($.in_("/", m.name) ? $.at($.split(m.name, "/", 1), 1) : "");  // GitHub puts everything in one top folder
        if (!$.T(m.isfile()) || !$.startswith(rel, PARTS) || $.in_("..", $.split(rel, "/"))) {
          continue;
        }
        dst = os.path.join(folder, ...$.arr($.split(rel, "/")));
        os.makedirs(os.path.dirname(dst), { exist_ok: true });
        const $$5 = $.open(dst, "wb");
        f = $.enter($$5);
        try {
          f.write(tar.extractfile(m).read());
        } finally {
          $.exit($$5);
        }
      }
    } finally {
      $.exit($$4);
    }
  } catch ($$e) {
    if ($.is_error($$e, tarfile.TarError, $.OSError, $.EOFError)) {
      e = $$e;
      sys.exit(`the download is not a usable archive (${$.str(e)})`);
    } else {
      throw $$e;
    }
  }
}

function fetch_and_run(argv, ref) {
  let asked;
  [asked, ref] = [$.or(ref, () => ""), $.or(ref, () => "main")];
  $.print(`Fetching ${$.str($.or($.get(os.environ, "AIDLC_ARCHIVE"), () => `${$.str(REPO)} at ${$.str(ref)} from GitHub`))} ...`, { flush: true });
  const tmp = tempfile.mkdtemp({ prefix: "aidlc-framework-" });
  try {
    unpack(download(ref), tmp);
    if (!$.T(is_package(tmp)) || !os.path.isfile(os.path.join(tmp, "install.mjs"))) {
      sys.exit(`${$.str(REPO)} at '${$.str(ref)}' does not hold the framework (no VERSION, framework/.claude and install.mjs)`);
    }
    if ($.T(argv) && $.in_($.at(argv, 0), $.tuple(["install", "upgrade"]))) {
      // here, so that it holds for a release whose own installer does not check
      no_profile(tmp, $.at(argv, 0), profile_of(argv));
    }
    return subprocess.call([sys.executable, os.path.join(tmp, "install.mjs"), ...$.arr(argv)], { env: $.dict([...$.items(os.environ), ["AIDLC_FROM", `${$.str(REPO)}@${$.str(ref)}`], ["AIDLC_REF", asked], ["PYTHONDONTWRITEBYTECODE", "1"]]) });
  } finally {
    shutil.rmtree(tmp, { ignore_errors: true });
  }
}

/** The folder named to `install` or `upgrade`, read before the arguments are parsed: the release's own installer parses them. */
function project_of(argv) {
  let i = 1;
  while (i < $.len(argv)) {
    if ($.in_($.at(argv, i), $.tuple(["--profile", "--runtime", "--name"]))) {
      i += 2;
      continue;
    }
    if (!$.startswith($.at(argv, i), "-")) {
      return $.at(argv, i);
    }
    i += 1;
  }
  return "";
}

/** The profile that would be used: the one named, else for `upgrade` the one the project has. */
function profile_of(argv) {
  for (const [i, a] of $.iter($.enumerate(argv))) {
    if ($.startswith(a, "--profile=")) {
      return $.at($.split(a, "=", 1), 1);
    }
    if (a === "--profile" && $.lt($.plus(i, 1), $.len(argv))) {
      return $.at(argv, $.plus(i, 1));
    }
  }
  const target = ($.at(argv, 0) === "upgrade" ? project_of(argv) : "");
  const m = ($.T(target) ? load_manifest(os.path.abspath(target)) : null);
  return ($.T(m) ? $.get(m, "profile", "generic") : "generic");
}

/** A package without the profile cannot install it, and upgrading from one would remove the profile's files. */
function no_profile(package_, command, profile) {
  if (profile !== "generic" && !os.path.isdir(os.path.join(package_, "profiles", profile))) {
    sys.exit(`this package has no profile '${$.str(profile)}': nothing was changed. Run \`${$.str(command)} --local\` in the clone that holds profiles/${$.str(profile)}.`);
  }
}

/** Run the latest release's own installer. Nothing changes when there is none, or when the project is past it. */
function run_latest(argv) {
  const [latest, why] = $.unpack(latest_release(), 2);
  if (!$.T(latest)) {
    sys.exit((("could not find the latest release, so nothing was changed:\n  " + $.join("\n  ", why)) + "\nName a version with --ref, or add --local in a clone to install its own files."));
  }
  const target = project_of(argv);
  // a plain `install` on an installed project is left to the installer, which says to use `upgrade`
  const replaces = ($.at(argv, 0) === "upgrade" || $.in_("--force", argv));
  const m = ($.T(target) && replaces ? load_manifest(os.path.abspath(target)) : null);
  const have = ($.T(m) ? version_key($.at(m, "version")) : null);
  if ($.T(have) && $.gt(have, version_key($.slice(latest, 1)))) {
    sys.exit(`${$.str(target)} has ${$.str($.at(m, "version"))}, which is newer than the latest release ${$.str(latest)}: nothing was changed.\n\`--ref ${$.str(latest)}\` goes back to the release. To move forward, name a --ref, or add --local in a clone.`);
  }
  return fetch_and_run(argv, latest);
}

/** (argv without --ref, its value) */
function take_ref(argv) {
  let [out, ref, i] = [[], null, 0];
  while ($.lt(i, $.len(argv))) {
    if ($.at(argv, i) === "--ref") {
      if ($.ge($.plus(i, 1), $.len(argv)) || $.startswith($.at(argv, $.plus(i, 1)), "-")) {
        sys.exit("--ref needs a branch, tag or commit");
      }
      [ref, i] = [$.at(argv, $.plus(i, 1)), $.plus(i, 2)];
      continue;
    }
    if ($.startswith($.at(argv, i), "--ref=")) {
      ref = $.slice($.at(argv, i), $.len("--ref="));
    } else {
      $.append(out, $.at(argv, i));
    }
    i = $.iadd(i, 1);
  }
  if (ref != null && !$.T(re.fullmatch(String.raw`[A-Za-z0-9][\w./-]*`, ref))) {
    sys.exit(`'${$.str(ref)}' is not a branch, tag or commit name`);
  }
  return $.tuple([out, ref]);
}

// ---- helpers ---------------------------------------------------------------------------------------------------
function version() {
  return $.strip($.open(os.path.join(PKG, "VERSION"), { encoding: "utf-8" }).read());
}

function sha(path) {
  let f;
  const h = hashlib.sha256();
  const $$6 = $.open(path, "rb");
  f = $.enter($$6);
  try {
    $.update(h, f.read());
  } finally {
    $.exit($$6);
  }
  return h.hexdigest();
}

function read(path, default_ = "") {
  let f;
  try {
    const $$7 = $.open(path, { encoding: "utf-8" });
    f = $.enter($$7);
    try {
      return f.read();
    } finally {
      $.exit($$7);
    }
  } catch ($$e) {
    if ($.is_error($$e, $.OSError)) {
      return default_;
    } else {
      throw $$e;
    }
  }
}

function write(path, text) {
  let f;
  os.makedirs(os.path.dirname(path), { exist_ok: true });
  const $$8 = $.open(path, "w", { encoding: "utf-8" });
  f = $.enter($$8);
  try {
    f.write(text);
  } finally {
    $.exit($$8);
  }
}

function walk(root, skip = $.tuple([])) {
  return (os.path.isdir(root) ? $.dict($.arr(os.walk(root)).flatMap(([d, _, fs]) => $.arr(fs).filter((f) => f !== ".DS_Store" && !$.endswith(f, ".pyc") && !$.in_(f, skip)).map((f) => [$.replace(os.path.relpath(os.path.join(d, f), root), os.sep, "/"), os.path.join(d, f)]))) : $.dict());
}

/** {relative path: source file}: the core framework, then the profile's files on top. The tests are Python, so only that version has them. */
function payload(profile, runtime) {
  const files = walk(os.path.join(PKG, "framework"));
  if (profile !== "generic") {
    $.update(files, walk(os.path.join(PKG, "profiles", profile), $.tuple([PROFILE_CONFIG])));
  }
  if (runtime === "python") {
    return $.dict($.arr($.items(files)).filter(([rel, src]) => !$.endswith(rel, ".mjs")).map(([rel, src]) => [rel, src]));
  }
  return $.dict([...$.items($.dict($.arr($.items(files)).filter(([rel, src]) => !$.endswith(rel, ".py") && !$.in_("/tests/", rel)).map(([rel, src]) => [rel, src]))), ...$.items(walk(os.path.join(PKG, "node")))]);
}

/** The names of our scripts, without `.py` or `.mjs`. */
function node_scripts() {
  return $.bitor($.set($.arr(walk(os.path.join(PKG, "node"))).map((rel) => $.slice(os.path.basename(rel), null, -4))), ALSO_OURS);
}

/** A text of the framework as the Node.js version says it: `python3 x/a.py` is `node x/a.mjs`. The framework's own tests are
 * Python and stay in its repository, so lines that only tell how to run them go. */
function for_node(text, names) {
  text = re.sub("(?m)^(?:\\| `[^`|]*\\btest_\\w+\\.py\\b.*\\||Tests: `python3 [^`]*`\\.)\\n", "", text);
  text = re.sub(String.raw`(?ms)^## Terminal: the framework's own tests\n.*?(?=^## |\Z)`, "", text);
  const one = $.join("|", $.sorted(names, { key: (n) => $.tuple([$.neg($.len(n)), n]) }));
  text = re.sub(`\\bpython3?( +(?:-u +)?[\\"']?(?:(?:<[^>\\n]*>|[^\\s\\"'\`|;])*[^\\w\\s\\"'\`|;-])?(?:${one}))\\.py\\b`, String.raw`node\1.mjs`, text);
  text = re.sub(`(?<![\\w-])(${one})\\.py\\b`, String.raw`\1.mjs`, text);
  text = re.sub(String.raw`\bpython3 (?=\$[A-Z])`, "node ", text);
  for (const [a, b] of $.iter(NODE_WORDS)) {
    text = $.replace(text, a, b);
  }
  return text;
}

/** The same files as they are written into a project: for Node.js, the texts are changed first, in the folder `work`. */
function written_for(files, runtime, work) {
  let f, old, new_;
  if (runtime === "python") {
    return files;
  }
  const [out, names] = [$.dict(), node_scripts()];
  for (const [rel, src] of $.iter($.items(files))) {
    $.put(out, rel, src);
    if ($.endswith(rel, ".mjs")) {
      continue;
    }
    try {
      const $$9 = $.open(src, { encoding: "utf-8", newline: "" });
      f = $.enter($$9);
      try {
        old = f.read();
      } finally {
        $.exit($$9);
      }
    } catch ($$e) {
      if ($.is_error($$e, $.ValueError)) {
        // not a text
        continue;
      } else {
        throw $$e;
      }
    }
    new_ = for_node(old, names);
    if (!$.eq(new_, old)) {
      $.put(out, rel, os.path.join(work, ...$.arr($.split(rel, "/"))));
      os.makedirs(os.path.dirname($.at(out, rel)), { exist_ok: true });
      shutil.copy2(src, $.at(out, rel));
      const $$10 = $.open($.at(out, rel), "w", { encoding: "utf-8", newline: "" });
      f = $.enter($$10);
      try {
        f.write(new_);
      } finally {
        $.exit($$10);
      }
    }
  }
  return out;
}

function profile_config(profile) {
  const p = os.path.join(PKG, "profiles", profile, PROFILE_CONFIG);
  return (profile !== "generic" && os.path.isfile(p) ? $.plus("\n", $.open(p, { encoding: "utf-8" }).read()) : "");
}

function git(target, ...args) {
  const p = subprocess.run(["git", "-C", target, ...$.arr(args)], { capture_output: true, text: true });
  return ($.eq(p.returncode, 0) ? $.strip(p.stdout) : "");
}

function render(text, values) {
  for (const [k, v] of $.iter($.items(values))) {
    text = $.replace(text, ($.plus("{{", k) + "}}"), v);
  }
  return text;
}

function template(name, runtime) {
  const text = read(os.path.join(PKG, "templates", name));
  return (runtime === "node" ? for_node(text, node_scripts()) : text);
}

function load_manifest(target) {
  try {
    return json.loads(read(os.path.join(target, MANIFEST)));
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}

function save_manifest(target, m) {
  write(os.path.join(target, MANIFEST), (json.dumps(m, { indent: 2, sort_keys: true }) + "\n"));
}

// ---- detecting the project -------------------------------------------------------------------------------------
/** name, description, stack, commands (key -> command), tier rows (glob, tier, why). */
function detect(target, ci = false) {
  let pkg, scripts, pm, run, py, m;
  let [name, desc, stack, cmds] = [os.path.basename(os.path.abspath(target)), "", "unknown stack", $.dict()];
  const has = (p) => os.path.exists(os.path.join(target, p));
  let tiers = [
    $.tuple(["*.md", 1, "docs and copy"]), $.tuple(["docs/*", 1, "docs"]), $.tuple([".claude/*", 1, "agent guidance, no runtime behaviour"]),
    $.tuple(["aidlc/*", 1, "workflow records and method"]),
  ];
  if ($.T(has("package.json"))) {
    try {
      pkg = json.loads(read(os.path.join(target, "package.json")));
    } catch ($$e) {
      if ($.is_error($$e, $.ValueError)) {
        pkg = $.dict();
      } else {
        throw $$e;
      }
    }
    [name, desc] = [$.or($.get(pkg, "name"), () => name), $.get(pkg, "description", "")];
    scripts = $.get(pkg, "scripts", $.dict());
    // A project with no packages has no lockfile: then a script that starts bun says what runs it
    pm = ($.T(has("pnpm-lock.yaml")) ? "pnpm" : ($.T(has("yarn.lock")) ? "yarn" : ($.T(has("bun.lockb")) || $.T(has("bun.lock")) ? "bun" : ($.T(has("package-lock.json")) || !($.arr($.values(scripts)).some((v) => $.startswith($.str(v), "bun "))) ? "npm" : "bun"))));
    run = (s) => ($.in_(pm, $.tuple(["yarn", "pnpm"])) ? `${pm} ${$.str(s)}` : `${pm} run ${$.str(s)}`);
    stack = `Node.js, ${pm}`;
    for (const [key, cand] of $.iter($.tuple([
      $.tuple(["build", "build"]), $.tuple(["test", "test"]), $.tuple(["coverage", "test:coverage"]), $.tuple(["lint", "lint"]),
      $.tuple(["typecheck", "typecheck"]), $.tuple(["test_int", "test:int"]), $.tuple(["e2e", "e2e"]), $.tuple(["start", "start"]),
    ]))) {
      if ($.in_(cand, scripts)) {
        $.put(cmds, key, (key === "test" && pm !== "bun" ? `${pm} test` : run(cand)));
      }
    }
    tiers = $.iadd(tiers, [$.tuple(["*.test.*", 1, "tests only"]), $.tuple(["*.spec.*", 1, "tests only"]), $.tuple(["e2e/*", 1, "end-to-end scenarios"])]);
  } else if ($.T(has("pyproject.toml")) || $.T(has("setup.py")) || $.T(has("requirements.txt"))) {
    stack = "Python";
    py = read(os.path.join(target, "pyproject.toml"));
    m = re.search(String.raw`(?m)^name\s*=\s*"([^"]+)"`, py);
    name = ($.T(m) ? m.group(1) : name);
    m = re.search(String.raw`(?m)^description\s*=\s*"([^"]*)"`, py);
    desc = ($.T(m) ? m.group(1) : "");
    $.put(cmds, "test", "python3 -m pytest");
    $.put(cmds, "coverage", "python3 -m pytest --cov");
    if ($.in_("ruff", py) || $.T(has("ruff.toml"))) {
      $.put(cmds, "lint", "ruff check .");
    }
    if ($.in_("mypy", py) || $.T(has("mypy.ini"))) {
      $.put(cmds, "typecheck", "mypy .");
    }
    tiers = $.iadd(tiers, [$.tuple(["test_*.py", 1, "tests only"]), $.tuple(["*_test.py", 1, "tests only"]), $.tuple(["tests/*", 1, "tests only"])]);
  } else if ($.T(has("go.mod"))) {
    stack = "Go";
    m = re.search(String.raw`(?m)^module\s+(\S+)`, read(os.path.join(target, "go.mod")));
    name = ($.T(m) ? os.path.basename(m.group(1)) : name);
    $.update(cmds, { build: "go build ./...", test: "go test ./...", lint: "go vet ./...", coverage: "go test -cover ./..." });
    tiers = $.iadd(tiers, [$.tuple(["*_test.go", 1, "tests only"])]);
  } else if ($.T(has("Cargo.toml"))) {
    stack = "Rust";
    m = re.search(String.raw`(?m)^name\s*=\s*"([^"]+)"`, read(os.path.join(target, "Cargo.toml")));
    name = ($.T(m) ? m.group(1) : name);
    $.update(cmds, { build: "cargo build", test: "cargo test", lint: "cargo clippy" });
    tiers = $.iadd(tiers, [$.tuple(["tests/*", 1, "tests only"])]);
  } else if ($.T(has("pom.xml")) || $.T(has("build.gradle")) || $.T(has("build.gradle.kts"))) {
    stack = "JVM";
    $.update(cmds, { test: ($.T(has("pom.xml")) ? "mvn test" : "./gradlew test"), build: ($.T(has("pom.xml")) ? "mvn package" : "./gradlew build") });
    tiers = $.iadd(tiers, [$.tuple(["src/test/*", 1, "tests only"])]);
  }
  if ($.T(ci) || $.T(has(".github/workflows"))) {
    $.append(tiers, $.tuple([".github/workflows/*", 3, "the pipeline runs with the project's credentials"]));
  }
  for (const f of $.iter($.tuple(["Dockerfile", "compose.yaml", "docker-compose.yml", "docker-compose.yaml"]))) {
    if ($.T(has(f))) {
      $.append(tiers, $.tuple([f, 3, "how it is built and run"]));
    }
  }
  for (const d of $.iter($.tuple(["migrations", "db/migrate", "alembic", "prisma", "infra", "terraform", "deploy", "k8s", "helm"]))) {
    if ($.T(has(d))) {
      $.append(tiers, $.tuple([`${$.str(d)}/*`, 3, "data and infrastructure changes are hard to undo"]));
    }
  }
  tiers = $.iadd(tiers, [$.tuple(["*secret*", 3, "secret values must never be shown or committed"]), $.tuple(["*/auth*", 3, "credentials and token handling"])]);
  if ($.T($.get(cmds, "test"))) {
    // the check every change must pass: Develop runs it, G4 needs it
    $.put(cmds, "baseline", $.join(" && ", $.arr($.tuple(["lint", "typecheck", "test", "build"])).filter((k) => $.in_(k, cmds)).map((k) => $.at(cmds, k))));
  }
  return $.tuple([name, desc, stack, cmds, tiers]);
}

const WORK_PREFIX = re.compile("(feature|feat|bugfix|fix|hotfix|chore|docs|refactor|test|perf|style|build|ci|spike)/");
function default_branch(target, notes = null) {
  const cur = git(target, "symbolic-ref", "--short", "HEAD");
  for (const b of $.iter($.tuple(["main", "master"]))) {
    if ($.T(git(target, "rev-parse", "--verify", "--quiet", b))) {
      return b;
    }
  }
  const head = git(target, "symbolic-ref", "--short", "refs/remotes/origin/HEAD");
  if ($.T(head)) {
    return $.at($.split(head, "/", 1), -1);
  }
  if ($.T($.match(WORK_PREFIX, cur))) {
    if (notes != null) {
      $.append(notes, `the checkout is on ${$.str(cur)}, a work branch, and there is no main or master: [project] default_branch is set to main; change it in aidlc/config.toml if the project uses another`);
    }
    return "main";
  }
  return $.or(cur, () => $.or(git(target, "config", "init.defaultBranch"), () => "main"));
}

// ---- scaffolding (project files, written once) -----------------------------------------------------------------
function scaffold(target, a, notes) {
  let rel, k, text, path, cmd_list;
  let [name, desc, stack, cmds, tiers] = $.unpack(detect(target, a.ci), 5);
  name = $.or(a.name, () => name);
  const person = $.or(git(target, "config", "user.name"), () => "Owner");
  const today = datetime.date.today().isoformat();
  const on_github = $.in_("github.com", git(target, "remote", "get-url", "origin"));
  if (a.mode === "team" && !on_github) {
    $.append(notes, "team mode reads G3 from a GitHub pull request, and this project has no GitHub remote: add one, or set mode = \"solo\"");
  }
  const cmd_lines = $.or($.arr($.items(cmds)).map(([k, v]) => `${$.str(k)} = "${$.str(v)}"`), () => ["# build = \"...\"", "# test = \"...\""]);
  for (k of $.iter($.tuple(["baseline", "build", "test", "lint", "typecheck", "coverage", "test_int", "e2e"]))) {
    if (!$.in_(k, cmds)) {
      $.append(cmd_lines, `# ${$.str(k)} = ""`);
    }
  }
  const values = $.dict({
    name: name, description: $.or(desc, () => `${$.str(name)} (describe it in one line)`), default_branch: default_branch(target, notes),
    mode: $.or(a.mode, () => "solo"),
    review: (a.mode === "team" || (!$.T(a.mode) && on_github) ? "pull_request" : "record"),
    stack: stack, commands: $.join("\n", cmd_lines), person: person, date: today,
    rows: $.join("\n", $.arr(tiers).map(([g, t, w]) => `| \`${$.str(g)}\` | ${$.str(t)} | ${$.str(w)} |`)),
  });
  const files = $.dict({
    "aidlc/config.toml": $.plus(template("config.toml", a.runtime), profile_config(a.profile)),
    "docs/aidlc/risk-tiers.md": template("risk-tiers.md", a.runtime),
    "docs/aidlc/policy.md": template("policy.md", a.runtime),
    "docs/aidlc/improvement-backlog.md": template("improvement-backlog.md", a.runtime),
    "docs/aidlc/instruction-reviews.md": template("instruction-reviews.md", a.runtime),
    "docs/aidlc/architecture-review-log.md": template("architecture-review-log.md", a.runtime),
    ".claude/skills/aidlc-code-review/references/learned-rules.md": template("learned-rules.md", a.runtime),
    "aidlc/specs/README.md": `# Specs

One numbered folder per feature, plus \`system/\` for ADRs, the product glossary and architecture pointers. Rules: \`.claude/skills/aidlc-workflow-status/references/framework.md\`.

## Features

| # | Feature | Lane | Where it is | Last gate | Branch |
|---|---|---|---|---|---|
`,
    "aidlc/specs/system/glossary.md": `# Product glossary

| Term | Meaning | Feature |
|---|---|---|
`,
    "aidlc/specs/system/architecture.md": `# System architecture

Where the living architecture is, and what each feature changed.
`,
    "aidlc/specs/system/adr/.gitkeep": "",
    "aidlc/knowledge/README.md": template("knowledge/README.md", a.runtime),
  });
  for (const role of $.iter($.sorted(os.listdir(os.path.join(PKG, "templates", "knowledge", "roles"))))) {
    $.put(files, `aidlc/knowledge/roles/${$.str(role)}`, template(`knowledge/roles/${$.str(role)}`, a.runtime));
  }
  if ($.T(a.ci)) {
    $.put(files, ".github/workflows/aidlc.yml", template("ci/aidlc.yml", a.runtime));
    $.put(files, ".github/pull_request_template.md", template("ci/pull_request_template.md", a.runtime));
  }
  const made = [];
  for ([rel, text] of $.iter($.items(files))) {
    path = os.path.join(target, rel);
    if (os.path.exists(path)) {
      $.append(notes, `kept your existing ${$.str(rel)}`);
      continue;
    }
    write(path, render(text, values));
    $.append(made, rel);
  }
  // the instruction file: a managed block, or a new file
  const claude = os.path.join(target, ".claude", "CLAUDE.md");
  const block = $.rstrip(template("CLAUDE.block.md", a.runtime), "\n");
  if (os.path.exists(claude)) {
    text = read(claude);
    text = ($.T($.search(BLOCK_RE, text)) ? $.sub(BLOCK_RE, (_m) => block, text) : ((($.rstrip(text, "\n") + "\n\n") + block) + "\n"));
    write(claude, text);
    $.append(made, ".claude/CLAUDE.md (block added)");
  } else {
    cmd_list = ($.join("\n", $.arr($.items(cmds)).map(([k, v]) => `- \`${$.str(v)}\` (${$.str(k)})`)) || "- (add your build, test and lint commands)");
    write(claude, render(template("CLAUDE.new.md", a.runtime), $.dict([...$.items(values), ["block", block], ["commands_list", cmd_list]])));
    $.append(made, ".claude/CLAUDE.md");
  }
  const gi = os.path.join(target, ".gitignore");
  const want = ["aidlc/config.local.toml", "__pycache__/"];
  const have = read(gi);
  const add = want.filter((w) => !$.in_(w, $.split(have, "\n")));
  if (add.length > 0) {
    write(gi, (((($.rstrip(have, "\n") + ($.T(have) ? "\n\n" : "")) + "# AI-DLC\n") + $.join("\n", add)) + "\n"));
    $.append(made, ".gitignore");
  }
  return $.tuple([made, values]);
}

// ---- the guard hook: one entry of ours in the project's .claude/settings.json ----------------------------------------
function script(name, runtime) {
  return $.plus(name, (runtime === "node" ? ".mjs" : ".py"));
}

/** A missing file must not block every tool call (python3 exits 2 on it, which means "deny" to Claude Code): the doctor reports it instead. */
function guard_entry(runtime) {
  const guard = script("$CLAUDE_PROJECT_DIR/.claude/hooks/aidlc_guard", runtime);
  return $.dict({
    matcher: "^(Bash|PowerShell|Edit|Write|MultiEdit|NotebookEdit)$|^mcp__.*(merge|push)",
    hooks: [$.dict({ type: "command", timeout: 30, command: `[ ! -f "${$.str(guard)}" ] || ${$.str($.at(START, runtime))} "${$.str(guard)}"` })],
  });
}

/** The project's settings as a dict, {} when there are none, None when the file is not something we can edit safely. */
function load_settings(target) {
  let s;
  const path = os.path.join(target, ".claude", "settings.json");
  if (!os.path.exists(path)) {
    return $.dict();
  }
  try {
    s = json.loads($.or(read(path), () => "{}"));
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      return null;
    } else {
      throw $$e;
    }
  }
  const hooks = ($.isinstance(s, $.dict) ? $.get(s, "hooks", $.dict()) : null);
  return ($.isinstance(hooks, $.dict) && $.isinstance($.get(hooks, "PreToolUse", []), $.list) ? s : null);
}

function is_guard(entry) {
  return ($.isinstance(entry, $.dict) && $.arr($.get(entry, "hooks", [])).some((h) => ($.isinstance(h, $.dict)) && ($.T(re.search(String.raw`aidlc_guard\.(py|mjs)\b`, $.str($.get(h, "command", "")))))));
}

function guard_on(target) {
  return $.arr($.get($.get($.or(load_settings(target), () => $.dict()), "hooks", $.dict()), "PreToolUse", [])).some((e) => $.T(is_guard(e)));
}

/** Add our entry once. Returns a note when it could not. */
function register_guard(target, runtime) {
  const s = load_settings(target);
  if (s == null) {
    return ".claude/settings.json is not plain JSON with a `hooks` table, so the guard is NOT active: add its entry by hand (runbook, The guard)";
  }
  if (!$.T(guard_on(target))) {
    $.append($.setdefault($.setdefault(s, "hooks", $.dict()), "PreToolUse", []), guard_entry(runtime));
    write(os.path.join(target, ".claude", "settings.json"), (json.dumps(s, { indent: 2, ensure_ascii: false }) + "\n"));
  }
  return "";
}

/** Point our entry at the scripts of this runtime. What you changed in it, such as its timeout, stays. */
function switch_guard(target, runtime) {
  const [s, want] = [load_settings(target), $.at($.at($.at(guard_entry(runtime), "hooks"), 0), "command")];
  for (const entry of $.iter($.get($.get($.or(s, () => $.dict()), "hooks", $.dict()), "PreToolUse", []))) {
    if ($.T(is_guard(entry))) {
      for (const h of $.iter($.at(entry, "hooks"))) {
        if ($.isinstance(h, $.dict) && $.in_("aidlc_guard.", $.str($.get(h, "command", "")))) {
          $.put(h, "command", want);
        }
      }
    }
  }
  if ($.T(s)) {
    write(os.path.join(target, ".claude", "settings.json"), (json.dumps(s, { indent: 2, ensure_ascii: false }) + "\n"));
  }
}

function unregister_guard(target) {
  const [s, path] = [load_settings(target), os.path.join(target, ".claude", "settings.json")];
  if (!$.T(s) || !$.T(guard_on(target))) {
    return;
  }
  $.put($.at(s, "hooks"), "PreToolUse", $.arr($.at($.at(s, "hooks"), "PreToolUse")).filter((e) => !$.T(is_guard(e))));
  if (!$.T($.at($.at(s, "hooks"), "PreToolUse"))) {
    $.del($.at(s, "hooks"), "PreToolUse");
  }
  if (!$.T($.at(s, "hooks"))) {
    $.del(s, "hooks");
  }
  if ($.T(s)) {
    write(path, (json.dumps(s, { indent: 2, ensure_ascii: false }) + "\n"));
  } else {
    os.remove(path);
  }
}

// ---- the commit check: .git/hooks/commit-msg, only when asked for (--commit-hook) ------------------------------------
const REFUSED = 3;  // the script's own exit code for "refuse"; anything else, a missing or broken python3 or node included, lets the commit through
/** The shell line that runs the check. The project may be a folder inside the repository. */
function commit_line(target, runtime) {
  const here = $.replace(git(target, "rev-parse", "--show-prefix"), "'", String.raw`'\''`);
  return `f="$(git rev-parse --show-toplevel)"/'${here}.claude/hooks/${$.str(script("aidlc_commit_msg", runtime))}'; if [ -f "$f" ]; then ${$.str($.at(START, runtime))} "$f" "$1" || [ $? -ne ${$.str(REFUSED)} ] || exit 1; fi`;
}

function commit_script(target, runtime) {
  return ($.plus(`#!/bin/sh\n# AI-DLC: is this commit in a lane? (written by ${$.str(script("install", runtime))} --commit-hook; delete this file to turn it off)\n`, commit_line(target, runtime)) + "\n");
}

function hook_text(path) {
  let f;
  try {
    const $$11 = $.open(path, { encoding: "utf-8", errors: "replace" });
    f = $.enter($$11);
    try {
      return f.read();
    } finally {
      $.exit($$11);
    }
  } catch ($$e) {
    if ($.is_error($$e, $.OSError)) {
      return "";
    } else {
      throw $$e;
    }
  }
}

/** (the commit-msg hook a person would edit, may we write it?), or ("", False) outside a repository. A folder set with
 * core.hooksPath is not ours to write to: it may be shared, tracked in git, or made by a tool such as husky. */
function commit_hook(target) {
  let p = git(target, "rev-parse", "--git-path", "hooks/commit-msg");
  if (!$.T(p)) {
    return $.tuple(["", false]);
  }
  p = os.path.normpath(os.path.join(target, p));
  if (os.path.basename(os.path.dirname(p)) === "_") {
    // husky generates .husky/_ and runs .husky/commit-msg
    return $.tuple([os.path.join(os.path.dirname(os.path.dirname(p)), "commit-msg"), false]);
  }
  return $.tuple([p, !$.T(git(target, "config", "core.hooksPath"))]);
}

function commit_check_on(target, runtime) {
  return $.in_(commit_line(target, runtime), hook_text($.at(commit_hook(target), 0)));
}

/** The commit check of the other runtime, when it is on, becomes this one's. Returns what to tell the owner, or "". */
function switch_commit_hook(target, was, runtime) {
  const [path, ours] = $.unpack(commit_hook(target), 2);
  if (!$.T(path) || !$.T(commit_check_on(target, was))) {
    return "";
  }
  if ($.T(ours) && $.eq(hook_text(path), commit_script(target, was))) {
    write(path, commit_script(target, runtime));
    return "";
  }
  return `your own commit hook still runs the old script. In ${$.str(path)}, put this line in place of ours: ${$.str(commit_line(target, runtime))}`;
}

/** The project's own files that still run the scripts of the other version. Records, such as specs, are left as they are. */
function names_old_scripts(target, was) {
  const found = git(target, "grep", "-lE", $.mod(String.raw`\.claude/(skills|hooks)/[^ ]*\%s`, script("", was)), "--", ".", ":!.claude", ":!docs", ":!aidlc/specs", ":!aidlc/audit", ":!aidlc/knowledge");
  return $.splitlines(found);
}

/** Write the hook when git's own hooks folder has none. Returns what to tell the owner; it never stops the installer. */
function add_commit_hook(target, runtime) {
  let e;
  const [path, ours] = $.unpack(commit_hook(target), 2);
  if (!$.T(path)) {
    return "the commit check needs a git repository: run `git init`, then `upgrade --commit-hook`";
  }
  if ($.T(commit_check_on(target, runtime))) {
    return "the commit check is already on";
  }
  if ($.T(ours) && !$.T(os.path.lexists(path))) {
    try {
      write(path, commit_script(target, runtime));
      os.chmod(path, 493);
      return `commit check on in ${os.path.relpath(path, target)} (this clone only: hooks are not committed)`;
    } catch ($$e) {
      if ($.is_error($$e, $.OSError)) {
        e = $$e;
        return `the commit check is NOT on: ${$.str(e)}`;
      } else {
        throw $$e;
      }
    }
  }
  const name = (os.path.basename(os.path.dirname(path)) === ".husky" ? ".husky/commit-msg" : `it: ${$.str(path)}`);
  return `the commit check is NOT on: you have your own hooks. To turn it on, add this line to ${name}: ${$.str(commit_line(target, runtime))}`;
}

// ---- commands --------------------------------------------------------------------------------------------------
function cmd_install(a, work) {
  let written, same, dst, _, note;
  const target = os.path.abspath(a.project);
  if (!os.path.isdir(target)) {
    sys.exit(`${target} is not a directory`);
  }
  if ($.T(load_manifest(target)) && !$.T(a.force)) {
    sys.exit(`${target} already has the framework installed (version ${$.str($.at(load_manifest(target), "version"))}). Use \`upgrade\`, or --force.`);
  }
  let notes = [];
  if (!os.path.isdir(os.path.join(target, ".git")) && !$.T(git(target, "rev-parse", "--git-dir"))) {
    $.append(notes, "not a git repository: some checkers (tiers, batches, releases, metrics) need git history; run `git init`");
  }
  a.runtime = $.or(a.runtime, () => RUNTIME);
  const files = written_for(payload(a.profile, a.runtime), a.runtime, work);
  const manifest = $.dict({ version: version(), runtime: a.runtime, from: $.or($.get(os.environ, "AIDLC_FROM"), () => "a clone"), profile: a.profile, installed: datetime.datetime.now().isoformat({ timespec: "seconds" }), files: $.dict() });
  written = same = 0;
  const conflicts = [];
  for (const [rel, src] of $.iter($.sorted($.items(files)))) {
    dst = os.path.join(target, rel);
    if (os.path.exists(dst) && !$.eq(sha(dst), sha(src))) {
      if (!$.T(a.force)) {
        $.append(conflicts, rel);
        continue;
      }
    } else if (os.path.exists(dst)) {
      same = $.iadd(same, 1);
      $.put($.at(manifest, "files"), rel, sha(src));
      continue;
    }
    os.makedirs(os.path.dirname(dst), { exist_ok: true });
    shutil.copy2(src, dst);
    $.put($.at(manifest, "files"), rel, sha(src));
    written = $.iadd(written, 1);
  }
  let made = [];
  if (!$.T(a.no_scaffold)) {
    [made, _] = $.unpack(scaffold(target, a, notes), 2);
  }
  $.put(manifest, "guard", !($.T(a.no_guard) || $.T(a.no_scaffold)));
  if ($.T($.at(manifest, "guard"))) {
    note = register_guard(target, a.runtime);
    notes = $.iadd(notes, ($.T(note) ? [note] : []));
    made = $.iadd(made, ($.T(note) ? [] : [".claude/settings.json (guard hook)"]));
  } else {
    $.append(notes, "the guard is not active: pushes, merges and gate-log edits by an agent are not stopped (`upgrade --restore` turns it on)");
  }
  save_manifest(target, manifest);
  if ($.T(a.commit_hook)) {
    $.append(notes, add_commit_hook(target, a.runtime));
  }
  $.print(`AI-DLC framework ${$.str(version())} (${$.str(a.profile)} profile, ${$.str($.at(START, a.runtime))} scripts) installed in ${target}`);
  $.print(`  ${$.str(written)} framework file(s) written, ${$.str(same)} already identical, ${$.str($.len(conflicts))} left alone because you have your own`);
  if ($.T(made)) {
    $.print(("  project files created: " + $.join(", ", made)));
  }
  for (const c of $.iter($.slice(conflicts, null, 10))) {
    $.print(`  CONFLICT ${$.str(c)}: exists and differs; kept yours (use --force to replace it)`);
  }
  for (const n of $.iter(notes)) {
    $.print(`  note: ${$.str(n)}`);
  }
  run_checks(target, a.runtime);
  $.print(((`
Next: start Claude Code in ${target} and run \`/aidlc-adopt\`: it retargets the framework's examples,
risk tiers and commands to this project, with you approving each file. Then \`/aidlc-new <your first intent>\`.

The commands, CLAUDE.md and the guard load only in a session started in that folder. An agent that works on it from
another folder has none of them` + ($.T(a.commit_hook) ? "" : "; `upgrade --commit-hook` adds a check that runs for every commit of this clone")) + ".\nKeep formatters, linters and test runners out of .claude/ and aidlc/: a tool that rewrites those files turns the next\nupgrade into a merge."));
}

function run_checks(target, runtime) {
  let p, last;
  const exe = (runtime === RUNTIME ? sys.executable : shutil.which($.at(START, runtime)));
  const ws = os.path.join(target, ".claude", "skills", "aidlc-workflow-status", "scripts");
  $.print("\nChecks:");
  if (!$.T(exe)) {
    $.print(`  FAIL ${$.str($.at(START, runtime))} is not on the PATH: the scripts need it`);
    return;
  }
  for (const [label, args] of $.iter($.tuple([
    $.tuple(["config", [exe, script(`${ws}/aidlc_config`, runtime), "validate"]]),
    $.tuple(["framework", [exe, script(`${ws}/aidlc_doctor`, runtime), "--scope", "framework"]]),
  ]))) {
    p = subprocess.run(args, { cwd: target, capture_output: true, text: true });
    last = $.or($.slice($.splitlines($.strip($.plus(p.stdout, p.stderr))).filter((ln) => $.strip(ln)), -1), () => ["(no output)"]);
    $.print(`  ${($.eq(p.returncode, 0) ? "ok  " : "FAIL")} ${$.str(label)}: ${$.str($.at(last, 0))}`);
  }
}

function cmd_upgrade(a, work) {
  let src, rel, dst, upstream, base, twin, mine, why, claude, text, block, old_calls;
  const target = os.path.abspath(a.project);
  const old = load_manifest(target);
  if (!$.T(old)) {
    sys.exit(`${target} has no ${MANIFEST}: run \`install\` first`);
  }
  const was = $.get(old, "version");  // `old` takes the new version below, before the summary is printed
  const profile = $.or(a.profile, () => $.at(old, "profile"));
  no_profile(PKG, "upgrade", profile);
  const before = $.get(old, "runtime", "python");  // versions before the Node.js scripts did not say
  const runtime = $.or(a.runtime, () => before);
  const files = written_for(payload(profile, runtime), runtime, work);
  // Version 0.1.0 also recorded the bytecode of a clone whose scripts had been run. It is nobody's file: Python rewrites it.
  $.put(old, "files", $.dict($.arr($.items($.at(old, "files"))).filter(([rel, base]) => !$.endswith(rel, ".pyc")).map(([rel, base]) => [rel, base])));
  let [new_files, updated, kept, removed, same] = [$.dict(), [], [], [], 0];
  const notes = [];
  for ([rel, src] of $.iter($.sorted($.items(files)))) {
    dst = os.path.join(target, rel);
    upstream = sha(src);
    base = $.get($.at(old, "files"), rel);
    if (!os.path.exists(dst)) {
      if (base == null && !$.eq(runtime, before)) {
        // a script you deleted in the other version stays deleted
        twin = $.plus($.at(os.path.splitext(rel), 0), (runtime === "node" ? ".py" : ".mjs"));
        base = (!os.path.exists(os.path.join(target, twin)) ? $.get($.at(old, "files"), twin) : null);
      }
      if ($.T(base) && !$.T(a.restore)) {
        $.append(kept, $.tuple([rel, "you deleted it; kept deleted (--restore brings it back)"]));
        $.put(new_files, rel, base);
        continue;
      }
      $.append(updated, $.tuple([rel, "new"]));
      $.put(new_files, rel, upstream);
      if (!$.T(a.dry_run)) {
        os.makedirs(os.path.dirname(dst), { exist_ok: true });
        shutil.copy2(src, dst);
      }
      continue;
    }
    mine = sha(dst);
    if ($.eq(mine, upstream)) {
      same += 1;
      $.put(new_files, rel, upstream);
    } else if ($.eq(mine, base)) {
      // untouched by you: safe to replace
      $.append(updated, $.tuple([rel, "updated"]));
      $.put(new_files, rel, upstream);
      if (!$.T(a.dry_run)) {
        shutil.copy2(src, dst);
      }
    } else if ($.eq(upstream, base)) {
      // edited by you, and the package has not changed it since
      $.append(kept, $.tuple([rel, "you edited it; the package has no newer version"]));
      $.put(new_files, rel, base);
    } else {
      // edited by you (or yours before we shipped it): keep it, offer ours
      why = ($.T(base) ? "you edited it" : "it was already yours");
      $.append(kept, $.tuple([rel, `${$.str(why)}; the new version is ${$.str(rel)}.new`]));
      $.put(new_files, rel, upstream);  // offered once: the next upgrade writes .new only if it changes again
      if (!$.T(a.dry_run)) {
        shutil.copy2(src, (dst + ".new"));
      }
    }
  }
  for ([rel, base] of $.iter($.sorted($.items($.at(old, "files"))))) {
    if ($.in_(rel, files)) {
      continue;
    }
    dst = os.path.join(target, rel);
    if (os.path.exists(dst) && $.eq(sha(dst), base)) {
      $.append(removed, rel);
      if (!$.T(a.dry_run)) {
        os.remove(dst);
      }
    } else if (os.path.exists(dst)) {
      $.append(kept, $.tuple([rel, "no longer in the framework, but you edited it; kept"]));
      $.put(new_files, rel, base);
    }
  }
  if (!$.T(a.dry_run)) {
    // the managed block in the instruction file follows the framework
    claude = os.path.join(target, ".claude", "CLAUDE.md");
    text = read(claude);
    block = $.rstrip(template("CLAUDE.block.md", runtime), "\n");
    if ($.T($.search(BLOCK_RE, text))) {
      write(claude, $.sub(BLOCK_RE, (_m) => block, text));
    }
    // the guard: on when this version first brings it; after that, taking it out is your choice until --restore
    if (!$.in_("guard", old) || $.T(a.restore)) {
      $.append(notes, register_guard(target, runtime));
      $.put(old, "guard", true);
    } else if ($.T($.at(old, "guard")) && !$.T(guard_on(target))) {
      $.append(notes, "you took the guard out of .claude/settings.json; kept out (--restore brings it back)");
    }
    if (!$.eq(runtime, before)) {
      if ($.T(guard_on(target))) {
        switch_guard(target, runtime);
      }
      $.append(notes, switch_commit_hook(target, before, runtime));
      $.append(notes, `the generated knowledge pages name the script that wrote them: run ${$.str(script("kb_build", runtime))} build once`);
      old_calls = names_old_scripts(target, before);
      if ($.T(old_calls)) {
        $.append(notes, (("these files of yours still run the old scripts: " + $.join(", ", $.slice(old_calls, null, 10))) + ($.len(old_calls) > 10 ? " ..." : "")));
      }
    }
    $.update(old, { version: version(), profile: profile, runtime: runtime, ...$.kwobj($.dict({ from: $.or($.get(os.environ, "AIDLC_FROM"), () => "a clone") })), files: new_files, upgraded: datetime.datetime.now().isoformat({ timespec: "seconds" }) });
    save_manifest(target, old);
  } else if (!$.in_("guard", old) || $.T(a.restore)) {
    $.append(notes, "would add the guard hook to .claude/settings.json");
  }
  const tag = ($.T(a.dry_run) ? "would be" : "were");
  if (!$.eq(runtime, before)) {
    $.print(`The scripts ${($.T(a.dry_run) ? "would change" : "changed")} from ${$.str($.at(START, before))} to ${$.str($.at(START, runtime))}.`);
  }
  $.print(`AI-DLC framework ${$.str(was)} -> ${$.str(version())} (${$.str(profile)}): ${$.str($.len(updated))} file(s) ${tag} updated, ${$.str(same)} unchanged, ${$.str($.len(removed))} removed, ${$.str($.len(kept))} kept`);
  for ([rel, why] of $.iter($.slice(updated, null, 15))) {
    $.print(`  ${$.fmt(why, "8")} ${$.str(rel)}`);
  }
  for (rel of $.iter(removed)) {
    $.print(`  removed  ${$.str(rel)}`);
  }
  for ([rel, why] of $.iter(kept)) {
    $.print(`  KEPT     ${$.str(rel)}: ${$.str(why)}`);
  }
  const waiting = $.sum(kept.map(([_, why]) => $.endswith(why, ".new")));
  if ($.T(waiting)) {
    $.print(`  ${$.str(waiting)} edited file(s) have a newer version beside them. Until you merge each .new file, old and new scripts run together and their answers may not agree.`);
  }
  if ($.T(a.commit_hook)) {
    $.append(notes, ($.T(a.dry_run) ? "would turn the commit check on" : add_commit_hook(target, runtime)));
  }
  for (const note of $.iter(notes)) {
    if ($.T(note)) {
      $.print(`  note: ${$.str(note)}`);
    }
  }
  if (!$.T(a.dry_run)) {
    run_checks(target, runtime);
  }
}

/** (how the installed version stands, to end status's first line; why, when that is not known) */
function standing(installed) {
  let hint, note;
  const ref = $.get(os.environ, "AIDLC_REF");
  if ($.T(ref) || ($.T($.get(os.environ, "AIDLC_ARCHIVE")) && !$.T($.get(os.environ, "AIDLC_RELEASES")))) {
    // compare with the package at hand
    hint = ($.T(ref) ? `upgrade --ref ${$.str(ref)}` : "upgrade");
    return $.tuple([(`package is ${$.str(version())}` + (!$.eq(installed, version()) ? `  -> run \`${hint}\`` : "  (current)")), []]);
  }
  const [latest, why] = $.unpack(latest_release(), 2);
  if (!$.T(latest)) {
    return $.tuple(["the latest release could not be read", why]);
  }
  const mine = version_key(installed);
  if ($.eq(installed, $.slice(latest, 1))) {
    note = "(current)";
  } else if ($.T(mine) && $.gt(mine, version_key($.slice(latest, 1)))) {
    note = "(yours is newer: not released yet)";
  } else {
    note = `-> run \`upgrade --ref ${$.str(latest)}\``;
  }
  return $.tuple([`latest release is ${$.str(latest)}  ${note}`, []]);
}

function cmd_status(a, _work) {
  let p;
  const target = os.path.abspath(a.project);
  const m = load_manifest(target);
  if (!$.T(m)) {
    sys.exit(`${target}: the framework is not installed here (no ${MANIFEST})`);
  }
  const runtime = $.get(m, "runtime", "python");
  const [modified, missing, pending] = [[], [], []];
  for (const [rel, base] of $.iter($.sorted($.items($.at(m, "files"))))) {
    p = os.path.join(target, rel);
    if (!os.path.exists(p)) {
      $.append(missing, rel);
    } else if (!$.eq(sha(p), base)) {
      $.append(modified, rel);
    }
    if (os.path.exists((p + ".new"))) {
      $.append(pending, $.plus(rel, ".new"));
    }
  }
  const [stands, why] = $.unpack(standing($.at(m, "version")), 2);
  $.print(`installed ${$.str($.at(m, "version"))} (${$.str($.at(m, "profile"))} profile, ${$.str($.at(START, runtime))} scripts) on ${$.str($.slice($.at(m, "installed"), null, 10))} from ${$.str($.get(m, "from", "a clone"))}; ${$.str(stands)}`);
  for (const line of $.iter(why)) {
    $.print(`  ${$.str(line)}`);
  }
  $.print(`${$.str($.len($.at(m, "files")))} framework files: ${$.str($.len(modified))} edited by you, ${$.str($.len(missing))} missing, ${$.str($.len(pending))} .new file(s) to merge`);
  $.print(("guard: " + ($.T(guard_on(target)) && os.path.isfile(os.path.join(target, script(".claude/hooks/aidlc_guard", runtime))) ? "active, in Claude Code sessions started in this folder" : "NOT active (`upgrade --restore` turns it on)")));
  $.print(("commit check: " + ($.T(commit_check_on(target, runtime)) ? "on in this clone" : "off (`upgrade --commit-hook` turns it on)")));
  for (const [label, rows] of $.iter($.tuple([$.tuple(["edited", modified]), $.tuple(["missing", missing]), $.tuple(["to merge", pending])]))) {
    for (const r of $.iter($.slice(rows, null, 20))) {
      $.print(`  ${$.fmt(label, "9")} ${$.str(r)}`);
    }
  }
}

function cmd_uninstall(a, _work) {
  let base, rel, p, cache, text, stripped;
  const target = os.path.abspath(a.project);
  const m = load_manifest(target);
  if (!$.T(m)) {
    sys.exit(`${target}: the framework is not installed here`);
  }
  unregister_guard(target);  // first: a hook must never point at a file that is gone
  const [hook, ours] = $.unpack(commit_hook(target), 2);
  if ($.T(ours) && $.eq(hook_text(hook), commit_script(target, $.get(m, "runtime", "python")))) {
    os.remove(hook);
  }
  let [removed, kept] = [0, []];
  for ([rel, base] of $.iter($.sorted($.items($.at(m, "files"))))) {
    p = os.path.join(target, rel);
    if (!os.path.exists(p)) {
      continue;
    }
    if (!$.eq(sha(p), base) && $.T(a.keep_modified)) {
      $.append(kept, rel);
      continue;
    }
    os.remove(p);
    removed += 1;
  }
  for (rel of $.iter($.at(m, "files"))) {
    // the .new copies are ours whether or not you kept the file
    if (os.path.exists(os.path.join(target, $.plus(rel, ".new")))) {
      os.remove(os.path.join(target, $.plus(rel, ".new")));
    }
  }
  const dirs_ours = $.set($.arr($.at(m, "files")).map((rel) => os.path.dirname(os.path.join(target, rel))));
  for (const d of $.iter(dirs_ours)) {
    // bytecode Python wrote next to our scripts
    cache = os.path.join(d, "__pycache__");
    if (os.path.isdir(cache) && $.arr(os.listdir(cache)).every((f) => $.endswith(f, ".pyc"))) {
      shutil.rmtree(cache);
    }
  }
  for (const [d, _dirs, _files] of $.iter($.sorted(os.walk(os.path.join(target, ".claude")), { key: (x) => $.neg($.len($.at(x, 0))) }))) {
    if (!$.T(os.listdir(d))) {
      os.rmdir(d);
    }
  }
  const claude = os.path.join(target, ".claude", "CLAUDE.md");
  if (os.path.exists(claude)) {
    // the managed block is ours; the rest of the file is yours
    text = $.open(claude, { encoding: "utf-8" }).read();
    stripped = ($.rstrip($.sub(BLOCK_RE, "", text)) + "\n");
    if (stripped !== text) {
      write(claude, stripped);
    }
  }
  os.remove(os.path.join(target, MANIFEST));
  $.print(`removed ${$.str(removed)} framework file(s) from ${target}; kept ${$.str($.len(kept))} you edited`);
  $.print("kept as yours: aidlc/ (config, specs, knowledge), docs/aidlc/ records, the learned rules, .claude/CLAUDE.md (its aidlc-framework block removed). Delete them by hand if you want no trace.");
}

function cmd_list(_a, _work) {
  $.print(`aidlc-framework ${$.str(version())}`);
  for (const p of $.iter(profiles())) {
    $.print((`  ${$.fmt(p, "10")} ${$.str($.len(payload(p, RUNTIME)))} files` + (p === "generic" ? "  (the core framework)" : ($.plus("  (core + profiles/", p) + ")"))));
  }
}

function main() {
  let work;
  if ($.lt(sys.version_info, $.at(NEEDS, RUNTIME))) {
    sys.exit(`AI-DLC needs ${$.capitalize(RUNTIME)} ${$.join(".", $.map($.str, $.at(NEEDS, RUNTIME)))} or newer; this is ${$.str($.at(sys.version.split(), 0))} (${$.str(sys.executable)}). Run it with a newer one`);
  }
  const [argv, ref] = $.unpack(take_ref($.slice(sys.argv, 1)), 2);
  const asks_help = (!$.T(argv) || $.in_("-h", argv) || $.in_("--help", argv));
  const local = $.in_("--local", argv);
  if (local && !asks_help && ($.T(ref) || !$.T(is_package(PKG)))) {
    sys.exit("--local installs the package beside install.mjs: use it in a clone, without --ref");
  }
  // without --ref, `install` and `upgrade` take the latest release; AIDLC_FROM says this is already the copy that was downloaded
  const newest = ($.bool(argv) && $.in_($.at(argv, 0), $.tuple(["install", "upgrade"])) && !($.T(ref) || local || $.T($.get(os.environ, "AIDLC_FROM"))));
  if (newest && !asks_help) {
    if ($.T($.get(os.environ, "AIDLC_ARCHIVE"))) {
      sys.exit(fetch_and_run(argv, null));
    }
    sys.exit(run_latest(argv));
  }
  const looks_up = ($.eq($.slice(argv, null, 1), ["status"]) && !$.T($.get(os.environ, "AIDLC_ARCHIVE")));  // `status` needs no package to ask for the releases
  if (($.T(ref) || !($.T(is_package(PKG)) || looks_up)) && !asks_help) {
    sys.exit(fetch_and_run(argv, ref));
  }
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  const sp = ap.add_subparsers({ dest: "cmd", required: true });
  const i = sp.add_parser("install");
  i.add_argument("project");
  i.add_argument("--profile", { choices: profiles(), default: "generic" });
  i.add_argument("--name");
  i.add_argument("--mode", { choices: ["solo", "team"], help: "how the project is worked on, written to aidlc/config.toml (default: solo)" });
  i.add_argument("--ci", { action: "store_true", help: "also add .github/workflows/aidlc.yml and a pull request template" });
  i.add_argument("--no-scaffold", { action: "store_true", help: "framework files only; write no project files" });
  i.add_argument("--no-guard", { action: "store_true", help: "do not register the guard hook in .claude/settings.json" });
  i.add_argument("--commit-hook", { action: "store_true", help: "also add a git commit-msg hook that names commits with product code in no lane" });
  i.add_argument("--force", { action: "store_true", help: "overwrite files you already have" });
  i.add_argument("--local", { action: "store_true", help: "install the clone beside install.mjs, not the latest release" });
  i.add_argument("--runtime", { choices: $.sorted(START), help: `which version of the scripts to install (default: ${RUNTIME})` });
  const u = sp.add_parser("upgrade");
  u.add_argument("project");
  u.add_argument("--profile", { choices: profiles() });
  u.add_argument("--dry-run", { action: "store_true" });
  u.add_argument("--local", { action: "store_true", help: "install the clone beside install.mjs, not the latest release" });
  u.add_argument("--commit-hook", { action: "store_true", help: "add the git commit-msg hook to this clone" });
  u.add_argument("--restore", { action: "store_true", help: "bring back framework files you deleted, and the guard hook" });
  u.add_argument("--runtime", { choices: $.sorted(START), help: "switch the project to this version of the scripts (default: the one it has)" });
  const s = sp.add_parser("status");
  s.add_argument("project");
  const x = sp.add_parser("uninstall");
  x.add_argument("project");
  x.add_argument("--keep-modified", { action: "store_true", help: "keep framework files you edited" });
  sp.add_parser("list");
  const a = ap.parse_args(argv);
  const $$12 = tempfile.TemporaryDirectory({ prefix: "aidlc-write-" });
  work = $.enter($$12);
  try {
    ($.at($.dict({ install: cmd_install, upgrade: cmd_upgrade, status: cmd_status, uninstall: cmd_uninstall, list: cmd_list }), a.cmd))(a, work);
  } finally {
    $.exit($$12);
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
