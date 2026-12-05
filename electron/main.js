const { app, BrowserWindow, ipcMain, dialog, shell } = require('electron');
const { spawn } = require('child_process');
const crypto = require('crypto');
const http = require('http');
const path = require('path');
const fs = require('fs');

const TOKEN = crypto.randomBytes(16).toString('hex');
let py = null, port = 0, win = null;

function startEngine() {
  return new Promise((resolve, reject) => {
    const root = app.isPackaged ? path.dirname(process.execPath) : path.join(__dirname, '..');
    const exe = app.isPackaged ? path.join(root, 'GloSkelEngine.exe') : (process.env.GLOSKEL_PY || 'python');
    const args = app.isPackaged ? [TOKEN] : [path.join(__dirname, 'engine.py'), TOKEN];
    py = spawn(exe, args, { cwd: root, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } });
    let buf = '';
    py.stdout.on('data', d => {
      buf += d.toString();
      const m = buf.match(/PORT (\d+)/);
      if (m && !port) { port = +m[1]; resolve(); }
    });
    py.on('error', reject);
    py.on('exit', c => { if (!port) reject(new Error('engine exited ' + c)); });
  });
}

function call(p, body) {
  return new Promise((resolve, reject) => {
    const data = body === undefined ? '' : JSON.stringify(body);
    const req = http.request({ host: '127.0.0.1', port, path: p, method: 'POST', headers: { 'X-Token': TOKEN, 'Content-Length': Buffer.byteLength(data), 'Content-Type': 'application/json' } }, res => {
      let s = '';
      res.setEncoding('utf8');
      res.on('data', c => (s += c));
      res.on('end', () => { try { const j = JSON.parse(s); res.statusCode === 200 ? resolve(j) : reject(new Error(j.error || res.statusCode)); } catch (e) { reject(e); } });
    });
    req.on('error', reject);
    req.end(data);
  });
}

ipcMain.handle('api', (_, p, body) => call(p, body));
ipcMain.handle('open-file', async (_, o) => { const r = await dialog.showOpenDialog(win, o); return r.canceled ? null : r.filePaths; });
ipcMain.handle('save-file', async (_, o) => { const r = await dialog.showSaveDialog(win, o); return r.canceled ? null : r.filePath; });
ipcMain.handle('open-path', (_, p) => shell.openPath(p));
ipcMain.handle('show-item', (_, p) => shell.showItemInFolder(p));
ipcMain.handle('open-url', (_, u) => { if (/^https:\/\//.test(u)) shell.openExternal(u); });
ipcMain.handle('read-text', (_, p) => fs.readFileSync(p, 'utf8'));
ipcMain.handle('locale', () => app.getLocale());
ipcMain.handle('win', (_, a) => { if (!win) return; if (a === 'min') win.minimize(); else if (a === 'max') win.isMaximized() ? win.unmaximize() : win.maximize(); else win.close(); });

async function boot() {
  win = new BrowserWindow({ width: 1280, height: 820, minWidth: 1100, minHeight: 700, backgroundColor: '#070C08', frame: false, show: false, title: 'Glo.Skel',
    icon: path.join(__dirname, 'assets', 'icon.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false } });
  win.removeMenu();
  win.once('ready-to-show', () => win.show());
  try { await startEngine(); } catch (e) { dialog.showErrorBox('Glo.Skel', 'Python engine failed: ' + e.message + '\nSet GLOSKEL_PY to python.exe'); app.quit(); return; }
  win.loadFile(path.join(__dirname, 'ui', 'index.html'));
}

app.whenReady().then(boot);
app.on('before-quit', () => { if (py) py.kill(); });
app.on('window-all-closed', () => app.quit());
