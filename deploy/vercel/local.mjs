import { once } from 'node:events';
import { preview } from 'vite';
import signaling from './api/sign_in.mjs';

signaling.listen(0, '127.0.0.1');
await once(signaling, 'listening');
const address = signaling.address();
const server = await preview({
    preview: {
        host: '127.0.0.1',
        port: Number(process.env.LAGINA_PORT || 5182),
        strictPort: true,
        proxy: {
            '/sign_in': { target: `http://127.0.0.1:${address.port}`, ws: true },
        },
    },
});
server.printUrls();
