"""Refresh one non-personal schedule projection and its HTTP validators."""
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .archive import import_day
from .schedule import STATION, source_url

PARSER_VERSION = 2


def refresh(db, day):
    url = source_url(day)
    key = (STATION, str(day), url, PARSER_VERSION)
    headers = {"Accept":"application/json", "User-Agent":"SlantIndex/0.1"}
    previous = db.execute("""SELECT etag,last_modified FROM retrieval
        WHERE station=? AND day=? AND source_url=? AND parser_version=?""", key).fetchone()
    if previous:
        if previous["etag"]:
            headers["If-None-Match"] = previous["etag"]
        if previous["last_modified"]:
            headers["If-Modified-Since"] = previous["last_modified"]
    try:
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            if response.status != 200:
                raise ValueError(f"Expected a complete schedule response, received HTTP {response.status}")
            body = response.read()
            metadata = (PARSER_VERSION, response.status, response.headers.get("ETag"),
                        response.headers.get("Last-Modified"))
    except HTTPError as error:
        if error.code != 304 or len(headers) == 2:
            raise
        with db:
            db.execute("""UPDATE retrieval SET http_status=304,checked_at=?
                WHERE station=? AND day=? AND source_url=? AND parser_version=?""",
                       (datetime.now(timezone.utc).isoformat(), *key))
        return
    import_day(db, day, body, url, metadata=metadata)
