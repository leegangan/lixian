// ═══════════════════════════════════════════
// Analysis Page
// ═══════════════════════════════════════════

function initAnalysisPage() {
  document.getElementById('btn-load-analysis').addEventListener('click', loadAnalysis);
  document.getElementById('btn-load-progress').addEventListener('click', loadProgress);
  loadAnalysisExamSelect();
}

async function loadAnalysisExamSelect() {
  try {
    const exams = await API.get('/api/exams/');
    const select = document.getElementById('analysis-exam-select');
    select.innerHTML = '<option value="">-- 选择考试 --</option>' +
      exams.filter(e => e.submission_count > 0).map(e => `<option value="${e.id}">${escapeHtml(e.name)} (${e.submission_count}份)</option>`).join('');
  } catch (e) { /* ignore */ }
}

async function loadAnalysis() {
  const examId = document.getElementById('analysis-exam-select').value;
  if (!examId) { toast('请选择考试'); return; }

  const container = document.getElementById('analysis-content');
  container.innerHTML = '<div class="loading">加载中...</div>';

  try {
    const data = await API.get(`/api/analysis/exam/${examId}`);
    if (data.error) { container.innerHTML = `<div class="empty">${data.error}</div>`; return; }
    renderExamAnalysis(data);
  } catch (e) { container.innerHTML = `<div class="error-msg">${e.message}</div>`; }
}

function renderExamAnalysis(data) {
  const s = data.summary;
  const colors = ['#52c41a', '#73d13d', '#ffc53d', '#ff7a45', '#ff4d4f'];
  const maxCount = Math.max(...(data.distribution || []).map(d => d.count), 1);

  document.getElementById('analysis-content').innerHTML = `
    <div class="card">
      <h2>${data.exam_name} · 成绩总览</h2>
      <div class="stats-grid">
        ${[['考生人数', s.student_count], ['平均分', s.mean], ['中位数', s.median], ['标准差', s.stdev], ['最高分', s.max_score], ['最低分', s.min_score], ['及格率', (s.pass_rate * 100).toFixed(0) + '%']].map(([l, v]) => `
          <div class="stat-card"><div class="value">${v}</div><div class="label">${l}</div></div>
        `).join('')}
      </div>
    </div>

    <div class="card">
      <h2>分数分布</h2>
      <div class="bar-chart">
        ${(data.distribution || []).map((d, i) => `
          <div class="bar-col">
            <div class="bar-count">${d.count}</div>
            <div class="bar" style="height:${(d.count / maxCount * 130) || 4}px;background:${colors[i]}"></div>
            <div class="bar-label">${d.label}</div>
            <div style="font-size:10px;color:var(--text-muted)">${d.range}</div>
          </div>
        `).join('')}
      </div>
    </div>

    <div class="card">
      <h2>逐题分析</h2>
      <table>
        <tr><th>题号</th><th>正确率</th><th>平均得分</th><th>满分</th><th>难度</th></tr>
        ${(data.question_stats || []).map(q => `
          <tr>
            <td>第${q.number}题</td>
            <td>${(q.correct_rate * 100).toFixed(0)}%</td>
            <td>${q.avg_score}</td>
            <td>${q.max_score}</td>
            <td>${q.correct_rate >= 0.8 ? '简单' : q.correct_rate >= 0.5 ? '中等' : '困难'}</td>
          </tr>
        `).join('')}
      </table>
    </div>

    <div class="card">
      <h2>成绩排名</h2>
      ${(data.ranking || []).length === 0 ? '<div class="empty">暂无数据</div>' : `
        <table>
          <tr><th>排名</th><th>学生</th><th>得分</th></tr>
          ${data.ranking.map(r => `
            <tr>
              <td>${r.rank <= 3 ? ['🥇','🥈','🥉'][r.rank-1] : r.rank}</td>
              <td>${escapeHtml(r.student_name) || '(未命名)'}</td>
              <td><b>${r.total_score}</b> / ${r.max_score}</td>
            </tr>
          `).join('')}
        </table>
      `}
    </div>

    ${data.ai_analysis ? `
    <div class="card">
      <h2>AI 综合分析</h2>
      <div class="md-content">${escapeHtml(data.ai_analysis)}</div>
    </div>` : ''}
  `;
}

async function loadProgress() {
  const name = document.getElementById('progress-student-name').value.trim();
  if (!name) { toast('请输入学生姓名'); return; }

  const container = document.getElementById('progress-content');
  container.innerHTML = '<div class="loading">分析中...</div>';

  try {
    const data = await API.get(`/api/analysis/student?student_name=${encodeURIComponent(name)}`);
    if (data.error) { container.innerHTML = `<div class="empty">${data.error}</div>`; return; }
    renderProgress(data);
  } catch (e) { container.innerHTML = `<div class="error-msg">${e.message}</div>`; }
}

function renderProgress(data) {
  const container = document.getElementById('progress-content');
  container.innerHTML = `
    <div class="card">
      <h2>${data.student_name} · 学习轨迹</h2>
      <table>
        <tr><th>考试</th><th>日期</th><th>得分</th><th>得分率</th></tr>
        ${(data.exams || []).map(e => {
          const pct = e.max_score > 0 ? (e.total_score / e.max_score * 100).toFixed(0) : 0;
          return `<tr>
            <td>${escapeHtml(e.exam_name)}</td>
            <td>${e.date ? e.date.slice(0, 10) : ''}</td>
            <td><b>${e.total_score}</b> / ${e.max_score}</td>
            <td><span class="tag ${pct >= 80 ? 'tag-green' : pct >= 60 ? 'tag-orange' : 'tag-red'}">${pct}%</span></td>
          </tr>`;
        }).join('')}
      </table>
    </div>

    ${data.knowledge_stats ? `
    <div class="card">
      <h2>知识板块掌握情况</h2>
      <table>
        <tr><th>知识点</th>${(data.exams || []).map(e => `<th>${escapeHtml(e.exam_name)}</th>`).join('')}</tr>
        ${Object.entries(data.knowledge_stats).map(([kp, edata]) => `
          <tr>
            <td><b>${escapeHtml(kp)}</b></td>
            ${(data.exams || []).map(e => `<td>${edata[e.exam_name] || '-'}</td>`).join('')}
          </tr>
        `).join('')}
      </table>
    </div>` : ''}

    ${data.ai_analysis ? `
    <div class="card">
      <h2>AI 综合评价</h2>
      <div class="md-content">${escapeHtml(data.ai_analysis)}</div>
    </div>` : ''}
  `;
}

function escapeHtml(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
