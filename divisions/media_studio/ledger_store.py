"""Single-studio transaction boundary. No external payment or transfer adapter."""

import json
import secrets
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from hashlib import sha256

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS events(
        grant_id TEXT, action TEXT, contract TEXT, signature TEXT, recorded TEXT,
        PRIMARY KEY(grant_id,action))""",
    "CREATE TABLE IF NOT EXISTS jobs(job_id TEXT PRIMARY KEY, receipt TEXT, artifact BLOB)",
    """CREATE TABLE IF NOT EXISTS applications(
        account TEXT, public_key TEXT, requested TEXT NOT NULL, PRIMARY KEY(account,public_key))""",
    """CREATE TABLE IF NOT EXISTS studio_accounts(
        account TEXT PRIMARY KEY, public_key TEXT NOT NULL UNIQUE, token_hash TEXT NOT NULL UNIQUE,
        reviewed TEXT NOT NULL, active INTEGER NOT NULL CHECK(active IN (0,1)))""",
    """CREATE TABLE IF NOT EXISTS royalty_sheets(
        release_id TEXT PRIMARY KEY, contract TEXT NOT NULL, splits TEXT NOT NULL,
        receipt_hash TEXT NOT NULL, state TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS simulation_events(
        release_id TEXT REFERENCES royalty_sheets(release_id), seq INTEGER, actor TEXT NOT NULL,
        action TEXT NOT NULL, recorded TEXT NOT NULL, PRIMARY KEY(release_id,seq),
        UNIQUE(release_id,actor,action))""",
    """CREATE TABLE IF NOT EXISTS simulated_credits(
        release_id TEXT REFERENCES royalty_sheets(release_id), account TEXT, master_cents BIGINT NOT NULL,
        publishing_cents BIGINT NOT NULL, PRIMARY KEY(release_id,account))""",
)


class LedgerConflict(ValueError):
    pass


def now():
    return datetime.now(UTC).isoformat()


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=()):
        return self.connection.execute(sql.replace("?", "%s"), params)


class LedgerStore:
    """Use a dedicated DB per studio. PostgreSQL configuration must be explicit."""

    def __init__(self, path, dsn=None):
        self.path = path
        self._dsn = dsn
        if dsn is not None and not dsn.strip():
            raise ValueError("empty PostgreSQL configuration")
        with self.transaction() as con:
            for sql in SCHEMA:
                con.execute(
                    sql.replace("artifact BLOB", "artifact BYTEA") if dsn else sql
                )

    @contextmanager
    def transaction(self):
        if self._dsn is None:
            with closing(sqlite3.connect(self.path, timeout=15)) as con, con:
                con.execute("PRAGMA foreign_keys=ON")
                con.execute("BEGIN IMMEDIATE")
                yield con
            return
        import psycopg

        try:
            with psycopg.connect(self._dsn, connect_timeout=5) as connection:
                connection.execute("SET LOCAL lock_timeout='15s'")
                # Serialize local approval checks and writes as in SQLite BEGIN IMMEDIATE.
                connection.execute("SELECT pg_advisory_xact_lock(637341892)")
                yield PostgresConnection(connection)
        except psycopg.IntegrityError as exc:
            raise LedgerConflict("conflicting studio record") from exc

    def request_account(self, account, key):
        with self.transaction() as con:
            con.execute(
                "INSERT INTO applications VALUES(?,?,?) ON CONFLICT DO NOTHING",
                (account, key, now()),
            )

    def activate(self, account, key):
        """Operator-only, after independently matching the applicant to this exact key."""
        token = secrets.token_hex(32)
        with self.transaction() as con:
            row = con.execute(
                "SELECT requested FROM applications WHERE account=? AND public_key=?",
                (account, key),
            ).fetchone()
            if not row:
                raise PermissionError("no matching pending key")
            con.execute(
                "INSERT INTO studio_accounts VALUES(?,?,?,?,1)",
                (account, key, sha256(token.encode()).hexdigest(), now()),
            )
            con.execute("DELETE FROM applications WHERE account=?", (account,))
        return token

    def disable(self, account):
        with self.transaction() as con:
            if (
                con.execute(
                    "UPDATE studio_accounts SET active=0 WHERE account=? AND active=1",
                    (account,),
                ).rowcount
                != 1
            ):
                raise LookupError("active ledger account not found")

    def accounts(self):
        with self.transaction() as con:
            return {
                name: {"public_key": key, "token_sha256": token}
                for name, key, token in con.execute(
                    "SELECT account, public_key, token_hash FROM studio_accounts WHERE active=1"
                )
            }

    @staticmethod
    def save_sheet(con, job, rows, receipt_hash):
        con.execute(
            "INSERT INTO royalty_sheets VALUES(?,?,?,?,?)",
            (
                job["release_id"],
                json.dumps(job, allow_nan=False),
                json.dumps(rows),
                receipt_hash,
                "draft",
            ),
        )

    def simulate(self, vault, rid, actor, action="status"):
        from .consent_vault import digest, encode, require
        from .music_engine import split_sheet

        with self.transaction() as con:
            row = con.execute(
                "SELECT contract,splits,receipt_hash,state FROM royalty_sheets WHERE release_id=?",
                (rid,),
            ).fetchone()
            require(row and actor in vault.accounts, "unknown or unauthorized release")
            job, rows, receipt_hash, state = (
                json.loads(row[0]),
                json.loads(row[1]),
                row[2],
                row[3],
            )
            producer = job["producer_account_id"]
            parties = {p["buddy_account_id"] for p in rows}
            require(actor in parties | {producer}, "unknown or unauthorized release")
            record = con.execute(
                "SELECT receipt FROM jobs WHERE job_id=?", ("music:" + rid,)
            ).fetchone()
            require(record, "missing receipt")
            receipt = json.loads(record[0])
            require(
                receipt.pop("chain_of_title_receipt_sha256")
                == receipt_hash
                == digest(encode(receipt))
                and digest(encode(job)) == receipt["manifest_sha256"]
                and job["release_id"] == rid
                and split_sheet(job) == rows,
                "corrupt royalty record",
            )
            events = list(
                con.execute(
                    "SELECT actor,action,recorded FROM simulation_events WHERE release_id=? ORDER BY seq",
                    (rid,),
                )
            )
            approved = {a for a, op, _ in events if op == "approve"}
            if action != "status":
                allowed = {
                    "hold": actor == producer and state == "draft",
                    "approve": actor in parties - approved and state == "held",
                    "dispute": state == "held",
                    "cancel": actor == producer and state in ("held", "disputed"),
                    "release": actor == producer
                    and state == "held"
                    and approved == parties,
                }
                if not allowed.get(action):
                    raise LedgerConflict(
                        "invalid simulation transition or missing approvals"
                    )
                if action in ("hold", "approve", "release"):
                    require(parties <= vault.accounts.keys(), "inactive participant")
                    require(
                        vault.proofs(con, job) == receipt["verified_consent_proofs"],
                        "rights changed",
                    )
                if action == "approve":
                    approved.add(actor)
                if action == "release":
                    for p in rows:
                        con.execute(
                            "INSERT INTO simulated_credits VALUES(?,?,?,?)",
                            (
                                rid,
                                p["buddy_account_id"],
                                p["master_cents"],
                                p["publishing_cents"],
                            ),
                        )
                state = {
                    "hold": "held",
                    "approve": "held",
                    "dispute": "disputed",
                    "cancel": "cancelled",
                    "release": "released",
                }[action]
                event = (actor, action, now())
                con.execute(
                    "INSERT INTO simulation_events VALUES(?,?,?,?,?)",
                    (rid, len(events) + 1, *event),
                )
                con.execute(
                    "UPDATE royalty_sheets SET state=? WHERE release_id=?", (state, rid)
                )
                events.append(event)
            visible = [
                p for p in rows if actor == producer or p["buddy_account_id"] == actor
            ]
            credits = [
                {"account": a, "master_cents": m, "publishing_cents": p}
                for a, m, p in con.execute(
                    "SELECT account,master_cents,publishing_cents FROM simulated_credits WHERE release_id=? ORDER BY account",
                    (rid,),
                )
                if actor == producer or a == actor
            ]
            return {
                "simulation_only": True,
                "paid": False,
                "state": state,
                "release_id": rid,
                "receipt_sha256": receipt_hash,
                "outstanding_approvals": len(parties - approved),
                "splits": visible,
                "simulated_credits": credits,
                "history": [
                    {
                        "actor": a if actor in (producer, a) else "participant",
                        "action": op,
                        "recorded": t,
                    }
                    for a, op, t in events
                ],
            }


if __name__ == "__main__":
    import argparse
    import os
    from pathlib import Path

    cli = argparse.ArgumentParser(description="Private operator account review")
    cli.add_argument("action", choices=["activate", "disable"])
    cli.add_argument("account")
    cli.add_argument("--verified-key")
    args = cli.parse_args()
    root = Path(os.environ["BUDDY_STUDIO_HOME"])
    if (
        not root.is_absolute()
        or root.stat().st_mode & 0o077
        or (root / "verified.json").exists()
    ):
        cli.error("use private ledger mode, without verified.json")
    store = LedgerStore(root / "studio.db", os.environ.get("BUDDY_STUDIO_DSN"))
    if args.action == "activate":
        print(store.activate(args.account, args.verified_key))
    else:
        store.disable(args.account)
