import { file, input } from "./inputs.js";
export function fields(root, d, change) {
  let semantic = input(
    root,
    "Semantic ranking · English",
    "checkbox",
    "",
    () => {
      d.semantic = semantic.checked;
      change();
    },
  );
  semantic.checked = !!d.semantic;
  file(root, "Previous pages · CSV or JSON", d, "before", change);
  file(root, "New pages · CSV or JSON", d, "after", change);
  file(root, "Redirect pairs · CSV", d, "redirects", change);
}

export const theme = "routes",
  title = "Redirects",
  table = "Page inventory",
  columns = ["Original path", "Finding", "Final destination"],
  start = "Compare site exports",
  intro =
    "Choose two Drupal exports and an optional CSV with one redirect per line. Replace the sample inputs before starting a new audit.";
export const meta = {
  icon: "M5 7h13a6 6 0 0 1 0 12h-6m4-5-5 5 5 5M5 7l4-4M5 7l4 4M4 25h3",
  create: "New audit",
  edit: "Edit sources",
  search: "Find a path",
};
export function metrics(root, j, { el }) {
  let r = j.result;
  let n = r.rows.length,
    issues = r.rows.filter((x) => x.issue).length;
  el(root, "b", n + " URLs");
  let bar = el(root, "div", "", "meter");
  el(bar, "i").style.width = (100 * (n - issues)) / n + "%";
  el(root, "span", n - issues + " verified", "ok");
  el(root, "span", issues + " flagged", "warn");
  el(root, "span", Object.keys(r.plan).length + " proposed redirects");
}
export function cells(tr, r, { el, status }) {
  el(tr, "td", r.subject);
  status(tr, r);
  el(tr, "td", r.trail.at(-1));
}
export function stage(root, j, { el, jump, button }) {
  let links = j.result.edges;
  el(root, "h2", "Internal links");
  for (let e of links.slice(0, 10)) {
    let row = el(root, "div", "", "path");
    el(row, "code", e[0]);
    el(row, "span", "→");
    el(row, "code", e[1]);
    el(row, "span", e[3] || e[2], e[3] ? "warn" : "ok");
  }
  if (!links.length) el(root, "p", "No internal links in matched pages.");
}
export function detail(root, r, j, { el }) {
  let line = el(root, "div", "", "line");
  el(line, "h2", "Redirect trace");
  el(line, "small", r.trail.length - 1 + " hops");
  let path = el(root, "ol", "", "trail");
  for (let [i, item] of r.trail.entries()) {
    let li = el(path, "li");
    el(
      li,
      "small",
      i === 0
        ? "Original"
        : i === r.trail.length - 1
          ? "Destination"
          : "Redirect",
    );
    el(li, "code", item);
  }
  el(root, "b", r.finding, r.issue ? "warn" : "ok");
}
export function inspect(root, row, j, { button, save, el, write }) {
  el(root, "h3", "Possible destinations");
  if (row.uncertain) el(root, "p", "Check the page content. No clear match.");
  for (let c of row.candidates) {
    let b = button(
      root,
      "",
      () => {
        let d = structuredClone(j.source);
        if (typeof d.redirects === "string")
          throw Error("Edit imported CSV in Edit sources");
        d.redirects = (d.redirects || []).filter(([k]) => k !== row.id);
        if (c.path !== row.id) d.redirects.push([row.id, c.path]);
        return save(d);
      },
      "candidate",
    );
    el(b, "code", c.path);
    el(b, "span", Math.round(c.score * 100) + "%");
    b.style.setProperty("--bar", Math.max(0, Math.round(c.score * 100)) + "%");
    b.disabled =
      !write() ||
      (row.trail.length === 1 && row.finding !== "Missing destination");
  }
  el(
    root,
    "p",
    row.candidates.length
      ? "Choose a path to test a new mapping. Percentages show text similarity."
      : "No matching pages in this language.",
  );
}
