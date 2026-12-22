"""Server settings for the production image; see docs/PRODUCTION_DEPLOYMENT_PLAN.md."""
import os

from daroobank.log_format import production_logging

bind = '0.0.0.0:8000'
worker_class = 'gthread'
# Each busy thread can hold one PostgreSQL connection: workers * threads per container.
workers = int(os.environ.get('WEB_CONCURRENCY', '2'))
threads = 4
timeout = 30
graceful_timeout = 30
max_requests = 1000
max_requests_jitter = 100
# The heartbeat file must not wait on a disk, and the root filesystem may be read-only.
worker_tmp_dir = '/dev/shm'
# Only daroobank.middleware.TrustedProxySchemeMiddleware decides whether a forwarded
# scheme is believed; by default the server would also believe a loopback peer.
forwarded_allow_ips = ''
control_socket_disable = True
# Request lines hold search terms and addresses, so the proxy owns any access log.
accesslog = None
errorlog = None
logconfig_dict = production_logging()
