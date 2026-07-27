#!/usr/bin/env python3
"""Shared env-var loading for the ops OS tools.

Real process environment variables always take precedence over `.env`.
"""
import os
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent


def _load_env():
    env_path = ROOT / ".env"
    if env_path.is_file():
        for key, value in dotenv_values(env_path).items():
            os.environ.setdefault(key, value)


_load_env()


def get(key, default=None, required=False):
    value = os.environ.get(key, default)
    if required and not value:
        raise RuntimeError(f"Missing required env var: {key}")
    return value
