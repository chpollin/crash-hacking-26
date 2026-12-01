// Three locally checked source readings in knowledge/relations.md.
export const correspondenceExamples = [
  {
    id: "5b62070b-786b-4059-990e-e6d8429d12b9",
    title: "Brief von Bertha von Suttner an Heinrich Glücksmann",
    source: "https://www.digital.wienbibliothek.at/id/5462175",
    writer: { name: "Bertha von Suttner", gnd: "118620126" },
    recipients: [{ name: "Heinrich Glücksmann", gnd: "116682256" }],
  },
  {
    id: "dd456ab9-da68-488c-bb7f-fa0336c07d5b",
    title: "Briefe an Josef und Josefa Swoboda",
    source: "https://www.digital.wienbibliothek.at/id/5460537",
    writer: { name: "Rudolf Swoboda", gnd: "138583595" },
    recipients: [{ name: "Josef Swoboda", gnd: "1025825330" }, { name: "Josefa Swoboda", gnd: "1025825721" }],
    bundle: true,
  },
  {
    id: "60018105-980f-4e90-88f0-446379536e38",
    title: "Brief an Josef Keck und ... Pierer",
    source: "https://www.digital.wienbibliothek.at/id/5402702",
    writer: { name: "Joseph Anton von Sonnenthal", gnd: "1239070233" },
    recipients: [{ name: "Josef Keck" }, { name: "… Pierer", uncertain: true }],
  },
];
