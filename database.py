import sqlite3
import random
import json

DB_PATH = 'questions.db'

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS questions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                question    TEXT NOT NULL,
                type        TEXT NOT NULL CHECK(type IN ('mcq','tf')),
                options     TEXT,          -- JSON array for MCQ, NULL for T/F
                answer      TEXT NOT NULL, -- correct answer text
                explanation TEXT,
                topic       TEXT DEFAULT 'General',
                times_seen  INTEGER DEFAULT 0,
                times_correct INTEGER DEFAULT 0,
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()

# ─────────────────────────────────────────────
# CRUD
# ─────────────────────────────────────────────

def add_questions(questions: list) -> int:
    """Insert a list of question dicts. Returns number inserted."""
    inserted = 0
    with get_conn() as conn:
        for q in questions:
            qtype = q.get('type', 'mcq').lower()
            if qtype not in ('mcq', 'tf'):
                continue

            options = q.get('options')
            if qtype == 'mcq' and options:
                options_json = json.dumps(options)
            else:
                options_json = None

            answer = str(q.get('answer', '')).strip()
            question_text = str(q.get('question', '')).strip()
            if not question_text or not answer:
                continue

            # Normalise T/F answers
            if qtype == 'tf':
                answer = 'True' if answer.lower() in ('true', 't', 'yes', '1') else 'False'

            conn.execute('''
                INSERT INTO questions (question, type, options, answer, explanation, topic)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                question_text,
                qtype,
                options_json,
                answer,
                q.get('explanation', ''),
                q.get('topic', 'General')
            ))
            inserted += 1
        conn.commit()
    return inserted


def get_questions(topic=None, qtype=None, limit=50, shuffle=True) -> list:
    query = 'SELECT * FROM questions WHERE 1=1'
    params = []
    if topic and topic != 'All':
        query += ' AND topic = ?'
        params.append(topic)
    if qtype and qtype != 'all':
        query += ' AND type = ?'
        params.append(qtype)

    if shuffle:
        query += ' ORDER BY RANDOM()'
    else:
        query += ' ORDER BY id'

    query += ' LIMIT ?'
    params.append(limit)

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()

    result = []
    for row in rows:
        q = dict(row)
        if q['options']:
            q['options'] = json.loads(q['options'])
        result.append(q)
    return result


def get_topics() -> list:
    with get_conn() as conn:
        rows = conn.execute(
            'SELECT topic, COUNT(*) as count FROM questions GROUP BY topic ORDER BY topic'
        ).fetchall()
    return [{'topic': r['topic'], 'count': r['count']} for r in rows]


def record_answer(question_id: int, correct: bool):
    with get_conn() as conn:
        conn.execute('''
            UPDATE questions
            SET times_seen = times_seen + 1,
                times_correct = times_correct + ?
            WHERE id = ?
        ''', (1 if correct else 0, question_id))
        conn.commit()


def get_stats() -> dict:
    with get_conn() as conn:
        total = conn.execute('SELECT COUNT(*) FROM questions').fetchone()[0]
        seen = conn.execute('SELECT COUNT(*) FROM questions WHERE times_seen > 0').fetchone()[0]
        correct = conn.execute('SELECT SUM(times_correct) FROM questions').fetchone()[0] or 0
        attempts = conn.execute('SELECT SUM(times_seen) FROM questions').fetchone()[0] or 0

        by_topic = conn.execute('''
            SELECT topic,
                   COUNT(*) as total,
                   SUM(times_seen) as seen,
                   SUM(times_correct) as correct
            FROM questions
            GROUP BY topic
        ''').fetchall()

    return {
        'total_questions': total,
        'questions_seen': seen,
        'total_attempts': attempts,
        'total_correct': correct,
        'accuracy': round(correct / attempts * 100, 1) if attempts else 0,
        'by_topic': [dict(r) for r in by_topic]
    }


def reset_stats():
    with get_conn() as conn:
        conn.execute('UPDATE questions SET times_seen=0, times_correct=0')
        conn.commit()

def delete_all_questions() -> int:
    """Delete every question. Returns count of deleted rows."""
    with get_conn() as conn:
        count = conn.execute('SELECT COUNT(*) FROM questions').fetchone()[0]
        conn.execute('DELETE FROM questions')
        conn.execute('DELETE FROM sqlite_sequence WHERE name="questions"')
        conn.commit()
    return count

def delete_questions_by_topic(topic: str) -> int:
    """Delete all questions for a given topic. Returns count deleted."""
    with get_conn() as conn:
        count = conn.execute(
            'SELECT COUNT(*) FROM questions WHERE topic = ?', (topic,)
        ).fetchone()[0]
        conn.execute('DELETE FROM questions WHERE topic = ?', (topic,))
        conn.commit()
    return count
