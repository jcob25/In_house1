import sqlite3
DB='candidates.db'

conn = sqlite3.connect(DB)
c = conn.cursor()

# drop and recreate tables
c.executescript('''
DROP TABLE IF EXISTS candidates;
DROP TABLE IF EXISTS candidate_skills;
DROP TABLE IF EXISTS jobs;
DROP TABLE IF EXISTS job_skills;

CREATE TABLE candidates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT,
  years_exp REAL,
  summary TEXT
);

CREATE TABLE candidate_skills (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  candidate_id INTEGER,
  skill TEXT
);

CREATE TABLE jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT,
  description TEXT,
  min_years REAL
);

CREATE TABLE job_skills (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER,
  skill TEXT
);
''')

# sample data
c.execute("INSERT INTO candidates (name, years_exp, summary) VALUES (?, ?, ?)", ("Alice Kumar", 4.0, "Backend engineer experienced in Python, Flask, REST APIs"))
c.execute("INSERT INTO candidates (name, years_exp, summary) VALUES (?, ?, ?)", ("Bob Singh", 2.5, "Frontend dev skilled in React, JS, CSS. Interested in UX"))
c.execute("INSERT INTO candidates (name, years_exp, summary) VALUES (?, ?, ?)", ("Carol Das", 6.0, "Data scientist; Python, pandas, scikit-learn, ML pipelines"))

skills = [
    (1, 'python'), (1, 'flask'), (1, 'rest'),
    (2, 'javascript'), (2, 'react'), (2, 'css'),
    (3, 'python'), (3, 'pandas'), (3, 'machine learning')
]
for cid, skill in skills:
    c.execute("INSERT INTO candidate_skills (candidate_id, skill) VALUES (?, ?)", (cid, skill))

# sample jobs
c.execute("INSERT INTO jobs (title, description, min_years) VALUES (?, ?, ?)", ("Backend Engineer", "Build RESTful services using Python/Flask", 3))
c.execute("INSERT INTO jobs (title, description, min_years) VALUES (?, ?, ?)", ("Frontend Engineer", "Work on React apps and modern frontend stack", 2))



job_skills = [
    (1, 'python'), (1, 'flask'), (1, 'rest'),
    (2, 'javascript'), (2, 'react')
]
for jid, skill in job_skills:
    c.execute("INSERT INTO job_skills (job_id, skill) VALUES (?, ?)", (jid, skill))

conn.commit()
conn.close()
print('DB created and seeded: candidates.db')
