# Place roles in the Albertina OPEN records

The S3 workspace contains 8,948 rule-proposed place statements for 8,815 of 137,747 Albertina objects. Every statement has role `unknown`, so none qualifies for an explicit-role map. In the corresponding raw ProvidedCHO records, the populated fields include title and creator, while spatial, currentLocation, coverage and description have no populated values. Titles and creator biographies answer different geographical questions.

## Sample and review candidates

Take the 500 lowest SHA-256 digests of the UTF-8 Kulturpool UUIDs in `data/samples/S3/albertina__2026-07-13T14-03-47Z.jsonl.gz`. Match their IDs against the Albertina detail shards referenced in S3 build `3d8a330607a84fb572449d00`. Of the 500 records, 34 already have a workspace place statement. A case-insensitive whole-word search of the titles for Wien, Paris, Rom, Venedig, Dresden, Neapel, Berlin, London, Graz or Salzburg found 35 records. These counts describe overlapping screens. The following cases were selected to show differences in role and geographic precision. The short list of city names measures neither recall nor collection-wide coverage.

| Kulturpool UUID | Verbatim raw passage | Workspace place | Reading for review |
|---|---|---|---|
| d4df24a1-c8a9-4966-a38a-c4e31ed0eea3 | “Wien, von der Spinnerin am Kreuz aus gesehen” | Wien, unknown | Vienna is the depicted city. Spinnerin am Kreuz marks the viewpoint. Preserve both roles. |
| fff3783b-fcf9-4df0-a8f1-ae340d0f6c90 | “Beschrifteter Grundriss vom Marsfeld in Paris” | Paris, unknown | The plan represents the Marsfeld. Paris locates that feature at city precision. |
| 92b18c99-9dac-44a7-b14b-1f9408c85ad6 | “Blick auf S. Stefano Rotondo bei Rom” | Empty | Candidate depicted site. Retain the source qualifier “bei Rom” until the site identity is checked. |
| d2f4d769-c59d-4cd8-a4e4-d525b5456555 | “Karte der Umgebung von Neapel” | Empty | The map covers the area around Naples. A point at the city centre would misstate the extent. |
| d3fe59b8-1ad7-4c10-9296-932bf77f60f3 | “Wien, Krieau, Trabrennanlage, Wettbewerbsprojekt” | Wien, unknown | A design for an intended project site. The title alone leaves construction history open. |
| b35b0c5f-2834-427e-b5d2-95f016bb3a3c | “Antwortschreiben von Eva und Valentin Rosenfeld, Wien XIII., Wattmanngasse 11” | Wien, unknown | Address associated with correspondents. Origin, destination and place of writing remain unresolved. |
| 7cfb77b4-0d3f-4c82-9a7e-03b08aa669f1 | “Unbestimmt, Rom (?), Palast” | Empty | The catalogue itself questions the identification. Preserve that uncertainty. |
| b9e5d0f2-ef08-467d-aeb6-9457ad85a197 | “Augsburg 1497 oder 1498 - 1543 London” | Empty | The passage belongs to Holbein's creator.biographicalInformation. It concerns a person's life. |

All quoted passages except the final one are from aggregatedCHO.title. Candidate roles are readings proposed for human review. The highest-priority cases are explicit views and plans with a named subject. Accepting one requires a reviewed role, an authority identity for the intended feature or locality, and geographic precision appropriate to the source. Institution addresses have no evidentiary role in these assignments.

Source metadata from Kulturpool (CC0) and Albertina.
