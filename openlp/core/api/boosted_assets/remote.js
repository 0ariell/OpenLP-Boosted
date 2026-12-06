'use strict';

const stage = document.body.dataset.stage === 'true';
const byId = id => document.getElementById(id);
const translations = JSON.parse(byId('translations').textContent);
const t = text => translations[text] ?? text;
const api = new URL('../api/v2/', document.querySelector('.brand').href + '/');
let online = false;
let busy = false;
let requiresLogin = true;
let token = '';
let currentSlide = null;

async function request(path, body) {
    const options = {cache: 'no-store', signal: AbortSignal.timeout(4000)};
    if (body !== undefined) {
        options.method = 'POST';
        options.headers = {'Content-Type': 'application/json'};
        if (token) {
            options.headers.Authorization = token;
        }
        options.body = JSON.stringify(body);
    }
    const response = await fetch(new URL(path, api), options);
    if (!response.ok) {
        throw new Error(String(response.status));
    }
    return response.status === 204 ? null : response.json();
}

function feedback(message) {
    byId('feedback').textContent = message;
    byId('feedback').hidden = !message;
}

function updateControls() {
    const locked = requiresLogin && !token;
    byId('login').hidden = !online || !locked;
    byId('login').querySelector('button').disabled = busy;
    const disabled = !online || locked || busy;
    for (const button of document.querySelectorAll('[data-display]')) {
        button.disabled = disabled;
    }
    for (const button of document.querySelectorAll('[data-progress]')) {
        button.disabled = disabled || !currentSlide;
    }
    for (const button of document.querySelectorAll('[data-item]')) {
        button.disabled = disabled || button.dataset.valid === 'false';
    }
}

function renderService(items) {
    const list = byId('service');
    const signature = JSON.stringify(items.map(({id, title, selected, is_valid}) => [id, title, selected, is_valid]));
    if (list.dataset.signature === signature) {
        return;
    }
    const focusedId = document.activeElement.dataset.item;
    const rows = items.map(item => {
        const row = document.createElement('li');
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = item.title;
        button.dataset.item = item.id;
        button.dataset.valid = item.is_valid;
        if (item.selected) {
            button.setAttribute('aria-current', 'true');
        }
        row.append(button);
        return row;
    });
    list.replaceChildren(...rows);
    list.dataset.signature = signature;
    byId('service-empty').hidden = items.length > 0;
    updateControls();
    rows.find(row => row.firstChild.dataset.item === focusedId)?.firstChild.focus();
}

function renderLive(item, items) {
    const slides = item.slides ?? [];
    const index = slides.findIndex(slide => slide.selected);
    currentSlide = slides[index];
    const nextSlide = currentSlide && slides[index + 1];
    const serviceIndex = items.findIndex(entry => entry.id === item.id);
    const nextItem = currentSlide ? items[serviceIndex + 1] : null;
    byId('title').textContent = item.title ?? '';
    byId('current').textContent = currentSlide
        ? (currentSlide.text || currentSlide.title || t('Slide without text'))
        : t('Nothing on air.');
    byId('next').textContent = nextSlide?.text || nextSlide?.title || nextItem?.title || '—';
    const notes = [item.notes, currentSlide?.slide_notes].filter(Boolean).join('\n\n');
    byId('notes').textContent = notes;
    byId('notes-panel').hidden = !notes;
}

const POLL_MS = 1250;
const PUSH_FRESH_MS = 20000;
let lastPush = 0;
let pushSource = null;

function showConnection() {
    byId('connection').textContent = online ? t('Connected') : t('Disconnected · content may be out of date');
    byId('connection').dataset.state = online ? 'online' : 'offline';
    if (!stage) {
        updateControls();
    }
}

function applyState(live, items) {
    online = true;
    renderLive(live, items);
    if (!stage) {
        renderService(items);
    }
    showConnection();
}

async function refreshSystem() {
    try {
        requiresLogin = (await request('core/system')).login_required;
        updateControls();
    } catch {
        // The next poll or push shows the connection state
    }
}

/**
 * OpenLP pushes every change as it happens (server-sent events), so the page updates at once and the phone does
 * not ask all the time. The browser reconnects by itself when the connection drops.
 */
function connectPush() {
    if (!window.EventSource) {
        return;
    }
    pushSource?.close();
    const url = new URL('../../events', api);
    if (token) {
        url.searchParams.set('token', token);
    }
    pushSource = new EventSource(url);
    pushSource.onmessage = event => {
        lastPush = Date.now();
        const state = JSON.parse(event.data);
        applyState(state.live, state.service);
    };
    pushSource.onerror = () => {
        online = Date.now() - lastPush < PUSH_FRESH_MS && online;
        showConnection();
    };
}

/**
 * The fallback: ask for the state now and then. It only runs while no push has arrived lately, for example on
 * a browser without server-sent events or while the remote asks for a login the stream cannot carry.
 */
async function poll() {
    try {
        if (Date.now() - lastPush >= PUSH_FRESH_MS) {
            const [live, items] = await Promise.all([request('controller/live-items'), request('service/items')]);
            applyState(live, items);
        }
    } catch {
        online = false;
        showConnection();
    } finally {
        window.setTimeout(poll, POLL_MS);
    }
}

async function command(path, body, onSuccess) {
    if (!online || busy) {
        return;
    }
    busy = true;
    feedback('');
    updateControls();
    try {
        const result = await request(path, body);
        onSuccess?.(result);
    } catch (error) {
        if (error.message === '401') {
            token = '';
            requiresLogin = true;
            feedback(path === 'core/login' ? t('Invalid username or password.') : t('Sign in again to unlock controls.'));
        } else {
            feedback(t('Could not confirm the command. Check the live view before trying again.'));
        }
    } finally {
        busy = false;
        updateControls();
    }
}

if (stage) {
    const updateClock = () => {
        byId('clock').textContent = new Date().toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
    };
    updateClock();
    window.setInterval(updateClock, 1000);
} else {
    byId('login').addEventListener('submit', event => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = new FormData(form);
        command('core/login', Object.fromEntries(data), result => {
            token = result.token;
            form.reset();
            connectPush();
        });
    });
    byId('display-controls').addEventListener('click', event => {
        const display = event.target.dataset.display;
        if (display && !event.target.disabled) {
            command('core/display', {display});
        }
    });
    byId('slide-controls').addEventListener('click', event => {
        const action = event.target.dataset.progress;
        if (action && !event.target.disabled) {
            command('controller/progress', {action});
        }
    });
    byId('service').addEventListener('click', event => {
        const id = event.target.dataset.item;
        if (id && !event.target.disabled) {
            command('service/show', {id});
        }
    });
}

refreshSystem();
connectPush();
poll();
