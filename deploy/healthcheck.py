"""Container health: does a worker answer HTTP at all? It touches no database.

Any response counts, including the redirect to HTTPS that a plain request receives.
Database readiness is `/health/ready/`, which stays opt-in.
"""
import http.client
import os
import sys


def answers(port=8000, timeout=3):
    host = os.environ.get('DAROOBANK_ALLOWED_HOSTS', '').split(',')[0].strip().lstrip('.') or 'localhost'
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        connection.request('HEAD', '/health/live/', headers={'Host': host})
        return connection.getresponse().status < 500
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


if __name__ == '__main__':
    sys.exit(0 if answers() else 1)
