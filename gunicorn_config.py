import os

# Server socket
bind = "0.0.0.0:8000"
backlog = 2048

# Worker processes
workers = int(os.getenv('WEB_CONCURRENCY', 3))
worker_class = "sync"
worker_connections = 1000
timeout = 30
keepalive = 2

# Logging
accesslog = "-"
errorlog = "-"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# Process naming
proc_name = "omnilend_prod"

# SSL (terminate at reverse proxy like Render/Nginx)
# certfile = "/path/to/cert.pem"
# keyfile = "/path/to/key.pem"