"""Reuse the English prototype’s source marks and timeline in the pinned pilot."""

from pathlib import Path


def combine(out: Path) -> None:
    def read(name: str, edition: str = "pilot") -> str:
        return (out / edition / name).read_text(encoding="utf-8")

    def write(name: str, text: str) -> None:
        (out / name).write_text(text, encoding="utf-8")

    cube = read("geo/cube.js")
    early = read("geo/cube.js", "early")
    marks = early[early.index("  function mark(") : early.index("  /** Central Europe")]
    marks = marks.replace("function ring(", "function suggestion(")
    cube = (
        cube[: cube.index("  function mark(")]
        + marks
        + cube[cube.index("  function cue(") :]
    )
    cube = cube.replace(
        'ink: token("--ink"),',
        """ink: token("--ink"),
      auth: token("--auth"), rule: token("--rule"), llm: token("--llm"),""",
    )
    # Preserve the pilot's area scale, with room for an outline on a single record.
    cube = cube.replace("const MIN_MARK_AREA = 5;", "const MIN_MARK_AREA = 10;")
    write("geo/cube.js", cube)

    bar = read("shared/filterbar.js").replace("import { fold,", "import { glyph, fold,")
    bar = bar.replace(
        "option(source.label, null,", "option(source.label, glyph(source.glyph),"
    )
    bar = bar.replace(
        "Larger marks show more records.",
        "Larger marks show more records. A blue centre with a green ring combines catalogue links and rule-based matches.",
    )
    write("shared/filterbar.js", bar)

    timeline = read("shared/band.js", "early")
    timeline = timeline.replace("the Without place view", "Explore").replace(
        "Show in Without place", "Show in Explore"
    )
    # Counts of undated records can exceed the largest decade by several times.
    # Keep them out of the decade scale and expose the values on the buttons.
    timeline = (
        timeline[: timeline.index("    const wu =")]
        + """    const nUp = num(data.placedUndated);
    const nDown = num(data.unplacedUndated);
    undUp.textContent = phone ? nUp : `With place ${nUp}`;
    undDown.textContent = phone ? nDown : `Without place ${nDown}`;
    const xr = w - right - (phone ? 50 : 138);
"""
        + timeline[timeline.index("    L = layout") :]
    )
    timeline = (
        timeline[: timeline.index("    // Undated pair:")]
        + "    ctx.globalAlpha = 1;\n"
        + timeline[timeline.index("    const tipUp =") :]
    )
    timeline = timeline.replace(
        "    open = openYear;", "    open = openYear;\n    inspect(next);"
    )
    timeline = timeline.replace(
        "  new ResizeObserver(draw)",
        """  const inspect = attachInspector(plot, canvas, () => L);
  new ResizeObserver(draw)""",
    )
    timeline = 'import { attachInspector } from "./inspect.js";\n' + timeline
    write(
        "shared/inspect.js",
        Path(__file__).with_name("inspect.js").read_text(encoding="utf-8"),
    )
    timeline = timeline.replace('"On the map"', '"With place"').replace(
        '"Earlier"', '"Before 1400"'
    )
    timeline = timeline.replace(
        "const maxTop = Math.max(1, ...data.placed.map(sum));",
        "const maxTop = Math.max(1, ...data.placed.map(sum), ...data.unplaced);",
    )
    timeline = timeline.replace(
        "const maxBot = Math.max(1, ...data.unplaced);", "const maxBot = maxTop;"
    )
    timeline = timeline.replace("[xu, xu + wu]", "[xr, w - right]")
    write("shared/timeline.js", timeline)
    css = read("shared/app.css", "early")
    write(
        "shared/timeline.css",
        css[css.index("  /* Time band.") : css.index("  /* Drawer: a head")],
    )
    page = (out / "index.html").read_text(encoding="utf-8")
    write(
        "index.html",
        page.replace(
            "</head>", '<link rel="stylesheet" href="shared/timeline.css"></head>'
        ),
    )

    app = read("shared/app.js")
    app = 'import { createBand as createTimeline } from "./timeline.js";\n' + app
    app = app.replace(
        "  const band = createBand(",
        """  const timeline = createTimeline({
    domain, onChange: (from, to) => store.set({ from, to }), onPart: choosePart,
  });
  stageWrap.after(timeline.element);
  const band = createBand(""",
    )
    app = app.replace(
        "    band.update(v.band,",
        """    timeline.element.hidden = state.view === "explore";
    if (!timeline.element.hidden) {
      timeline.update(v.band, state, state.openDecade ?? state.year ?? null);
    }
    band.update(v.band,""",
    )
    write("shared/app.js", app)
