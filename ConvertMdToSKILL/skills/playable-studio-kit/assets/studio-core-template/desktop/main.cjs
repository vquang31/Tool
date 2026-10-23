const { app, BrowserWindow } = require('electron');
const path = require('node:path');
app.whenReady().then(() => { const win = new BrowserWindow({ width: 1440, height: 900, backgroundColor: '#101722' }); win.loadFile(path.join(__dirname, '..', 'dist', 'index.html')); });
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
