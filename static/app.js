// app.js
let currentUser = null;
let selectedMarche = null;
let selectedIssue = null;

const API = ''; // Same origin

async function api(url, opts = {}) {
    const res = await fetch(API + url, {
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        ...opts,
        body: opts.body ? JSON.stringify(opts.body) : undefined
    });
    if (res.status === 401) {
        showScreen('login-screen');
        return null;
    }
    return res.json();
}

function showScreen(id) {
    document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
    document.getElementById(id).classList.add('active');
}

function showSection(name) {
    document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
    document.getElementById('sec-' + name).classList.add('active');
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    event.target.classList.add('active');
    
    if (name === 'classement') loadClassement();
    if (name === 'profil') loadProfil();
    if (name === 'marches') loadMarches();
}

function toast(msg, type = 'success') {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.style.display = 'block';
    t.style.borderColor = type === 'error' ? '#ff9999' : '#d4af37';
    t.style.color = type === 'error' ? '#ff9999' : '#d4af37';
    setTimeout(() => t.style.display = 'none', 4000);
}

async function login() {
    const username = document.getElementById('username-input').value.trim();
    if (!username) return;
    
    const data = await api('/api/auth', { method: 'POST', body: { username } });
    if (!data || data.error) {
        document.getElementById('login-error').textContent = data?.error || "Erreur.";
        return;
    }
    
    currentUser = data;
    document.getElementById('user-name').textContent = data.username;
    updateSolde(data.solde);
    showScreen('dashboard');
    showSection('marches');
    loadMarches();
    
    if (data.aumone) toast(data.aumone);
}

function updateSolde(solde) {
    document.getElementById('user-solde').textContent = solde + ' 💰';
    if (currentUser) currentUser.solde = solde;
}

async function logout() {
    await api('/api/logout', { method: 'POST' });
    currentUser = null;
    showScreen('login-screen');
}

async function loadMarches() {
    const marches = await api('/api/marches');
    const stats = await api('/api/stats');
    
    if (stats) {
        document.getElementById('stats-bar').innerHTML = `
            <div class="stat-pill">👥 Chevaliers : <span>${stats.joueurs}</span></div>
            <div class="stat-pill">📜 Prophéties : <span>${stats.marches}</span></div>
            <div class="stat-pill">🎫 Paris : <span>${stats.paris}</span></div>
        `;
    }
    
    const container = document.getElementById('marches-list');
    if (!marches || marches.length === 0) {
        container.innerHTML = '<div class="empty">Aucune prophétie en cours. Le royaume s\'ennuie.</div>';
        return;
    }
    
    container.innerHTML = marches.map(m => `
        <div class="card" onclick="selectMarche(${m.id})">
            <div class="card-header">
                <div class="card-title">${escapeHtml(m.titre)}</div>
                <div class="card-id">#${m.id}</div>
            </div>
            <div class="card-source">📖 ${escapeHtml(m.source_verite || 'Décret Royal')}</div>
            <div class="cotes-row">
                <div class="cote-box">
                    <div class="cote-label">${escapeHtml(m.issue_a || 'A')}</div>
                    <div class="cote-val">${m.cote_a}</div>
                </div>
                <div class="cote-box">
                    <div class="cote-label">Nul</div>
                    <div class="cote-val">${m.cote_nul}</div>
                </div>
                <div class="cote-box">
                    <div class="cote-label">${escapeHtml(m.issue_b || 'B')}</div>
                    <div class="cote-val">${m.cote_b}</div>
                </div>
            </div>
        </div>
    `).join('');
}

function selectMarche(id) {
    showSection('parier');
    loadMarcheDetail(id);
}

async function loadMarcheDetail(id) {
    const marches = await api('/api/marches');
    const m = marches.find(x => x.id === id);
    if (!m) return;
    
    selectedMarche = m;
    selectedIssue = null;
    
    const container = document.getElementById('parier-detail');
    container.innerHTML = `
        <div class="parier-form">
            <h3>${escapeHtml(m.titre)}</h3>
            <p style="color:var(--brown-light);margin-bottom:20px">📖 ${escapeHtml(m.source_verite || 'Décret Royal')}</p>
            
            <div class="cotes-big">
                <div class="cote-big" onclick="selectIssue('a', ${m.cote_a})" id="issue-a">
                    <div class="label">${escapeHtml(m.issue_a || 'Victoire A')}</div>
                    <div class="val">${m.cote_a}</div>
                </div>
                <div class="cote-big" onclick="selectIssue('nul', ${m.cote_nul})" id="issue-nul">
                    <div class="label">Match Nul</div>
                    <div class="val">${m.cote_nul}</div>
                </div>
                <div class="cote-big" onclick="selectIssue('b', ${m.cote_b})" id="issue-b">
                    <div class="label">${escapeHtml(m.issue_b || 'Victoire B')}</div>
                    <div class="val">${m.cote_b}</div>
                </div>
            </div>
            
            <input type="number" id="mise-input" class="mise-input" placeholder="Montant en Sous" min="1" oninput="updateGain()">
            <div class="gain-preview" id="gain-preview"></div>
            
            <button onclick="parier()" class="btn-gold">Sceller la Prophétie</button>
            <p id="parier-msg" class="message"></p>
        </div>
    `;
}

function selectIssue(issue, cote) {
    selectedIssue = issue;
    document.querySelectorAll('.cote-big').forEach(el => el.classList.remove('selected'));
    document.getElementById('issue-' + issue).classList.add('selected');
    updateGain();
}

function updateGain() {
    if (!selectedMarche || !selectedIssue) return;
    const mise = parseInt(document.getElementById('mise-input').value) || 0;
    const cote = selectedMarche['cote_' + selectedIssue];
    const gain = Math.floor(mise * cote);
    document.getElementById('gain-preview').textContent = mise > 0 ? `Gain potentiel : ${gain} 💰` : '';
}

async function parier() {
    if (!selectedMarche || !selectedIssue) {
        toast('Choisissez une issue, Sire.', 'error');
        return;
    }
    const montant = parseInt(document.getElementById('mise-input').value);
    if (!montant || montant < 1) {
        toast('Mise invalide.', 'error');
        return;
    }
    
    const data = await api('/api/parier', {
        method: 'POST',
        body: { marche_id: selectedMarche.id, issue: selectedIssue, montant }
    });
    
    if (data.error) {
        toast(data.error, 'error');
        return;
    }
    
    toast(data.message + (data.alerte ? ' ' + data.alerte : ''));
    updateSolde(currentUser.solde - montant);
    document.getElementById('parier-msg').textContent = 'Prophétie enregistrée !';
    loadMarches();
}

async function creerMarche() {
    const body = {
        titre: document.getElementById('c-titre').value,
        issue_a: document.getElementById('c-issue-a').value,
        issue_b: document.getElementById('c-issue-b').value,
        cote_a: parseFloat(document.getElementById('c-cote-a').value),
        cote_b: parseFloat(document.getElementById('c-cote-b').value),
        cote_nul: parseFloat(document.getElementById('c-cote-nul').value),
        source_verite: document.getElementById('c-source').value
    };
    
    const data = await api('/api/marches', { method: 'POST', body });
    if (data.error) {
        toast(data.error, 'error');
        return;
    }
    
    toast(data.message);
    document.getElementById('creer-msg').textContent = 'Créé avec succès !';
    // Reset form
    ['c-titre','c-issue-a','c-issue-b','c-source'].forEach(id => document.getElementById(id).value = '');
    loadMarches();
}

async function loadClassement() {
    const data = await api('/api/classement');
    const container = document.getElementById('classement-list');
    if (!data || data.length === 0) {
        container.innerHTML = '<div class="empty">Le royaume est vide.</div>';
        return;
    }
    
    const capital = 10000;
    container.innerHTML = data.map((j, i) => {
        const rankClass = i < 3 ? `rank-${i+1}` : '';
        const emoji = i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : '•';
        const ratio = j.solde / capital;
        let titre = i === 0 ? 'Le Grand Prophète' : ratio < 0.05 ? 'Le Bouffon du Village' : ratio > 2 ? 'La Rédemption du Paysan' : 'Chevalier';
        return `
            <div class="lb-item">
                <div style="display:flex;align-items:center;flex:1">
                    <div class="lb-rank ${rankClass}">${emoji}</div>
                    <div class="lb-name">${escapeHtml(j.username)}</div>
                    <div class="lb-titre">${titre}</div>
                </div>
                <div class="lb-solde">${j.solde} 💰</div>
            </div>
        `;
    }).join('');
}

async function loadProfil() {
    const me = await api('/api/me');
    const paris = await api('/api/mesparis');
    if (!me) return;
    
    document.getElementById('profil-name').textContent = me.username;
    document.getElementById('profil-solde').textContent = me.solde + ' 💰';
    
    const capital = 10000;
    const ratio = me.solde / capital;
    let titre = ratio < 0.05 ? 'Le Bouffon du Village' : ratio > 2 ? 'La Rédemption du Paysan' : 'Chevalier du Royaume';
    document.getElementById('profil-titre').textContent = `"${titre}"`;
    
    const actifs = document.getElementById('profil-paris-actifs');
    if (paris.actifs.length === 0) {
        actifs.innerHTML = '<div class="empty">Aucun pari en cours. Même pas peur ?</div>';
    } else {
        actifs.innerHTML = paris.actifs.map(p => `
            <div class="mini-item">
                <span>${escapeHtml(p.marche_titre)} — ${p.issue.toUpperCase()} @ ${p.cote}</span>
                <span>${p.montant} 💰</span>
            </div>
        `).join('');
    }
    
    const termines = document.getElementById('profil-paris-termines');
    if (paris.termines.length === 0) {
        termines.innerHTML = '<div class="empty">Pas d\'historique. Allez risquer des Sous !</div>';
    } else {
        termines.innerHTML = paris.termines.map(p => {
            const isWin = p.statut === 'GAGNE';
            const gain = isWin ? Math.floor(p.montant * p.cote) : 0;
            return `
                <div class="mini-item">
                    <span>${escapeHtml(p.marche_titre)} — ${p.issue.toUpperCase()}</span>
                    <span class="${isWin ? 'gain' : 'perte'}">${isWin ? '+' + gain : '-' + p.montant} 💰</span>
                </div>
            `;
        }).join('');
    }
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Auto refresh toutes les 30s si connecté
setInterval(() => {
    if (currentUser && document.getElementById('dashboard').classList.contains('active')) {
        const active = document.querySelector('.section.active');
        if (active.id === 'sec-marches') loadMarches();
        if (active.id === 'sec-classement') loadClassement();
    }
}, 30000);

// Check session au chargement
(async () => {
    const me = await api('/api/me');
    if (me) {
        currentUser = me;
        document.getElementById('user-name').textContent = me.username;
        updateSolde(me.solde);
        showScreen('dashboard');
        showSection('marches');
        loadMarches();
    }
})();