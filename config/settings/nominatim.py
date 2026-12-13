from config.env import env

# Nominatim's usage policy asks for a contact email in the User-Agent.
NOMINATIM_EMAIL = env("NOMINATIM_EMAIL", default="")
