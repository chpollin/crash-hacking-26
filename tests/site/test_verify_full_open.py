"""Verify that the coverage marker requires matching IDs in every export layer."""

import io
import json
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "site"))
import verify_full_open as full_open

UID = "4c21536a-c247-4c8a-a58b-443deeaa4d14"


@pytest.mark.parametrize("provider_index", [0, -1])
def test_scope_requires_valid_type_membership(
    tmp_path_factory: pytest.TempPathFactory, provider_index: int
) -> None:
    directory = tmp_path_factory.mktemp("open")
    archive_path = directory / "export.tar.gz"
    archive_record = {
        "kp_id": UID,
        "content": {
            "dataProvider": "Test Provider",
            "edmRights": "https://creativecommons.org/publicdomain/zero/1.0/",
        },
    }
    data = (json.dumps(archive_record) + "\n").encode()
    with tarfile.open(archive_path, "w:gz") as archive:
        member = tarfile.TarInfo("test.jsonl")
        member.size = len(data)
        archive.addfile(member, io.BytesIO(data))

    graph_path = directory / "record.jsonld"
    graph_path.write_text(
        json.dumps(
            {
                "@type": "schema:CreativeWork",
                "schema:identifier": UID,
                "schema:provider": "kp:collection/test-provider",
            }
        ),
        encoding="utf-8",
    )
    index = directory / "bins.json"
    original = json.dumps(
        {
            "bins": [],
            "meta": {
                "records": 1,
                "providers": {"test-provider": {"records": 1}},
                "providerOrder": ["test-provider"],
                "composition": {"neither": 1},
                "exploreRecords": {"test-provider": "leaves.json"},
                "objectTypes": "types.json",
            },
        }
    )
    index.write_text(original, encoding="utf-8")
    (directory / "leaves.json").write_text(
        json.dumps(
            {
                "records": [
                    {
                        "id": UID,
                        "provider": "test-provider",
                        "placement": None,
                        "y": None,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (directory / "types.json").write_text(
        json.dumps({"rows": [[UID, provider_index]]}), encoding="utf-8"
    )
    if provider_index < 0:
        with pytest.raises(full_open.site.Refused, match="invalid provider index"):
            full_open.verify(archive_path, graph_path, directory, mark=True)
        assert index.read_text(encoding="utf-8") == original
    else:
        assert (
            full_open.verify(archive_path, graph_path, directory, mark=True)["records"]
            == 1
        )
        assert json.loads(index.read_bytes())["meta"]["coverageScope"] == "full-open"
