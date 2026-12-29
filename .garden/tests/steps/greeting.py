"""Connects many times and sends each request together with the end of the encryption's greeting, as fast clients do.
usage: greeting.py PORT TIMES CA.pem   (fails when a request isn't answered)"""
import socket, ssl, sys, time
port, n = int(sys.argv[1]), int(sys.argv[2])
c = ssl.create_default_context(cafile=sys.argv[3])
req = b'GET /login HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n'
hung = ok = 0
for i in range(n):
    s = socket.create_connection(('127.0.0.1', port)); s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); s.settimeout(2)
    a, b = ssl.MemoryBIO(), ssl.MemoryBIO(); t = c.wrap_bio(a, b, server_hostname='localhost')
    try:
        t.do_handshake()
    except ssl.SSLWantReadError:
        pass
    s.sendall(b.read())
    try:
        while True:
            a.write(s.recv(65536))
            try:
                t.do_handshake()
                break
            except ssl.SSLWantReadError:
                pass
        t.write(req); s.sendall(b.read())
        ok += bool(s.recv(100))
    except TimeoutError: hung += 1
    s.close()
print('%d answered, %d never answered' % (ok, hung))
sys.exit(hung > 0)
