import getpass
import os
import secrets
import stat
import string
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Callable

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

#####################
##### VARIABLES #####
#####################

password_length = 128  # Length of the password for decryption
key_derivation_iterations = 2_000_000  # High iterations number (Bigger => Better => Needs more time encrypting/decrypting)
default_filename = "secrets.key"  # Default file name of the secret (Only for saving secrets as a file)
chunk_size = 1024 * 1024

#####################
####### LOGIC #######
#####################

def generate_random_password(password_length):
    characters = string.ascii_letters + string.digits + string.punctuation
    password = ''.join(secrets.choice(characters) for _ in range(password_length))
    return password

def derive_key(password, salt, key_derivation_iterations):
    # PBKDF2HMAC (Key Derivation Function)
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA512(),
        length=32,
        salt=salt,
        iterations=key_derivation_iterations,
        backend=default_backend()
    )
    return kdf.derive(password.encode())

def _replace_file_with_stream(filename, transform: Callable[[BinaryIO, BinaryIO], None]):
    """Replace a regular file only after its streamed transformation succeeds."""
    target = Path(os.path.abspath(filename))
    if target.is_symlink():
        raise ValueError("Symlink inputs are not supported.")

    source_fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    temporary_path = None
    try:
        with os.fdopen(source_fd, "rb") as source:
            source_fd = -1
            source_info = os.fstat(source.fileno())
            if not stat.S_ISREG(source_info.st_mode):
                raise ValueError("Input must be a regular file.")
            if source_info.st_nlink > 1:
                raise ValueError("Hard-linked files are not supported.")

            with tempfile.NamedTemporaryFile(
                mode="w+b", prefix=".crypt_file_", suffix=".tmp",
                dir=target.parent, delete=False
            ) as temporary:
                temporary_path = Path(temporary.name)
                transform(source, temporary)
                temporary.flush()
                # Retain rwx permissions without giving new content special bits.
                permissions = stat.S_IMODE(source_info.st_mode) & 0o777
                if hasattr(os, "fchmod"):
                    os.fchmod(temporary.fileno(), permissions)
                else:
                    os.chmod(temporary_path, permissions)
                os.fsync(temporary.fileno())

        os.replace(temporary_path, target)
        temporary_path = None
    finally:
        if source_fd >= 0:
            os.close(source_fd)
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def encrypt_file(filename, password):
    salt = os.urandom(16)
    key = derive_key(password, salt, key_derivation_iterations)
    iv = os.urandom(12)
    encryptor = Cipher(
        algorithms.AES(key), modes.GCM(iv), backend=default_backend()
    ).encryptor()

    def encrypt_stream(source, destination):
        # Keep the original layout: salt, IV, tag, then ciphertext.
        destination.write(salt + iv + b"\x00" * 16)
        while chunk := source.read(chunk_size):
            destination.write(encryptor.update(chunk))
        destination.write(encryptor.finalize())
        destination.seek(28)
        destination.write(encryptor.tag)

    _replace_file_with_stream(filename, encrypt_stream)


def decrypt_file(filename, password):
    def decrypt_stream(source, destination):
        header = source.read(44)
        if len(header) != 44:
            raise ValueError("Encrypted file is too short.")

        salt, iv, tag = header[:16], header[16:28], header[28:44]
        key = derive_key(password, salt, key_derivation_iterations)
        decryptor = Cipher(
            algorithms.AES(key), modes.GCM(iv, tag), backend=default_backend()
        ).decryptor()

        while chunk := source.read(chunk_size):
            destination.write(decryptor.update(chunk))
        # GCM plaintext is not trusted until this verifies the tag.
        destination.write(decryptor.finalize())

    _replace_file_with_stream(filename, decrypt_stream)

def get_timestamped_filename(base_filename):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name, ext = os.path.splitext(base_filename)
    return f"{name}_{timestamp}{ext}"

def save_password_to_file(secrets_file_name, _password):
    timestamped_name = get_timestamped_filename(secrets_file_name)
    name, ext = os.path.splitext(timestamped_name)
    suffix = 0
    while True:
        candidate = timestamped_name if suffix == 0 else f"{name}_{suffix}{ext}"
        try:
            descriptor = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            break
        except FileExistsError:
            suffix += 1

    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(_password)
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        os.unlink(candidate)
        raise
    print(f"Password saved to {candidate}")

def start_file_encryption(_filename, _password):
    print(f"Starting encryption ...")
    encrypt_file(_filename, _password)
    print(f"File \"{_filename}\" got successfully encrypted.")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("\n######################################\n")
        print("""--- Encrypt ---
            \n1. Start script:
            \npython crypt_file.py encrypt <path_to_file>
            \n2. Save password
            \n3. Define decryption password output (File/Console)
            \n
            """)
        print("""--- Decrypt ---
            \n1. Start script:
            \npython crypt_file.py decrypt <path_to_file>
            \n2. Paste in password
            """)
        print("######################################\n")
        sys.exit(1)

    action = sys.argv[1]
    filename = sys.argv[2]

    if action == "encrypt":
        # Generate random password
        password = generate_random_password(password_length)

        # Ask user where to output the password
        output_choice = input("Do you want to save the password to a file or print it to the console? ([f]ile/[c]onsole): ").strip().lower()

        if output_choice in ["file", "f"]:
            secrets_file_name = input(f"Enter the filename to save the password (Empty for default: {default_filename}): ").strip()
            
            if not secrets_file_name:
                secrets_file_name = default_filename
            else:
                secrets_file_name = str(Path(secrets_file_name).with_suffix(".key"))
            
            save_password_to_file(secrets_file_name, password)
            start_file_encryption(filename, password)
            
        elif output_choice in ["console", "c"]:
            print(f"Use this password to decrypt the file \"{filename}\":\n\n{password}\n")
            start_file_encryption(filename, password)
        else:
            print("Invalid choice. Password will not be saved.")
        
    elif action == "decrypt":
        get_password = getpass.getpass(prompt="Password: ")
        password = get_password
        try:
            decrypt_file(filename, password)
        except (InvalidTag, ValueError):
            print("Encryption failed. Wrong password or broken file?", file=sys.stderr)
            sys.exit(1)
        print(f"File {filename} decrypted.")
    else:
        print("Error. Use 'encrypt' or 'decrypt'.")
        sys.exit(1)
