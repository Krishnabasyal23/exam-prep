"""
pdf_processor.py
Reads a PDF and uses Claude to generate MCQ + T/F questions from it.
"""
import base64
import json
import re
import anthropic


def pdf_to_base64(path: str) -> str:
    with open(path, 'rb') as f:
        return base64.standard_b64encode(f.read()).decode('utf-8')


def process_pdf_with_claude(pdf_path: str, api_key: str, num_questions: int = 30, topic: str = 'General') -> list:
    """
    Send a PDF to Claude and get back a list of question dicts.
    Returns a list ready to be passed to add_questions().
    """
    client = anthropic.Anthropic(api_key=api_key)
    pdf_data = pdf_to_base64(pdf_path)

    mcq_count = round(num_questions * 0.65)
    tf_count = num_questions - mcq_count

    prompt = f"""You are an expert exam question writer. I am giving you a PDF study document.

Your task: Generate exactly {mcq_count} multiple-choice questions and {tf_count} true/false questions based on the content of this document.

Rules:
- Questions must be based ONLY on content in the document
- MCQ questions must have exactly 4 options (A, B, C, D)
- Vary difficulty: mix easy recall, medium comprehension, and hard application questions
- Include a brief explanation for each answer
- Topic label for all questions: "{topic}"

Return ONLY a valid JSON array. No markdown, no code blocks, no extra text. Example format:

[
  {{
    "question": "What is the primary purpose of X?",
    "type": "mcq",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "answer": "Option B",
    "explanation": "Option B is correct because...",
    "topic": "{topic}"
  }},
  {{
    "question": "X is always greater than Y.",
    "type": "tf",
    "options": null,
    "answer": "False",
    "explanation": "This is false because...",
    "topic": "{topic}"
  }}
]

Generate {mcq_count} MCQ and {tf_count} T/F questions now:"""

    response = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=8000,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": pdf_data
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }
        ]
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if Claude added them
    raw = re.sub(r'^```(?:json)?\s*', '', raw)
    raw = re.sub(r'\s*```$', '', raw)

    questions = json.loads(raw)

    # Ensure topic is set
    for q in questions:
        if not q.get('topic'):
            q['topic'] = topic

    return questions


def process_pdf_text_only(pdf_path: str, api_key: str, num_questions: int = 30, topic: str = 'General') -> list:
    """
    Fallback: extract text from PDF using pypdf then send as text to Claude.
    Use this if the PDF document upload fails.
    """
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ImportError("Install pypdf: pip install pypdf")

    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"

    # Truncate to avoid token limits (keep first ~30000 chars)
    text = text[:30000]

    client = anthropic.Anthropic(api_key=api_key)
    mcq_count = round(num_questions * 0.65)
    tf_count = num_questions - mcq_count

    prompt = f"""You are an expert exam question writer. Here is study material extracted from a PDF:

---
{text}
---

Generate exactly {mcq_count} multiple-choice questions and {tf_count} true/false questions based on this content.
Topic label: "{topic}"

Return ONLY a valid JSON array with this structure:
[
  {{
    "question": "...",
    "type": "mcq",
    "options": ["A", "B", "C", "D"],
    "answer": "correct option text",
    "explanation": "why this is correct",
    "topic": "{topic}"
  }},
  {{
    "question": "...",
    "type": "tf",
    "options": null,
    "answer": "True" or "False",
    "explanation": "why",
    "topic": "{topic}"
  }}
]"""

    response = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()
    raw = re.sub(r'^```(?:json)?\s*', '', raw)
    raw = re.sub(r'\s*```$', '', raw)

    return json.loads(raw)
