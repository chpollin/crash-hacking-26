"""Adapt the early camera, scale and time controls to the shared record model."""

from pathlib import Path


def install(out: Path) -> None:
    def read(name: str) -> str:
        return (out / name).read_text(encoding="utf-8")

    def write(name: str, text: str) -> None:
        (out / name).write_text(text, encoding="utf-8")

    early_state = read("early/shared/state.js")
    home = next(
        line
        for line in early_state.splitlines()
        if line.startswith("export const HOME_WINDOW")
    )
    state = read("pilot/shared/state.js").replace(
        "export const HOME_WINDOW", "export const EUROPE"
    )
    state += "\n" + home + "\n"
    state = state.replace('get("early") === "1"', 'get("early") !== "0"')
    state = state.replace(
        "early: state.cubeAllYears ? 1 : null", "early: state.cubeAllYears ? null : 0"
    )
    write("shared/state.js", state.replace("cubeAllYears: false", "cubeAllYears: true"))
    # The landing map still illustrates the European overview.
    write("shared/start.js", read("shared/start.js").replace("HOME_WINDOW", "EUROPE"))

    cube = read("geo/cube.js")
    early = read("early/geo/cube.js")
    limits = early[early.index("const HEIGHT_MIN") : early.index("const MARGIN")]
    cube = (
        cube[: cube.index("const HEIGHT_MIN")]
        + limits
        + cube[cube.index("const LABEL_BLOCK_R") :]
    )
    cube = cube.replace("import { HOME_WINDOW,", "import { HOME_WINDOW, EUROPE,")
    cube = cube.replace(
        "const europe = createProjection([...HOME_WINDOW])",
        "const europe = createProjection([...EUROPE])",
    )
    cube = cube.replace("(HOME_WINDOW[2] - HOME_WINDOW[0])", "(EUROPE[2] - EUROPE[0])")
    cube = cube.replace("return to Europe", "return to Central Europe").replace(
        "Use List to browse", "Use Explore to browse"
    )
    cube = cube.replace(
        "else mark(s, c);",
        """else {
        if (data.level === 0 && !data.recordLevel) ctx.globalAlpha = 0.72;
        mark(s, c);
        ctx.globalAlpha = 1;
      }""",
    )
    # Use one area scale in the renderer and its legend, even after filtering.
    start = cube.index("  const radius = (g)")
    end = cube.index(";", start)
    formula = cube[cube.index("Math.sqrt", start) : end].replace("g.n", "n")
    cube = (
        cube[:start]
        + "  const radius = (g) => g.ring ? SUGGESTION_RADIUS : markRadius(g.n)"
        + cube[end:]
    )
    scale_start = cube.index("const R_MAX =")
    scale_end = cube.index("const SUGGESTION_RADIUS")
    scale = cube[scale_start:scale_end].replace(
        "const R_MAX = 12;", 'export const compact = matchMedia("(max-width: 45rem)");'
    )
    formula = formula.replace("R_MAX", "(compact.matches ? 19 : 27)")
    write("shared/size.js", scale + "export const markRadius = n => " + formula + ";\n")
    write(
        "geo/cube.js",
        'import { markRadius } from "../shared/size.js";\n'
        + cube[:scale_start]
        + cube[scale_end:],
    )

    geo = read("pilot/geo/index.js").replace(
        "import { HOME_WINDOW,", "import { HOME_WINDOW, EUROPE,"
    )
    geo = geo.replace(
        'tool("home", "Return to Europe"', 'tool("home", "Central Europe"'
    )
    geo = geo.replace(
        "    backButton,",
        """    backButton,
    h("button", {type: "button", class: "icon-btn extent-back europe", text: "Europe",
      onclick: () => { setWindow([...EUROPE]); cube.snapTo(mode); }}),""",
    )
    write("geo/index.js", geo)

    bar = read("shared/filterbar.js")
    bar = bar.replace(
        'state.view === "wuerfel" && state.cubeAllYears) list.push(chip("early", null, `Before ${EARLY}`',
        'state.view === "wuerfel" && !state.cubeAllYears && !earlierCheck.disabled) list.push(chip("early", null, `Since ${EARLY}`',
    )
    bar = bar.replace("cubeAllYears: false", "cubeAllYears: true")
    bar = (
        bar[: bar.index("  const markReading =")]
        + bar[bar.index("  const originOptions =") :]
    )
    bar = bar.replace(
        "  const originOptions =",
        """  const sizeKey = h("div", {class: "size-key"}, "Records",
    [1, 10, 100].map(n => {
      const disc = h("i", {"aria-hidden": "true"});
      const resize = () => { disc.style.width = 2 * markRadius(n) + "px"; };
      compact.addEventListener("change", resize);
      resize();
      return h("span", {}, disc, String(n));
    }));
  const markReading = h("div", { class: "mark-reading" }, sizeKey, "Blue centres show catalogue links. Green rings show rule-based matches.");
  const originOptions =""",
    )
    bar = bar.replace(
        "  const rail = h(",
        """  const sourceKey = h("button", {
    class:"source-key", type:"button", "aria-label":"Place source filters and legend",
    onclick: () => railGroups[0].click(),
  }, glyph("auth"), glyph("ruleLink"), "Place source");
  document.querySelector(".band").prepend(sourceKey);
  const rail = h(""",
    )
    write(
        "shared/filterbar.js",
        'import { markRadius, compact } from "./size.js";\n' + bar,
    )

    timeline = read("shared/timeline.js")
    timeline = timeline.replace(
        "const left = phone ? 44 : 60;", "const left = phone ? 75 : 110;"
    )
    timeline = timeline.replace(
        'ctx.fillText("With place", left + 4, top + 7);',
        'ctx.fillText("With place", 2, base - half / 2);',
    )
    timeline = timeline.replace("left - 6, base", "left - 14, base")
    timeline = timeline.replace(
        "lowerBtn.style.left = `${left + 2}px`;",
        """lowerBtn.style.left = "0px";
    lowerBtn.textContent = phone ? "No place" : "Without place";""",
    )
    timeline = timeline.replace("${hh - bottom - 16}px", "${base + half / 2 - 9}px")
    timeline = timeline.replace(
        'const und = "Undated";',
        'const und = from !== null || to !== null ? "" : "Undated";',
    )
    timeline = timeline.replace(
        "  const element = h(",
        """  const caption = h("p", {class:"time-scope"});
  const element = h(""",
    ).replace(
        '"aria-label": "Timeline" }, plot);',
        '"aria-label": "Timeline" }, caption, plot);',
    )
    timeline = timeline.replace(
        "    const w = plot.clientWidth;",
        """    const w = plot.clientWidth;
    const restricted = from !== null || to !== null;
    const message = restricted ? "All decades. Undated records excluded." : "Records by decade";
    if (caption.textContent !== message) caption.textContent = message;""",
    )
    timeline = timeline.replace(
        "const xr = w - right - (phone ? 50 : 138);",
        "const xr = w - right - (restricted ? 0 : phone ? 50 : 138);",
    )
    timeline = timeline.replace("axisLabels(ctx, w, 3)", "axisLabels(ctx, w, 7)")
    timeline = timeline.replace(
        "lowerBtn.style.left",
        'lowerBtn.setAttribute("aria-label", "Show dated records without a place");\n    lowerBtn.style.left',
    )
    write("shared/timeline.js", timeline)
    write(
        "experiment.css",
        read("experiment.css")
        + "\n"
        + Path(__file__).with_suffix(".css").read_text(encoding="utf-8"),
    )
