"""WSGI entry point for FORENSIQx backend."""

from app import create_app

app = create_app()
