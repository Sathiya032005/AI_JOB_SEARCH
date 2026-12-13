#!/usr/bin/env python
"""Django commands, e.g. `python manage.py migrate`."""
import sys

from jobagent.desktop import configure_env

if __name__ == "__main__":
    configure_env()
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
