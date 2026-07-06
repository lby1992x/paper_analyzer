/**
 * PaperAnalyzer v3 - LLM 分析 + 论文问答 + 历史记录
 */

// ===== 状态管理 =====
const state = {
    fileId: null,           // 新上传的文件 ID
    sessionId: null,        // 历史会话 ID（加载历史时使用）
    sessionMode: 'new',     // 'new' | 'history'
    currentMarkdown: '',
    currentFilename: '',
    taskName: '',
    isAnalyzing: false,
    isChatting: false,
    chatItems: [],
    selectAll: false,
    chatCounter: 0,
};

// ===== 初始化 =====
document.addEventListener('DOMContentLoaded', () => {
    initDragDrop();
    initTempSlider();
    initModelSelect();
    loadLLMConfig();
    initAutoSave();
    loadHistory();

    // 点击"开始新的分析"
    const newBtn = document.getElementById('newAnalysisBtn');
    if (newBtn) newBtn.addEventListener('click', newAnalysis);
});

// ===== 拖拽上传 =====
function initDragDrop() {
    const dropZone = document.getElementById('dropZone');
    const fileInput = document.getElementById('fileInput');

    ['dragenter', 'dragover'].forEach(event => {
        dropZone.addEventListener(event, (e) => {
            e.preventDefault(); e.stopPropagation();
            dropZone.classList.add('drag-over');
        });
    });
    ['dragleave', 'drop'].forEach(event => {
        dropZone.addEventListener(event, (e) => {
            e.preventDefault(); e.stopPropagation();
            dropZone.classList.remove('drag-over');
        });
    });
    dropZone.addEventListener('drop', (e) => {
        if (e.dataTransfer.files.length > 0) handleFile(e.dataTransfer.files[0]);
    });
    dropZone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) handleFile(e.target.files[0]);
    });
}

function handleFileSelect(event) {
    if (event.target.files[0]) handleFile(event.target.files[0]);
}

async function handleFile(file) {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
        showError('请上传 PDF 格式的文件'); return;
    }
    if (file.size > 32 * 1024 * 1024) {
        showError('文件大小超过 32MB 限制'); return;
    }

    const uploadArea = document.querySelector('.upload-area');
    uploadArea.style.opacity = '0.5';

    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch('/api/upload', { method: 'POST', body: formData });
        if (!response.ok) { const err = await response.json(); throw new Error(err.detail || '上传失败'); }
        const data = await response.json();
        if (data.success) {
            state.fileId = data.file_id;
            state.sessionId = null;
            state.sessionMode = 'new';
            state.chatItems = [];
            state.chatCounter = 0;
            state.taskName = '';
            document.getElementById('taskNameInput').value = '';
            document.getElementById('resultSection').style.display = 'none';
            document.getElementById('chatSection').style.display = 'none';
            showFilePreview(file.name, data.page_count);
        } else {
            throw new Error(data.error || '上传失败');
        }
    } catch (e) {
        showError(e.message);
    } finally {
        uploadArea.style.opacity = '1';
    }
}

function showFilePreview(filename, pages) {
    document.querySelector('.upload-area').style.display = 'none';
    document.getElementById('filePreview').style.display = 'flex';
    document.getElementById('fileName').textContent = filename;
    document.getElementById('filePages').textContent = pages > 0 ? `${pages} 页` : '';
}

function newAnalysis() {
    // 重置页面，重新显示上传区
    state.fileId = null;
    state.sessionId = null;
    state.sessionMode = 'new';
    state.currentMarkdown = '';
    state.chatItems = [];
    state.chatCounter = 0;
    document.getElementById('resultSection').style.display = 'none';
    document.getElementById('chatSection').style.display = 'none';
    document.getElementById('filePreview').style.display = 'none';
    document.querySelector('.upload-area').style.display = '';
    hideError();
}

// ===== LLM 配置 =====
function toggleConfig() {
    const header = document.querySelector('.llm-config .config-header');
    const body = document.getElementById('configBody');
    header.classList.toggle('collapsed');
    body.style.display = body.style.display === 'none' ? 'block' : 'none';
}

function initModelSelect() {
    const ms = document.getElementById('modelSelect');
    if (ms) ms.addEventListener('change', function () {
        document.getElementById('customModel').style.display = this.value === 'custom' ? 'block' : 'none';
    });
}

function initAutoSave() {
    ['apiKey', 'baseUrl', 'temperature'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.addEventListener('change', saveLLMConfig);
    });
    const ms = document.getElementById('modelSelect');
    if (ms) ms.addEventListener('change', saveLLMConfig);
    const cm = document.getElementById('customModel');
    if (cm) cm.addEventListener('input', saveLLMConfig);
}

function loadLLMConfig() {
    const saved = localStorage.getItem('paperAnalyzer_llmConfig');
    if (!saved) return;
    try {
        const c = JSON.parse(saved);
        document.getElementById('apiKey').value = c.api_key || '';
        document.getElementById('baseUrl').value = c.base_url || 'https://api.deepseek.com/v1';
        const ms = document.getElementById('modelSelect');
        const cm = document.getElementById('customModel');
        if (['deepseek-chat','deepseek-reasoner','gpt-4o-mini','gpt-4o','qwen-plus'].includes(c.model)) {
            ms.value = c.model; cm.style.display = 'none';
        } else if (c.model) {
            ms.value = 'custom'; cm.style.display = 'block'; cm.value = c.model;
        }
        document.getElementById('temperature').value = c.temperature ?? 0.3;
        document.getElementById('tempValue').textContent = (c.temperature ?? 0.3).toFixed(1);
    } catch(e) { console.error(e); }
}

function saveLLMConfig() {
    const ms = document.getElementById('modelSelect');
    let model = ms.value;
    if (model === 'custom') model = document.getElementById('customModel').value || 'deepseek-chat';
    const config = {
        api_key: document.getElementById('apiKey').value,
        base_url: document.getElementById('baseUrl').value || 'https://api.deepseek.com/v1',
        model, temperature: parseFloat(document.getElementById('temperature').value), max_tokens: 8192,
    };
    localStorage.setItem('paperAnalyzer_llmConfig', JSON.stringify(config));
    return config;
}

function getLLMConfig() {
    const ms = document.getElementById('modelSelect');
    let model = ms.value;
    if (model === 'custom') model = document.getElementById('customModel').value || 'deepseek-chat';
    return {
        api_key: document.getElementById('apiKey').value,
        base_url: document.getElementById('baseUrl').value || 'https://api.deepseek.com/v1',
        model, temperature: parseFloat(document.getElementById('temperature').value), max_tokens: 8192,
    };
}

function initTempSlider() {
    const s = document.getElementById('temperature');
    if (s) s.addEventListener('input', () => {
        document.getElementById('tempValue').textContent = parseFloat(s.value).toFixed(1);
    });
}

// ===== 开始分析 =====
async function startAnalysis() {
    if (!state.fileId) { showError('请先上传 PDF 文件'); return; }
    if (state.isAnalyzing) return;
    state.isAnalyzing = true;

    document.getElementById('resultSection').style.display = 'none';
    document.getElementById('chatSection').style.display = 'none';
    hideError();
    document.getElementById('analyzeBtn').disabled = true;

    // 保存任务名
    state.taskName = document.getElementById('taskNameInput').value.trim();
    if (state.taskName && state.fileId) {
        fetch(`/api/sessions/${state.fileId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ task_name: state.taskName }),
        }).catch(() => {});
    }

    const ps = document.getElementById('progressSection');
    ps.style.display = 'block';
    const pf = document.getElementById('progressFill');
    const pt = document.getElementById('progressText');
    pf.style.width = '5%'; pt.textContent = '正在提取 PDF 文本...';

    let interval = setInterval(() => {
        const cur = parseInt(pf.style.width) || 5;
        if (cur < 85) pf.style.width = (cur + Math.random() * 6) + '%';
    }, 800);

    saveLLMConfig();

    try {
        pt.textContent = '正在 LLM 分析中...';
        const resp = await fetch(`/api/analyze/${state.fileId}`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ llm_config: getLLMConfig() }),
        });
        clearInterval(interval);
        if (!resp.ok) { const e = await resp.json(); throw new Error(e.detail || '分析失败'); }
        const data = await resp.json();
        pf.style.width = '100%';
        setTimeout(() => {
            ps.style.display = 'none';
            if (data.success) {
                state.currentMarkdown = data.markdown;
                state.currentFilename = data.filename;
                state.chatItems = [];
                state.chatCounter = 0;
                state.sessionMode = 'new';
                showResult(data);
                loadHistory(); // 刷新历史列表
            } else {
                showError(data.error || '分析失败');
            }
            state.isAnalyzing = false;
            document.getElementById('analyzeBtn').disabled = false;
        }, 400);
    } catch (e) {
        clearInterval(interval); ps.style.display = 'none';
        showError(e.message);
        state.isAnalyzing = false;
        document.getElementById('analyzeBtn').disabled = false;
    }
}

// ===== 显示结果 =====
function showResult(data) {
    const sec = document.getElementById('resultSection');
    sec.style.display = 'block';
    sec.scrollIntoView({ behavior: 'smooth', block: 'start' });

    document.getElementById('resultMeta').textContent =
        (state.sessionMode === 'history' ? '历史记录' : 'LLM 分析') +
        (data.elapsed_seconds ? ` · ${data.elapsed_seconds.toFixed(1)}s` : '');

    if (typeof marked !== 'undefined') {
        marked.setOptions({ breaks: true, gfm: true });
        document.getElementById('markdownPreview').innerHTML = marked.parse(data.markdown);
    } else {
        document.getElementById('markdownPreview').innerHTML = '<pre>' + escapeHtml(data.markdown) + '</pre>';
    }
    document.getElementById('markdownSource').textContent = data.markdown;
    switchTab('preview');
    showChatSection();
}

function switchTab(tab) {
    document.querySelectorAll('.result-tabs .tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.style.display = 'none');
    if (tab === 'preview') {
        document.querySelector('.tab-btn:first-child').classList.add('active');
        document.getElementById('previewPanel').style.display = 'block';
    } else {
        document.querySelector('.tab-btn:last-child').classList.add('active');
        document.getElementById('sourcePanel').style.display = 'block';
    }
}

function copyMarkdown() {
    if (!state.currentMarkdown) return;
    navigator.clipboard.writeText(state.currentMarkdown).then(() => showToast('已复制到剪贴板', 'success'))
        .catch(() => {
            const ta = document.createElement('textarea'); ta.value = state.currentMarkdown;
            document.body.appendChild(ta); ta.select(); document.execCommand('copy');
            document.body.removeChild(ta); showToast('已复制到剪贴板', 'success');
        });
}

function downloadMarkdown() {
    const id = state.sessionMode === 'history' ? state.sessionId : state.fileId;
    if (!id) return;
    const a = document.createElement('a');
    a.href = `/api/download/${id}`;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
}

// ===== 问答功能 =====
function showChatSection() {
    const cs = document.getElementById('chatSection');
    cs.style.display = 'block';
    cs.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

async function sendMessage() {
    const input = document.getElementById('chatInput');
    const question = input.value.trim();
    const id = state.sessionMode === 'history' ? state.sessionId : state.fileId;
    if (!question || !id || state.isChatting) return;

    state.isChatting = true;
    input.value = '';
    document.getElementById('chatSendBtn').disabled = true;

    const cid = ++state.chatCounter;
    state.chatItems.push({ id: cid, question, answer: '', selected: true });
    renderChatPair(cid, question, '<span class="chat-typing">正在思考...</span>');

    // 根据 sessionMode 选择不同的 API 端点
    const endpoint = state.sessionMode === 'history'
        ? `/api/sessions/${id}/chat`
        : `/api/chat/${id}`;

    try {
        const resp = await fetch(endpoint, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question, llm_config: getLLMConfig() }),
        });
        if (!resp.ok) { const e = await resp.json(); throw new Error(e.detail || '问答失败'); }
        const data = await resp.json();
        const item = state.chatItems.find(c => c.id === cid);
        if (item) item.answer = data.success ? data.answer : ('抱歉：' + (data.error || '未知错误'));
        updateChatPair(cid, item ? item.answer : '请求失败');
    } catch (e) {
        const item = state.chatItems.find(c => c.id === cid);
        if (item) item.answer = '抱歉，请求失败：' + e.message;
        updateChatPair(cid, item ? item.answer : '请求失败');
    } finally {
        state.isChatting = false;
        document.getElementById('chatSendBtn').disabled = false;
        input.focus();
    }
}

function renderChatPair(chatId, question, answer) {
    const container = document.getElementById('chatMessages');
    const empty = container.querySelector('.chat-empty');
    if (empty) empty.remove();
    const wrapper = document.createElement('div');
    wrapper.className = 'chat-pair';
    wrapper.id = `chatPair-${chatId}`;
    wrapper.innerHTML = `
        <label class="chat-checkbox" title="勾选以参与批量复制">
            <input type="checkbox" checked onchange="onChatSelect(${chatId}, this.checked)">
            <span class="checkmark"></span>
        </label>
        <div class="chat-pair-body">
            <div class="chat-message chat-user"><div class="chat-avatar chat-avatar-q">Q</div><div class="chat-bubble-user">${escapeHtml(question)}</div></div>
            <div class="chat-message chat-assistant"><div class="chat-avatar chat-avatar-a">A</div><div class="chat-bubble-ai">${formatChatContent(answer)}</div></div>
        </div>`;
    container.appendChild(wrapper);
    container.scrollTop = container.scrollHeight;
    updateChatToolbar();
}

function updateChatPair(chatId, answer) {
    const wrapper = document.getElementById(`chatPair-${chatId}`);
    if (!wrapper) return;
    const bubble = wrapper.querySelector('.chat-bubble-ai');
    if (bubble) bubble.innerHTML = formatChatContent(answer);
    document.getElementById('chatMessages').scrollTop = document.getElementById('chatMessages').scrollHeight;
}

// ===== 勾选与复制 =====
function onChatSelect(chatId, checked) {
    const item = state.chatItems.find(c => c.id === chatId);
    if (item) item.selected = checked;
    updateChatToolbar();
}
function toggleSelectAll() {
    state.selectAll = !state.selectAll;
    state.chatItems.forEach(item => item.selected = state.selectAll);
    document.querySelectorAll('.chat-pair input[type=checkbox]').forEach(cb => { cb.checked = state.selectAll; });
    document.getElementById('selectAllBtn').textContent = state.selectAll ? '取消全选' : '全选';
    updateChatToolbar();
}
function updateChatToolbar() {
    const tb = document.getElementById('chatToolbar');
    const n = state.chatItems.filter(c => c.selected).length;
    if (state.chatItems.length === 0) { tb.style.display = 'none'; return; }
    tb.style.display = 'flex';
    document.getElementById('selectedCount').textContent = n;
}
async function copySelectedChats() {
    const selected = state.chatItems.filter(c => c.selected && c.answer);
    if (selected.length === 0) { showToast('请先勾选至少一条有回答的对话', 'error'); return; }
    let text = '【论文问答】\n\n';
    selected.forEach((item, i) => {
        text += `**Q${i + 1}：**${item.question}\n\n**A${i + 1}：**${stripHtml(item.answer)}\n\n---\n\n`;
    });
    try { await navigator.clipboard.writeText(text); showToast(`已复制 ${selected.length} 条问答`, 'success'); }
    catch(e) {
        const ta = document.createElement('textarea'); ta.value = text;
        document.body.appendChild(ta); ta.select(); document.execCommand('copy');
        document.body.removeChild(ta); showToast(`已复制 ${selected.length} 条问答`, 'success');
    }
}
function stripHtml(html) {
    const div = document.createElement('div'); div.innerHTML = html;
    div.querySelectorAll('br').forEach(br => br.replaceWith('\n'));
    div.querySelectorAll('p').forEach(p => p.replaceWith('\n' + p.textContent + '\n'));
    div.querySelectorAll('li').forEach(li => li.replaceWith('  - ' + li.textContent + '\n'));
    return div.textContent.trim();
}
function formatChatContent(text) {
    if (text.includes('<')) return text;
    return text.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        .replace(/^- (.+)$/gm, '<li>$1</li>')
        .replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>')
        .replace(/\n/g, '<br>');
}

// ===== 历史记录 =====
async function loadHistory() {
    try {
        const resp = await fetch('/api/sessions');
        const data = await resp.json();
        if (!data.success) return;
        renderHistoryList(data.sessions);
    } catch (e) { console.error('Failed to load history', e); }
}

function renderHistoryList(sessions) {
    const list = document.getElementById('historyList');
    const badge = document.getElementById('historyBadge');

    if (!sessions || sessions.length === 0) {
        list.innerHTML = '<div class="history-empty">暂无历史记录，上传并分析一篇论文后自动保存</div>';
        badge.style.display = 'none';
        return;
    }

    badge.textContent = sessions.length;
    badge.style.display = 'inline-flex';

    list.innerHTML = sessions.map(s => {
        const displayName = s.task_name || s.original_name;
        const hasTaskName = !!s.task_name;
        return `
        <div class="history-item" data-sid="${s.session_id}">
            <div class="history-item-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                </svg>
            </div>
            <div class="history-item-info" onclick="loadSession('${s.session_id}')">
                <div class="history-item-name" title="${escapeAttr(s.original_name)}">
                    <span class="history-task-name">${escapeHtml(displayName)}</span>
                    ${hasTaskName ? `<span class="history-original-name">${escapeHtml(s.original_name)}</span>` : ''}
                </div>
                <div class="history-item-meta">
                    ${s.pages} 页
                    ${s.has_markdown ? ' · 已分析' : ''}
                    ${s.chat_count > 0 ? ` · ${s.chat_count} 条问答` : ''}
                    ${s.analyzed_at ? ' · ' + s.analyzed_at.slice(0, 16).replace('T', ' ') : ''}
                </div>
            </div>
            <button class="history-rename-btn" onclick="event.stopPropagation(); renameSession('${s.session_id}', '${escapeAttr(displayName)}')" title="重命名">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="14" height="14">
                    <path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
                </svg>
            </button>
        </div>
    `}).join('');
}

async function loadSession(sessionId) {
    try {
        const resp = await fetch(`/api/sessions/${sessionId}`);
        if (!resp.ok) { showError('加载会话失败'); return; }
        const data = await resp.json();
        if (!data.success) { showError('会话数据异常'); return; }

        // 切换为历史模式
        state.sessionId = sessionId;
        state.fileId = null;
        state.sessionMode = 'history';
        state.chatItems = [];
        state.chatCounter = 0;

        // 隐藏上传区
        document.querySelector('.upload-area').style.display = 'none';
        document.getElementById('filePreview').style.display = 'none';
        document.getElementById('progressSection').style.display = 'none';
        hideError();

        // 显示分析结果
        if (data.markdown) {
            state.currentMarkdown = data.markdown;
            state.currentFilename = data.original_name;
            showResult({
                success: true,
                filename: data.original_name,
                markdown: data.markdown,
                elapsed_seconds: 0,
            });
            document.getElementById('resultMeta').textContent =
                '历史记录 · ' + (data.analyzed_at ? data.analyzed_at.slice(0, 16).replace('T', ' ') : '');
        }

        // 恢复问答历史
        if (data.chat_history && data.chat_history.length > 0) {
            // 先清空
            document.getElementById('chatMessages').innerHTML = '';
            showChatSection();
            data.chat_history.forEach(entry => {
                const cid = ++state.chatCounter;
                state.chatItems.push({ id: cid, question: entry.question, answer: entry.answer, selected: false });
                renderChatPair(cid, entry.question, entry.answer);
            });
        }

        showToast(`已加载：${data.original_name}`, 'success');

    } catch (e) {
        showError('加载失败：' + e.message);
    }
}

function toggleHistory() {
    const header = document.querySelector('.history-section .config-header');
    const body = document.getElementById('historyBody');
    header.classList.toggle('collapsed');
    if (body.style.display === 'none' || !body.style.display) {
        body.style.display = 'block';
        loadHistory();
    } else {
        body.style.display = 'none';
    }
}

async function renameSession(sessionId, currentName) {
    const newName = prompt('输入任务名（方便在历史记录中查找）：', currentName);
    if (newName === null) return;
    const trimmed = newName.trim();
    if (!trimmed) return;

    try {
        const resp = await fetch(`/api/sessions/${sessionId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ task_name: trimmed }),
        });
        if (!resp.ok) throw new Error('重命名失败');
        showToast('已重命名', 'success');
        loadHistory();
    } catch(e) {
        showError('重命名失败：' + e.message);
    }
}

function escapeAttr(text) {
    return text.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

// ===== 错误 / Toast =====
function showError(msg) {
    document.getElementById('errorMsg').textContent = msg;
    document.getElementById('errorToast').style.display = 'flex';
    setTimeout(hideError, 8000);
}
function hideError() {
    document.getElementById('errorToast').style.display = 'none';
}
function showToast(msg, type) {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = msg;
    toast.style.cssText = `position:fixed;bottom:24px;left:50%;transform:translateX(-50%);background:${type==='success'?'#10B981':'#EF4444'};color:white;padding:10px 24px;border-radius:8px;font-size:14px;font-weight:500;z-index:9999;animation:slideUp 0.3s ease;box-shadow:0 4px 12px rgba(0,0,0,0.15);`;
    document.body.appendChild(toast);
    setTimeout(() => { toast.style.opacity='0'; toast.style.transition='opacity 0.3s ease'; setTimeout(()=>toast.remove(),300); }, 2500);
}
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
