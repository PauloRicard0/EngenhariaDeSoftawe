"""HTTP transport and bounded server infrastructure, isolated from business routes."""
import hashlib
import logging
import os
import re
import ssl
import threading
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from access import ROUTES
from deployment import request_client_ip
from storage import encode
import http_compression
import performance
import state_delta
import visit_cache
import operational_state
import state_read_cache
import tv_registry
import network_security

class BoundedServer(ThreadingHTTPServer):
    request_queue_size = 64
    worker_limit = 24

    def __init__(self,*args,**kwargs):
        self.slots=threading.BoundedSemaphore(self.worker_limit)
        self.monitor=performance.Monitor()
        self.state_delta=state_delta.DeltaCache()
        self.visit_cache=visit_cache.VisitCache()
        self.projection_cache=operational_state.ProjectionCache()
        self.state_cache=state_read_cache.StateCache()
        self.tv_registry=tv_registry.Registry()
        self.security_lock=threading.Lock()
        self.network_security=None
        self.connection_log=None
        super().__init__(*args,**kwargs)

    def security_monitor(self):
        with self.security_lock:
            if self.network_security is None:
                self.network_security=network_security.SecurityMonitor(self.store.path)
            return self.network_security

    def connection_event(self,kind,ip=None,code=None):
        if self.connection_log is not None: self.connection_log.record(kind,ip,code)

    def get_request(self):
        socket, address = super().get_request()
        socket.settimeout(10)
        self.connection_event("tcp_accepted",address[0])
        return socket, address

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.monitor.reject()
            self.connection_event("worker_rejected",address[0])
            self.shutdown_request(request)
            return
        self.monitor.connection(1)
        try:
            super().process_request(request, address)
        except BaseException:
            self.monitor.connection(-1)
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            if isinstance(request,ssl.SSLSocket):
                try:
                    request.do_handshake()
                    self.connection_event('tls_ok',address[0])
                except TimeoutError:
                    self.connection_event('tls_timeout',address[0]); self.shutdown_request(request); return
                except ssl.SSLError:
                    self.connection_event('tls_failed',address[0]); self.shutdown_request(request); return
                except OSError:
                    self.connection_event('tls_disconnected',address[0]); self.shutdown_request(request); return
            super().process_request_thread(request, address)
        finally:
            self.monitor.connection(-1)
            self.slots.release()

# Em todas as respostas. A política de conteúdo (CSP) vai só nas páginas e nos scripts (CONTENT_SECURITY_POLICY).
SECURITY_HEADERS=(
    ('Referrer-Policy','no-referrer'),
    ('X-Frame-Options','DENY'),
    # O PCM não usa nenhum destes recursos do aparelho; recusá-los limita o estrago de um script indevido.
    ('Permissions-Policy','camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), '
                          'accelerometer=(), gyroscope=(), magnetometer=()'),
    ('Cross-Origin-Opener-Policy','same-origin'),
    ('Cross-Origin-Resource-Policy','same-origin'),
)
CONTENT_SECURITY_POLICY=("default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
                         "form-action 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")

def operational_transport_allowed(server, peer):
    """Never accept operational credentials over remote cleartext in production."""
    from ipaddress import ip_address
    try: local=ip_address(peer).is_loopback
    except ValueError: local=False
    return (local or bool(getattr(server,'tls_enabled',False)) or
            (bool(getattr(server,'lan_http',False)) and getattr(server,'environment','producao') in ('teste','homologacao')))


class TransportMixin:
    def send_response(self,code,message=None):
        self._metric_status=code
        super().send_response(code,message)

    def end_headers(self):
        for name,value in SECURITY_HEADERS:
            self.send_header(name,value)
        hsts=self.hsts()
        if hsts:
            self.send_header("Strict-Transport-Security",hsts)
        super().end_headers()

    def hsts(self):
        # Opcional: o navegador lembra o HSTS por meses e ele não se desfaz com uma reinstalação. Só entra quando a TI define
        # PCM_HSTS_MAX_AGE (segundos) e o acesso é mesmo por HTTPS (certificado próprio ou origem pública do IIS).
        seconds=os.environ.get('PCM_HSTS_MAX_AGE','').strip()
        https=getattr(self.server,'tls_enabled',False) or getattr(self.server,'public_origin',None)
        return 'max-age='+str(int(seconds)) if https and seconds.isdigit() and int(seconds)>0 else None

    def client_ip(self):
        return request_client_ip(self.client_address[0],getattr(self,'headers',None),
                                 bool(getattr(self.server,'public_origin',None)))

    def request_target(self):
        method=getattr(self,'command',None)
        path=getattr(self,'path','').partition('?')[0]
        # Record known paths only. Query parameters and credentials stay out of these logs.
        if path not in ROUTES.get(method,{}) and path not in ('/','/healthz','/mobile-check'):
            path='-'
        return method if method in ROUTES else 'HTTP',path

    def log_request(self,code='-',size='-'):
        method,path=self.request_target()
        logging.getLogger('pcm.http').info('%s %s %s %s',self.client_ip(),method,path,code)

    def check_origin(self):
        if self.headers.get('Sec-Fetch-Site')=='cross-site':
            raise PermissionError('Origem inválida.')
        origins=self.headers.get_all('Origin',[])
        if not origins:
            return
        public_origin=getattr(self.server,'public_origin',None)
        try:
            if len(origins)==1:
                if public_origin and origins[0]==public_origin:
                    return
                if not public_origin and urlsplit(origins[0]).netloc==self.headers.get('Host') and urlsplit(origins[0]).scheme==('https' if getattr(self.server,'tls_enabled',False) else 'http'):
                    return
        except ValueError:
            pass
        raise PermissionError('Origem inválida.')

    def send_data(self,value,status=200,cookie=None,conditional=False):
        # O corpo é montado agora: se falhar, a escrita em andamento é desfeita. O envio espera o commit, se houver escrita.
        body=encode(value).encode()
        hold=getattr(getattr(getattr(self,'server',None),'store',None),'hold',None)
        if hold is not None and hold(lambda: self.send_body(body,status,cookie,conditional)):
            return
        self.send_body(body,status,cookie,conditional)

    def send_body(self,body,status=200,cookie=None,conditional=False):
        # Resposta grande e sem cookie vai em gzip para quem aceita. O ETag identifica o corpo original e a codificação, para a
        # conferência (304) não custar nem a compressão.
        vary=http_compression.compressible(body,cookie)
        packed=vary and http_compression.accepts_gzip(self.headers.get('Accept-Encoding',''))
        tag='"'+hashlib.sha256(body).hexdigest()+('-gzip' if packed else '')+'"' if conditional else None
        if tag and self.headers.get('If-None-Match')==tag:
            self.send_response(304)
            self.send_header('Cache-Control','no-store')
            self.send_header('ETag',tag)
            if vary:
                self.send_header('Vary','Accept-Encoding')
            self.end_headers()
            return
        if packed:
            body=http_compression.compress(body)
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        if packed:
            self.send_header('Content-Encoding','gzip')
        if vary:
            self.send_header('Vary','Accept-Encoding')
        if cookie:
            self.send_header('Set-Cookie',cookie)
        if tag:
            self.send_header('ETag',tag)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.write_body(body)

    def write_body(self,body):
        self.wfile.write(body)
        self._security_tx=getattr(self,'_security_tx',0)+len(body)

    def body_length(self):
        """Accept only one unambiguous, decimal Content-Length; no chunked request bodies."""
        lengths=self.headers.get_all('Content-Length',[])
        if self.headers.get_all('Transfer-Encoding',[]) or len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,10}',lengths[0].strip()):
            self.close_connection=True
            raise ValueError('Comprimento ou codificação da requisição inválidos.')
        return int(lengths[0])

    def read_body(self,size,incomplete):
        body=self.rfile.read(size)
        self._security_rx=getattr(self,'_security_rx',0)+len(body)
        if len(body)!=size:
            self.close_connection=True
            raise ValueError(incomplete)
        return body

