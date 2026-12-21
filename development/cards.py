"""Adapt the pilot's record rows for comparison without changing record selection."""

from pathlib import Path


def install(out: Path) -> None:
    """Expose the pilot's existing place, source and rights fields before expansion."""
    panel = out / "shared/panel.js"
    code = panel.read_text(encoding="utf-8")
    start = code.index("function evidence(rec,")
    end = code.index("/** Results include", start)
    evidence = code[start:end]
    fields = evidence[
        evidence.index("  const pl =") : evidence.index("  const dates =")
    ]
    links = evidence[evidence.index("    provider ?") :]
    place = evidence[
        evidence.index(
            '    h(\n      "p",\n      { class: "rec-place"'
        ) : evidence.index("    placementEvidence(rec, places),")
    ]
    details = evidence[
        evidence.index("  const dates =") : evidence.index("  const location =")
    ]
    # Use the same renderers for evidence and previews as the pinned release.
    code = (
        code[:start]
        + f"""function summary(rec, places, title) {{
{fields}  return h("div", {{ class: "rec-summary" }},
    modelRecord ? null :
{place}{links}
function evidence(rec, places, date) {{
  const k = placementIndex(rec.placement);
  const modelRecord = Array.isArray(rec.modelEvidence);
{details}  return h("div", {{ class: "rec-body" }},
    dates, objectTypeEvidence(rec),
    modelRecord ? modelEvidence(rec.modelEvidence, places) : placementEvidence(rec, places),
  );
}}

"""
        + code[end:]
    )
    code = code.replace(
        "evidence(rec, places, title, date !==", "evidence(rec, places, date !=="
    )
    code = code.replace(
        "  item.append(body);", "  item.append(summary(rec, places, title), body);"
    )
    code = code.replace(
        '    icon("chevron"),',
        """    h("span", { class: "rec-explain", text: selected ? "Hide evidence" : "Show evidence" }),
    icon("chevron"),""",
    )
    panel.write_text(code, encoding="utf-8")
    with (out / "experiment.css").open("a", encoding="utf-8") as stylesheet:
        stylesheet.write(
            "\n" + Path(__file__).with_suffix(".css").read_text(encoding="utf-8")
        )
