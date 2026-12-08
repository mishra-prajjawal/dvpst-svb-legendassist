"""Reproduce the pinned pilot registry and plan bounded discovery without provider calls."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, UUID, uuid5
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/corpus-pilot.json"
SOURCE_HINTS = ROOT / "data/corpus-source-hints.json"
ROR_ID = re.compile(r"https://ror\.org/0[a-z0-9]{8}\Z")
HOST = re.compile(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z][a-z0-9-]*[a-z0-9]\Z")
SEARCH_MICROUSD = 4_000
CHUNK = 65_536
QUERY = {
    "en": ("registrar degree completion letter provisional certificate", "master admissions degree certificate application documents"),
    "es": ("certificado de finalización de estudios constancia de título en trámite", "admisión a maestría documentos título de grado"),
    "pt": ("declaração de conclusão graduação diploma provisório", "ingresso mestrado documentos diploma graduação"),
    "de": ("Studienabschluss Abschlussbestätigung vorläufiges Zeugnis", "Master Bewerbung Unterlagen Bachelorabschluss"),
    "ja": ("大学 卒業証明書 交付 卒業確定", "修士課程 出願書類 卒業証明書"),
    "ko": ("대학 졸업증명서 학위 증명 발급", "석사과정 입학 지원서류 학위 증명서"),
    "nl": ("afstudeerverklaring afgifte bachelor diploma", "master toelating documenten afstudeerverklaring diploma"),
}


def iter_records(stream):
    """Decode one record at a time from the verified JSON array."""
    decoder = json.JSONDecoder()
    if stream.read(1) != "[":
        raise ValueError("Expected ROR JSON array")
    pending = ""
    delimiter = False
    while chunk := stream.read(CHUNK):
        pending += chunk
        while pending := pending.lstrip():
            if delimiter:
                if pending[0] == "]":
                    if pending[1:].strip() or stream.read(1).strip():
                        raise ValueError("Unexpected text after ROR records")
                    return
                if pending[0] != ",":
                    raise ValueError("Invalid ROR record separator")
                pending = pending[1:]
                delimiter = False
                continue
            try:
                record, offset = decoder.raw_decode(pending)
            except json.JSONDecodeError:
                if len(pending) > 8 * CHUNK:
                    raise ValueError("ROR record exceeded stream bound") from None
                break
            if not isinstance(record, dict):
                raise ValueError("Invalid ROR record")
            yield record
            pending = pending[offset:]
            delimiter = True
    raise ValueError("Incomplete ROR registry array")


def project(record: dict) -> dict:
    if record["status"] != "active" or "education" not in record["types"]:
        raise ValueError(f"Pilot institution is not active education: {record['id']}")
    name, = (item["value"] for item in record["names"] if "ror_display" in item["types"])
    locations = record["locations"]
    location = locations[0]["geonames_details"]
    websites = sorted({urlsplit(link["value"]).hostname for link in record["links"]
                       if link["type"] == "website" and urlsplit(link["value"]).hostname})
    aliases = sorted({item["value"] for item in record["names"]
                      if item["value"].casefold() != name.casefold() and 1 <= len(item["value"]) <= 200})
    return {"name": name, "country": location["country_code"], "city": location["name"],
            "continent": location["continent_code"], "aliases": aliases, "website_hosts": websites}


def from_dump(archive: Path, release: dict, selected: set[str]) -> dict:
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != release["sha256"]:
            raise ValueError("ROR ZIP checksum mismatch")
        stream.seek(0)
        with ZipFile(stream) as zf, zf.open(release["json_filename"]) as raw, io.TextIOWrapper(raw, encoding="utf-8") as text:
            found = {entry["id"]: project(entry) for entry in iter_records(text) if entry.get("id") in selected}
    if found.keys() != selected:
        raise ValueError("Pinned ROR release is missing a selected organization")
    return found


def load_fixture() -> dict:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    organizations = fixture["organizations"]
    if len(organizations) != 25 or len({item["ror"] for item in organizations}) != 25:
        raise ValueError("Corpus pilot requires 25 distinct ROR identities")
    for item in organizations:
        if not ROR_ID.fullmatch(item["ror"]):
            raise ValueError("Invalid ROR identifier")
        if item.get("institution_id"):
            UUID(item["institution_id"])
        if not item["languages"] or len(set(item["languages"])) != len(item["languages"]) or any(
            locale not in QUERY for locale in item["languages"]
        ):
            raise ValueError("Invalid discovery languages")
        if not item["registry"]["website_hosts"] or any(not HOST.fullmatch(host) for host in item["registry"]["website_hosts"]):
            raise ValueError("Invalid registry website host")
    return fixture


def institution_id(item: dict) -> str:
    return item.get("institution_id") or str(uuid5(NAMESPACE_URL, item["ror"]))


def source_hints(organizations: list[dict]) -> dict:
    known = {item["ror"] for item in organizations}
    sources = json.loads(SOURCE_HINTS.read_text(encoding="utf-8"))["sources"]
    hints = {}
    for source in sources:
        url = urlsplit(source["url"])
        if (source["ror"] not in known or source["role"] not in {"issuer", "recipient"}
                or url.scheme != "https" or not url.hostname or url.netloc != url.hostname
                or not HOST.fullmatch(url.hostname) or not url.path.startswith("/")):
            raise ValueError("Invalid reviewed discovery source")
        hints.setdefault((source["ror"], source["role"]), set()).add(url.hostname)
    return hints


def search_plan(organizations: list[dict]) -> dict:
    tasks = []
    reviewed = source_hints(organizations)
    for item in organizations:
        public = item["registry"]
        for language in item["languages"]:
            for role, phrase in zip(("issuer", "recipient"), QUERY[language], strict=True):
                hosts = sorted(set(public["website_hosts"]) | reviewed.get((item["ror"], role), set()))
                if len(hosts) > 5:
                    raise ValueError("Discovery domain window exceeds the approved bound")
                tasks.append({
                    "task_id": str(uuid5(NAMESPACE_URL, f"{item['ror']}:{role}:{language}")),
                    "institution_id": institution_id(item), "ror": item["ror"], "role": role,
                    "language": language, "query": f"{public['name']} {phrase}",
                    "domain_hints": hosts, "status": "planned",
                })
    return {"institutions": len(organizations), "tasks": tasks, "provider_calls": 0,
            "estimated_search_microusd": len(tasks) * SEARCH_MICROUSD}


def write_sql(fixture: dict) -> None:
    def quote(value: str) -> str:
        return "'" + value.replace("'", "''") + "'"

    creates = []
    aliases = []
    for item in fixture["organizations"]:
        registry = item["registry"]
        creates.append("(" + ",".join(map(quote, (
            institution_id(item), item["ror"], registry["name"], registry["country"], registry["city"],
        ))) + f",{int(fixture['release']['registry_version'])})")
        aliases.extend(f"({quote(item['ror'])},{quote(name)})" for name in registry["aliases"])
    print("BEGIN;\nSET LOCAL ROLE credevia_migrate;\nSET LOCAL search_path=credevia,pg_catalog;"
          "\nSET LOCAL standard_conforming_strings=on;")
    print("INSERT INTO institutions(id,ror_id,display_name,country,city,registry_version) VALUES\n"
          + ",\n".join(creates) + "\nON CONFLICT (id) DO UPDATE SET ror_id=excluded.ror_id,"
          "display_name=excluded.display_name,country=excluded.country,city=excluded.city,"
          "registry_version=excluded.registry_version\nWHERE institutions.registry_version<excluded.registry_version;")
    if aliases:
        print("INSERT INTO institution_aliases(institution_id,display_name)\n"
              "SELECT i.id,a.label FROM institutions i JOIN (VALUES\n" + ",\n".join(aliases)
              + "\n) AS a(ror,label) ON i.ror_id=a.ror ON CONFLICT DO NOTHING;")
    tasks = search_plan(fixture["organizations"])["tasks"]
    rows = []
    for task in tasks:
        fields = ",".join(quote(task[column]) for column in ("task_id", "ror", "role", "language", "query"))
        hints = ",".join(quote(host) for host in task["domain_hints"])
        rows.append(f"({fields},ARRAY[{hints}])")
    print("INSERT INTO corpus_discovery(id,institution_id,role,language,query,domain_hints)\n"
          "SELECT t.task_id::uuid,i.id,t.role,t.language,t.query,t.hosts FROM institutions i JOIN (VALUES\n"
          + ",\n".join(rows)
          + "\n) AS t(task_id,ror,role,language,query,hosts) ON i.ror_id=t.ror\n"
          "ON CONFLICT (id) DO UPDATE SET query=excluded.query,domain_hints=excluded.domain_hints\n"
          "WHERE corpus_discovery.status='planned';")
    print("COMMIT;")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "sql", "verify-dump"))
    parser.add_argument("archive", type=Path, nargs="?")
    args = parser.parse_args()
    if (args.command == "verify-dump") != (args.archive is not None):
        parser.error("Supply the pinned archive for verify-dump")
    fixture = load_fixture()
    if args.command == "sql":
        write_sql(fixture)
    elif args.command == "plan":
        print(json.dumps(search_plan(fixture["organizations"]), ensure_ascii=False, indent=2))
    else:
        expected = {item["ror"]: item["registry"] for item in fixture["organizations"]}
        if from_dump(args.archive, fixture["release"], set(expected)) != expected:
            raise ValueError("The checked-in pilot does not match the pinned ROR records")
        print(f"Verified {len(expected)} organizations against ROR {fixture['release']['version']}")


if __name__ == "__main__":
    main()
