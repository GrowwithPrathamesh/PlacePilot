"""First-time setup for real use: master data (skills, roles, question bank) + the Admin account. No demo users."""

from .seed_demo import Command as SeedCommand


class Command(SeedCommand):
    help = "Create master data (departments, skills, job roles, practice sets) and the Admin account from .env."
    master_only = True
