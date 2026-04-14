/* ═══════════════════════════════════════════════════
   ExamAce — Game Logic
   ═══════════════════════════════════════════════════ */

// ─── State ───────────────────────────────────────────
const state = {
  questions:    [],
  index:        0,
  score:        0,
  correct:      0,
  streak:       0,
  bestStreak:   0,
  answered:     false,
  settings: {
    topic:  'All',
    type:   'all',
    limit:  25
  }
};

// ─── Screens ──────────────────────────────────────────
function showScreen(id) {
  document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
  document.getElementById(id).classList.add('active');
}

// ─── Lobby ────────────────────────────────────────────
async function initLobby() {
  showScreen('screen-lobby');
  await loadTopics();
  await loadLobbyStats();
}

async function loadTopics() {
  try {
    const res = await fetch('/api/topics');
    const topics = await res.json();
    const sel = document.getElementById('topic-select');
    sel.innerHTML = '<option value="All">All Topics</option>';
    for (const t of topics) {
      const opt = document.createElement('option');
      opt.value = t.topic;
      opt.textContent = `${t.topic}  (${t.count})`;
      sel.appendChild(opt);
    }
  } catch(e) { console.warn('Could not load topics', e); }
}

async function loadLobbyStats() {
  try {
    const res = await fetch('/api/stats');
    const s = await res.json();
    document.getElementById('stat-total').textContent = s.total_questions;
    document.getElementById('stat-seen').textContent  = s.questions_seen;
    document.getElementById('stat-acc').textContent   = s.accuracy + '%';
  } catch(e) {}
}

// Toggle button groups
function setupToggleGroup(groupId, stateKey) {
  const group = document.getElementById(groupId);
  group.querySelectorAll('.toggle-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      group.querySelectorAll('.toggle-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      state.settings[stateKey] = btn.dataset.val;
    });
  });
}

setupToggleGroup('type-group',  'type');
setupToggleGroup('count-group', 'limit');

document.getElementById('topic-select').addEventListener('change', e => {
  state.settings.topic = e.target.value;
});

document.getElementById('btn-start').addEventListener('click', startGame);
document.getElementById('btn-quit').addEventListener('click', () => {
  if (confirm('Quit this session?')) endGame();
});
document.getElementById('btn-play-again').addEventListener('click', startGame);
document.getElementById('btn-home').addEventListener('click', initLobby);

// ─── Game Start ───────────────────────────────────────
async function startGame() {
  const { topic, type, limit } = state.settings;
  const url = `/api/questions?topic=${encodeURIComponent(topic)}&type=${type}&limit=${limit}&shuffle=true`;

  try {
    const res = await fetch(url);
    const questions = await res.json();
    if (!questions.length) {
      alert('No questions found! Import some questions first via /admin.');
      return;
    }

    state.questions  = questions;
    state.index      = 0;
    state.score      = 0;
    state.correct    = 0;
    state.streak     = 0;
    state.bestStreak = 0;
    state.answered   = false;

    showScreen('screen-game');
    renderQuestion();
  } catch(e) {
    alert('Error loading questions: ' + e.message);
  }
}

// ─── Render Question ──────────────────────────────────
function renderQuestion() {
  const q = state.questions[state.index];
  if (!q) { endGame(); return; }

  state.answered = false;

  const total = state.questions.length;
  const idx   = state.index + 1;

  // Header
  document.getElementById('q-counter').textContent  = `Q ${idx} / ${total}`;
  document.getElementById('topic-badge').textContent = q.topic || 'General';
  document.getElementById('score-val').textContent   = state.score;
  document.getElementById('streak-val').textContent  = state.streak;

  // Progress bar
  document.getElementById('progress-bar').style.width = ((idx - 1) / total * 100) + '%';

  // Question
  document.getElementById('q-type-badge').textContent = q.type === 'mcq' ? 'MCQ' : 'TRUE / FALSE';
  document.getElementById('question-text').textContent = q.question;

  // Hide feedback
  const fp = document.getElementById('feedback-panel');
  fp.style.display = 'none';

  const optGrid = document.getElementById('options-grid');
  const tfBtns  = document.getElementById('tf-buttons');

  if (q.type === 'tf') {
    optGrid.style.display = 'none';
    tfBtns.style.display  = 'flex';
    // Reset TF buttons
    tfBtns.querySelectorAll('.tf-btn').forEach(b => {
      b.disabled = false;
      b.className = 'tf-btn';
    });
    tfBtns.querySelectorAll('.tf-btn').forEach(btn => {
      btn.onclick = () => handleAnswer(btn.dataset.ans, q, btn);
    });
  } else {
    optGrid.style.display = 'grid';
    tfBtns.style.display  = 'none';
    optGrid.innerHTML = '';

    const letters = ['A', 'B', 'C', 'D'];
    (q.options || []).forEach((opt, i) => {
      const btn = document.createElement('button');
      btn.className = 'option-btn';
      btn.innerHTML = `<span class="opt-letter">${letters[i]}</span> ${escapeHtml(opt)}`;
      btn.onclick = () => handleAnswer(opt, q, btn);
      optGrid.appendChild(btn);
    });
  }
}

// ─── Handle Answer ────────────────────────────────────
function handleAnswer(selected, question, clickedEl) {
  if (state.answered) return;
  state.answered = true;

  const correct = isCorrect(selected, question.answer);

  // Disable all buttons
  disableAllButtons();

  // Highlight correct / wrong
  if (question.type === 'tf') {
    document.querySelectorAll('.tf-btn').forEach(b => {
      if (isCorrect(b.dataset.ans, question.answer)) b.classList.add('correct');
    });
    if (!correct) clickedEl.classList.add('wrong');
  } else {
    document.querySelectorAll('.option-btn').forEach(btn => {
      // Find button text content (strip the letter span)
      const text = btn.childNodes[1]?.textContent?.trim() || btn.textContent.replace(/^[ABCD]\s*/, '').trim();
      if (isCorrect(text, question.answer)) btn.classList.add('correct');
    });
    if (!correct) clickedEl.classList.add('wrong');
  }

  // Update state
  if (correct) {
    state.correct++;
    state.streak++;
    if (state.streak > state.bestStreak) state.bestStreak = state.streak;

    // Score: base 10 + streak bonus
    const bonus = Math.min(state.streak - 1, 5) * 2;
    const pts   = 10 + bonus;
    state.score += pts;

    animateScore();
    if (state.streak >= 3) animateStreak();
  } else {
    state.streak = 0;
  }

  document.getElementById('score-val').textContent  = state.score;
  document.getElementById('streak-val').textContent = state.streak;

  // Record to DB
  fetch('/api/answer', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ question_id: question.id, correct })
  }).catch(() => {});

  // Show feedback
  showFeedback(correct, question);
}

function isCorrect(selected, answer) {
  return selected.trim().toLowerCase() === answer.trim().toLowerCase();
}

function disableAllButtons() {
  document.querySelectorAll('.option-btn, .tf-btn').forEach(b => b.disabled = true);
}

function showFeedback(correct, question) {
  const fp   = document.getElementById('feedback-panel');
  const hdr  = document.getElementById('feedback-header');
  const expl = document.getElementById('feedback-explanation');

  if (correct) {
    const streak = state.streak;
    const msgs = ['✅ Correct!', '✅ Nice work!', '🔥 Keep it up!', '⚡ Nailed it!', '💪 Perfect!'];
    const streakMsg = streak >= 3 ? ` (${streak} streak!)` : '';
    hdr.textContent  = msgs[Math.min(streak-1, msgs.length-1)] + streakMsg;
    hdr.className    = 'feedback-header correct-fb';
  } else {
    hdr.textContent = `❌ Wrong — correct answer: ${question.answer}`;
    hdr.className   = 'feedback-header wrong-fb';
  }

  expl.textContent = question.explanation || '';
  fp.style.display = 'block';

  document.getElementById('btn-next').onclick = () => {
    state.index++;
    if (state.index >= state.questions.length) {
      endGame();
    } else {
      renderQuestion();
    }
  };
}

// ─── End Game / Results ───────────────────────────────
function endGame() {
  const total   = state.questions.length;
  const correct = state.correct;
  const acc     = total ? Math.round(correct / total * 100) : 0;

  let emoji = '😤';
  if (acc >= 90) emoji = '🏆';
  else if (acc >= 75) emoji = '🎉';
  else if (acc >= 50) emoji = '💪';
  else if (acc >= 30) emoji = '📚';

  document.getElementById('results-emoji').textContent = emoji;
  document.getElementById('res-score').textContent   = state.score;
  document.getElementById('res-correct').textContent = `${correct}/${total}`;
  document.getElementById('res-acc').textContent     = acc + '%';
  document.getElementById('res-streak').textContent  = state.bestStreak;
  document.getElementById('big-bar-pct').textContent = acc + '%';

  showScreen('screen-results');

  // Animate bar
  setTimeout(() => {
    document.getElementById('big-bar').style.width = acc + '%';
  }, 100);

  // Progress bar to 100%
  document.getElementById('progress-bar').style.width = '100%';
}

// ─── Animations ───────────────────────────────────────
function animateScore() {
  const el = document.getElementById('score-val');
  el.classList.remove('score-pop');
  void el.offsetWidth;
  el.classList.add('score-pop');
}

function animateStreak() {
  const el = document.getElementById('streak-val');
  el.classList.remove('streak-fire');
  void el.offsetWidth;
  el.classList.add('streak-fire');
}

// ─── Keyboard shortcuts ───────────────────────────────
document.addEventListener('keydown', e => {
  const screen = document.querySelector('.screen.active');
  if (!screen) return;

  if (screen.id === 'screen-game' && state.answered) {
    if (e.key === 'Enter' || e.key === 'ArrowRight') {
      document.getElementById('btn-next').click();
    }
    return;
  }

  if (screen.id === 'screen-game') {
    const q = state.questions[state.index];
    if (!q) return;

    if (q.type === 'mcq') {
      const map = { '1': 0, '2': 1, '3': 2, '4': 3, 'a': 0, 'b': 1, 'c': 2, 'd': 3 };
      const idx = map[e.key.toLowerCase()];
      if (idx !== undefined) {
        const btns = document.querySelectorAll('.option-btn');
        if (btns[idx]) btns[idx].click();
      }
    } else if (q.type === 'tf') {
      if (e.key.toLowerCase() === 't') document.querySelector('.tf-btn[data-ans="True"]')?.click();
      if (e.key.toLowerCase() === 'f') document.querySelector('.tf-btn[data-ans="False"]')?.click();
    }
  }
});

// ─── Utilities ────────────────────────────────────────
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ─── Init ─────────────────────────────────────────────
initLobby();
