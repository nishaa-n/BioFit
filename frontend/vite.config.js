import {defineConfig} from 'vite';
export default defineConfig({server:{proxy:{'/api':'http://127.0.0.1:5001'}},build:{copyPublicDir:false,rollupOptions:{output:{manualChunks:{charts:['recharts']}}}}});
