"""
Daily UK law and policy feed collector.

Reads official sources, keeps recent items that match keywords.txt, drops
those in exclude.txt, and writes the rest to feeds/latest.csv. New rows are also
added to feeds/archive.csv. README.md explains it in plain English.
It uses only what comes with Python, so there is nothing to install.
"""

import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# SETTINGS: the parts you might want to change
# ---------------------------------------------------------------------------

# How many days to look back. 3 means today plus the previous 3 days.
DAYS_BACK = 3

# GOV.UK departments: "name in the CSV": "end of its GOV.UK web address".
# Example: gov.uk/government/organisations/home-office  ->  "home-office"
GOVUK_DEPARTMENTS = {
    "Home Office": "home-office",
    "Department for Transport": "department-for-transport",
    "Ministry of Justice": "ministry-of-justice",
    "Department for Education": "department-for-education",
    "Department of Health and Social Care": "department-of-health-and-social-care",
    "Department for Science, Innovation and Technology":
        "department-for-science-innovation-and-technology",
    "Cabinet Office": "cabinet-office",
    "Security Industry Authority": "security-industry-authority",
}

# ---------------------------------------------------------------------------
# You shouldn't need to change anything below here
# ---------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent
KEYWORDS_FILE = HERE / "keywords.txt"
EXCLUDE_FILE = HERE / "exclude.txt"
OUTPUT_FILE = HERE / "feeds" / "latest.csv"
ARCHIVE_FILE = HERE / "feeds" / "archive.csv"
COLUMNS = ["date", "publisher", "title", "url", "type"]
UK_TIME = ZoneInfo("Europe/London")
MAX_PAGES = 30  # safety stop, far more than a few days ever needs

ATOM = "{http://www.w3.org/2005/Atom}"
LEG = "{http://www.legislation.gov.uk/namespaces/metadata}"
BILL_PAGE = "https://bills.parliament.uk/bills/"

# Housekeeping steps that Parliament lists among a bill's real stages
PROCEDURAL_STAGE = re.compile(r"\b(motion|resolution|bill reintroduced)\b", re.I)


# ----- Small helpers -------------------------------------------------------

def download(url):
    """Fetch a web address. Try 3 times if the site is busy or drops out."""
    request = urllib.request.Request(
        url, headers={"User-Agent": "uk-policy-feed-collector/1.0"})
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return reply.read()
        except urllib.error.HTTPError as error:
            temporary = error.code == 429 or error.code >= 500
            if not temporary or attempt == 3:
                raise
        except OSError:
            if attempt == 3:
                raise
        time.sleep(5 * attempt)


def tidy(text):
    """Collapse line breaks and repeated spaces."""
    return " ".join((text or "").split())


def uk_date(timestamp):
    """Turn a UTC timestamp such as 2026-12-21T13:04:29Z into a UK date."""
    moment = datetime.fromisoformat(timestamp[:19]).replace(tzinfo=timezone.utc)
    return moment.astimezone(UK_TIME).date()


# ----- Step 1: fetch from each source --------------------------------------
# Each function reads newest first and stops once it passes the cut-off date.
# "search_text" is what the keywords are checked against.

def fetch_govuk(publisher, slug, cutoff):
    items = []
    for page in range(MAX_PAGES):
        query = urllib.parse.urlencode({
            "filter_organisations": slug,
            "order": "-public_timestamp",
            "count": 100,
            "start": page * 100,
            "fields": "title,link,public_timestamp,description,"
                      "content_store_document_type",
        })
        results = json.loads(
            download(f"https://www.gov.uk/api/search.json?{query}"))["results"]
        for result in results:
            title = tidy(result["title"])
            kind = result.get("content_store_document_type") or "page"
            items.append({
                "date": uk_date(result["public_timestamp"]),
                "publisher": publisher,
                "title": title,
                "url": urllib.parse.urljoin("https://www.gov.uk", result["link"]),
                "type": kind.replace("_", " ").capitalize(),
                "search_text": f"{title} {result.get('description') or ''}",
            })
        if not results or items[-1]["date"] < cutoff:
            return items
    raise RuntimeError("too many pages, dates may have stopped working")


def fetch_legislation(publisher, feed, cutoff):
    items = []
    for page in range(1, MAX_PAGES + 1):
        address = f"https://www.legislation.gov.uk/new/{feed}?page={page}"
        entries = ET.fromstring(download(address)).findall(ATOM + "entry")
        for entry in entries:
            title = tidy("".join(entry.find(ATOM + "title").itertext()))
            link = next(l.get("href") for l in entry.findall(ATOM + "link")
                        if l.get("rel") is None)
            link = link.replace("http://", "https://", 1)
            kind = entry.find(LEG + "DocumentMainType").get("Value")
            kind = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", kind)
            kind = kind.replace("United Kingdom", "UK")
            if title.lower() == "correction slip":
                # Say which law is being corrected, e.g. UKSI 2026/1227
                law, year, number = urllib.parse.urlparse(link).path.split("/")[1:4]
                title = f"Correction Slip: {law.upper()} {year}/{number}"
                kind += " correction"
            subjects = [c.get("term") for c in entry.findall(ATOM + "category")]
            summary = entry.find(ATOM + "summary")
            summary = "" if summary is None else "".join(summary.itertext())
            items.append({
                "date": uk_date(entry.findtext(ATOM + "published")),
                "publisher": publisher,
                "title": title,
                "url": link,
                "type": kind,
                "search_text": " | ".join([title, *subjects, summary]),
            })
        if not entries or items[-1]["date"] < cutoff:
            return items
    raise RuntimeError("too many pages, dates may have stopped working")


def stage_reached(stages, today):
    """
    Describe the latest stage that has actually happened.

    Parliament's own "current stage" is often the next one, so this uses sitting
    dates instead. Only dates before today count, because a sitting listed for
    today may not have happened yet.
    """
    reached = []
    for stage in stages:
        if PROCEDURAL_STAGE.search(stage["description"]):
            continue
        dates = [datetime.fromisoformat(sitting["date"][:19]).date()
                 for sitting in stage["stageSittings"] or [] if sitting["date"]]
        past = [date for date in dates if date < today]
        if past:
            reached.append((max(past), stage["sortOrder"], stage))
    if not reached:
        return "Bill stage: none recorded yet"
    date, _, stage = max(reached, key=lambda entry: entry[:2])
    name = stage["description"]
    for short, full in (("1st reading", "First Reading"), ("2nd reading", "Second Reading"),
                        ("3rd reading", "Third Reading"), (" stage", " Stage")):
        name = name.replace(short, full)
    # Royal Assent belongs to neither House, which the API calls "Unassigned"
    house = "" if stage["house"] == "Unassigned" else stage["house"] + " "
    return f"Bill stage: {house}{name}, {date.day} {date:%b %Y}"


def fetch_bills(publisher, _, cutoff):
    api = "https://bills-api.parliament.uk/api/v1/Bills"
    today = datetime.now(UK_TIME).date()
    items = []
    for page in range(MAX_PAGES):
        bills = json.loads(download(
            f"{api}?SortOrder=DateUpdatedDescending&Skip={page * 50}&Take=50"))["items"]
        for bill in bills:
            title = tidy(bill["shortTitle"])
            date = datetime.fromisoformat(bill["lastUpdate"][:19]).date()
            search_text, kind = title, "Bill"
            if date >= cutoff:
                # The list lacks the long title and past stages, so look them up
                detail = json.loads(download(f"{api}/{bill['billId']}"))
                search_text += f" | {detail.get('longTitle') or ''}"
                stages = json.loads(
                    download(f"{api}/{bill['billId']}/Stages?Take=100"))["items"]
                kind = stage_reached(stages, today)
            items.append({
                "date": date,
                "publisher": publisher,
                "title": title,
                "url": f"{BILL_PAGE}{bill['billId']}",
                "type": kind,
                "search_text": search_text,
            })
        if not bills or items[-1]["date"] < cutoff:
            return items
    raise RuntimeError("too many pages, dates may have stopped working")


SOURCES = [(name, fetch_govuk, slug) for name, slug in GOVUK_DEPARTMENTS.items()]
SOURCES += [
    ("legislation.gov.uk", fetch_legislation, "data.feed"),
    ("legislation.gov.uk (drafts)", fetch_legislation, "draft/data.feed"),
    ("UK Parliament", fetch_bills, None),
]


# ----- Step 2: keywords and exclusions -------------------------------------

def simplify(text):
    """Ignore capitals, hyphens and curly apostrophes when comparing."""
    text = text.lower().replace("\u2019", "'")
    return tidy(re.sub(r"[-\u2010-\u2015]", " ", text))


def load_phrases(file):
    """Read keywords.txt or exclude.txt and turn each line into a search pattern."""
    phrases = []
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            pattern = re.escape(simplify(line)).replace(r"\*", r"\w*")
            phrases.append((line, re.compile(rf"(?<!\w){pattern}(?!\w)")))
    return phrases


def find_matches(text, phrases):
    text = simplify(text)
    return [phrase for phrase, pattern in phrases if pattern.search(text)]


# ----- Step 3: remove duplicates -------------------------------------------

def remove_duplicates(items):
    """Keep one row per web address and list every publisher on it."""
    unique = {}
    for item in items:
        key = item["url"].rstrip("/").lower()
        if key not in unique:
            unique[key] = dict(item)
        elif item["publisher"] not in unique[key]["publisher"].split("; "):
            unique[key]["publisher"] += "; " + item["publisher"]
    return sorted(unique.values(),
                  key=lambda i: (-i["date"].toordinal(), i["publisher"], i["title"]))


# ----- Step 4: write the results -------------------------------------------

def write_rows(file, items, header):
    writer = csv.DictWriter(file, COLUMNS, extrasaction="ignore", lineterminator="\n")
    if header:
        writer.writeheader()
    writer.writerows(items)


def write_csv(items):
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:
        write_rows(file, items, header=True)


def archive_key(row):
    """
    What makes a row "the same" as one already in the archive.

    Pages and laws: same address and date, so a later update is a new row.
    Bills: same address and stage, so admin edits don't add rows.
    """
    url = row["url"].rstrip("/").lower()
    return (url, row["type"] if url.startswith(BILL_PAGE) else str(row["date"]))


def update_archive(items):
    """Add unseen rows to the end of the archive. Never alter existing rows."""
    existing = ""
    if ARCHIVE_FILE.exists():
        existing = ARCHIVE_FILE.read_text(encoding="utf-8-sig")
    seen = {archive_key(row) for row in csv.DictReader(existing.splitlines())}
    new = [item for item in reversed(items) if archive_key(item) not in seen]
    with open(ARCHIVE_FILE, "a", newline="", encoding="utf-8") as file:
        if existing and not existing.endswith("\n"):
            file.write("\n")
        write_rows(file, new, header=not existing)
    return len(new)


def write_report(counts, items, excluded, archived, cutoff):
    """Show what happened, on screen and on the GitHub run page."""
    lines = [f"## Items dated {cutoff} or later", "",
             "| Source | Fetched | Recent | Matched | Status |",
             "|---|---|---|---|---|"]
    lines += [f"| {' | '.join(str(cell) for cell in row)} |" for row in counts]
    lines += ["", f"**{len(items)} rows after exclusions and removing duplicates. "
              f"{archived} new in the archive.**", "",
              "| Date | Title | Keywords that matched |", "|---|---|---|"]
    for item in items:
        title = item["title"].replace("|", "/")
        lines.append(f"| {item['date']} | {title} | {', '.join(item['matched'])} |")
    if excluded:
        lines += ["", f"**{len(excluded)} rows dropped by exclude.txt**", "",
                  "| Date | Title | Phrases that dropped it |", "|---|---|---|"]
    for item in excluded:
        title = item["title"].replace("|", "/")
        lines.append(f"| {item['date']} | {title} | {', '.join(item['dropped_by'])} |")
    report = "\n".join(lines) + "\n"
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(report)


# ----- Run everything ------------------------------------------------------

def main():
    days_back = int(os.environ.get("DAYS_BACK") or DAYS_BACK)
    cutoff = datetime.now(UK_TIME).date() - timedelta(days=days_back)
    keywords = load_phrases(KEYWORDS_FILE)
    if not keywords:
        sys.exit("keywords.txt has no keywords in it, so nothing could match.")
    exclusions = load_phrases(EXCLUDE_FILE) if EXCLUDE_FILE.exists() else []
    matched, counts, failed = [], [], []

    for name, fetch, setting in SOURCES:
        try:
            fetched = fetch(name, setting, cutoff)
            if not fetched:
                raise RuntimeError("the source returned nothing at all")
        except Exception as error:  # one broken source must not stop the rest
            problem = tidy(f"{type(error).__name__}: {error}").replace("|", "/")
            failed.append(name)
            counts.append((name, "-", "-", "-", f"FAILED: {problem}"))
            continue
        recent = [item for item in fetched if item["date"] >= cutoff]
        for item in recent:
            item["matched"] = find_matches(item["search_text"], keywords)
        hits = [item for item in recent if item["matched"]]
        matched += hits
        counts.append((name, len(fetched), len(recent), len(hits), "OK"))

    for item in matched:
        item["dropped_by"] = find_matches(item["title"], exclusions)
    items = remove_duplicates([i for i in matched if not i["dropped_by"]])
    excluded = remove_duplicates([i for i in matched if i["dropped_by"]])

    archived = 0
    if len(failed) < len(SOURCES):
        write_csv(items)
        archived = update_archive(items)
    write_report(counts, items, excluded, archived, cutoff)

    if len(failed) == len(SOURCES):
        sys.exit("Every source failed, so both CSV files were left as they were.")
    if failed:
        sys.exit("The CSV files were updated, but these sources are missing "
                 "from this run: " + ", ".join(failed))


if __name__ == "__main__":
    main()
