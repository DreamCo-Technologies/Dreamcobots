"""Approval-gated Gmail productivity workflows built on the canonical worker."""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr
from typing import Any, Callable, Mapping

from buddy.comms.gmail_productivity_engine import (
    GmailCapabilities, GmailProductivityEngine, GmailTransport, GmailTriageResult,
)

@dataclass(frozen=True)
class FollowUpCandidate:
    thread_id: str
    recipient: str
    subject: str
    message_id: str
    last_sent_at: str

@dataclass(frozen=True)
class BulkArchivePlan:
    sender_counts: tuple[tuple[str, int], ...]
    thread_ids: tuple[str, ...]
    requires_owner_approval: bool = True

@dataclass(frozen=True)
class MorningBriefing:
    action_required: tuple[GmailTriageResult, ...]
    leads: tuple[GmailTriageResult, ...]
    invoices_receipts: tuple[GmailTriageResult, ...]
    waiting_on: tuple[GmailTriageResult, ...]
    staged_draft_ids: tuple[str, ...]
    extracted_action_count: int


class GmailProductivityWorkflows:
    """Planning and approval-gated execution; no send/delete operation is exposed."""
    def __init__(self, gmail: GmailTransport, engine: GmailProductivityEngine,
                 capabilities: GmailCapabilities,
                 authorize: Callable[[str, str, str], bool], owner_email: str):
        self.gmail=gmail; self.engine=engine; self.capabilities=capabilities
        self.authorize=authorize; self.owner_email=parseaddr(owner_email)[1].lower()
        if not self.owner_email: raise ValueError("verified mailbox owner email is required")

    def morning_briefing(self, results: list[GmailTriageResult]) -> MorningBriefing:
        groups=defaultdict(list); drafts=[]; actions=0
        for item in results:
            groups[item.intent.value].append(item)
            if item.draft_id: drafts.append(item.draft_id)
            actions+=len(item.action_items)
        return MorningBriefing(tuple(groups["Action-Required"]),tuple(groups["Leads"]),
            tuple(groups["Invoices-Receipts"]),tuple(groups["Waiting-On"]),tuple(drafts),actions)

    def find_unanswered_sent(self, *, days: int=3, max_threads: int=100) -> list[FollowUpCandidate]:
        if not 1 <= days <= 30 or not 1 <= max_threads <= 500:
            raise ValueError("follow-up scan bounds are invalid")
        cutoff=datetime.now(timezone.utc)-timedelta(days=days)
        query=f"in:sent older_than:{days}d -in:trash -in:drafts"
        candidates=[]; token=None; seen=set()
        while len(candidates)<max_threads:
            page=self.gmail.list_threads(query=query,page_token=token,page_size=min(100,max_threads-len(candidates)))
            for row in page.get("threads",[]):
                tid=str(row.get("id",""))
                if not tid or tid in seen: continue
                seen.add(tid)
                thread=self.gmail.get_thread(tid,metadata_only=True)
                messages=thread.get("messages",[])
                if not messages: continue
                latest=messages[-1]; headers=_headers(latest)
                sender=parseaddr(headers.get("from",""))[1].lower()
                if sender!=self.owner_email: continue
                stamp=latest.get("internalDate")
                try: sent_at=datetime.fromtimestamp(int(stamp)/1000,tz=timezone.utc)
                except (TypeError,ValueError,OverflowError): continue
                if sent_at>cutoff: continue
                recipient=parseaddr(headers.get("to",""))[1]
                msg_id=headers.get("message-id","")
                subject=headers.get("subject","")[:500]
                if not recipient or not msg_id: continue
                candidates.append(FollowUpCandidate(tid,recipient,subject,msg_id,sent_at.isoformat()))
                if len(candidates)>=max_threads: break
            token=page.get("nextPageToken")
            if not token: break
        return candidates

    def stage_followup(self, candidate: FollowUpCandidate, *, approval_reference: str,
                       body: str|None=None) -> str:
        text=body or ("Hi,\n\nJust following up on my previous note. "
                      "Please let me know if you have any questions.\n\nBest,")
        return self.engine.stage_followup(thread_id=candidate.thread_id,
            recipient=candidate.recipient,subject=candidate.subject,
            original_message_id=candidate.message_id,body=text,
            approval_reference=approval_reference)

    def plan_promotional_cleanup(self, *, days: int=30, max_threads: int=500) -> BulkArchivePlan:
        if not 1<=days<=90 or not 1<=max_threads<=500:
            raise ValueError("cleanup scan bounds are invalid")
        counts=Counter(); ids=[]; token=None; seen=set()
        query=f"category:promotions newer_than:{days}d -in:trash"
        while len(ids)<max_threads:
            page=self.gmail.list_threads(query=query,page_token=token,page_size=min(100,max_threads-len(ids)))
            for row in page.get("threads",[]):
                tid=str(row.get("id",""))
                if not tid or tid in seen: continue
                seen.add(tid)
                thread=self.gmail.get_thread(tid,metadata_only=True)
                messages=thread.get("messages",[])
                if not messages: continue
                sender=parseaddr(_headers(messages[-1]).get("from",""))[1].lower()
                if not sender: continue
                counts[sender]+=1; ids.append(tid)
                if len(ids)>=max_threads: break
            token=page.get("nextPageToken")
            if not token: break
        return BulkArchivePlan(tuple(counts.most_common()),tuple(ids),True)

    def archive_approved(self, thread_ids: list[str], *, approval_reference: str) -> list[str]:
        if not self.capabilities.archive:
            raise PermissionError("archive capability has not been granted")
        if not thread_ids or len(thread_ids)>100 or len(set(thread_ids))!=len(thread_ids):
            raise ValueError("archive batch must contain 1-100 unique thread IDs")
        completed=[]
        for tid in thread_ids:
            if not self.authorize("archive",tid,approval_reference):
                raise PermissionError("archive approval missing or invalid for exact thread")
            self.gmail.modify_thread(tid,add_labels=[],remove_labels=["INBOX"])
            completed.append(tid)
        return completed


def _headers(message: Mapping[str,Any])->dict[str,str]:
    payload=message.get("payload") or {}
    headers=payload.get("headers",[]) if isinstance(payload,Mapping) else []
    return {str(h.get("name","")).lower():str(h.get("value",""))[:2000]
            for h in headers if isinstance(h,Mapping)}
