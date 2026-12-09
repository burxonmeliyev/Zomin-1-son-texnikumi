"""gunicorn sozlamalari: gunicorn -c deploy/gunicorn.conf.py config.wsgi:application"""

bind = '127.0.0.1:8000'      # faqat nginx ko'radi, tashqariga ochilmaydi
workers = 3                  # (2 x CPU) + 1 atrofida; SQLite uchun ko'p qilmang
threads = 2
timeout = 120                # katta fayl yuklash uchun
graceful_timeout = 30
max_requests = 1000          # xotira oqishidan himoya: worker vaqti-vaqti bilan yangilanadi
max_requests_jitter = 100
limit_request_line = 4094
limit_request_fields = 100
accesslog = '-'
errorlog = '-'
forwarded_allow_ips = '127.0.0.1'
