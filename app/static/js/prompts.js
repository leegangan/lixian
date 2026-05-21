// ═══════════════════════════════════════════
// Prompt Management Page
// ═══════════════════════════════════════════

const PROMPT_LABELS = {
  parse_exam: '试卷解析 — 从OCR文本提取试题结构、题型、分值',
  parse_answer: '答案匹配 — 从答案图片OCR文本提取标准答案',
  grade_submission: '批改评分 — 比对学生答卷与标准答案，逐题评分',
  exam_analysis: '考试分析 — 基于成绩数据生成综合报告',
  student_progress: '学生进步追踪 — 分析历次考试趋势与薄弱环节',
};

function initPromptsPage() {
  loadPrompts();
}

async function loadPrompts() {
  const container = document.getElementById('prompts-list');
  container.innerHTML = '<div class="loading">加载中...</div>';

  try {
    const list = await API.get('/api/prompts/');

    let html = '<div style="display:grid;gap:12px">';
    for (const p of list) {
      const desc = PROMPT_LABELS[p.name] || p.description || '';
      html += `
        <div class="question-item" style="justify-content:space-between;align-items:center">
          <div>
            <strong>${escapeHtml(p.name)}</strong>
            <span class="tag ${p.is_custom ? 'tag-orange' : 'tag-green'}" style="margin-left:8px">${p.is_custom ? '已自定义' : '内置默认'}</span>
            <span style="font-size:12px;color:var(--text-muted);margin-left:6px">${escapeHtml(desc)}</span>
          </div>
          <button class="btn btn-sm btn-outline" onclick="editPrompt('${escapeHtml(p.name)}')">${p.is_custom ? '编辑' : '查看/自定义'}</button>
        </div>`;
    }
    html += '</div>';
    container.innerHTML = html;
  } catch (e) {
    container.innerHTML = '<div class="error-msg">加载失败</div>';
  }
}

async function editPrompt(name) {
  const container = document.getElementById('prompt-editor');
  container.innerHTML = '<div class="loading">加载中...</div>';
  container.scrollIntoView({ behavior: 'smooth' });

  let prompt = { name, system_prompt: '', user_prompt_template: '', is_custom: false };
  try {
    prompt = await API.get(`/api/prompts/${name}`);
  } catch (e) {
    // fall back to empty form
  }

  const desc = PROMPT_LABELS[name] || '';
  container.innerHTML = `
    <div class="card">
      <h2>
        ${escapeHtml(name)}
        <span class="tag ${prompt.is_custom ? 'tag-orange' : 'tag-green'}" style="margin-left:8px;font-size:12px">${prompt.is_custom ? '已自定义' : '内置默认'}</span>
      </h2>
      <p style="color:var(--text-muted);font-size:13px;margin-bottom:12px">${escapeHtml(desc)}</p>
      <div class="form-group">
        <label>System Prompt</label>
        <textarea id="edit-system-prompt" rows="4" style="font-family:monospace;font-size:13px">${escapeHtml(prompt.system_prompt)}</textarea>
      </div>
      <div class="form-group">
        <label>User Prompt Template（使用 {key} 作为占位符）</label>
        <textarea id="edit-user-template" rows="12" style="font-family:monospace;font-size:13px">${escapeHtml(prompt.user_prompt_template)}</textarea>
      </div>
      <div style="display:flex;gap:8px">
        <button class="btn btn-primary" id="btn-save-prompt">保存</button>
        ${prompt.is_custom ? '<button class="btn btn-danger btn-sm" id="btn-reset-prompt">重置为默认</button>' : ''}
        <button class="btn btn-outline btn-sm" id="btn-close-editor">关闭</button>
      </div>
    </div>
  `;

  document.getElementById('btn-save-prompt').addEventListener('click', async () => {
    const system_prompt = document.getElementById('edit-system-prompt').value;
    const user_prompt_template = document.getElementById('edit-user-template').value;
    try {
      await API.put(`/api/prompts/${name}`, { system_prompt, user_prompt_template });
      toast('提示词已保存');
      loadPrompts();
      container.innerHTML = '';
    } catch (e) { toast('保存失败: ' + e.message); }
  });

  const resetBtn = document.getElementById('btn-reset-prompt');
  if (resetBtn) {
    resetBtn.addEventListener('click', async () => {
      if (!confirm('确定重置为默认提示词？')) return;
      try {
        await API.delete(`/api/prompts/${name}`);
        toast('已重置');
        loadPrompts();
        container.innerHTML = '';
      } catch (e) { toast('重置失败: ' + e.message); }
    });
  }

  document.getElementById('btn-close-editor').addEventListener('click', () => {
    container.innerHTML = '';
  });
}
