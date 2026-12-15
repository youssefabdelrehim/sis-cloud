import os, pymysql
from flask import Flask, jsonify, request

app = Flask(__name__)

def db():
    return pymysql.connect(host=os.environ["DB_HOST"], user=os.environ["DB_USER"],
                           password=os.environ["DB_PASS"], database="sis",
                           cursorclass=pymysql.cursors.DictCursor)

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

@app.post("/api/register")
def register():
    d = request.get_json()
    c = db()
    try:
        with c.cursor() as cur:
            cur.execute("UPDATE courses SET seats = seats - 1 WHERE id=%s AND seats > 0", (d["course_id"],))
            if cur.rowcount == 0:
                c.rollback()
                return {"error": "course full"}, 409
            cur.execute("INSERT INTO enrollments (student_id, course_id) VALUES (%s, %s)",
                        (d["student_id"], d["course_id"]))
        c.commit()
        return {"status": "registered"}, 201
    except pymysql.err.IntegrityError:
        c.rollback()
        return {"error": "already registered or unknown student"}, 409
    finally:
        c.close()
