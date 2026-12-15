import os
import pymysql
import redis
from flask import Flask, jsonify, request

app = Flask(__name__)

# Redis is optional: if REDIS_HOST is not set, seats are counted in MySQL only.
REDIS_HOST = os.environ.get("REDIS_HOST")
cache = redis.Redis(host=REDIS_HOST, port=6379, ssl=os.environ.get("REDIS_TLS") == "true",
                    decode_responses=True, socket_timeout=2) if REDIS_HOST else None


def db():
    return pymysql.connect(host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
                           password=os.environ["DB_PASS"], database="sis",
                           cursorclass=pymysql.cursors.DictCursor)


def reserve_seat_in_cache(cur, course_id):
    """Fast in-memory seat counter (case study: Redis seat counters). True = seat reserved."""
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


@app.post("/api/register")
def register():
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
