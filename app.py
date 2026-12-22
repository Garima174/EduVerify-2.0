"""
EduVerify 2.0 — Python Flask Backend Application
===============================================
A multi-college digital graduation certificate platform featuring
cryptographic verification, Ethereum blockchain integration,
and direct MySQL Workbench compatibility.
"""

import os
import io
import csv
import re
from datetime import datetime
from flask import (
    Flask, request, jsonify, render_template, send_from_directory,
    session, Response, abort
)
from flask_cors import CORS
from config import Config
import db
from mailer import send_certificate_email
from blockchain import blockchain_service

app = Flask(
    __name__,
    template_folder="templates",
    static_folder=".",
    static_url_path=""
)
app.secret_key = Config.SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Allow CORS for development convenience
CORS(app, supports_credentials=True)

# Helper: JSON responses
def json_response(success: bool, message: str, **kwargs):
    payload = {"success": success, "message": message}
    payload.update(kwargs)
    return jsonify(payload)

# -------------------------------------------------------------
# Static and Frontend Routes
# -------------------------------------------------------------
@app.route("/")
@app.route("/index.html")
def index_page():
    return render_template("index.html")

@app.route("/style.css")
def serve_css():
    return send_from_directory(os.path.dirname(__file__), "style.css", mimetype="text/css")

@app.route("/script.js")
def serve_js():
    return send_from_directory(os.path.dirname(__file__), "script.js", mimetype="application/javascript")

# -------------------------------------------------------------
# Authentication Routes
# -------------------------------------------------------------
@app.route("/api/super_admin_login", methods=["POST"])
def super_admin_login():
    data = request.get_json(silent=True) or request.form
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return json_response(False, "Username and password are required.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, username, password FROM super_admin WHERE username = %s LIMIT 1", (username,))
            admin = cur.fetchone()

        if not admin or not db.verify_password(password, admin["password"]):
            return json_response(False, "Invalid credentials.")

        session.clear()
        session["role"] = "super_admin"
        session["admin_id"] = admin["id"]
        session["username"] = admin["username"]

        return json_response(True, "Login successful.", role="super_admin", username=admin["username"])
    finally:
        conn.close()

@app.route("/api/college_login", methods=["POST"])
def college_login():
    data = request.get_json(silent=True) or request.form
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return json_response(False, "Username and password are required.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, college_name, username, password, status FROM colleges WHERE username = %s LIMIT 1", (username,))
            college = cur.fetchone()

        if not college or not db.verify_password(password, college["password"]):
            return json_response(False, "Invalid credentials.")

        if college["status"] != "active":
            return json_response(False, "Your college account has been deactivated. Contact the administrator.")

        session.clear()
        session["role"] = "college"
        session["college_id"] = college["id"]
        session["college_name"] = college["college_name"]
        session["username"] = college["username"]

        return json_response(
            True, "Login successful.",
            role="college",
            college_id=college["id"],
            college_name=college["college_name"]
        )
    finally:
        conn.close()

@app.route("/api/student_login", methods=["POST"])
def student_login():
    data = request.get_json(silent=True) or request.form
    student_id = (data.get("student_id") or "").strip().upper()

    if not student_id:
        return json_response(False, "Student ID is required.")

    if not re.match(r"^STU-\d{4}-[A-Z0-9]{6}$", student_id):
        return json_response(False, "Invalid Student ID format.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT c.*, col.college_name
            FROM certificates c
            JOIN colleges col ON col.id = c.college_id
            WHERE c.student_id = %s
            LIMIT 1
            """, (student_id,))
            cert = cur.fetchone()

        if not cert:
            return json_response(False, "No certificate found for this Student ID.")

        # Serialize dates for JSON
        if cert.get("issue_date") and hasattr(cert["issue_date"], "isoformat"):
            cert["issue_date"] = cert["issue_date"].isoformat()
        if cert.get("created_at") and hasattr(cert["created_at"], "isoformat"):
            cert["created_at"] = cert["created_at"].isoformat()

        session.clear()
        session["role"] = "student"
        session["student_id"] = cert["student_id"]
        session["certificate_id"] = cert["certificate_id"]

        return json_response(True, "Login successful.", role="student", certificate=cert)
    finally:
        conn.close()

@app.route("/api/get_session", methods=["GET"])
def get_session_info():
    role = session.get("role")
    if role == "super_admin":
        return jsonify({
            "success": True,
            "role": "super_admin",
            "username": session.get("username", "superadmin")
        })
    elif role == "college":
        return jsonify({
            "success": True,
            "role": "college",
            "college_id": session.get("college_id", 0),
            "college_name": session.get("college_name", "")
        })
    elif role == "student":
        student_id = session.get("student_id")
        cert = None
        if student_id:
            conn = db.get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute("""
                    SELECT c.*, col.college_name
                    FROM certificates c
                    JOIN colleges col ON col.id = c.college_id
                    WHERE c.student_id = %s LIMIT 1
                    """, (student_id,))
                    cert = cur.fetchone()
                if cert:
                    if cert.get("issue_date") and hasattr(cert["issue_date"], "isoformat"):
                        cert["issue_date"] = cert["issue_date"].isoformat()
                    if cert.get("created_at") and hasattr(cert["created_at"], "isoformat"):
                        cert["created_at"] = cert["created_at"].isoformat()
            finally:
                conn.close()

        return jsonify({
            "success": True,
            "role": "student",
            "certificate": cert
        })

    return jsonify({"success": False, "role": None})

@app.route("/api/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return json_response(True, "Logged out successfully.")

# -------------------------------------------------------------
# Super Admin: College Management
# -------------------------------------------------------------
@app.route("/api/get_colleges", methods=["GET"])
def get_colleges():
    if session.get("role") != "super_admin":
        return json_response(False, "Unauthorized.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT c.id, c.college_name, c.official_email, c.username, c.status, c.created_at,
                   COUNT(cert.id) AS total_certificates
            FROM colleges c
            LEFT JOIN certificates cert ON cert.college_id = c.id
            GROUP BY c.id
            ORDER BY c.created_at DESC
            """)
            colleges = cur.fetchall()

            for col in colleges:
                if col.get("created_at") and hasattr(col["created_at"], "isoformat"):
                    col["created_at"] = col["created_at"].isoformat()

            cur.execute("SELECT COUNT(*) AS total_colleges FROM colleges")
            stats = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS total_certs FROM certificates")
            cert_stats = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS active_colleges FROM colleges WHERE status='active'")
            active_stats = cur.fetchone()

        return json_response(
            True, "OK",
            colleges=colleges,
            stats={
                "total_colleges": int(stats["total_colleges"]),
                "active_colleges": int(active_stats["active_colleges"]),
                "total_certs": int(cert_stats["total_certs"])
            }
        )
    finally:
        conn.close()

@app.route("/api/add_college", methods=["POST"])
def add_college():
    if session.get("role") != "super_admin":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    college_name = (data.get("college_name") or "").strip()
    official_email = (data.get("official_email") or "").strip()
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not college_name or not official_email or not username or not password:
        return json_response(False, "All fields are required.")

    if not re.match(r"^[^@]+@[^@]+\.[^@]+$", official_email):
        return json_response(False, "Invalid email address.")

    if len(password) < 8:
        return json_response(False, "Password must be at least 8 characters.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM colleges WHERE username = %s OR official_email = %s LIMIT 1", (username, official_email))
            if cur.fetchone():
                return json_response(False, "Username or email already exists.")

            hashed = db.hash_password(password)
            cur.execute("""
            INSERT INTO colleges (college_name, official_email, username, password, status)
            VALUES (%s, %s, %s, %s, 'active')
            """, (college_name, official_email, username, hashed))
            college_id = cur.lastrowid

        return json_response(True, "College account created successfully.", college_id=college_id)
    finally:
        conn.close()

@app.route("/api/update_college", methods=["POST"])
def update_college():
    if session.get("role") != "super_admin":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cid = int(data.get("id") or 0)
    college_name = (data.get("college_name") or "").strip()
    official_email = (data.get("official_email") or "").strip()
    username = (data.get("username") or "").strip()

    if not cid or not college_name or not official_email or not username:
        return json_response(False, "All fields are required.")

    if not re.match(r"^[^@]+@[^@]+\.[^@]+$", official_email):
        return json_response(False, "Invalid email address.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM colleges WHERE (username = %s OR official_email = %s) AND id != %s LIMIT 1", (username, official_email, cid))
            if cur.fetchone():
                return json_response(False, "Username or email already used by another college.")

            cur.execute("UPDATE colleges SET college_name=%s, official_email=%s, username=%s WHERE id=%s", (college_name, official_email, username, cid))

        return json_response(True, "College updated successfully.")
    finally:
        conn.close()

@app.route("/api/toggle_college_status", methods=["POST"])
def toggle_college_status():
    if session.get("role") != "super_admin":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cid = int(data.get("id") or 0)
    if not cid:
        return json_response(False, "College ID required.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM colleges WHERE id = %s LIMIT 1", (cid,))
            col = cur.fetchone()
            if not col:
                return json_response(False, "College not found.")

            new_status = "inactive" if col["status"] == "active" else "active"
            cur.execute("UPDATE colleges SET status = %s WHERE id = %s", (new_status, cid))

        return json_response(True, "Status updated.", new_status=new_status)
    finally:
        conn.close()

@app.route("/api/reset_college_password", methods=["POST"])
def reset_college_password():
    if session.get("role") != "super_admin":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cid = int(data.get("id") or 0)
    new_password = (data.get("new_password") or "").strip()

    if not cid or not new_password:
        return json_response(False, "College ID and new password are required.")
    if len(new_password) < 8:
        return json_response(False, "Password must be at least 8 characters.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            hashed = db.hash_password(new_password)
            cur.execute("UPDATE colleges SET password = %s WHERE id = %s", (hashed, cid))

        return json_response(True, "Password reset successfully.")
    finally:
        conn.close()

# -------------------------------------------------------------
# College Portal: Account & Certificate Management
# -------------------------------------------------------------
@app.route("/api/change_password", methods=["POST"])
def change_password():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    curr_pw = (data.get("current_password") or "").strip()
    new_pw = (data.get("new_password") or "").strip()

    if not curr_pw or not new_pw:
        return json_response(False, "All fields required.")
    if len(new_pw) < 8:
        return json_response(False, "Password must be at least 8 characters.")

    college_id = session.get("college_id")
    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT password FROM colleges WHERE id = %s LIMIT 1", (college_id,))
            col = cur.fetchone()

            if not col or not db.verify_password(curr_pw, col["password"]):
                return json_response(False, "Current password is incorrect.")

            new_hashed = db.hash_password(new_pw)
            cur.execute("UPDATE colleges SET password = %s WHERE id = %s", (new_hashed, college_id))

        return json_response(True, "Password changed successfully.")
    finally:
        conn.close()

@app.route("/api/get_certificates", methods=["GET"])
def get_certificates():
    role = session.get("role")
    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            if role == "college":
                college_id = session.get("college_id")
                cur.execute("""
                SELECT c.*, col.college_name
                FROM certificates c
                JOIN colleges col ON col.id = c.college_id
                WHERE c.college_id = %s
                ORDER BY c.created_at DESC
                """, (college_id,))
                certs = cur.fetchall()
            elif role == "super_admin":
                cur.execute("""
                SELECT c.*, col.college_name
                FROM certificates c
                JOIN colleges col ON col.id = c.college_id
                ORDER BY c.created_at DESC
                """)
                certs = cur.fetchall()
            elif role == "student":
                student_id = session.get("student_id")
                cur.execute("""
                SELECT c.*, col.college_name
                FROM certificates c
                JOIN colleges col ON col.id = c.college_id
                WHERE c.student_id = %s
                LIMIT 1
                """, (student_id,))
                cert = cur.fetchone()
                if not cert:
                    return json_response(False, "Certificate not found.")
                if cert.get("issue_date") and hasattr(cert["issue_date"], "isoformat"):
                    cert["issue_date"] = cert["issue_date"].isoformat()
                if cert.get("created_at") and hasattr(cert["created_at"], "isoformat"):
                    cert["created_at"] = cert["created_at"].isoformat()
                return json_response(True, "OK", certificate=cert)
            else:
                return json_response(False, "Unauthorized.")

        for cert in certs:
            if cert.get("issue_date") and hasattr(cert["issue_date"], "isoformat"):
                cert["issue_date"] = cert["issue_date"].isoformat()
            if cert.get("created_at") and hasattr(cert["created_at"], "isoformat"):
                cert["created_at"] = cert["created_at"].isoformat()

        return json_response(True, "OK", certificates=certs)
    finally:
        conn.close()

@app.route("/api/add_certificate", methods=["POST"])
def add_certificate():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    college_id = int(session.get("college_id"))
    college_name = session.get("college_name", "")

    student_name = (data.get("student_name") or "").strip()
    student_email = (data.get("student_email") or "").strip()
    student_phone = (data.get("student_phone") or "").strip()
    degree_type = (data.get("degree_type") or "").strip()
    course = (data.get("course") or "").strip()
    graduation_year = int(data.get("graduation_year") or 0)
    issue_date = (data.get("issue_date") or "").strip()
    template = (data.get("template") or "classic").strip()

    if not student_name or not student_email or not degree_type or not course or not graduation_year or not issue_date:
        return json_response(False, "All required fields must be filled.")

    if not re.match(r"^[^@]+@[^@]+\.[^@]+$", student_email):
        return json_response(False, "Invalid student email.")

    if template not in ["classic", "modern", "royal", "minimal"]:
        template = "classic"

    conn = db.get_connection()
    try:
        student_id = db.unique_student_id(conn)
        cert_id = db.unique_certificate_id(conn)

        # 1. Compute cryptographic SHA-256 fingerprint for certificate
        cert_payload = {
            "certificate_id": cert_id,
            "student_id": student_id,
            "student_name": student_name,
            "college_id": college_id,
            "degree_type": degree_type,
            "course": course,
            "graduation_year": graduation_year,
            "issue_date": issue_date
        }
        cert_hash = blockchain_service.compute_certificate_hash(cert_payload)

        # 2. Record on Blockchain (or generate cryptographic pending proof)
        bc_res = blockchain_service.record_certificate(
            cert_id=cert_id,
            student_name=student_name,
            college_name=college_name,
            degree_type=degree_type,
            course=course,
            graduation_year=graduation_year,
            cert_hash=cert_hash
        )

        bc_status = bc_res.get("status", "pending")
        bc_tx = bc_res.get("tx_hash")
        bc_block = bc_res.get("block_number")

        # 3. Store in MySQL
        with conn.cursor() as cur:
            cur.execute("""
            INSERT INTO certificates
              (college_id, student_id, certificate_id, student_name, student_email,
               student_phone, degree_type, course, graduation_year, issue_date, template,
               blockchain_hash, blockchain_tx, blockchain_block, blockchain_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                college_id, student_id, cert_id,
                student_name, student_email, student_phone,
                degree_type, course, graduation_year, issue_date, template,
                cert_hash, bc_tx, bc_block, bc_status
            ))

        return json_response(
            True, "Certificate created successfully.",
            student_id=student_id,
            certificate_id=cert_id,
            blockchain_status=bc_status,
            blockchain_hash=cert_hash,
            blockchain_tx=bc_tx
        )
    finally:
        conn.close()

@app.route("/api/update_certificate", methods=["POST"])
def update_certificate():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cid = int(data.get("id") or 0)
    college_id = int(session.get("college_id"))

    student_name = (data.get("student_name") or "").strip()
    student_email = (data.get("student_email") or "").strip()
    student_phone = (data.get("student_phone") or "").strip()
    degree_type = (data.get("degree_type") or "").strip()
    course = (data.get("course") or "").strip()
    graduation_year = int(data.get("graduation_year") or 0)
    issue_date = (data.get("issue_date") or "").strip()
    template = (data.get("template") or "classic").strip()

    if not cid or not student_name or not student_email or not degree_type or not course or not graduation_year or not issue_date:
        return json_response(False, "All required fields must be filled.")

    if not re.match(r"^[^@]+@[^@]+\.[^@]+$", student_email):
        return json_response(False, "Invalid email.")

    if template not in ["classic", "modern", "royal", "minimal"]:
        template = "classic"

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, certificate_id, student_id FROM certificates WHERE id = %s AND college_id = %s LIMIT 1", (cid, college_id))
            existing = cur.fetchone()
            if not existing:
                return json_response(False, "Certificate not found or access denied.")

            # Recompute hash
            cert_payload = {
                "certificate_id": existing["certificate_id"],
                "student_id": existing["student_id"],
                "student_name": student_name,
                "college_id": college_id,
                "degree_type": degree_type,
                "course": course,
                "graduation_year": graduation_year,
                "issue_date": issue_date
            }
            new_hash = blockchain_service.compute_certificate_hash(cert_payload)

            cur.execute("""
            UPDATE certificates
            SET student_name=%s, student_email=%s, student_phone=%s,
                degree_type=%s, course=%s, graduation_year=%s, issue_date=%s, template=%s,
                blockchain_hash=%s
            WHERE id=%s AND college_id=%s
            """, (
                student_name, student_email, student_phone,
                degree_type, course, graduation_year, issue_date, template,
                new_hash, cid, college_id
            ))

        return json_response(True, "Certificate updated successfully.")
    finally:
        conn.close()

@app.route("/api/delete_certificate", methods=["POST"])
def delete_certificate():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cid = int(data.get("id") or 0)
    college_id = int(session.get("college_id"))

    if not cid:
        return json_response(False, "Certificate ID required.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM certificates WHERE id = %s AND college_id = %s LIMIT 1", (cid, college_id))
            if not cur.fetchone():
                return json_response(False, "Certificate not found or access denied.")

            cur.execute("DELETE FROM certificates WHERE id = %s AND college_id = %s", (cid, college_id))

        return json_response(True, "Certificate deleted successfully.")
    finally:
        conn.close()

# -------------------------------------------------------------
# CSV Import and Export
# -------------------------------------------------------------
@app.route("/api/import_bulk", methods=["POST"])
def import_bulk():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    if "csv_file" not in request.files:
        return json_response(False, "No file uploaded.")

    file = request.files["csv_file"]
    college_id = int(session.get("college_id"))
    college_name = session.get("college_name", "")

    if not file.filename.lower().endswith(".csv"):
        return json_response(False, "Only CSV files are allowed.")

    try:
        stream = io.StringIO(file.stream.read().decode("utf-8-sig"), newline=None)
        reader = csv.DictReader(stream)
    except Exception as e:
        return json_response(False, f"Could not read CSV file: {str(e)}")

    required = ["student_name", "student_email", "degree_type", "course", "graduation_year", "issue_date"]
    headers = [h.strip() for h in (reader.fieldnames or [])]
    for req in required:
        if req not in headers:
            return json_response(False, f"Missing column: {req}. Required columns: {', '.join(required)}")

    success_count = 0
    errors = []
    row_num = 1

    conn = db.get_connection()
    try:
        for row in reader:
            row_num += 1
            cleaned = {k.strip(): (v or "").strip() for k, v in row.items()}
            student_name = cleaned.get("student_name", "")
            student_email = cleaned.get("student_email", "")
            student_phone = cleaned.get("student_phone", "")
            degree_type = cleaned.get("degree_type", "")
            course = cleaned.get("course", "")
            try:
                graduation_year = int(cleaned.get("graduation_year", 0))
            except ValueError:
                graduation_year = 0
            issue_date = cleaned.get("issue_date") or datetime.now().strftime("%Y-%m-%d")
            template = cleaned.get("template", "classic")
            if template not in ["classic", "modern", "royal", "minimal"]:
                template = "classic"

            if not student_name or not student_email or not degree_type or not course or not graduation_year:
                errors.append(f"Row {row_num}: missing required data.")
                continue

            if not re.match(r"^[^@]+@[^@]+\.[^@]+$", student_email):
                errors.append(f"Row {row_num}: invalid email '{student_email}'.")
                continue

            try:
                sid = db.unique_student_id(conn)
                cid = db.unique_certificate_id(conn)

                cert_payload = {
                    "certificate_id": cid,
                    "student_id": sid,
                    "student_name": student_name,
                    "college_id": college_id,
                    "degree_type": degree_type,
                    "course": course,
                    "graduation_year": graduation_year,
                    "issue_date": issue_date
                }
                cert_hash = blockchain_service.compute_certificate_hash(cert_payload)

                with conn.cursor() as cur:
                    cur.execute("""
                    INSERT INTO certificates
                      (college_id, student_id, certificate_id, student_name, student_email,
                       student_phone, degree_type, course, graduation_year, issue_date, template,
                       blockchain_hash, blockchain_status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
                    """, (
                        college_id, sid, cid,
                        student_name, student_email, student_phone,
                        degree_type, course, graduation_year, issue_date, template,
                        cert_hash
                    ))
                success_count += 1
            except Exception as e:
                errors.append(f"Row {row_num}: {str(e)}")

        return json_response(
            True, f"Import complete. {success_count} records added.",
            success_count=success_count,
            errors=errors
        )
    finally:
        conn.close()

@app.route("/api/export_csv", methods=["GET"])
def export_csv():
    if session.get("role") != "college":
        abort(403)

    college_id = int(session.get("college_id"))
    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT student_name, student_email, student_phone, degree_type, course,
                   graduation_year, issue_date, student_id, certificate_id, template, blockchain_status, created_at
            FROM certificates
            WHERE college_id = %s
            ORDER BY created_at DESC
            """, (college_id,))
            certs = cur.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Student Name", "Student Email", "Phone", "Degree", "Course",
            "Graduation Year", "Issue Date", "Student ID", "Certificate ID", "Template", "Blockchain Status", "Created At"
        ])
        for row in certs:
            writer.writerow([
                row.get("student_name", ""),
                row.get("student_email", ""),
                row.get("student_phone", ""),
                row.get("degree_type", ""),
                row.get("course", ""),
                row.get("graduation_year", ""),
                str(row.get("issue_date", "")),
                row.get("student_id", ""),
                row.get("certificate_id", ""),
                row.get("template", ""),
                row.get("blockchain_status", ""),
                str(row.get("created_at", ""))
            ])

        csv_data = output.getvalue()
        filename = f"certificates_{datetime.now().strftime('%Y-%m-%d')}.csv"
        return Response(
            csv_data,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename=\"{filename}\""}
        )
    finally:
        conn.close()

# -------------------------------------------------------------
# Certificate Rendering & Verification
# -------------------------------------------------------------
@app.route("/api/render_certificate", methods=["GET"])
def render_certificate():
    cert_id = (request.args.get("cert_id") or "").strip().upper()
    download = "download" in request.args
    is_print = "print" in request.args

    if not cert_id:
        return "<p style='font-family:sans-serif;color:red;padding:40px;'>Certificate ID is required.</p>", 400

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT c.*, col.college_name
            FROM certificates c
            JOIN colleges col ON col.id = c.college_id
            WHERE c.certificate_id = %s
            LIMIT 1
            """, (cert_id,))
            cert = cur.fetchone()

        if not cert:
            return "<p style='font-family:sans-serif;padding:40px;text-align:center;color:#ef4444;font-size:18px;'>❌ Certificate not found.</p>", 404

        template = cert.get("template") or "classic"
        if template not in ["classic", "modern", "royal", "minimal"]:
            template = "classic"

        # Format issue date
        raw_date = cert.get("issue_date")
        if raw_date:
            if isinstance(raw_date, str):
                try:
                    dt = datetime.strptime(raw_date, "%Y-%m-%d")
                    cert["formatted_issue_date"] = dt.strftime("%d %B %Y")
                except Exception:
                    cert["formatted_issue_date"] = raw_date
            elif hasattr(raw_date, "strftime"):
                cert["formatted_issue_date"] = raw_date.strftime("%d %B %Y")
        else:
            cert["formatted_issue_date"] = datetime.now().strftime("%d %B %Y")

        verify_url = f"{Config.VERIFY_URL}{cert['certificate_id']}"

        return render_template(
            "render_certificate.html",
            cert=cert,
            template=template,
            verify_url=verify_url,
            download=download,
            print=is_print
        )
    finally:
        conn.close()

@app.route("/api/verify", methods=["GET", "POST"])
def verify_certificate():
    data = request.get_json(silent=True) or request.values
    cert_id = (data.get("cert_id") or "").strip().upper()

    if not cert_id:
        return json_response(False, "Certificate ID is required.")

    if not re.match(r"^CERT-\d{4}-[A-Z0-9]{6}$", cert_id):
        return json_response(False, "INVALID_FORMAT", status="INVALID")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT c.certificate_id, c.student_name, c.degree_type, c.course,
                   c.graduation_year, c.issue_date, c.created_at,
                   c.blockchain_hash, c.blockchain_tx, c.blockchain_block, c.blockchain_status,
                   col.college_name
            FROM certificates c
            JOIN colleges col ON col.id = c.college_id
            WHERE c.certificate_id = %s
            LIMIT 1
            """, (cert_id,))
            cert = cur.fetchone()

        if not cert:
            return json_response(False, "Certificate not found.", status="INVALID")

        # Format dates
        if cert.get("issue_date") and hasattr(cert["issue_date"], "isoformat"):
            cert["issue_date"] = cert["issue_date"].isoformat()
        if cert.get("created_at") and hasattr(cert["created_at"], "isoformat"):
            cert["created_at"] = cert["created_at"].isoformat()

        # Check blockchain verification
        bc_verification = blockchain_service.verify_on_chain(cert_id, cert.get("blockchain_hash"))

        return json_response(
            True, "Certificate is valid.",
            status="VALID",
            certificate=cert,
            blockchain={
                "status": cert.get("blockchain_status", "not_recorded"),
                "hash": cert.get("blockchain_hash"),
                "tx_hash": cert.get("blockchain_tx"),
                "block": cert.get("blockchain_block"),
                "on_chain_verified": bc_verification.get("verified", False),
                "contract_address": bc_verification.get("contract_address")
            }
        )
    finally:
        conn.close()

# -------------------------------------------------------------
# Messaging: Email & WhatsApp
# -------------------------------------------------------------
@app.route("/api/send_email", methods=["POST"])
def send_email():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cid = int(data.get("cert_id") or 0)
    college_id = int(session.get("college_id"))

    if not cid:
        return json_response(False, "Certificate ID required.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT c.*, col.college_name
            FROM certificates c
            JOIN colleges col ON col.id = c.college_id
            WHERE c.id = %s AND c.college_id = %s
            LIMIT 1
            """, (cid, college_id))
            cert = cur.fetchone()

        if not cert:
            return json_response(False, "Certificate not found or access denied.")

        ok, msg = send_certificate_email(cert)
        return json_response(ok, msg)
    finally:
        conn.close()

@app.route("/api/send_bulk_email", methods=["POST"])
def send_bulk_email():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cert_ids = data.get("cert_ids") or []
    college_id = int(session.get("college_id"))

    if not cert_ids or not isinstance(cert_ids, list):
        return json_response(False, "No certificates selected.")

    valid_ids = [int(i) for i in cert_ids if str(i).isdigit() and int(i) > 0]
    if not valid_ids:
        return json_response(False, "Invalid certificate IDs.")

    conn = db.get_connection()
    try:
        placeholders = ",".join(["%s"] * len(valid_ids))
        with conn.cursor() as cur:
            cur.execute(f"""
            SELECT c.*, col.college_name
            FROM certificates c
            JOIN colleges col ON col.id = c.college_id
            WHERE c.id IN ({placeholders}) AND c.college_id = %s
            """, (*valid_ids, college_id))
            certs = cur.fetchall()

        if not certs:
            return json_response(False, "No valid certificates found.")

        sent = 0
        failed = 0
        errors = []

        for cert in certs:
            ok, msg = send_certificate_email(cert)
            if ok:
                sent += 1
            else:
                failed += 1
                errors.append(f"{cert.get('student_name', '')}: {msg}")

        return json_response(
            True, f"Done! {sent} email(s) sent, {failed} failed.",
            sent=sent,
            failed=failed,
            errors=errors
        )
    finally:
        conn.close()

@app.route("/api/share_whatsapp", methods=["POST"])
def share_whatsapp():
    if session.get("role") != "college":
        return json_response(False, "Unauthorized.")

    data = request.get_json(silent=True) or request.form
    cid = int(data.get("cert_id") or 0)
    college_id = int(session.get("college_id"))

    if not cid:
        return json_response(False, "Certificate ID required.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT c.student_name, c.student_id, c.certificate_id, c.student_phone, col.college_name
            FROM certificates c
            JOIN colleges col ON col.id = c.college_id
            WHERE c.id = %s AND c.college_id = %s
            LIMIT 1
            """, (cid, college_id))
            cert = cur.fetchone()

        if not cert:
            return json_response(False, "Certificate not found or access denied.")

        verify_url = f"{Config.VERIFY_URL}{cert['certificate_id']}"
        msg = (
            f"🎓 *EduVerify 2.0 - Certificate Ready*\n\n"
            f"Dear *{cert['student_name']}*,\n\n"
            f"Your graduation certificate from *{cert['college_name']}* is ready!\n\n"
            f"🔑 *Your Private Student ID* (keep safe):\n`{cert['student_id']}`\n\n"
            f"Use this ID to log in and view your certificate at:\n{Config.APP_URL}\n\n"
            f"📋 *Certificate ID* (for public verification):\n`{cert['certificate_id']}`\n\n"
            f"✅ Verify online: {verify_url}\n\n"
            f"_Powered by EduVerify 2.0_"
        )

        import urllib.parse
        encoded = urllib.parse.quote(msg)

        phone = re.sub(r"\D", "", cert.get("student_phone") or "")
        if phone and len(phone) >= 10:
            if len(phone) == 10:
                phone = "91" + phone
            wa_link = f"https://wa.me/{phone}?text={encoded}"
        else:
            wa_link = f"https://wa.me/?text={encoded}"

        return json_response(True, "WhatsApp link generated.", whatsapp_url=wa_link)
    finally:
        conn.close()

# -------------------------------------------------------------
# Blockchain Status and Sync API
# -------------------------------------------------------------
@app.route("/api/blockchain_status", methods=["GET"])
def blockchain_status_endpoint():
    status = blockchain_service.get_status()
    return json_response(True, "Blockchain node status", **status)

@app.route("/api/sync_blockchain", methods=["POST"])
def sync_blockchain():
    """Syncs pending unrecorded certificates to Ethereum smart contract."""
    if session.get("role") not in ("super_admin", "college"):
        return json_response(False, "Unauthorized.")

    if not blockchain_service.is_ready:
        return json_response(False, "Ethereum Smart Contract not ready. Please configure .env and deploy contract.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
            SELECT c.*, col.college_name
            FROM certificates c
            JOIN colleges col ON col.id = c.college_id
            WHERE c.blockchain_status IN ('pending', 'not_recorded', 'failed')
            LIMIT 50
            """)
            pending = cur.fetchall()

        synced = 0
        failed = 0
        for cert in pending:
            cert_hash = cert.get("blockchain_hash")
            if not cert_hash:
                cert_hash = blockchain_service.compute_certificate_hash(cert)

            bc_res = blockchain_service.record_certificate(
                cert_id=cert["certificate_id"],
                student_name=cert["student_name"],
                college_name=cert["college_name"],
                degree_type=cert["degree_type"],
                course=cert["course"],
                graduation_year=cert["graduation_year"],
                cert_hash=cert_hash
            )

            if bc_res.get("status") == "confirmed":
                with conn.cursor() as cur:
                    cur.execute("""
                    UPDATE certificates
                    SET blockchain_hash=%s, blockchain_tx=%s, blockchain_block=%s, blockchain_status='confirmed'
                    WHERE id=%s
                    """, (cert_hash, bc_res.get("tx_hash"), bc_res.get("block_number"), cert["id"]))
                synced += 1
            else:
                failed += 1

        return json_response(True, f"Synced {synced} certificates to blockchain. {failed} failed.", synced=synced, failed=failed)
    finally:
        conn.close()

# -------------------------------------------------------------
# Main Application Launcher
# -------------------------------------------------------------
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print(">>> Starting EduVerify 2.0 (Python Flask + MySQL + Blockchain)")
    print("=" * 60)
    # Automatically verify and migrate MySQL database
    db.init_db()

    print(f"\n[URL] Web Application running at: {Config.APP_URL}")
    print(f"[URL] Certificate Verification at: {Config.APP_URL}/?page=verify")
    print("=" * 60 + "\n")

    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
