// ═══════════════════════════════════════════
// Exam Management Page
// ═══════════════════════════════════════════

let paperUpload, keyUpload;
let ocrPreviewData = [];
let examMetaData = null;
let editingExamId = null;

function initExamPage() {
  paperUpload = setupUpload('paper-upload-zone', 'paper-file', 'paper-previews');
  keyUpload = setupUpload('key-upload-zone', 'key-file', 'key-previews');

  document.getElementById('paper-upload-zone').addEventListener('files-changed', () => {
    document.getElementById('btn-ocr-preview').classList.toggle('hidden', paperUpload.getFiles().length === 0);
  });

  document.getElementById('btn-ocr-preview').addEventListener('click', doOCRPreview);
  document.getElementById('btn-submit-exam').addEventListener('click', submitExam);
  document.getElementById('btn-cancel-edit').addEventListener('click', cancelEdit);
  loadExamList();
}

async function doOCRPreview() {
  const btn = document.getElementById('btn-ocr-preview');
  if (paperUpload.getFiles().length === 0) { toast('请先上传试卷图片'); return; }

  btn.disabled = true; btn.textContent = 'AI 识别中...';
  const fd = new FormData();
  paperUpload.getFiles().forEach(f => fd.append('paper_files', f));
  keyUpload.getFiles().forEach(f => fd.append('key_files', f));

  try {
    const data = await API.postForm('/api/exams/preview', fd);
    ocrPreviewData = data.questions;
    examMetaData = data.exam_meta;
    renderQuestionTable();
    document.getElementById('btn-submit-exam').classList.remove('hidden');
    toast(`识别到 ${data.questions.length} 道题 (${data.parsed_by === 'ai' ? 'AI提取' : '规则匹配'})`);
  } catch (e) { toast('识别失败: ' + e.message); }
  btn.disabled = false; btn.textContent = '重新识别';
}

function renderQuestionTable() {
  const container = document.getElementById('exam-questions-table');
  if (ocrPreviewData.length === 0) {
    container.innerHTML = '<div class="empty">未识别到题目</div>';
    return;
  }
  container.innerHTML = `
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px">
      <span style="font-size:13px;color:var(--text-secondary)">批量分值:</span>
      <input type="number" id="batch-score" value="0" min="0" step="0.5" style="width:80px;padding:6px 8px;border:1px solid var(--border);border-radius:4px;font-size:13px">
      <button class="btn btn-sm btn-outline" id="btn-batch-score">全部应用</button>
      <span style="margin-left:auto;font-size:14px">总分: <b id="total-score-display" style="color:#e65100">0</b></span>
    </div>
    <div style="overflow-x:auto">
    <table>
      <tr><th>题号</th><th>题型</th><th>答案</th><th>分值</th><th>知识点</th><th>题目内容</th><th></th></tr>
      ${ocrPreviewData.map((q, i) => `
        <tr>
          <td><b>${q.number}</b></td>
          <td>
            <select id="q-type-${i}" style="padding:4px 6px;border:1px solid var(--border);border-radius:4px;font-size:12px">
              <option value="choice" ${q.type === 'choice' ? 'selected' : ''}>选择</option>
              <option value="fill" ${q.type === 'fill' ? 'selected' : ''}>填空</option>
              <option value="essay" ${q.type === 'essay' ? 'selected' : ''}>简答</option>
            </select>
          </td>
          <td><input type="text" id="q-ans-${i}" value="${escapeHtml(q.answer || '')}" style="width:60px;padding:4px 6px;border:1px solid var(--border);border-radius:4px;font-size:12px"></td>
          <td><input type="number" id="q-score-${i}" value="${q.score || 0}" min="0" step="0.5" style="width:60px;padding:4px 6px;border:1px solid var(--border);border-radius:4px;font-size:12px" oninput="updateTotalScore()"></td>
          <td><input type="text" id="q-know-${i}" value="${escapeHtml(q.knowledge || '')}" style="width:110px;padding:4px 6px;border:1px solid var(--border);border-radius:4px;font-size:12px" placeholder="知识点"></td>
          <td><input type="text" id="q-content-${i}" value="${escapeHtml(q.content || '')}" style="width:140px;padding:4px 6px;border:1px solid var(--border);border-radius:4px;font-size:12px" placeholder="题目内容"></td>
          <td><button class="btn btn-sm btn-danger" onclick="this.closest('tr').remove()">删除</button></td>
        </tr>
      `).join('')}
    </table>
    </div>
  `;
  document.getElementById('btn-batch-score').addEventListener('click', () => {
    const v = document.getElementById('batch-score').value;
    document.querySelectorAll('[id^=q-score-]').forEach(el => { el.value = v; });
    updateTotalScore();
  });
  updateTotalScore();
}

function updateTotalScore() {
  let total = 0;
  document.querySelectorAll('[id^=q-score-]').forEach(el => { total += parseFloat(el.value) || 0; });
  const display = document.getElementById('total-score-display');
  if (display) display.textContent = Math.round(total * 10) / 10;
}

function collectQuestions() {
  return ocrPreviewData.map((q, i) => {
    const el = (id) => document.getElementById(id + '-' + i);
    return {
      number: q.number,
      type: el('q-type')?.value || 'choice',
      answer: el('q-ans')?.value?.trim() || '',
      score: parseFloat(el('q-score')?.value) || 0,
      knowledge: el('q-know')?.value?.trim() || '',
      content: el('q-content')?.value?.trim() || '',
    };
  });
}

async function submitExam() {
  const name = document.getElementById('exam-name').value.trim();
  if (!name) { toast('请填写考试名称'); return; }

  const questions = collectQuestions();
  const btn = document.getElementById('btn-submit-exam');
  btn.disabled = true; btn.textContent = editingExamId ? '更新中...' : '创建中...';

  try {
    if (editingExamId) {
      const fd = new FormData();
      fd.append('name', name);
      fd.append('questions', JSON.stringify(questions));
      await API.putForm(`/api/exams/${editingExamId}`, fd);
      toast('试卷已更新');
    } else {
      const fd = new FormData();
      fd.append('name', name);
      fd.append('questions', JSON.stringify(questions));
      paperUpload.getFiles().forEach(f => fd.append('paper_files', f));
      keyUpload.getFiles().forEach(f => fd.append('answer_files', f));
      await API.postForm('/api/exams/', fd);
      toast('试卷创建成功');
    }
    cancelEdit();
    loadExamList();
  } catch (e) { toast('错误: ' + e.message); }
  btn.disabled = false; btn.textContent = '确认提交';
}

function cancelEdit() {
  editingExamId = null;
  ocrPreviewData = [];
  examMetaData = null;
  document.getElementById('exam-name').value = '';
  document.getElementById('exam-questions-table').innerHTML = '';
  document.getElementById('btn-submit-exam').classList.add('hidden');
  document.getElementById('btn-cancel-edit').classList.add('hidden');
  document.getElementById('btn-ocr-preview').classList.add('hidden');
  paperUpload?.clear();
  keyUpload?.clear();
}

async function loadExamList() {
  try {
    const exams = await API.get('/api/exams/');
    const list = document.getElementById('exam-list');
    if (exams.length === 0) { list.innerHTML = '<div class="empty">暂无试卷，创建第一个吧</div>'; return; }
    list.innerHTML = exams.map(e => `
      <div class="question-item" style="justify-content:space-between">
        <div>
          <strong>${escapeHtml(e.name)}</strong>
          <span class="tag tag-blue" style="margin-left:8px">${e.question_count}题</span>
          <span class="tag tag-green" style="margin-left:4px">${e.submission_count}份批改</span>
          <span style="color:var(--text-muted);font-size:12px;margin-left:8px">${formatDate(e.created_at)}</span>
        </div>
        <div style="display:flex;gap:6px">
          <button class="btn btn-sm btn-outline" onclick="editExam(${e.id})">编辑</button>
          <button class="btn btn-sm btn-danger" onclick="deleteExam(${e.id})">删除</button>
        </div>
      </div>
    `).join('');
  } catch (e) { toast('加载试卷列表失败'); }
}

async function editExam(id) {
  try {
    const exam = await API.get(`/api/exams/${id}`);
    editingExamId = id;
    document.getElementById('exam-name').value = exam.name;
    ocrPreviewData = exam.questions.map(q => ({
      number: q.number, type: q.type, answer: q.correct_answer,
      score: q.score, knowledge: q.knowledge_point_name || '',
      content: q.content,
    }));
    renderQuestionTable();
    document.getElementById('btn-ocr-preview').classList.add('hidden');
    document.getElementById('btn-submit-exam').classList.remove('hidden');
    document.getElementById('btn-submit-exam').textContent = '更新试卷';
    document.getElementById('btn-cancel-edit').classList.remove('hidden');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } catch (e) { toast('加载失败: ' + e.message); }
}

async function deleteExam(id) {
  if (!confirm('确定删除该试卷及所有批改记录？')) return;
  try {
    await API.delete(`/api/exams/${id}`);
    toast('已删除');
    loadExamList();
  } catch (e) { toast('删除失败: ' + e.message); }
}

function escapeHtml(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
