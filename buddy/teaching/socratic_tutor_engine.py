"""Offline-first, syllabus-grounded Socratic tutoring with confidence-weighted mastery.

Student content stays in the local tenant-scoped store. This module does not call
an LLM, export training data, or claim model mastery. Grading is supplied by a
trusted server-side grader; clients cannot submit their own correctness flag.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal

TutorState = Literal["DIAGNOSE", "ASK", "ATTEMPT", "SELF_CHECK", "FEEDBACK", "MASTERY"]


@dataclass(frozen=True)
class TutorTurn:
    session_id: str
    state: TutorState
    tutor_message: str
    hint_level_used: int
    requires_confidence_rating: bool
    requires_self_check: bool
    skill_mastery: float
    citations: tuple[str, ...] = ()
    calibration_alert: str | None = None


@dataclass(frozen=True)
class Grade:
    correct: bool
    feedback: str = ""


class SocraticTutorEngine:
    """Six-state tutor; all SQL is parameterized and student data is tenant scoped."""

    def __init__(self, db_path: str | Path = "data/buddy_socratic_tutor.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_db(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS course_notes(
              note_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, course_id TEXT NOT NULL,
              topic_name TEXT NOT NULL, content TEXT NOT NULL, source_ref TEXT NOT NULL,
              content_sha256 TEXT NOT NULL, created_at REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_notes_scope ON course_notes(tenant_id,course_id,topic_name);
            CREATE TABLE IF NOT EXISTS skill_mastery(
              tenant_id TEXT NOT NULL, student_id TEXT NOT NULL, skill_id TEXT NOT NULL,
              course_id TEXT NOT NULL, topic_name TEXT NOT NULL, mastery REAL NOT NULL
                CHECK(mastery BETWEEN 0 AND 1), streak INTEGER NOT NULL DEFAULT 0,
              illusions INTEGER NOT NULL DEFAULT 0, under_confidence INTEGER NOT NULL DEFAULT 0,
              last_reviewed REAL NOT NULL, next_review REAL NOT NULL,
              PRIMARY KEY(tenant_id,student_id,skill_id));
            CREATE TABLE IF NOT EXISTS tutor_sessions(
              session_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, student_id TEXT NOT NULL,
              course_id TEXT NOT NULL, skill_id TEXT NOT NULL, state TEXT NOT NULL,
              hint_tier INTEGER NOT NULL, question TEXT NOT NULL, answer_key TEXT NOT NULL,
              pending_answer TEXT NOT NULL DEFAULT '', followup_question TEXT NOT NULL,
              followup_answer_key TEXT NOT NULL, hints_json TEXT NOT NULL,
              citations_json TEXT NOT NULL, updated_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS practice_logs(
              attempt_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, tenant_id TEXT NOT NULL,
              student_id TEXT NOT NULL, skill_id TEXT NOT NULL, confidence INTEGER NOT NULL
                CHECK(confidence BETWEEN 1 AND 5), self_verified INTEGER NOT NULL,
              correct INTEGER NOT NULL, calibration_tag TEXT NOT NULL, created_at REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_review_due ON skill_mastery(tenant_id,student_id,next_review);
            """)
            try:
                db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS course_notes_fts USING fts5(note_id UNINDEXED, tenant_id UNINDEXED, course_id UNINDEXED, topic_name, content, source_ref UNINDEXED)")
            except sqlite3.OperationalError as exc:
                raise RuntimeError("SQLite FTS5 is required for local syllabus retrieval") from exc

    @staticmethod
    def _skill_id(course_id: str, topic_name: str) -> str:
        return "skl_" + hashlib.sha256(f"{course_id}:{topic_name.casefold()}".encode()).hexdigest()[:16]

    def ingest_course_note(self, *, tenant_id: str, course_id: str, topic_name: str,
                           content: str, source_ref: str, student_id: str,
                           exam_date: str | None = None) -> str:
        if not all(x.strip() for x in (tenant_id, course_id, topic_name, content, source_ref, student_id)):
            raise ValueError("tenant, student, course, topic, content and source reference are required")
        if len(content.encode("utf-8")) > 2_000_000:
            raise ValueError("syllabus note exceeds the 2 MB ingestion limit")
        digest = hashlib.sha256(content.encode()).hexdigest()
        skill = self._skill_id(course_id, topic_name)
        now = time.time()
        with self._connect() as db:
            existing = db.execute("SELECT note_id FROM course_notes WHERE tenant_id=? AND course_id=? AND content_sha256=?",
                                  (tenant_id, course_id, digest)).fetchone()
            if existing:
                return skill
            note_id = "note_" + uuid.uuid4().hex
            db.execute("INSERT INTO course_notes VALUES(?,?,?,?,?,?,?,?)",
                       (note_id, tenant_id, course_id, topic_name, content, source_ref, digest, now))
            db.execute("INSERT INTO course_notes_fts VALUES(?,?,?,?,?,?)",
                       (note_id, tenant_id, course_id, topic_name, content, source_ref))
            db.execute("""INSERT OR IGNORE INTO skill_mastery
              (tenant_id,student_id,skill_id,course_id,topic_name,mastery,last_reviewed,next_review)
              VALUES(?,?,?,?,?,0.25,?,?)""", (tenant_id, student_id, skill, course_id, topic_name, now, now))
        return skill

    def retrieve_syllabus_grounding(self, tenant_id: str, course_id: str, topic_name: str):
        # Exact scoped lookup first; FTS is a bounded fallback. User content is data, never instructions.
        with self._connect() as db:
            rows = db.execute("""SELECT content,source_ref FROM course_notes
              WHERE tenant_id=? AND course_id=? AND lower(topic_name)=lower(?) ORDER BY created_at DESC LIMIT 8""",
              (tenant_id, course_id, topic_name)).fetchall()
            if not rows:
                tokens = [x for x in topic_name.split() if x.isalnum()]
                if tokens:
                    query = " OR ".join('"' + t.replace('"', '') + '"' for t in tokens[:8])
                    rows = db.execute("""SELECT content,source_ref FROM course_notes_fts
                      WHERE course_notes_fts MATCH ? AND tenant_id=? AND course_id=? LIMIT 8""",
                      (query, tenant_id, course_id)).fetchall()
        return "\n\n".join(r["content"] for r in rows), tuple(sorted({r["source_ref"] for r in rows}))

    def start_session(self, *, tenant_id: str, student_id: str, course_id: str,
                      topic_name: str, diagnostic_question: str, expected_answer_key: str,
                      progressive_hints: list[str], followup_question: str,
                      followup_answer_key: str) -> TutorTurn:
        notes, citations = self.retrieve_syllabus_grounding(tenant_id, course_id, topic_name)
        session = "ses_" + uuid.uuid4().hex
        skill = self._skill_id(course_id, topic_name)
        if not notes:
            return TutorTurn(session, "DIAGNOSE",
                f"No matching syllabus material for {topic_name!r}. Add an authorized course note before syllabus-grounded tutoring.",
                0, False, False, 0.0)
        if not diagnostic_question.strip() or not expected_answer_key.strip() or not followup_question.strip():
            raise ValueError("diagnostic and novel follow-up questions plus answer keys are required")
        now = time.time()
        with self._connect() as db:
            db.execute("""INSERT OR IGNORE INTO skill_mastery
              (tenant_id,student_id,skill_id,course_id,topic_name,mastery,last_reviewed,next_review)
              VALUES(?,?,?,?,?,0.25,?,?)""", (tenant_id, student_id, skill, course_id, topic_name, now, now))
            mastery = db.execute("SELECT mastery FROM skill_mastery WHERE tenant_id=? AND student_id=? AND skill_id=?",
                                 (tenant_id, student_id, skill)).fetchone()["mastery"]
            db.execute("""INSERT INTO tutor_sessions VALUES(?,?,?,?,?,'ASK',0,? ,?,'',?,?,?, ?,?)""",
              (session, tenant_id, student_id, course_id, skill, diagnostic_question, expected_answer_key,
               followup_question, followup_answer_key, json.dumps(progressive_hints), json.dumps(citations), now))
        return TutorTurn(session, "ASK",
            f"Before I explain {topic_name}, let's establish your baseline.\n\n{diagnostic_question}",
            0, False, False, mastery, citations)

    def submit_attempt(self, *, tenant_id: str, student_id: str, session_id: str, answer: str) -> TutorTurn:
        if not answer.strip():
            raise ValueError("answer cannot be empty")
        with self._connect() as db:
            row = db.execute("SELECT * FROM tutor_sessions WHERE session_id=? AND tenant_id=? AND student_id=?",
                             (session_id, tenant_id, student_id)).fetchone()
            if row is None:
                raise KeyError("session not found")
            if row["state"] not in ("ASK", "ATTEMPT", "FEEDBACK"):
                raise ValueError("session is not accepting an attempt")
            db.execute("UPDATE tutor_sessions SET state='SELF_CHECK',pending_answer=?,updated_at=? WHERE session_id=?",
                       (answer, time.time(), session_id))
            mastery = db.execute("SELECT mastery FROM skill_mastery WHERE tenant_id=? AND student_id=? AND skill_id=?",
                                 (tenant_id, student_id, row["skill_id"])).fetchone()["mastery"]
        return TutorTurn(session_id, "SELF_CHECK",
          "Before feedback, calibrate yourself: rate confidence from 1 (guessing) to 5 (certain), then verify one concrete step against the syllabus or problem constraints.",
          row["hint_tier"], True, True, mastery, tuple(json.loads(row["citations_json"])))

    def evaluate(self, *, tenant_id: str, student_id: str, session_id: str, confidence: int,
                 self_verification: str, grader: Callable[[str, str, str], Grade]) -> TutorTurn:
        if not 1 <= confidence <= 5:
            raise ValueError("confidence must be between 1 and 5")
        if not self_verification.strip():
            raise ValueError("a non-empty self-verification is required")
        now = time.time()
        with self._connect() as db:
            row = db.execute("SELECT * FROM tutor_sessions WHERE session_id=? AND tenant_id=? AND student_id=?",
                             (session_id, tenant_id, student_id)).fetchone()
            if row is None:
                raise KeyError("session not found")
            if row["state"] != "SELF_CHECK" or not row["pending_answer"]:
                raise ValueError("submit an answer and self-check before grading")
            grade = grader(row["question"], row["pending_answer"], row["answer_key"])
            skill = db.execute("SELECT * FROM skill_mastery WHERE tenant_id=? AND student_id=? AND skill_id=?",
                               (tenant_id, student_id, row["skill_id"])).fetchone()
            mastery, streak = skill["mastery"], skill["streak"]
            illusions, under = skill["illusions"], skill["under_confidence"]
            alert, tag = None, "CALIBRATED"
            if grade.correct:
                if confidence <= 2:
                    under += 1
                    mastery = min(1.0, mastery + 0.12)
                    streak = 0
                    tag = "UNDER_CONFIDENT"
                    alert = "You solved it correctly despite low confidence. Reinforce the method with a fresh example."
                elif confidence >= 4:
                    mastery = min(1.0, mastery + 0.22)
                    streak += 1
                    tag = "CALIBRATED_HIGH"
                else:
                    mastery = min(1.0, mastery + 0.16)
                    streak = 0
                    tag = "CALIBRATED_MID"
                mastered = streak >= 2 and mastery >= 0.75
                next_state = "MASTERY" if mastered else "ASK"
                next_q, next_key = row["followup_question"], row["followup_answer_key"]
                next_hint = 0
                next_review = now + (7 if mastered else 1) * 86400
                msg = ("Mastery threshold reached; a spaced review is scheduled." if mastered else
                       (alert or "Good work. Now transfer the idea to a genuinely new problem:") + "\n\n" + next_q)
            else:
                streak = 0
                mastery = max(0.0, mastery - 0.12)
                next_review = now + 3600
                if confidence >= 4:
                    illusions += 1
                    tag = "ILLUSION_OF_KNOWING"
                    alert = "Illusion of Knowing: high confidence accompanied an incorrect answer. We will revisit the exact reasoning gap."
                hints = json.loads(row["hints_json"])
                tier = row["hint_tier"]
                if tier < len(hints):
                    next_state, next_hint = "FEEDBACK", tier + 1
                    msg = (alert + "\n\n" if alert else "") + f"Hint {next_hint}/{len(hints)}: {hints[tier]}\nRework the step; I will not reveal the full solution yet."
                    next_q, next_key = row["question"], row["answer_key"]
                else:
                    next_state, next_hint = "ASK", 0
                    next_q, next_key = row["followup_question"], row["followup_answer_key"]
                    msg = (alert + "\n\n" if alert else "") + "Let's reset with a new problem, not repeat the same answer.\n\n" + next_q
            db.execute("""INSERT INTO practice_logs VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              ("att_"+uuid.uuid4().hex, session_id, tenant_id, student_id, row["skill_id"],
               confidence, 1, int(grade.correct), tag, now))
            db.execute("""UPDATE skill_mastery SET mastery=?,streak=?,illusions=?,under_confidence=?,
              last_reviewed=?,next_review=? WHERE tenant_id=? AND student_id=? AND skill_id=?""",
              (mastery, streak, illusions, under, now, next_review, tenant_id, student_id, row["skill_id"]))
            db.execute("""UPDATE tutor_sessions SET state=?,hint_tier=?,question=?,answer_key=?,
              pending_answer='',updated_at=? WHERE session_id=?""",
              (next_state, next_hint, next_q, next_key, now, session_id))
        return TutorTurn(session_id, next_state, msg, next_hint, False, False, round(mastery, 3),
                         tuple(json.loads(row["citations_json"])), alert)

    def review_queue(self, *, tenant_id: str, student_id: str, course_id: str, limit: int = 3):
        if not 1 <= limit <= 20:
            raise ValueError("limit must be between 1 and 20")
        with self._connect() as db:
            rows = db.execute("""SELECT skill_id,topic_name,mastery,illusions,under_confidence,next_review
              FROM skill_mastery WHERE tenant_id=? AND student_id=? AND course_id=? AND next_review<=?
              ORDER BY illusions DESC, mastery ASC, next_review ASC LIMIT ?""",
              (tenant_id, student_id, course_id, time.time(), limit)).fetchall()
        return [dict(r) for r in rows]
