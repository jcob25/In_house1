from flask import Flask, request, jsonify
import sqlite3
from sqlite3 import Row
import re
from flask_cors import CORS
import pdfplumber
import os

# ---------- Config ----------
DB = 'candidates.db'
app = Flask(__name__)
CORS(app)
app.config['JSON_SORT_KEYS'] = False

# Upload folder for resumes
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# ---------- Helper Functions ----------
def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = Row
    return conn

def tokenize(text):
    if not text:
        return []
    return re.findall(r"[a-zA-Z0-9#+]+", text.lower())

def score_candidate_for_job(candidate, job):
    cand_skills = set([s.lower() for s in candidate.get('skills', [])])
    job_skills = set([s.lower() for s in job.get('skills', [])])
    overlap = len(cand_skills & job_skills)
    overlap_score = overlap / max(len(job_skills), 1)
    cand_exp = float(candidate.get('years_exp', 0))
    job_min = float(job.get('min_years', 0))
    exp_score = min(1.0, cand_exp / job_min) if job_min > 0 else 1.0
    job_keywords = tokenize(job.get('title', '') + ' ' + job.get('description', ''))
    summary_tokens = tokenize(candidate.get('summary', ''))
    kw_matches = sum(1 for k in job_keywords if k in summary_tokens)
    kw_score = kw_matches / max(len(job_keywords), 1)
    score = 0.5 * overlap_score + 0.3 * exp_score + 0.2 * kw_score
    return round(score, 4)

# ---------- API Routes ----------
@app.route('/candidates', methods=['GET'])
def list_candidates():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, name, years_exp, summary FROM candidates")
    rows = cur.fetchall()
    data = []
    for r in rows:
        cid = r['id']
        cur2 = conn.execute("SELECT skill FROM candidate_skills WHERE candidate_id=?", (cid,))
        skills = [x[0] for x in cur2.fetchall()]
        data.append({
            'id': cid,
            'name': r['name'],
            'years_exp': r['years_exp'],
            'summary': r['summary'],
            'skills': skills
        })
    conn.close()
    return jsonify(data)

@app.route('/jobs', methods=['GET'])
def list_jobs():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, title, description, min_years FROM jobs")
    rows = cur.fetchall()
    data = []
    for r in rows:
        jid = r['id']
        cur2 = conn.execute("SELECT skill FROM job_skills WHERE job_id=?", (jid,))
        skills = [x[0] for x in cur2.fetchall()]
        data.append({
            'id': jid,
            'title': r['title'],
            'description': r['description'],
            'min_years': r['min_years'],
            'skills': skills
        })
    conn.close()
    return jsonify(data)

@app.route('/add_job', methods=['POST'])
def add_job():
    payload = request.json
    title = payload.get('title')
    description = payload.get('description', '')
    min_years = payload.get('min_years', 0)
    skills = payload.get('skills', [])
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO jobs (title, description, min_years) VALUES (?, ?, ?)",
                (title, description, min_years))
    job_id = cur.lastrowid
    for s in skills:
        cur.execute("INSERT INTO job_skills (job_id, skill) VALUES (?, ?)", (job_id, s))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok', 'job_id': job_id})

@app.route('/upload_resume_file', methods=['POST'])
def upload_resume_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
    file.save(filepath)

    text = ""
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            text += page.extract_text() + "\n"

    exp_match = re.search(r"(\d+(\.\d+)?)\s+years?", text, re.IGNORECASE)
    years_exp = float(exp_match.group(1)) if exp_match else 0
    common_skills = ['python', 'flask', 'django', 'react', 'javascript', 
                     'css', 'html', 'pandas', 'machine learning', 'sql', 'java']
    skills = [skill for skill in common_skills if re.search(skill, text, re.IGNORECASE)]
    summary = text[:200]
    name = request.form.get('name', file.filename.split('.')[0])

    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO candidates (name, years_exp, summary) VALUES (?, ?, ?)",
                (name, years_exp, summary))
    cid = cur.lastrowid
    for s in skills:
        cur.execute("INSERT INTO candidate_skills (candidate_id, skill) VALUES (?, ?)", (cid, s))
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "candidate_id": cid,
        "name": name,
        "years_exp": years_exp,
        "skills": skills,
        "summary": summary
    })

@app.route('/match/<int:job_id>', methods=['GET'])
def match_job(job_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, title, description, min_years FROM jobs WHERE id=?", (job_id,))
    job_row = cur.fetchone()
    if not job_row:
        return jsonify({'error': 'job not found'}), 404
    jid = job_row['id']
    cur2 = conn.execute("SELECT skill FROM job_skills WHERE job_id=?", (jid,))
    job_skills = [x[0] for x in cur2.fetchall()]
    job = {
        'id': jid,
        'title': job_row['title'],
        'description': job_row['description'],
        'min_years': job_row['min_years'],
        'skills': job_skills
    }

    candidates = []
    for c in conn.execute("SELECT id, name, years_exp, summary FROM candidates"):
        cid = c['id']
        cur3 = conn.execute("SELECT skill FROM candidate_skills WHERE candidate_id=?", (cid,))
        cskills = [x[0] for x in cur3.fetchall()]
        cand = {
            'id': cid,
            'name': c['name'],
            'years_exp': c['years_exp'],
            'summary': c['summary'],
            'skills': cskills
        }
        cand['score'] = score_candidate_for_job(cand, job)
        candidates.append(cand)

    conn.close()
    candidates_sorted = sorted(candidates, key=lambda x: x['score'], reverse=True)
    return jsonify({'job': job, 'matches': candidates_sorted})

# ---------- Delete candidate ----------
@app.route('/delete_candidate/<int:candidate_id>', methods=['DELETE'])
def delete_candidate(candidate_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM candidate_skills WHERE candidate_id=?", (candidate_id,))
    cur.execute("DELETE FROM candidates WHERE id=?", (candidate_id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "message": f"Candidate {candidate_id} deleted"})

# ---------- Run ----------
if __name__ == '__main__':
    app.run(debug=True)
