import { defineConfig } from 'vite';

const port = 5179;
const backend = `http://127.0.0.1:${Number(process.env.EDGE_ATLAS_PORT || 5178)}`;
const privateDirs = ['public', 'snapshot', 'snapshot-runs', 'viewer-browser', 'test-results'];

export default defineConfig({
  // The exporter keeps private state here, not distributable assets.
  publicDir: false,
  plugins: [{
    name: 'local-viewer-only',
    configureServer(server) {
      // Run before Vite's proxy: never manufacture a trusted Origin for a foreign POST.
      server.middlewares.use((req, res, next) => {
        const { host, origin } = req.headers;
        const boundPort = server.httpServer.address().port;
        const local = host === `127.0.0.1:${boundPort}` || host === `localhost:${boundPort}`;
        const matching = origin === `http://${host}`;
        const site = req.headers['sec-fetch-site'];
        const read = req.method === 'GET' || req.method === 'HEAD';
        if (!local || (site && !['none', 'same-origin'].includes(site)) ||
            (!matching && (!read || origin !== undefined))) {
          res.writeHead(403).end();
          return;
        }
        // publicDir:false alone still leaves Vite's project-root file routes.
        const path = req.url.split('?')[0];
        if (!/^\/(?:$|index\.html$|src\/|node_modules\/|@vite\/|@fs\/|api\/)/.test(path)) {
          res.writeHead(404).end();
          return;
        }
        next();
      });
    },
  }],
  server: {
    host: '127.0.0.1', port, strictPort: true, cors: false,
    fs: {
      strict: true, allow: ['index.html', 'src', 'node_modules'],
      deny: ['.env', '.env.*', '*.{crt,pem}', '**/.git/**', '**/data*.json',
        ...privateDirs.map(dir => `**/${dir}/**`)],
    },
    watch: { ignored: privateDirs.map(dir => `**/${dir}/**`) },
    proxy: {
      '^/api/': { target: backend, changeOrigin: true, headers: { Origin: backend }, ws: false },
    },
  },
});
