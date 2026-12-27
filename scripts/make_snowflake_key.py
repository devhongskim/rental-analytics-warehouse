"""Generate a key pair for Snowflake's pipeline_user.

The private key is saved OUTSIDE the repository, in your home folder. The public key is
printed so you can attach it to the user in Snowflake.
Usage: python -m scripts.make_snowflake_key
"""
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

key_dir = Path.home() / ".snowflake"
key_dir.mkdir(exist_ok=True)
private_path = key_dir / "rental_dw_key.p8"

if private_path.exists():
    raise SystemExit(f"{private_path} already exists. Not overwriting it.")

private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

private_path.write_bytes(private_key.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
))

public_pem = private_key.public_key().public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo,
).decode()
public_body = "".join(line for line in public_pem.splitlines() if "-----" not in line)

print(f"Private key saved to: {private_path}")
print("\nRun this in Snowsight (as ACCOUNTADMIN):\n")
print(f"alter user pipeline_user set rsa_public_key = '{public_body}';")