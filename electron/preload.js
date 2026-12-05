const { contextBridge, ipcRenderer, webUtils } = require('electron');
const inv = (c, ...a) => ipcRenderer.invoke(c, ...a);
contextBridge.exposeInMainWorld('gs', {
  api: (p, b) => inv('api', p, b),
  openFile: o => inv('open-file', o),
  saveFile: o => inv('save-file', o),
  openPath: p => inv('open-path', p),
  showItem: p => inv('show-item', p),
  openUrl: u => inv('open-url', u),
  readText: p => inv('read-text', p),
  locale: () => inv('locale'),
  win: a => inv('win', a),
  pathOf: f => webUtils.getPathForFile(f),
});
