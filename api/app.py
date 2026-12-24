import os
import re
import time
import uuid

import pymysql
import redis
from flask import Flask, jsonify, request

app = Flask(__name__)

# Redis is optional: without REDIS_HOST, seats are counted in MySQL only
# and the waiting room is off (everyone is admitted).
REDIS_HOST = os.environ.get("REDIS_HOST")
cache = redis.Redis(host=REDIS_HOST, port=6379, ssl=os.environ.get("REDIS_TLS") == "true",
                    decode_responses=True, socket_timeout=2) if REDIS_HOST else None


def db():
    return pymysql.connect(host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
                           password=os.environ["DB_PASS"], database="sis",
                           cursorclass=pymysql.cursors.DictCursor)


# ---------------------------------------------------------------------------
# Redis seat counters (case study: in-memory seat allocation)
# ---------------------------------------------------------------------------
def reserve_seat_in_cache(cur, course_id):
    """Fast in-memory seat counter. True = seat reserved."""
    if not cache:
        return True
    key = f"seats:{course_id}"
    if not cache.exists(key):
        cur.execute("SELECT seats FROM courses WHERE id=%s", (course_id,))
        row = cur.fetchone()
        if not row:
            return False
        cache.setnx(key, row["seats"])
    if cache.decr(key) < 0:
        cache.incr(key)
        return False
    return True


def release_seat_in_cache(course_id):
    if cache:
        cache.incr(f"seats:{course_id}")


# ---------------------------------------------------------------------------
# Virtual waiting room (case study: absorb registration bursts)
# Only N tabs are "active" at once; the rest wait in a FIFO queue kept in Redis,
# so the API containers stay stateless. Change N live with: SET wr:limit <n>
# ---------------------------------------------------------------------------
WR_LIMIT = int(os.environ.get("WAITING_ROOM_LIMIT", "500"))
WR_TTL = 30   # seconds without a heartbeat before a tab loses its place (active or queued)

# Atomic, so 2-4 API containers never admit more than N between them.
WR_CHECK = """
local now, ttl, limit, token = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3]), ARGV[4]
redis.call('ZREMRANGEBYSCORE', 'wr:active', '-inf', now - ttl)
for _, t in ipairs(redis.call('ZRANGEBYSCORE', 'wr:seen', '-inf', now - ttl)) do
  redis.call('ZREM', 'wr:queue', t); redis.call('ZREM', 'wr:seen', t)
end
if not redis.call('ZSCORE', 'wr:active', token) then
  if not redis.call('ZSCORE', 'wr:queue', token) then
    redis.call('ZADD', 'wr:queue', redis.call('INCR', 'wr:seq'), token)
  end
  redis.call('ZADD', 'wr:seen', now, token)
  local free = limit - redis.call('ZCARD', 'wr:active')
  local rank = redis.call('ZRANK', 'wr:queue', token)
  if rank >= free then return math.max(rank - math.max(free, 0) + 1, 1) end
  redis.call('ZREM', 'wr:queue', token); redis.call('ZREM', 'wr:seen', token)
end
redis.call('ZADD', 'wr:active', now, token)
return 0
"""


@app.post("/api/queue")
def queue():
    token = (request.get_json(silent=True) or {}).get("token")
    if not (isinstance(token, str) and re.fullmatch(r"[0-9a-f]{32}", token)):
        token = uuid.uuid4().hex
    try:   # Redis missing or down -> let everyone in (design for failure)
        position = cache.eval(WR_CHECK, 0, time.time(), WR_TTL,
                              int(cache.get("wr:limit") or WR_LIMIT), token) if cache else 0
    except redis.RedisError:
        position = 0
    return {"token": token, "admitted": position == 0, "position": position}


def admitted(token):
    try:
        return not cache or (cache.zscore("wr:active", token or "") is not None)
    except redis.RedisError:
        return True


# ---------------------------------------------------------------------------
# Mock timetable (case study: timetabling; the page also shows tuition from it)
# ---------------------------------------------------------------------------
SCHEDULE = {4201: ("Sunday", "10:00 - 11:40", "B-201"), 4202: ("Monday", "12:00 - 13:40", "B-105"),
            4307: ("Tuesday", "08:30 - 10:10", "Lab C3"), 4308: ("Wednesday", "14:00 - 15:40", "Lab C1")}


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/courses")
def courses():
    c = db()
    try:
        with c.cursor() as cur:
            cur.execute("SELECT id, name, seats FROM courses")
            return jsonify(cur.fetchall())
    finally:
        c.close()


@app.get("/api/transcript/<int:student_id>")
def transcript(student_id):
    c = db()
    try:
        with c.cursor() as cur:
            cur.execute("SELECT name FROM students WHERE id=%s", (student_id,))
            student = cur.fetchone()
            if not student:
                return {"error": "student not found"}, 404
            cur.execute("""SELECT g.course_id, co.name, g.credits, g.grade_points
                           FROM grades g JOIN courses co ON co.id = g.course_id
                           WHERE g.student_id=%s""", (student_id,))
            rows = cur.fetchall()
        credits = sum(r["credits"] for r in rows)
        gpa = round(sum(r["credits"] * float(r["grade_points"]) for r in rows) / credits, 2) if credits else 0
        return jsonify({"student": student["name"], "gpa": gpa,
                        "courses": [{"id": r["course_id"], "name": r["name"], "credits": r["credits"],
                                     "grade_points": float(r["grade_points"])} for r in rows]})
    finally:
        c.close()


@app.get("/api/schedule/<int:student_id>")
def schedule(student_id):
    c = db()
    try:
        with c.cursor() as cur:
            cur.execute("SELECT name FROM students WHERE id=%s", (student_id,))
            student = cur.fetchone()
            if not student:
                return {"error": "student not found"}, 404
            cur.execute("""SELECT co.id, co.name FROM enrollments e JOIN courses co ON co.id = e.course_id
                           WHERE e.student_id=%s ORDER BY co.id""", (student_id,))
            rows = cur.fetchall()
        return jsonify({"student": student["name"], "slots": [
            dict(zip(("id", "name", "day", "time", "room"), (r["id"], r["name"], *SCHEDULE.get(r["id"], ("TBA",) * 3))))
            for r in rows]})
    finally:
        c.close()


@app.post("/api/register")
def register():
    if not admitted(request.headers.get("X-Queue-Token")):
        return {"error": "please wait for your turn in the waiting room"}, 429
    d = request.get_json()
    course_id, student_id = d["course_id"], d["student_id"]
    c = db()
    reserved = False
    try:
        with c.cursor() as cur:
            reserved = reserve_seat_in_cache(cur, course_id)
            if not reserved:
                return {"error": "course full"}, 409
            cur.execute("UPDATE courses SET seats = seats - 1 WHERE id=%s AND seats > 0", (course_id,))
            if cur.rowcount == 0:
                c.rollback()
                release_seat_in_cache(course_id)
                return {"error": "course full"}, 409
            cur.execute("INSERT INTO enrollments (student_id, course_id) VALUES (%s, %s)",
                        (student_id, course_id))
        c.commit()
        return {"status": "registered"}, 201
    except pymysql.err.IntegrityError:
        c.rollback()
        release_seat_in_cache(course_id)
        return {"error": "already registered or unknown student"}, 409
    finally:
        c.close()
