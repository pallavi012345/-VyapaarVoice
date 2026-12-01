import os
from app import create_app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3000))
    debug = os.environ.get('FLASK_DEBUG', 'false').lower() in ('true', '1')
    # Run bound to 0.0.0.0 so it is accessible within and outside Docker container
    app.run(host='0.0.0.0', port=port, debug=debug)
