// Refresh the reviewed copies of Pi's AI-gateway files that ~/.pi/agent links
// to, from the work overlay. A file that fails review keeps its last reviewed
// copy, so an unreviewed change never reaches Pi, even when an apply stops
// before this runs.
//
// A file that resolves inside the overlay is a reviewed copy and is taken as
// is. models.json may instead resolve upstream, elsewhere in the work repo.
// Then every provider must match the one the overlay's reviewed.json holds,
// field for field apart from its models, and each model may set only fields
// that cannot change where Pi sends a request or what it sends with it. Pi
// resolves `!command` and `$NAME` in apiKey and headers, lets a model override
// baseUrl, and falls back to a built-in endpoint when baseUrl is missing, so a
// check on what a file adds would miss a deletion or a renamed provider.
// Extensions are code Pi loads, so they must be reviewed copies; one that
// differs from upstream is named.
//
// With --derive, it writes a devbox's gateway models.json instead: the
// reviewed upstream provider that the overlay's devbox-gateway.json names,
// with that file's endpoint and token command.
import { existsSync, lstatSync, mkdirSync, readFileSync, realpathSync, renameSync, writeFileSync } from "node:fs";
import { dirname, isAbsolute, join, relative } from "node:path";
import { parseArgs } from "node:util";

// Display, pricing and limits only. api, baseUrl, headers, compat and the
// sampling fields stay with the reviewed provider.
const MODEL_FIELDS = new Set([
  "id", "name", "reasoning", "input", "inputLimits", "cost", "promptCache",
  "contextWindow", "maxTokens", "thinkingLevelMap",
]);

const { values: options, positionals: files } = parseArgs({
  options: {
    root: { type: "string" }, pi: { type: "string" }, out: { type: "string" }, derive: { type: "string" },
  },
  allowPositionals: true,
});
if (!options.root || !options.pi || !(options.derive || (options.out && files.length))) {
  console.error("usage: reviewed-gateway-copies.mjs --root <overlay> --pi <overlay pi dir> " +
    "(--out <copies dir> <file>... | --derive <devbox models.json>)");
  process.exit(2);
}

const warn = (message) => console.error(`[dotfiles] warning: pi gateway: ${message}`);
const resolve = (path) => {
  try {
    return realpathSync(path);
  } catch {
    return null;
  }
};
const inside = (path, root) => {
  const rest = relative(root, path);
  return rest !== "" && !rest.startsWith("..") && !isAbsolute(rest);
};
const parse = (text, path) => {
  try {
    return JSON.parse(text);
  } catch (error) {
    throw new Error(`${path} does not parse: ${error.message}`);
  }
};
const canonical = (value) =>
  JSON.stringify(value, (_, node) =>
    node && typeof node === "object" && !Array.isArray(node)
      ? Object.fromEntries(Object.keys(node).sort().map((key) => [key, node[key]]))
      : node);
const isObject = (value) => value && typeof value === "object" && !Array.isArray(value);

function reviewedProviders(path, root) {
  const real = resolve(path);
  if (!real) throw new Error(`${path} is missing`);
  if (!inside(real, root)) throw new Error(`${path} resolves to ${real}, outside the overlay`);
  const providers = parse(readFileSync(real, "utf8"), path)?.providers;
  if (!isObject(providers) || !Object.values(providers).every(isObject)) {
    throw new Error(`${path} has no "providers" object of reviewed provider entries`);
  }
  return providers;
}

function differences(models, reviewed) {
  const found = [];
  if (!isObject(models)) return ["the file is not a JSON object"];
  for (const key of Object.keys(models)) {
    if (key !== "$schema" && key !== "providers") found.push(`top-level "${key}"`);
  }
  const providers = isObject(models.providers) ? models.providers : {};
  for (const name of new Set([...Object.keys(providers), ...Object.keys(reviewed)])) {
    const theirs = providers[name];
    if (!isObject(theirs)) {
      found.push(`provider ${name} ${name in providers ? "is not an object" : "is gone"}`);
      continue;
    }
    if (!(name in reviewed)) {
      found.push(`new provider ${name}`);
      continue;
    }
    const { models: list = [], ...fields } = theirs;
    for (const field of new Set([...Object.keys(fields), ...Object.keys(reviewed[name])])) {
      if (canonical(fields[field]) !== canonical(reviewed[name][field])) found.push(`${name}.${field}`);
    }
    if (!Array.isArray(list)) {
      found.push(`${name}.models is not a list`);
      continue;
    }
    for (const model of list) {
      if (!isObject(model) || typeof model.id !== "string") {
        found.push(`${name} has a model without an id`);
        continue;
      }
      const extra = Object.keys(model).filter((key) => !MODEL_FIELDS.has(key));
      if (extra.length) found.push(`${name} model ${model.id} sets ${extra.join(", ")}`);
    }
  }
  return found;
}

const root = resolve(options.root);
if (!root) {
  warn(`the work overlay ${options.root} is missing; Pi keeps any reviewed copies it has.`);
  process.exit(0);
}
const reviewedPath = join(options.pi, "reviewed.json");
const modelsReal = resolve(join(options.pi, "models.json"));
const upstream = modelsReal && !inside(modelsReal, root) ? dirname(modelsReal) : null;
const keptNote = (dest) => existsSync(dest)
  ? `Pi keeps the reviewed copy from an earlier apply (${dest})`
  : "Pi has no copy of it until this is fixed";

// The overlay's file, read once so the bytes checked are the bytes used, or an
// error saying why it cannot be used. `compare` is the copy a reviewer diffs
// an upstream models.json against, when there is one.
function reviewedContent(file, compare) {
  const source = join(options.pi, file);
  const real = resolve(source);
  if (!real) {
    let link = null;
    try {
      link = lstatSync(source).isSymbolicLink();
    } catch {}
    // A link whose target the sparse checkout left out dangles.
    throw new Error(link
      ? `${source} links to a file the overlay checkout lacks; check the overlay's sparse-paths and the apply's work overlay warnings`
      : `the work overlay does not hold ${source}`);
  }
  const content = readFileSync(real);
  if (!inside(real, root)) {
    if (file !== "models.json") {
      throw new Error(`${source} resolves to ${real}, outside the overlay, and an extension must be a reviewed copy`);
    }
    const found = differences(parse(content.toString("utf8"), real), reviewedProviders(reviewedPath, root));
    if (found.length) {
      const review = compare ? `Review it with \`diff -u ${compare} ${real}\`` : "Review the change upstream";
      throw new Error(`${real} differs from the reviewed providers in ${reviewedPath}: ${found.join("; ")}. ` +
        `${review}, then update reviewed.json in the work repo`);
    }
  } else if (upstream && file.startsWith("extensions/")) {
    const theirs = join(upstream, file);
    if (existsSync(theirs) && !readFileSync(theirs).equals(content)) {
      warn(`${source} differs from ${theirs}; review \`diff -u ${source} ${theirs}\` and copy it into the overlay.`);
    }
  }
  return content;
}

// The devbox reaches the gateway at its own host with its own token command,
// which the overlay's devbox-gateway.json names; upstream's endpoint and key
// are the laptop's. Only the provider it names is kept, renamed to the one the
// devbox's acpx route uses, so upstream's anthropic override, which would move
// Pi's Claude off Vertex, stays out.
function devboxSpec() {
  const path = join(options.pi, "devbox-gateway.json");
  const real = resolve(path);
  if (!real) throw new Error(`the work overlay does not hold ${path}`);
  if (!inside(real, root)) throw new Error(`${path} resolves to ${real}, outside the overlay`);
  const spec = parse(readFileSync(real, "utf8"), path);
  const strings = ["from", "provider", "baseUrl", "apiKey"];
  if (!isObject(spec) || !strings.every((key) => typeof spec[key] === "string" && spec[key])) {
    throw new Error(`${path} must set ${strings.join(", ")} as strings`);
  }
  let url = null;
  try {
    url = new URL(spec.baseUrl);
  } catch {}
  if (url?.protocol !== "https:" || !url.hostname) throw new Error(`${path}: baseUrl must be an https URL`);
  return spec;
}

function install(content, dest) {
  if (existsSync(dest) && readFileSync(dest).equals(content)) return;
  mkdirSync(dirname(dest), { recursive: true });
  const temporary = `${dest}.${process.pid}.tmp`;
  writeFileSync(temporary, content, { mode: 0o644 });
  renameSync(temporary, dest);
  console.log(`[dotfiles] pi gateway: updated ${dest}`);
}

if (options.derive) {
  try {
    const spec = devboxSpec();
    const models = parse(reviewedContent("models.json", null).toString("utf8"), join(options.pi, "models.json"));
    const provider = models.providers?.[spec.from];
    if (!isObject(provider)) throw new Error(`the gateway's models.json has no ${spec.from} provider`);
    const derived = { providers: { [spec.provider]: { ...provider, baseUrl: spec.baseUrl, apiKey: spec.apiKey } } };
    install(Buffer.from(`${JSON.stringify(derived, null, 2)}\n`), options.derive);
  } catch (error) {
    warn(`devbox gateway models: ${error.message}. ${keptNote(options.derive)}.`);
  }
} else {
  for (const file of files) {
    const dest = join(options.out, file);
    try {
      install(reviewedContent(file, dest), dest);
    } catch (error) {
      warn(`${error.message}. ${keptNote(dest)}.`);
    }
  }
}
