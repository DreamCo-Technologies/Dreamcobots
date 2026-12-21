"""Authorized JSON and iCalendar import adapters for Buddy opportunity feeds.

These parsers perform no network requests. Callers must fetch feeds only through
an authorized source connector and retain the original feed URL as provenance.
"""
from __future__ import annotations
import hashlib, json, re
from datetime import datetime, timezone
from typing import Any
from .catalog import Opportunity, normalize_opportunity

def _unfold_ics(text: str) -> list[str]:
    lines=[]
    for line in text.replace("\r\n","\n").replace("\r","\n").split("\n"):
        if line.startswith((" ","\t")) and lines:
            lines[-1]+=line[1:]
        elif line:
            lines.append(line)
    return lines

def _ics_value(lines: list[str], key: str) -> str:
    prefix=key.upper()+":"
    for line in lines:
        if line.upper().startswith(prefix):
            return line[len(prefix):].strip()
        if line.upper().startswith(key.upper()+";") and ":" in line:
            name,value=line.split(":",1)
            if name.split(";",1)[0].upper()==key.upper():
                return value.strip()
    return ""

def _ics_datetime(value: str) -> str:
    value=value.strip()
    if not re.fullmatch(r"\d{8}T\d{6}Z",value):
        raise ValueError("iCalendar event timestamps must be UTC with a trailing Z")
    parsed=datetime.strptime(value,"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return parsed.isoformat()

def parse_ics_calendar(content: str | bytes, *, source_name: str, source_url: str,
                       state_code: str = "") -> list[Opportunity]:
    """Parse VEVENT records; reject floating/local timestamps rather than guessing zones."""
    if isinstance(content,bytes):
        content=content.decode("utf-8-sig")
    if not isinstance(content,str) or len(content.encode("utf-8"))>5*1024*1024:
        raise ValueError("calendar must be UTF-8 text no larger than 5 MiB")
    lines=_unfold_ics(content)
    output=[]
    current=None
    for line in lines:
        upper=line.upper()
        if upper=="BEGIN:VEVENT":
            if current is not None:
                raise ValueError("nested VEVENT is invalid")
            current=[]
        elif upper=="END:VEVENT":
            if current is None:
                raise ValueError("END:VEVENT without BEGIN:VEVENT")
            title=_ics_value(current,"SUMMARY")
            uid=_ics_value(current,"UID")
            event_url=_ics_value(current,"URL") or source_url
            if title:
                starts=_ics_datetime(_ics_value(current,"DTSTART"))
                end_value=_ics_value(current,"DTEND")
                ends=_ics_datetime(end_value) if end_value else ""
                status=_ics_value(current,"STATUS").lower()
                identity=uid or hashlib.sha256((source_url+"|"+title+"|"+starts).encode()).hexdigest()
                output.append(normalize_opportunity({
                    "opportunity_id":identity,"dedupe_key":"ics:"+identity,"kind":"event",
                    "title":title,"source_name":source_name,"source_url":event_url,
                    "location":_ics_value(current,"LOCATION"),"state_code":state_code,
                    "starts_at":starts,"ends_at":ends,"status":"cancelled" if status=="cancelled" else "discovered",
                    "retrieved_at":datetime.now(timezone.utc).isoformat(),
                    "metadata":{"feed_url":source_url,"provider_uid":uid,"format":"ics"}
                }))
            current=None
        elif current is not None:
            current.append(line)
    if current is not None:
        raise ValueError("unterminated VEVENT")
    return output

def parse_json_opportunity_feed(payload: dict[str, Any], *, source_name: str,
                                source_url: str, kind: str,
                                state_code: str = "") -> list[Opportunity]:
    """Map a documented/authorized JSON feed into the canonical opportunity model."""
    if not isinstance(payload,dict):
        raise ValueError("JSON feed must be an object")
    items=payload.get("items")
    if not isinstance(items,list):
        raise ValueError("JSON feed must contain an items list")
    output=[]
    for index,item in enumerate(items):
        if not isinstance(item,dict):
            continue
        mapped={
            "opportunity_id":item.get("id") or item.get("uid") or "",
            "kind":kind,"title":item.get("title") or item.get("name"),
            "source_name":source_name,"source_url":item.get("url") or item.get("link") or source_url,
            "summary":item.get("summary") or item.get("description") or "",
            "location":item.get("location") or "",
            "state_code":item.get("state_code") or state_code,
            "starts_at":item.get("starts_at") or item.get("start") or "",
            "ends_at":item.get("ends_at") or item.get("end") or "",
            "closes_at":item.get("closes_at") or "",
            "price_cents":item.get("price_cents"),
            "currency":item.get("currency") or "USD",
            "status":item.get("status") or "discovered",
            "retrieved_at":item.get("retrieved_at") or datetime.now(timezone.utc).isoformat(),
            "source_record_id":str(item.get("id") or item.get("uid") or index),
            "dedupe_key":"feed:"+str(item.get("id") or item.get("uid") or hashlib.sha256((kind+"|"+source_url+"|"+str(item.get("title") or item.get("name") or "").casefold()).encode()).hexdigest()),
            "metadata":{"feed_url":source_url,"format":"json"}
        }
        output.append(normalize_opportunity(mapped))
    return output
