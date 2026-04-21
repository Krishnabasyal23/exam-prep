from flask import Flask, render_template, request, jsonify
import json
import os
from database import init_db, get_questions, add_questions, get_stats, get_topics, reset_stats, record_answer, delete_all_questions, delete_questions_by_topic
from pdf_processor import process_pdf_with_claude

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max

os.makedirs('uploads', exist_ok=True)
init_db()

# ─────────────────────────────────────────────
# GAME ROUTES
# ─────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/admin')
def admin():
    return render_template('admin.html')

# ─────────────────────────────────────────────
# QUESTION API
# ─────────────────────────────────────────────

@app.route('/api/questions')
def api_questions():
    topic = request.args.get('topic', None)
    qtype = request.args.get('type', None)   # 'mcq' or 'tf'
    limit = int(request.args.get('limit', 50))
    shuffle = request.args.get('shuffle', 'true').lower() == 'true'
    questions = get_questions(topic=topic, qtype=qtype, limit=limit, shuffle=shuffle)
    return jsonify(questions)

@app.route('/api/topics')
def api_topics():
    topics = get_topics()
    return jsonify(topics)

@app.route('/api/stats')
def api_stats():
    stats = get_stats()
    return jsonify(stats)

@app.route('/api/answer', methods=['POST'])
def api_answer():
    data = request.json
    question_id = data.get('question_id')
    correct = data.get('correct', False)
    record_answer(question_id, correct)
    return jsonify({'ok': True})

@app.route('/api/reset_stats', methods=['POST'])
def api_reset_stats():
    reset_stats()
    return jsonify({'ok': True})

@app.route('/api/delete/all', methods=['POST'])
def api_delete_all():
    """Wipe every question from the database — fresh start for a new subject."""
    count = delete_all_questions()
    return jsonify({'ok': True, 'deleted': count})

@app.route('/api/delete/topic', methods=['POST'])
def api_delete_topic():
    """Delete all questions belonging to a specific topic."""
    topic = request.json.get('topic', '').strip()
    if not topic:
        return jsonify({'error': 'No topic provided'}), 400
    count = delete_questions_by_topic(topic)
    return jsonify({'ok': True, 'deleted': count, 'topic': topic})

# ─────────────────────────────────────────────
# IMPORT ROUTES
# ─────────────────────────────────────────────

@app.route('/api/import/json', methods=['POST'])
def import_json():
    """
    Import questions from NotebookLM or any JSON.
    Accepts a JSON body or a .json file upload.

    Expected format (array of objects):
    [
      {
        "question": "What is X?",
        "type": "mcq",           // "mcq" or "tf"
        "options": ["A","B","C","D"],   // mcq only
        "answer": "A",           // for mcq: option text or A/B/C/D; for tf: "True"/"False"
        "explanation": "...",    // optional
        "topic": "Chapter 1"     // optional
      },
      ...
    ]
    """
    try:
        if request.content_type and 'multipart/form-data' in request.content_type:
            file = request.files.get('file')
            if not file:
                return jsonify({'error': 'No file uploaded'}), 400
            raw = file.read().decode('utf-8')
            questions = json.loads(raw)
        else:
            questions = request.json
            if not questions:
                return jsonify({'error': 'No JSON data'}), 400

        count = add_questions(questions)
        return jsonify({'ok': True, 'imported': count})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/import/pdf', methods=['POST'])
def import_pdf():
    """Upload one or more PDFs; Claude reads them and generates questions."""
    api_key = request.form.get('api_key', '').strip()
    if not api_key:
        return jsonify({'error': 'Anthropic API key required'}), 400

    files = request.files.getlist('pdfs')
    if not files:
        return jsonify({'error': 'No PDF files uploaded'}), 400

    num_questions = int(request.form.get('num_questions', 30))
    topic = request.form.get('topic', 'General')

    total_imported = 0
    errors = []

    for f in files:
        if not f.filename.lower().endswith('.pdf'):
            errors.append(f'{f.filename}: not a PDF')
            continue
        path = os.path.join(app.config['UPLOAD_FOLDER'], f.filename)
        f.save(path)
        try:
            questions = process_pdf_with_claude(path, api_key, num_questions, topic)
            count = add_questions(questions)
            total_imported += count
        except Exception as e:
            errors.append(f'{f.filename}: {str(e)}')

    return jsonify({'ok': True, 'imported': total_imported, 'errors': errors})


if __name__ == '__main__':
    print("🎮 Exam Prep Game running at http://localhost:5000")
    app.run(debug=True, port=5000)
