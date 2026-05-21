// ═══════════════════════════════════════════
// Grading Page
// ═══════════════════════════════════════════

let gradeUpload;

function initGradingPage() {
  gradeUpload = setupUpload('grade-upload-zone', 'grade-file', 'grade-previews');
  document.getElementById('btn-submit-grade').addEventListener('click', submitGrading);
  loadExamSelect();
}

async function loadExamSelect() {
  try {
    const exams = await API.get('/api/exams/');
    const select = document.getElementById('grade-exam-select');
    select.innerHTML = '<option value="">-- 选择试卷 --</option>' +
      exams.map(e => `<option value="${e.id}">${escapeHtml(e.name)} (${e.question_count}题, 已批${e.submission_count}份)</option>`).join('');
  } catch (e) { /* ignore */ }
}

async function submitGrading() {
  const examId = document.getElementById('grade-exam-select').value;
  const studentName = document.getElementById('grade-student-name').value.trim();
  const files = gradeUpload.getFiles();

  if (!examId || files.length === 0) { toast('请选择试卷并上传学生答卷'); return; }

  const btn = document.getElementById('btn-submit-grade');
  btn.disabled = true; btn.textContent = 'AI 批改中...';

  try {
    const fd = new FormData();
    files.forEach(f => fd.append('files', f));
    fd.append('exam_id', examId);
    if (studentName) fd.append('student_name', studentName);

    const data = await API.postForm('/api/grading/', fd);
    renderGradeResult(data);
    toast('批改完成');
  } catch (e) { toast('批改失败: ' + e.message); }
  btn.disabled = false; btn.textContent = '开始评分';
}

function renderGradeResult(data) {
  const container = document.getElementById('grade-result');
  const pct = data.max_score > 0 ? Math.round(data.total_score / data.max_score * 100) : 0;
  const color = pct >= 90 ? 'var(--success)' : pct >= 60 ? 'var(--warning)' : 'var(--danger)';
  const bg = pct >= 90 ? '#e8f5e9' : pct >= 60 ? '#fff3e0' : '#ffebee';

  const correctCount = data.answers.filter(a => a.is_correct).length;
  const totalCount = data.answers.length;

  container.innerHTML = `
    <div class="result-card" style="background:${bg}">
      <div class="score" style="color:${color}">${data.total_score} / ${data.max_score}</div>
      <div class="label">${data.student_name || '学生'} · ${data.exam_name} · 得分率 ${pct}% · 正确 ${correctCount}/${totalCount}</div>
    </div>

    <div class="card" style="margin-top:16px">
      <h2>逐题详情</h2>
      ${data.answers.map(a => `
        <div class="question-item ${a.is_correct ? 'correct' : 'wrong'}">
          <span class="q-num">第${a.question_number}题</span>
          <span class="q-info">
            <span class="tag ${a.question_type === 'choice' ? 'tag-blue' : a.question_type === 'fill' ? 'tag-orange' : 'tag-green'}">${a.question_type === 'choice' ? '选择' : a.question_type === 'fill' ? '填空' : '简答'}</span>
            学生: <b>${escapeHtml(a.student_answer) || '(空)'}</b> →
            答案: <b>${escapeHtml(a.correct_answer)}</b>
            ${a.knowledge_point_name ? `<span class="tag tag-blue" style="margin-left:6px">${escapeHtml(a.knowledge_point_name)}</span>` : ''}
          </span>
          <span style="font-weight:600;color:${a.is_correct ? 'var(--success)' : 'var(--danger)'};white-space:nowrap">${a.score}/${a.max_score}</span>
        </div>
      `).join('')}
    </div>

    ${data.ai_analysis ? `
    <div class="card">
      <h2>AI 分析报告</h2>
      <div class="md-content">${escapeHtml(data.ai_analysis)}</div>
    </div>` : ''}
  `;
}

function escapeHtml(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
