import { theme } from "./product.js";
export { theme };
export const title = "Service checks",
  table = title,
  start = title,
  columns = ["Item", "Result", "Evidence"];
export const intro =
  "Load a journeys JSON file or edit the example below. Each run retains its own input and review history.";
export function fields(root, data, change, { el, fail }) {
  const label = el(root, "label", "Service checks · JSON");
  const f = el(label, "input");
  f.type = "file";
  f.accept = ".json";
  f.onchange = async () => {
    try {
      const value = JSON.parse(await f.files[0].text());
      data.journeys =
        Object.keys(value).length === 1 && value.journeys
          ? value.journeys
          : value;
      change();
    } catch (e) {
      fail(e);
    }
  };
}
export function metrics(root, j, { el }) {
  for (const [k, v] of Object.entries(j.result.metrics)) {
    const box = el(root, "div");
    el(box, "small", k);
    el(box, "strong", v);
  }
}
export function cells(tr, r, { el, status }) {
  el(tr, "td", r.subject);
  status(tr, r);
  el(tr, "td", r.evidence);
}
export function detail(root, r, j, { el }) {
  el(root, "small", r.subject);
  el(root, "h2", r.finding);
  el(root, "p", r.evidence);
}
export function stage(root, j, { el }) {
  el(
    root,
    "p",
    "Build " +
      j.source.journeys.build +
      " · Release requires successful checks and manual evidence for this build.",
  );
}
export function inspect(root, r, j, { el, button, write, save }) {
  for (const c of r.checks) {
    el(root, "h3", c.step + " · " + c.status);
    el(root, "p", c.evidence);
  }
  if (!write() || j.state !== "review") return;
  const panel = el(root, "details");
  el(panel, "summary", "Record manual test");
  const method = el(panel, "select");
  method.append(new Option("Keyboard"), new Option("Screen reader"));
  const result = el(panel, "select");
  result.append(new Option("Failed"), new Option("Pass"));
  const fields = ["tester", "environment", "notes"].map((k) => {
    const input = el(el(panel, "label", k), "input");
    input.name = k;
    input.required = true;
    return input;
  });
  button(panel, "Save new snapshot", () => {
    if (!fields.every((f) => f.reportValidity() && f.value.trim())) return;
    const data = structuredClone(j.source);
    const item = data.journeys.journeys.find((c) => c.entry === r.id);
    item.manual ??= {};
    item.manual[method.value] = {
      ...Object.fromEntries(fields.map((f) => [f.name, f.value.trim()])),
      result: result.value,
      build: data.journeys.build,
    };
    return save(data);
  });
}
