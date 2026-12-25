import os

# Dummy keys so the tests run without a .env file. Set before app modules load.
os.environ["API_KEYS"] = "testkey123"
os.environ["ADMIN_KEY"] = "adminkey789"
