import { createServer } from 'node:http';
import { createProxyMiddleware } from '@nvidia/nvcf-proxy';

const allowedMethods = new Set(['GET', 'POST', 'DELETE']);
let proxy;

function nvcfProxy() {
    const { NVCF_API_KEY, NVCF_FUNCTION_ID, NVCF_FUNCTION_VERSION_ID } = process.env;
    if (!NVCF_API_KEY || !NVCF_FUNCTION_ID || !NVCF_FUNCTION_VERSION_ID) return undefined;
    return proxy ??= createProxyMiddleware({
        endpoint: 'https://grpc.nvcf.nvidia.com',
        enableLogging: false,
        functionDetails: {
            apiKey: NVCF_API_KEY,
            functionId: NVCF_FUNCTION_ID,
            functionVersionId: NVCF_FUNCTION_VERSION_ID,
        },
    });
}

function authorizeRequest(request, isUpgrade) {
    const url = new URL(request.url ?? '/', 'http://localhost');
    if (url.pathname !== '/sign_in' && url.pathname !== '/api/sign_in') return 404;
    if (!allowedMethods.has(request.method)) return 405;
    if (request.headers['sec-fetch-site'] === 'cross-site') return 403;

    const host = request.headers.host;
    const scheme = process.env.VERCEL ? 'https' : 'http';
    const origin = request.headers.origin;
    if ((isUpgrade || origin) && origin !== `${scheme}://${host}`) return 403;
    if (!nvcfProxy()) return 503;

    // Vercel may expose the function path after applying the public route rewrite.
    request.url = '/sign_in' + url.search;
    delete request.headers['x-vercel-protection-bypass'];
    delete request.headers['x-vercel-set-bypass-cookie'];
    return 200;
}

const server = createServer((request, response) => {
    const status = authorizeRequest(request, false);
    if (status !== 200) {
        response.writeHead(status, { 'cache-control': 'no-store' }).end();
        return;
    }
    proxy(request, response);
});

server.on('upgrade', (request, socket, head) => {
    const status = authorizeRequest(request, true);
    if (status !== 200) {
        const message = { 403: 'Forbidden', 404: 'Not Found', 405: 'Method Not Allowed', 503: 'Service Unavailable' };
        socket.end(`HTTP/1.1 ${status} ${message[status]}\r\nConnection: close\r\nContent-Length: 0\r\n\r\n`);
        return;
    }
    proxy.upgrade(request, socket, head);
});

export default server;
