"""Durable claim -> unlocked one-shot submission -> token-bound outcome."""
import time
import uuid

import dev_storage_policy as p
import storage_watch_db as store
import storage_watch_native as native
from storage_watch import binding

STATES = {"pending", "deferred", "attempted", "uncertain", "accepted_by_adapter",
          "unavailable", "expired", "superseded", "cancelled", "failed"}


def claim(db, row, now):
    config = store.settings(db)
    current = db.execute("SELECT * FROM control").fetchone()
    if current["run"] != row["run_id"] or config["adapter"] == "off":
        return None
    db.execute("""UPDATE notification_deliveries SET status='uncertain',changed=?
                  WHERE status='attempted' AND changed<?""", (now, now-30))
    db.execute("""UPDATE notification_deliveries SET status='expired',changed=?
                  WHERE status IN ('pending','deferred') AND expires<=?""", (now, now))
    db.execute("""UPDATE notification_deliveries SET status='superseded',changed=?
                  WHERE status IN ('pending','deferred') AND event_id NOT IN
                  (SELECT latest FROM alerts)""", (now,))
    # Require the exact current observation to reaffirm active conditions.
    # A resolution is eligible only on its recording run.
    rows = db.execute("""SELECT d.event_id,e.kind,e.level FROM notification_deliveries d
        JOIN alert_events e USING(event_id) JOIN alerts a ON a.latest=d.event_id
        WHERE d.status IN ('pending','deferred') AND d.due<=? AND d.adapter=? AND d.attempts<?
        AND a.run=? AND a.binding=? AND a.uncertain=0
        AND ((a.state='open' AND a.ack IS NULL) OR e.kind='resolution')
        AND ((e.level=2 AND e.kind!='resolution') OR ? >= ?)
        ORDER BY CASE WHEN e.kind='resolution' THEN 0 ELSE e.level END DESC,d.event_id LIMIT 64""",
        (now, config["adapter"], config["attempts"], row["run_id"], binding(row),
         now, current["last_sent"] + config["cooldown"])).fetchall()
    if not rows:
        return None
    token = uuid.uuid4().hex
    ids = [r["event_id"] for r in rows]
    db.executemany("""UPDATE notification_deliveries SET token=?,attempts=attempts+1,
                      status='attempted',changed=? WHERE event_id=? AND status IN ('pending','deferred')""",
                   [(token, now, eid) for eid in ids])
    severity = "recovery" if rows[0]["kind"] == "resolution" else "critical" if rows[0]["level"] == 2 else "warning"
    return token, config, p.digest(sorted(ids)), severity


def finish(db, token, config, result, now):
    if result not in {"accepted_by_adapter", "deferred", "failed", "unavailable", "uncertain"}:
        result = "uncertain"
    current = store.settings(db)
    if result == "deferred" and current != config:
        result = "cancelled"
    changed = db.execute("""UPDATE notification_deliveries
        SET status=CASE WHEN ?='deferred' AND attempts>=? THEN 'unavailable' ELSE ? END,changed=?,due=?
        WHERE token=? AND status='attempted'""",
        (result, config["attempts"], result, now, now+config["cooldown"], token)).rowcount
    if changed and result in {"accepted_by_adapter", "uncertain"}:
        db.execute("UPDATE control SET last_sent=max(last_sent,?)", (now,))


def dispatch(root, row):
    with store.store(root, write=True, expected=row["workspace"]) as db:
        batch = claim(db, row, int(time.time()))
    if batch is None:
        return
    token, config, key, severity = batch
    try:
        outcome = native.deliver(config, key, severity)
    except Exception:
        outcome = "uncertain"
    with store.store(root, write=True, expected=row["workspace"]) as db:
        finish(db, token, config, outcome, int(time.time()))


def control(root, command, args):
    if command == "disable":
        store.configure(root, store.DEFAULT)
        return dict(status="disabled", pending="cancelled", in_flight="may finish", cli="available")
    if command == "enable":
        config = dict(adapter=args.adapter, minimum=2 if args.minimum == "critical" else 1,
                      cooldown=args.cooldown, attempts=args.attempts, recovery=args.recovery,
                      helper=args.helper, digest=args.sha256)
        store.validate_config(config)
        state = native.capability(config)
        if state != "ready":
            return dict(status="unavailable", capability=state, changed=False)
        store.configure(root, config)
        return dict(status="enabled", adapter=args.adapter, pending="previous queue cancelled")
    with store.store(root) as db:
        config = store.settings(db)
        counts = {} if db is None else dict(db.execute(
            "SELECT status,count(*) FROM notification_deliveries GROUP BY status"))
        last = None if db is None else db.execute(
            "SELECT status,changed FROM notification_deliveries ORDER BY changed DESC,rowid DESC LIMIT 1").fetchone()
        if not counts.keys() <= STATES or last and type(last["changed"]) is not int:
            raise ValueError("WATCH_CORRUPT")
    if command == "test":
        if config["adapter"] == "off":
            return dict(status="unavailable", capability="disabled")
        return dict(status=native.deliver(config, p.digest(uuid.uuid4().hex), "test"), synthetic=True)
    host = native.environment()
    state = native.capability(config)
    return dict(status="disabled" if config["adapter"] == "off" else "enabled",
                environment=host, interop=native.interoperability(), preferred="windows" if host == "wsl2" else host,
                adapter=config["adapter"], capability=state, minimum="critical" if config["minimum"] == 2 else "warning",
                cooldown_seconds=config["cooldown"], max_attempts=config["attempts"], recovery=config["recovery"],
                pending=counts.get("pending", 0)+counts.get("deferred", 0), in_flight=counts.get("attempted", 0),
                uncertain=counts.get("uncertain", 0), last_result=last["status"] if last else "none",
                last_change_utc_seconds=last["changed"] if last else None, cli="available" if db else "no_store")
