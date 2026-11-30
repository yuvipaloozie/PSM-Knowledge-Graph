"""Run the Dash app locally using a production WSGI server."""
import os
from waitress import serve
from dashboard.app import server

if __name__ == '__main__':
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', '8055'))
    print(f'PSM Safety Twin: http://{host}:{port}', flush=True)
    serve(server, host=host, port=port, threads=6)
