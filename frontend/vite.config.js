import {defineConfig} from 'vite';
export default defineConfig(({mode})=>({publicDir:mode==='device'?false:'public',base:mode==='device'?'/':(process.env.GOLDI_BASE||'./'),build:{outDir:mode==='device'?'device-dist':'dist',rollupOptions:{input:mode==='device'?'device.html':'index.html'}},server:{proxy:{'/api':'http://127.0.0.1:8097'}}}));
