"""
notebooklm_import.py
────────────────────
Converts NotebookLM exported questions into the database format
and imports them directly. Run from the exam-prep folder.

Usage:
    python notebooklm_import.py questions.json --topic "Chapter 3"
    python notebooklm_import.py questions.txt  --topic "Midterm"   (text format)

NotebookLM JSON format (what you copy from NotebookLM study guide):
[
  {
    "question": "...",
    "choices": ["A. ...", "B. ...", "C. ...", "D. ..."],
    "answer": "A",
    "type": "multiple_choice"
  },
  {
    "question": "...",
    "answer": "True",
    "type": "true_false"
  }
]

This script also handles the raw text format from NotebookLM.
"""
import sys
import json
import argparse
import re

def convert_notebooklm_json(raw_questions, topic='General'):
    """Convert NotebookLM JSON to our DB format."""
    converted = []
    for q in raw_questions:
        qtype_raw = q.get('type', 'multiple_choice').lower()

        if 'true' in qtype_raw or 'false' in qtype_raw or 'tf' in qtype_raw:
            qtype = 'tf'
            answer = q.get('answer', 'True')
            if answer in ('A', 'B', 'C', 'D'):
                answer = 'True' if answer == 'A' else 'False'
            converted.append({
                'question': q.get('question', '').strip(),
                'type': 'tf',
                'options': None,
                'answer': answer,
                'explanation': q.get('explanation', q.get('rationale', '')),
                'topic': q.get('topic', topic)
            })
        else:
            qtype = 'mcq'
            choices = q.get('choices', q.get('options', []))
            # Strip "A. ", "B. " prefixes if present
            clean_choices = []
            for c in choices:
                c = re.sub(r'^[A-Da-d][.)]\s*', '', str(c)).strip()
                clean_choices.append(c)

            raw_answer = str(q.get('answer', 'A')).strip()
            # If answer is A/B/C/D, resolve to text
            letter_map = {'A': 0, 'B': 1, 'C': 2, 'D': 3}
            if raw_answer.upper() in letter_map and clean_choices:
                idx = letter_map[raw_answer.upper()]
                answer_text = clean_choices[idx] if idx < len(clean_choices) else raw_answer
            else:
                answer_text = re.sub(r'^[A-Da-d][.)]\s*', '', raw_answer).strip()

            converted.append({
                'question': q.get('question', '').strip(),
                'type': 'mcq',
                'options': clean_choices,
                'answer': answer_text,
                'explanation': q.get('explanation', q.get('rationale', '')),
                'topic': q.get('topic', topic)
            })

    return converted


def parse_text_format(text, topic='General'):
    """
    Parse plain text Q&A format like:
        1. What is X?
        A) Option one
        B) Option two
        C) Option three
        D) Option four
        Answer: B

    or True/False:
        5. X is always true.
        Answer: False
    """
    questions = []
    # Split by numbered questions
    blocks = re.split(r'\n\s*\d+\.\s+', '\n' + text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue

        lines = block.split('\n')
        question_text = lines[0].strip()

        options = []
        answer_raw = ''
        explanation = ''

        for line in lines[1:]:
            line = line.strip()
            opt_match = re.match(r'^([A-Da-d])[).]\s*(.+)', line)
            ans_match = re.match(r'^[Aa]nswer:\s*(.+)', line)
            exp_match = re.match(r'^[Ee]xplanation:\s*(.+)', line)

            if opt_match:
                options.append(opt_match.group(2).strip())
            elif ans_match:
                answer_raw = ans_match.group(1).strip()
            elif exp_match:
                explanation = exp_match.group(1).strip()

        if not question_text:
            continue

        if options:
            letter_map = {'A': 0, 'B': 1, 'C': 2, 'D': 3,
                          'a': 0, 'b': 1, 'c': 2, 'd': 3}
            if answer_raw.upper() in ('A', 'B', 'C', 'D') and options:
                idx = letter_map.get(answer_raw, 0)
                answer_text = options[idx] if idx < len(options) else answer_raw
            else:
                answer_text = answer_raw

            questions.append({
                'question': question_text,
                'type': 'mcq',
                'options': options,
                'answer': answer_text,
                'explanation': explanation,
                'topic': topic
            })
        else:
            # T/F
            answer = 'True' if answer_raw.lower() in ('true', 't', 'yes') else 'False'
            questions.append({
                'question': question_text,
                'type': 'tf',
                'options': None,
                'answer': answer,
                'explanation': explanation,
                'topic': topic
            })

    return questions


def main():
    parser = argparse.ArgumentParser(description='Import NotebookLM questions into the exam DB')
    parser.add_argument('file', help='Path to questions.json or questions.txt')
    parser.add_argument('--topic', default='General', help='Topic/chapter label')
    parser.add_argument('--dry-run', action='store_true', help='Preview without importing')
    args = parser.parse_args()

    with open(args.file, 'r', encoding='utf-8') as f:
        content = f.read().strip()

    if args.file.endswith('.json') or content.startswith('['):
        raw = json.loads(content)
        questions = convert_notebooklm_json(raw, topic=args.topic)
    else:
        questions = parse_text_format(content, topic=args.topic)

    print(f"✅ Parsed {len(questions)} questions")

    mcq = sum(1 for q in questions if q['type'] == 'mcq')
    tf  = sum(1 for q in questions if q['type'] == 'tf')
    print(f"   MCQ: {mcq}  |  True/False: {tf}")

    if args.dry_run:
        print("\n--- DRY RUN (first 3 questions) ---")
        for q in questions[:3]:
            print(json.dumps(q, indent=2))
        return

    # Import into DB
    import sys, os
    sys.path.insert(0, os.path.dirname(__file__))
    from database import init_db, add_questions
    init_db()
    count = add_questions(questions)
    print(f"🎉 Imported {count} questions into questions.db  (topic: '{args.topic}')")


if __name__ == '__main__':
    main()
