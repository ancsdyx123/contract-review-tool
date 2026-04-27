import os
import threading
import time
import uuid

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file

load_dotenv()

from extractor import extract_text
from generator import generate_all
from reviewer import analyze_contract

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB

BASE_DIR   = os.path.dirname(__file__)
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

ALLOWED_EXT = {"docx", "pdf"}


def _ext(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _cleanup(job_id: str, delay: int = 300):
    def _delete():
        time.sleep(delay)
        for suffix in ["_report.docx", "_annotated.docx", "_revised.docx"]:
            try:
                os.remove(os.path.join(OUTPUT_DIR, f"{job_id}{suffix}"))
            except OSError:
                pass
        try:
            for f in os.listdir(UPLOAD_DIR):
                if f.startswith(job_id):
                    os.remove(os.path.join(UPLOAD_DIR, f))
        except OSError:
            pass
    threading.Thread(target=_delete, daemon=True).start()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    if "contract" not in request.files:
        return jsonify({"error": "未收到文件"}), 400

    file  = request.files["contract"]
    party = request.form.get("party", "乙方")
    ext   = _ext(file.filename)

    if ext not in ALLOWED_EXT:
        return jsonify({"error": "仅支持 .docx 和 .pdf 文件"}), 400

    job_id      = str(uuid.uuid4())[:8]
    upload_path = os.path.join(UPLOAD_DIR, f"{job_id}.{ext}")
    file.save(upload_path)

    try:
        text     = extract_text(upload_path, ext)
        analysis = analyze_contract(text, party)
        generate_all(analysis, text, job_id, OUTPUT_DIR)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        _cleanup(job_id)

    return jsonify({"job_id": job_id})


@app.route("/download/<job_id>/<doc_type>")
def download(job_id, doc_type):
    names = {
        "report":    ("审查报告", f"{job_id}_report.docx"),
        "annotated": ("标注修订版", f"{job_id}_annotated.docx"),
        "revised":   ("修改版合同", f"{job_id}_revised.docx"),
    }
    if doc_type not in names:
        return "Not found", 404

    label, filename = names[doc_type]
    path = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(path):
        return "文件已过期，请重新上传", 404

    return send_file(path, as_attachment=True, download_name=f"{label}.docx")


if __name__ == "__main__":
    app.run(debug=False, port=5000)
