"""
EduVerify 2.0 - Email Delivery Service
=====================================
Sends graduation credentials to students via SMTP (Gmail, SendGrid, Mailgun, etc.)
with rich HTML and responsive design.
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, Any, Tuple
from config import Config

def send_certificate_email(cert: Dict[str, Any]) -> Tuple[bool, str]:
    """Sends an email with private Student ID and Certificate ID to the student."""
    if not Config.MAIL_USERNAME or Config.MAIL_USERNAME == "your_gmail@gmail.com":
        return False, "Email not configured. Please set MAIL_USERNAME and MAIL_PASSWORD in .env."

    student_email = cert.get("student_email", "").strip()
    student_name = cert.get("student_name", "")
    college_name = cert.get("college_name", "Your College")
    student_id = cert.get("student_id", "")
    certificate_id = cert.get("certificate_id", "")
    degree_type = cert.get("degree_type", "")
    course = cert.get("course", "")
    graduation_year = cert.get("graduation_year", "")
    issue_date = str(cert.get("issue_date", ""))

    login_url = Config.APP_URL
    verify_url = f"{Config.VERIFY_URL}{certificate_id}"

    html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><style>
  body {{ font-family: "DM Sans", Arial, sans-serif; background:#f4f4f5; margin:0; padding:0; }}
  .wrapper {{ max-width:600px; margin:40px auto; background:#fff; border-radius:16px; overflow:hidden; box-shadow:0 4px 24px rgba(0,0,0,0.08); }}
  .header {{ background:linear-gradient(135deg,#18181b,#1e1a2e); padding:40px; text-align:center; }}
  .header h1 {{ color:#fff; font-size:28px; margin:0; letter-spacing:-1px; }}
  .header h1 span {{ color:#a78bfa; }}
  .header p {{ color:#94a3b8; font-size:14px; margin:8px 0 0; }}
  .body {{ padding:36px 40px; }}
  .greeting {{ font-size:20px; font-weight:700; color:#18181b; margin-bottom:8px; }}
  .text {{ font-size:15px; color:#52525b; line-height:1.7; margin-bottom:20px; }}
  .id-box {{ background:#f4f4f5; border-radius:12px; padding:20px 24px; margin:20px 0; border-left:4px solid #7c3aed; }}
  .id-label {{ font-size:11px; letter-spacing:2px; text-transform:uppercase; color:#a1a1aa; margin-bottom:6px; }}
  .id-value {{ font-family:monospace; font-size:20px; font-weight:700; color:#7c3aed; letter-spacing:2px; }}
  .cert-box {{ background:#f0fdf4; border-radius:12px; padding:20px 24px; margin:20px 0; border-left:4px solid #22c55e; }}
  .cert-label {{ font-size:11px; letter-spacing:2px; text-transform:uppercase; color:#a1a1aa; margin-bottom:6px; }}
  .cert-value {{ font-family:monospace; font-size:16px; font-weight:700; color:#16a34a; letter-spacing:2px; }}
  .details {{ background:#fafafa; border-radius:12px; padding:20px 24px; margin:20px 0; }}
  .detail-row {{ display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid #e4e4e7; }}
  .detail-row:last-child {{ border-bottom:none; }}
  .detail-key {{ color:#71717a; font-size:13px; }}
  .detail-val {{ color:#18181b; font-size:13px; font-weight:600; }}
  .btn-wrap {{ text-align:center; margin:28px 0; }}
  .btn {{ display:inline-block; background:#7c3aed; color:#fff; padding:14px 32px; border-radius:10px; text-decoration:none; font-weight:600; font-size:15px; }}
  .btn-verify {{ display:inline-block; background:#f4f4f5; color:#18181b; padding:10px 24px; border-radius:8px; text-decoration:none; font-size:13px; margin-top:10px; border:1px solid #e4e4e7; }}
  .footer {{ background:#f4f4f5; padding:24px 40px; text-align:center; }}
  .footer p {{ color:#a1a1aa; font-size:12px; margin:4px 0; }}
  .warning {{ background:#fef9c3; border-radius:8px; padding:12px 16px; font-size:13px; color:#854d0e; margin-top:16px; }}
</style></head>
<body>
<div class="wrapper">
  <div class="header">
    <h1>EduVerify <span>2.0</span></h1>
    <p>Digital Certificate Platform</p>
  </div>
  <div class="body">
    <div class="greeting">🎓 Congratulations, {student_name}!</div>
    <div class="text">Your graduation certificate has been officially issued by <strong>{college_name}</strong>. Please find your credentials below.</div>

    <div class="id-box">
      <div class="id-label">🔑 Your Private Student ID — Keep this secret</div>
      <div class="id-value">{student_id}</div>
    </div>
    <div class="warning">⚠️ Do NOT share your Student ID with anyone. It is your private login credential.</div>

    <div class="cert-box">
      <div class="cert-label">📋 Certificate ID — Share for verification</div>
      <div class="cert-value">{certificate_id}</div>
    </div>

    <div class="details">
      <div class="detail-row"><span class="detail-key">Degree</span><span class="detail-val">{degree_type}</span></div>
      <div class="detail-row"><span class="detail-key">Course</span><span class="detail-val">{course}</span></div>
      <div class="detail-row"><span class="detail-key">Year</span><span class="detail-val">{graduation_year}</span></div>
      <div class="detail-row"><span class="detail-key">Issue Date</span><span class="detail-val">{issue_date}</span></div>
      <div class="detail-row"><span class="detail-key">Issued By</span><span class="detail-val">{college_name}</span></div>
    </div>

    <div class="btn-wrap">
      <a href="{login_url}" class="btn">🎓 View My Certificate</a><br>
      <a href="{verify_url}" class="btn-verify">🔍 Verify Certificate</a>
    </div>

    <div class="text" style="font-size:13px;color:#71717a;">To view your certificate, go to <strong>{login_url}</strong> → Student Login → enter your Student ID above.</div>
  </div>
  <div class="footer">
    <p>This email was sent by <strong>EduVerify 2.0</strong> on behalf of {college_name}</p>
    <p>© EduVerify 2.0 · Digital Certificate Platform</p>
  </div>
</div>
</body></html>"""

    plain_body = (
        f"Congratulations {student_name}!\n\n"
        f"Your graduation certificate has been issued by {college_name}.\n\n"
        f"YOUR PRIVATE STUDENT ID (DO NOT SHARE):\n{student_id}\n\n"
        f"CERTIFICATE ID (for verification):\n{certificate_id}\n\n"
        f"Degree   : {degree_type}\n"
        f"Course   : {course}\n"
        f"Year     : {graduation_year}\n"
        f"Issued   : {issue_date}\n\n"
        f"View certificate: {login_url}\n"
        f"Verify certificate: {verify_url}\n\n"
        f"Powered by EduVerify 2.0"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"🎓 Your Graduation Certificate — {certificate_id}"
    msg["From"] = f"{Config.MAIL_FROM_NAME} <{Config.MAIL_FROM_EMAIL}>"
    msg["To"] = student_email

    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        server = smtplib.SMTP(Config.MAIL_HOST, Config.MAIL_PORT, timeout=15)
        if Config.MAIL_ENCRYPTION.lower() in ("tls", "starttls"):
            server.starttls()
        server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
        server.sendmail(Config.MAIL_FROM_EMAIL, [student_email], msg.as_string())
        server.quit()
        return True, f"Email sent successfully to {student_email}"
    except Exception as e:
        return False, f"Failed to send email: {str(e)}"
